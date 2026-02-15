"""
CW Language Semantic Analyzer — Phase 3
Part of the CyberWorld (CW) compiler pipeline.

Pipeline: Lexer → Parser → Semantic → IR → Optimizer → Backend

Walks the AST and performs:
  1. Symbol resolution    — every name refers to a declared symbol
  2. Type inference       — every expression has a type
  3. Layer enforcement    — @metal can't use @app-only constructs
  4. Shadow validation    — const can't be shadowed, chains are valid
  5. Scope management     — const (global), let (block), var (global)
  6. Bit size tracking    — collects all values per variable (for Phase 6 optimizer)
  7. Error reporting      — "Error [line:col]: message" format

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
from typing import Optional
from .ast_nodes import *


# ---------------------------------------------------------------------------
# Layers
# ---------------------------------------------------------------------------

LAYER_RANK = {"metal": 0, "sys": 1, "app": 2, None: 2}

# Which node types are forbidden in which layers
METAL_FORBIDDEN = {ClassDecl, TraitDecl, ImplDecl, AsyncBlock, AwaitExpr}
SYS_FORBIDDEN   = {ClassDecl}


# ---------------------------------------------------------------------------
# Type system  (lightweight — full type classes come in Phase 4)
# ---------------------------------------------------------------------------

class CWType:
    """Represents the inferred CW type of a symbol or expression."""

    # Primitive type names
    UNKNOWN  = "unknown"   # not yet resolved
    NUMBER   = "number"
    DECIMAL  = "decimal"
    ALPHA    = "alpha"
    ALNUM    = "alnum"
    BOOL     = "bool"
    BYTE     = "byte"
    U8 = "u8"; U16 = "u16"; U32 = "u32"; U64 = "u64"
    I8 = "i8"; I16 = "i16"; I32 = "i32"; I64 = "i64"
    F32 = "f32"; F64 = "f64"
    PTR      = "ptr"
    VOID     = "void"
    ANY      = "any"

    # Friendly → precise mapping used for layer demotion
    FRIENDLY_TO_PRECISE = {
        NUMBER: U32, DECIMAL: F64, ALPHA: PTR, BOOL: U8, BYTE: U8,
    }

    # Which types are allowed per layer
    METAL_TYPES = {U8, U16, U32, U64, I8, I16, I32, I64, F32, F64, PTR, BOOL, BYTE, VOID}
    SYS_TYPES   = METAL_TYPES | {NUMBER, DECIMAL, ALPHA, ALNUM, BOOL, BYTE}
    APP_TYPES   = SYS_TYPES | {ANY, UNKNOWN}

    def __init__(self, name: str, nullable: bool = False):
        self.name     = name
        self.nullable = nullable

    def __repr__(self):
        return f"CWType({self.name})"

    def __eq__(self, other):
        if isinstance(other, CWType): return self.name == other.name
        if isinstance(other, str):    return self.name == other
        return False

    def is_numeric(self) -> bool:
        return self.name in {
            CWType.NUMBER, CWType.DECIMAL,
            CWType.U8, CWType.U16, CWType.U32, CWType.U64,
            CWType.I8, CWType.I16, CWType.I32, CWType.I64,
            CWType.F32, CWType.F64, CWType.BYTE,
        }

    def is_allowed_in(self, layer: Optional[str]) -> bool:
        if layer == "metal": return self.name in CWType.METAL_TYPES
        if layer == "sys":   return self.name in CWType.SYS_TYPES
        return True  # app allows everything


# Convenience singletons
T_NUMBER  = CWType(CWType.NUMBER)
T_DECIMAL = CWType(CWType.DECIMAL)
T_ALPHA   = CWType(CWType.ALPHA)
T_BOOL    = CWType(CWType.BOOL)
T_VOID    = CWType(CWType.VOID)
T_UNKNOWN = CWType(CWType.UNKNOWN)
T_ANY     = CWType(CWType.ANY)


def type_from_name(name: str) -> CWType:
    """Convert a type keyword string to a CWType."""
    return CWType(name)


# ---------------------------------------------------------------------------
# Symbol
# ---------------------------------------------------------------------------

class Symbol:
    """A declared name in a scope."""

    def __init__(self,
                 name:     str,
                 kind:     str,        # "const" | "let" | "var" | "fn" | "class" | "struct" | "param"
                 cw_type:  CWType,
                 node:     Node,
                 is_const: bool = False,
                 is_shadow: bool = False,
                 shadow_source: Optional[str] = None):
        self.name          = name
        self.kind          = kind
        self.cw_type       = cw_type
        self.node          = node
        self.is_const      = is_const
        self.is_shadow     = is_shadow
        self.shadow_source = shadow_source
        # Bit analysis: all literal values assigned to this symbol
        self.assigned_values: list[int | float] = []

    def __repr__(self):
        return f"Symbol({self.name}: {self.cw_type.name} [{self.kind}])"


# ---------------------------------------------------------------------------
# Scope
# ---------------------------------------------------------------------------

class Scope:
    """A symbol table for one lexical scope."""

    def __init__(self, parent: Optional[Scope] = None, name: str = "<scope>"):
        self.parent  = parent
        self.name    = name
        self.symbols: dict[str, Symbol] = {}

    def define(self, sym: Symbol):
        self.symbols[sym.name] = sym

    def lookup(self, name: str) -> Optional[Symbol]:
        """Walk up the scope chain."""
        if name in self.symbols:
            return self.symbols[name]
        if self.parent:
            return self.parent.lookup(name)
        return None

    def lookup_local(self, name: str) -> Optional[Symbol]:
        return self.symbols.get(name)


# ---------------------------------------------------------------------------
# Semantic Analyzer
# ---------------------------------------------------------------------------

class SemanticError(Exception):
    pass


# ---------------------------------------------------------------------------
# Stdlib module symbol table — Phase 14
# 'use metal.cpu' → bu semboller scope'a eklenir
# ---------------------------------------------------------------------------
_STDLIB_MODULES: dict[str, list] = {
    # metal layer
    "metal":         [("halt","fn",CWType("void")),("cli","fn",CWType("void")),("sti","fn",CWType("void")),("nop","fn",CWType("void"))],
    "metal.cpu":     [("halt","fn",CWType("void")),("cli","fn",CWType("void")),("sti","fn",CWType("void")),("nop","fn",CWType("void"))],
    "metal.port":    [("outb","fn",CWType("void")),("inb","fn",CWType("number")),("outw","fn",CWType("void")),("inw","fn",CWType("number"))],
    "metal.mem":     [("poke8","fn",CWType("void")),("peek8","fn",CWType("number")),("poke16","fn",CWType("void")),("peek16","fn",CWType("number")),("poke32","fn",CWType("void")),("peek32","fn",CWType("number"))],
    "metal.vga":     [("vga_write","fn",CWType("void")),("vga_clear","fn",CWType("void")),("vga_print","fn",CWType("void"))],
    # sys layer
    "sys":           [("exit","fn",CWType("void")),("getpid","fn",CWType("number")),("write","fn",CWType("number")),("read","fn",CWType("number"))],
    "sys.process":   [("exit","fn",CWType("void")),("getpid","fn",CWType("number")),("fork","fn",CWType("number"))],
    "sys.file":      [("write","fn",CWType("number")),("read","fn",CWType("number")),("close","fn",CWType("number"))],
    "sys.mem":       [("brk","fn",CWType("number"))],
    # core layer (all)
    "core":          [("min","fn",CWType("number")),("max","fn",CWType("number")),("abs","fn",CWType("number")),("clamp","fn",CWType("number"))],
    "core.math":     [("min","fn",CWType("number")),("max","fn",CWType("number")),("abs","fn",CWType("number")),("clamp","fn",CWType("number"))],
    "core.string":   [("len","fn",CWType("number")),("concat","fn",CWType("alpha")),("upper","fn",CWType("alpha")),("lower","fn",CWType("alpha")),("trim","fn",CWType("alpha")),("contains","fn",CWType("bool"))],
    # app layer
    "app":           [("list_new","fn",CWType("alpha")),("panic","fn",CWType("void")),("assert_eq","fn",CWType("void"))],
    "app.collections":[("list_new","fn",CWType("alpha")),("list_push","fn",CWType("void")),("list_pop","fn",CWType("number")),("list_len","fn",CWType("number")),("list_get","fn",CWType("number"))],
}

class SemanticAnalyzer:
    """
    Walk the AST, build scopes, infer types, enforce layer rules.

    Usage:
        analyzer = SemanticAnalyzer()
        analyzer.analyze(program_node)
        # analyzer.errors  — list of error strings
        # analyzer.warnings — list of warning strings
    """

    def __init__(self):
        self.errors:   list[str] = []
        self.warnings: list[str] = []
        self.layer:    Optional[str] = None   # current layer context
        self._global   = Scope(name="<global>")
        self._scope    = self._global
        self._fn_stack: list[FnDecl] = []     # for return type checking

    # ------------------------------------------------------------------
    # Public entry
    # ------------------------------------------------------------------

    def analyze(self, program: Program) -> bool:
        """Analyze the full AST. Returns True if no errors."""
        self.layer = program.layer
        self._register_builtins()
        for stmt in program.statements:
            self._visit(stmt)
        return len(self.errors) == 0

    # ------------------------------------------------------------------
    # Error / warning helpers
    # ------------------------------------------------------------------

    def _err(self, node: Node, msg: str):
        self.errors.append(f"Error [{node.line}:{node.col}]: {msg}")

    def _warn(self, node: Node, msg: str):
        self.warnings.append(f"Warning [{node.line}:{node.col}]: {msg}")

    # ------------------------------------------------------------------
    # Scope helpers
    # ------------------------------------------------------------------

    def _push(self, name: str = "<block>") -> Scope:
        self._scope = Scope(parent=self._scope, name=name)
        return self._scope

    def _pop(self):
        if self._scope.parent:
            self._scope = self._scope.parent

    def _define(self, sym: Symbol):
        self._scope.define(sym)

    def _lookup(self, name: str) -> Optional[Symbol]:
        return self._scope.lookup(name)

    # ------------------------------------------------------------------
    # Built-in symbols
    # ------------------------------------------------------------------

    def _register_builtins(self):
        """Register built-in functions and types in global scope."""
        builtins = [
            # @app stdlib
            ("print",       "fn", T_VOID),
            ("println",     "fn", T_VOID),
            ("read",        "fn", T_ALPHA),
            # @metal cpu
            ("halt",        "fn", T_VOID),
            ("cli",         "fn", T_VOID),
            ("sti",         "fn", T_VOID),
            ("nop",         "fn", T_VOID),
            # @metal port I/O
            ("outb",        "fn", T_VOID),
            ("inb",         "fn", T_NUMBER),
            ("outw",        "fn", T_VOID),
            ("inw",         "fn", T_NUMBER),
            ("outd",        "fn", T_VOID),
            ("ind",         "fn", T_NUMBER),
            # @metal memory
            ("poke8",       "fn", T_VOID),
            ("peek8",       "fn", T_NUMBER),
            ("poke16",      "fn", T_VOID),
            ("peek16",      "fn", T_NUMBER),
            ("poke32",      "fn", T_VOID),
            ("peek32",      "fn", T_NUMBER),
            # @metal vga
            ("vga_write",   "fn", T_VOID),
            ("vga_clear",   "fn", T_VOID),
            ("vga_print",   "fn", T_VOID),
            # @all inline asm
            ("asm",         "fn", T_VOID),
            # @sys process
            ("exit",        "fn", T_VOID),
            ("getpid",      "fn", T_NUMBER),
            ("fork",        "fn", T_NUMBER),
            # @sys file I/O
            ("write",       "fn", T_NUMBER),
            ("read",        "fn", T_NUMBER),
            ("close",       "fn", T_NUMBER),
            # @sys memory
            ("brk",         "fn", T_NUMBER),
            ("syscall",     "fn", T_NUMBER),
            # @core math (all layers)
            ("min",          "fn", T_NUMBER),
            ("max",          "fn", T_NUMBER),
            ("abs",          "fn", T_NUMBER),
            ("clamp",        "fn", T_NUMBER),
            # @core type conversion
            ("to_number",    "fn", T_NUMBER),
            ("to_alpha",     "fn", T_ALPHA),
            # @core string (app layer)
            ("len",          "fn", T_NUMBER),
            ("concat",       "fn", T_ALPHA),
            ("slice",        "fn", T_ALPHA),
            ("contains",     "fn", T_BOOL),
            ("split",        "fn", T_ALPHA),
            ("trim",         "fn", T_ALPHA),
            ("upper",        "fn", T_ALPHA),
            ("lower",        "fn", T_ALPHA),
            # @app collections
            ("list_new",     "fn", T_ALPHA),
            ("list_push",    "fn", T_VOID),
            ("list_pop",     "fn", T_NUMBER),
            ("list_len",     "fn", T_NUMBER),
            ("list_get",     "fn", T_NUMBER),
            # @app error handling
            ("panic",        "fn", T_VOID),
            ("assert_eq",    "fn", T_VOID),
        ]
        for name, kind, typ in builtins:
            # Create minimal node for position
            dummy = Node()
            self._global.define(Symbol(name=name, kind=kind,
                                       cw_type=typ, node=dummy))

    # ------------------------------------------------------------------
    # Layer checks
    # ------------------------------------------------------------------

    def _check_layer(self, node: Node):
        """Enforce layer restrictions on node types."""
        if self.layer == "metal":
            if type(node) in METAL_FORBIDDEN:
                self._err(node, f"{type(node).__name__} is not allowed in @metal layer")
        elif self.layer == "sys":
            if type(node) in SYS_FORBIDDEN:
                self._err(node, f"{type(node).__name__} is not allowed in @sys layer")

    def _check_type_layer(self, cw_type: CWType, node: Node):
        """Ensure a type is valid in the current layer."""
        if not cw_type.is_allowed_in(self.layer):
            self._err(node,
                f"type '{cw_type.name}' is not allowed in @{self.layer} layer — "
                f"use a precise type (u8, u16, u32...)")

    # ------------------------------------------------------------------
    # Main visitor dispatch
    # ------------------------------------------------------------------

    def _visit(self, node: Node) -> CWType:
        """Dispatch to the right visit method."""
        method = f"_visit_{type(node).__name__}"
        visitor = getattr(self, method, self._visit_unknown)
        return visitor(node)

    def _visit_unknown(self, node: Node) -> CWType:
        # Nodes we don't need to analyze (doc comments, etc.)
        return T_UNKNOWN

    # ------------------------------------------------------------------
    # Declarations
    # ------------------------------------------------------------------

    def _visit_ConstDecl(self, node: ConstDecl) -> CWType:
        val_type = self._visit(node.value)
        hint     = self._resolve_type_hint(node.type_hint)
        typ      = hint if hint != T_UNKNOWN else val_type
        self._check_type_layer(typ, node)
        sym = Symbol(name=node.name, kind="const", cw_type=typ,
                     node=node, is_const=True)
        self._track_value(sym, node.value)
        if self._scope.lookup_local(node.name):
            self._err(node, f"'{node.name}' is already declared in this scope")
        else:
            self._define(sym)
        return typ

    def _visit_LetDecl(self, node: LetDecl) -> CWType:
        val_type = self._visit(node.value) if node.value else T_UNKNOWN
        hint     = self._resolve_type_hint(node.type_hint)
        typ      = hint if hint != T_UNKNOWN else val_type
        self._check_type_layer(typ, node)
        sym = Symbol(name=node.name, kind="let", cw_type=typ, node=node)
        if node.value:
            self._track_value(sym, node.value)
        self._define(sym)
        return typ

    def _visit_VarDecl(self, node: VarDecl) -> CWType:
        val_type = self._visit(node.value) if node.value else T_UNKNOWN
        hint     = self._resolve_type_hint(node.type_hint)
        typ      = hint if hint != T_UNKNOWN else val_type
        self._check_type_layer(typ, node)
        sym = Symbol(name=node.name, kind="var", cw_type=typ, node=node)
        if node.value:
            self._track_value(sym, node.value)
        # var goes to global scope
        self._global.define(sym)
        return typ

    def _visit_ShadowDecl(self, node: ShadowDecl) -> CWType:
        source = self._lookup(node.source)
        if source is None:
            self._err(node, f"shadow source '{node.source}' is not declared")
            return T_UNKNOWN
        if source.is_const:
            self._err(node, f"cannot shadow a const — '{node.source}' is a universal constant")
            return T_UNKNOWN
        sym = Symbol(name=node.name, kind="let", cw_type=source.cw_type,
                     node=node, is_shadow=True, shadow_source=node.source)
        self._define(sym)
        return source.cw_type

    def _visit_FnDecl(self, node: FnDecl) -> CWType:
        self._check_layer(node)
        if node.is_async and self.layer == "metal":
            self._err(node, "async functions are not allowed in @metal layer")

        return_type = self._resolve_type_hint(node.return_type)
        sym = Symbol(name=node.name, kind="fn", cw_type=return_type, node=node)
        self._define(sym)

        self._push(f"fn:{node.name}")
        self._fn_stack.append(node)

        # Register params
        for param in node.params:
            pt = self._resolve_type_hint(param.type_hint) if param.type_hint else T_UNKNOWN
            self._define(Symbol(name=param.name, kind="param",
                                cw_type=pt, node=param))

        self._visit(node.body)
        self._fn_stack.pop()
        self._pop()
        return return_type

    def _visit_ClassDecl(self, node: ClassDecl) -> CWType:
        self._check_layer(node)
        sym = Symbol(name=node.name, kind="class",
                     cw_type=CWType(node.name), node=node)
        self._define(sym)

        if node.parent:
            parent_sym = self._lookup(node.parent)
            if parent_sym is None:
                self._err(node, f"parent class '{node.parent}' is not declared")

        self._push(f"class:{node.name}")
        for member in node.members:
            self._visit(member)
        self._pop()
        return CWType(node.name)

    def _visit_StructDecl(self, node: StructDecl) -> CWType:
        sym = Symbol(name=node.name, kind="struct",
                     cw_type=CWType(node.name), node=node)
        self._define(sym)
        self._push(f"struct:{node.name}")
        for field in node.fields:
            ft = self._resolve_type_hint(field.type_hint)
            self._check_type_layer(ft, field)
            self._define(Symbol(name=field.name, kind="let",
                                cw_type=ft, node=field))
        self._pop()
        return CWType(node.name)

    def _visit_TraitDecl(self, node: TraitDecl) -> CWType:
        self._check_layer(node)
        sym = Symbol(name=node.name, kind="trait",
                     cw_type=CWType(node.name), node=node)
        self._define(sym)
        self._push(f"trait:{node.name}")
        for method in node.methods:
            self._visit(method)
        self._pop()
        return CWType(node.name)

    def _visit_ImplDecl(self, node: ImplDecl) -> CWType:
        if node.trait_name:
            trait_sym = self._lookup(node.trait_name)
            if trait_sym is None:
                self._err(node, f"trait '{node.trait_name}' is not declared")
        target_sym = self._lookup(node.target)
        if target_sym is None:
            self._err(node, f"type '{node.target}' is not declared")
        self._push(f"impl:{node.target}")
        for method in node.methods:
            self._visit(method)
        self._pop()
        return T_VOID

    def _visit_UseDecl(self, node: UseDecl) -> CWType:
        """
        Modül import: 'use metal.serial' gibi.
        Modülün tüm public sembollerini mevcut scope'a ekle.
        Phase 14: stdlib modül sistemi.
        """
        parts  = node.path.split(".")
        layer  = parts[0]  # metal / sys / core / app
        module = parts[1] if len(parts) > 1 else None

        # Modülü scope'a kaydet (dot-access için: metal.halt şeklinde)
        self._define(Symbol(name=layer, kind="module",
                            cw_type=T_UNKNOWN, node=node))

        # Stdlib sembollerini direkt scope'a da ekle (unqualified kullanım)
        stdlib_exports = _STDLIB_MODULES.get(node.path, [])
        dummy = node
        for sym_name, sym_kind, sym_type in stdlib_exports:
            if not self._global.lookup_local(sym_name):
                self._global.define(Symbol(name=sym_name, kind=sym_kind,
                                           cw_type=sym_type, node=dummy))
        return T_VOID

    def _visit_FieldDecl(self, node: FieldDecl) -> CWType:
        ft = self._resolve_type_hint(node.type_hint)
        self._check_type_layer(ft, node)
        return ft

    # ------------------------------------------------------------------
    # Statements
    # ------------------------------------------------------------------

    def _visit_Block(self, node: Block) -> CWType:
        self._push("<block>")
        last = T_VOID
        for stmt in node.stmts:
            last = self._visit(stmt)
        self._pop()
        return last

    def _visit_ReturnStmt(self, node: ReturnStmt) -> CWType:
        val_type = self._visit(node.value) if node.value else T_VOID
        return val_type

    def _visit_ExprStmt(self, node: ExprStmt) -> CWType:
        return self._visit(node.expr)

    def _visit_BreakStmt(self, node: BreakStmt) -> CWType:
        return T_VOID

    def _visit_ContinueStmt(self, node: ContinueStmt) -> CWType:
        return T_VOID

    def _visit_IfStmt(self, node: IfStmt) -> CWType:
        self._visit(node.condition)
        self._visit(node.then_block)
        if node.else_block:
            self._visit(node.else_block)
        return T_VOID

    def _visit_ForStmt(self, node: ForStmt) -> CWType:
        iter_type = self._visit(node.iterable)
        self._push("<for>")
        # Loop variable
        elem_type = T_NUMBER if iter_type == T_UNKNOWN else iter_type
        self._define(Symbol(name=node.var, kind="let",
                            cw_type=elem_type, node=node))
        self._visit(node.body)
        self._pop()
        return T_VOID

    def _visit_WhileStmt(self, node: WhileStmt) -> CWType:
        self._visit(node.condition)
        self._visit(node.body)
        return T_VOID

    def _visit_LoopStmt(self, node: LoopStmt) -> CWType:
        self._visit(node.body)
        return T_VOID

    def _visit_MatchStmt(self, node: MatchStmt) -> CWType:
        self._visit(node.value)
        for arm in node.arms:
            self._push("<match_arm>")
            self._visit(arm.pattern)
            if arm.guard:
                self._visit(arm.guard)
            self._visit(arm.body)
            self._pop()
        return T_VOID

    def _visit_MatchArm(self, node: MatchArm) -> CWType:
        return self._visit(node.body)

    def _visit_TryStmt(self, node: TryStmt) -> CWType:
        self._visit(node.body)
        for catch in node.catches:
            self._push("<catch>")
            err_type = self._resolve_type_hint(catch.type_hint) if catch.type_hint else T_UNKNOWN
            self._define(Symbol(name=catch.name, kind="let",
                                cw_type=err_type, node=catch))
            self._visit(catch.body)
            self._pop()
        if node.finally_block:
            self._visit(node.finally_block)
        return T_VOID

    def _visit_AsyncBlock(self, node: AsyncBlock) -> CWType:
        self._check_layer(node)
        self._visit(node.body)
        return T_VOID

    # ------------------------------------------------------------------
    # Expressions
    # ------------------------------------------------------------------

    def _visit_BinaryExpr(self, node: BinaryExpr) -> CWType:
        lt = self._visit(node.left)
        rt = self._visit(node.right)
        # Arithmetic → numeric result
        if node.op in ("+", "-", "*", "/", "%"):
            if lt.is_numeric() and rt.is_numeric():
                return lt
            # String concat with +
            if node.op == "+" and (lt == T_ALPHA or rt == T_ALPHA):
                return T_ALPHA
        # Comparison → bool
        if node.op in ("==", "!=", "<", ">", "<=", ">=", "&&", "||"):
            return T_BOOL
        return lt

    def _visit_UnaryExpr(self, node: UnaryExpr) -> CWType:
        return self._visit(node.operand)

    def _visit_AssignExpr(self, node: AssignExpr) -> CWType:
        target_type = self._visit(node.target)
        val_type    = self._visit(node.value)

        # Check const assignment
        if isinstance(node.target, Identifier):
            sym = self._lookup(node.target.name)
            if sym and sym.is_const:
                self._err(node, f"cannot assign to const '{node.target.name}'")
            elif sym:
                self._track_value(sym, node.value)

        return target_type

    def _visit_CallExpr(self, node: CallExpr) -> CWType:
        fn_type = self._visit(node.callee)
        for arg in node.args:
            self._visit(arg)
        # If callee is a known function, return its type
        if isinstance(node.callee, Identifier):
            sym = self._lookup(node.callee.name)
            if sym:
                return sym.cw_type
        if isinstance(node.callee, FieldAccess):
            return T_UNKNOWN  # resolved in Phase 4 (type system)
        return T_UNKNOWN

    def _visit_FieldAccess(self, node: FieldAccess) -> CWType:
        self._visit(node.object)
        return T_UNKNOWN  # full resolution in Phase 4

    def _visit_IndexExpr(self, node: IndexExpr) -> CWType:
        self._visit(node.collection)
        self._visit(node.index)
        return T_UNKNOWN

    def _visit_BitSliceExpr(self, node: BitSliceExpr) -> CWType:
        self._visit(node.target)
        # Validate layer — bit slicing only in @metal and @sys
        if self.layer == "app":
            self._warn(node, "bit slicing is unusual in @app layer — consider @sys or @metal")
        return CWType(CWType.U8)   # result is always a byte-sized value

    def _visit_RangeExpr(self, node: RangeExpr) -> CWType:
        self._visit(node.start)
        self._visit(node.end)
        return T_NUMBER

    def _visit_IfExpr(self, node: IfExpr) -> CWType:
        self._visit(node.condition)
        t1 = self._visit(node.then_expr)
        t2 = self._visit(node.else_expr)
        return t1 if t1 == t2 else T_UNKNOWN

    def _visit_AwaitExpr(self, node: AwaitExpr) -> CWType:
        if self.layer == "metal":
            self._err(node, "await is not allowed in @metal layer")
        return self._visit(node.expr)

    def _visit_StructLiteralExpr(self, node) -> CWType:
        sym = self._lookup(node.type_name)
        if sym is None:
            self._err(node, f"type '{node.type_name}' is not declared")
        for fname, fval in node.fields:
            if fval:
                self._visit(fval)
        return CWType(node.type_name)

    # ------------------------------------------------------------------
    # Literals
    # ------------------------------------------------------------------

    def _visit_NumberLit(self, node: NumberLit) -> CWType:
        raw = node.value.replace("_", "")
        if "." in raw:
            return T_DECIMAL
        return T_NUMBER

    def _visit_StringLit(self, node: StringLit) -> CWType:
        return T_ALPHA

    def _visit_CharLit(self, node: CharLit) -> CWType:
        return CWType(CWType.U8)

    def _visit_BoolLit(self, node: BoolLit) -> CWType:
        return T_BOOL

    def _visit_Identifier(self, node: Identifier) -> CWType:
        sym = self._lookup(node.name)
        if sym is None:
            self._err(node, f"'{node.name}' is not declared")
            return T_UNKNOWN
        return sym.cw_type

    def _visit_SelfExpr(self, node: SelfExpr) -> CWType:
        sym = self._lookup("self")
        if sym:
            return sym.cw_type
        return T_UNKNOWN

    # ------------------------------------------------------------------
    # Type helpers
    # ------------------------------------------------------------------

    def _resolve_type_hint(self, hint: Optional[Node]) -> CWType:
        """Convert a type AST node to a CWType."""
        if hint is None:
            return T_UNKNOWN
        if isinstance(hint, TypeName):
            return type_from_name(hint.name)
        if isinstance(hint, PtrType):
            return CWType(CWType.PTR)
        if isinstance(hint, TupleType):
            return T_UNKNOWN  # Phase 4
        return T_UNKNOWN

    def _track_value(self, sym: Symbol, value_node: Node):
        """Record literal values assigned to a symbol for bit analysis."""
        if isinstance(value_node, NumberLit):
            raw = value_node.value.replace("_", "")
            try:
                if raw.startswith("0x") or raw.startswith("0X"):
                    sym.assigned_values.append(int(raw, 16))
                elif raw.startswith("0b") or raw.startswith("0B"):
                    sym.assigned_values.append(int(raw, 2))
                elif "." in raw:
                    sym.assigned_values.append(float(raw))
                else:
                    sym.assigned_values.append(int(raw))
            except ValueError:
                pass
