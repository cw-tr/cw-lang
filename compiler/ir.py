"""
CW Language Intermediate Representation — Phase 5
Part of the CyberWorld (CW) compiler pipeline.

Pipeline: Lexer → Parser → Semantic → TypeSystem → IR → Optimizer → Backend

IR sits between the AST (source-level) and the Backend (machine-level).
It is platform-independent but machine-friendly.

Design:
  - SSA form: every value assigned exactly once  (%0, %1, %2 ...)
  - Flat instruction list: no nested blocks, control flow via labels + jumps
  - Typed: every operand carries its CW type
  - Layer-aware: @metal IR rejects heap allocations, async, etc.

Example — CW source:
    fn topla(a: number, b: number) -> number {
        return a + b
    }

Example — CW IR:
    fn topla(a:number, b:number) -> number:
      %0 = add number %a, %b
      ret number %0

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
from typing import Optional, Union
from dataclasses import dataclass, field
from enum import Enum, auto


# ---------------------------------------------------------------------------
# Operand — the "atom" of IR
# ---------------------------------------------------------------------------

class OpKind(Enum):
    TEMP    = auto()   # %0, %1 — SSA temporary
    CONST   = auto()   # literal value: 42, 3.14, "hi"
    PARAM   = auto()   # function parameter
    GLOBAL  = auto()   # global variable (var)
    LABEL   = auto()   # branch target


@dataclass
class Operand:
    """A typed value in an IR instruction."""
    kind:    OpKind
    name:    str          # "%0", "42", "loop_start", "port" ...
    cw_type: str          # "number", "u16", "bool", "alpha" ...

    def __str__(self):
        return f"{self.cw_type} {self.name}"

    def is_temp(self):   return self.kind == OpKind.TEMP
    def is_const(self):  return self.kind == OpKind.CONST
    def is_label(self):  return self.kind == OpKind.LABEL


def temp(name: str, typ: str) -> Operand:
    return Operand(OpKind.TEMP, name, typ)

def const(value: str, typ: str) -> Operand:
    return Operand(OpKind.CONST, value, typ)

def param(name: str, typ: str) -> Operand:
    return Operand(OpKind.PARAM, f"%{name}", typ)

def global_var(name: str, typ: str) -> Operand:
    return Operand(OpKind.GLOBAL, f"@{name}", typ)

def label(name: str) -> Operand:
    return Operand(OpKind.LABEL, name, "label")


# ---------------------------------------------------------------------------
# IR Instructions
# ---------------------------------------------------------------------------

class Instr:
    """Base class for all IR instructions."""

    def __repr__(self):
        return self.emit()

    def emit(self) -> str:
        raise NotImplementedError


@dataclass
class BinOp(Instr):
    """
    %dest = op type %left, %right
    ops: add sub mul div mod
         eq neq lt gt lte gte
         and or xor shl shr
    """
    dest:  Operand
    op:    str
    left:  Operand
    right: Operand

    def emit(self):
        return f"  {self.dest.name} = {self.op} {self.dest.cw_type} {self.left.name}, {self.right.name}"


@dataclass
class UnOp(Instr):
    """
    %dest = op type %src
    ops: neg not bnot
    """
    dest: Operand
    op:   str
    src:  Operand

    def emit(self):
        return f"  {self.dest.name} = {self.op} {self.dest.cw_type} {self.src.name}"


@dataclass
class Assign(Instr):
    """
    %dest = copy type %src
    Used for variable assignments and parameter binding.
    """
    dest: Operand
    src:  Operand

    def emit(self):
        return f"  {self.dest.name} = copy {self.dest.cw_type} {self.src.name}"


@dataclass
class LoadConst(Instr):
    """
    %dest = const type value
    """
    dest:  Operand
    value: str     # raw literal string

    def emit(self):
        return f"  {self.dest.name} = const {self.dest.cw_type} {self.value}"


@dataclass
class Call(Instr):
    """
    %dest = call return_type fn_name(arg0, arg1, ...)
    If dest is None: void call
    """
    dest:    Optional[Operand]
    fn_name: str
    args:    list[Operand]

    def emit(self):
        args_str = ", ".join(f"{a.cw_type} {a.name}" for a in self.args)
        ret_type = self.dest.cw_type if self.dest else "void"
        dest_str = f"{self.dest.name} = " if self.dest else ""
        return f"  {dest_str}call {ret_type} {self.fn_name}({args_str})"


@dataclass
class Ret(Instr):
    """
    ret type %value
    ret void
    """
    value: Optional[Operand]

    def emit(self):
        if self.value:
            return f"  ret {self.value.cw_type} {self.value.name}"
        return "  ret void"


@dataclass
class Label(Instr):
    """
    label_name:
    Branch target. Not really an instruction — marks a position.
    """
    name: str

    def emit(self):
        return f"{self.name}:"


@dataclass
class Jump(Instr):
    """
    jump label
    Unconditional branch.
    """
    target: str

    def emit(self):
        return f"  jump {self.target}"


@dataclass
class Branch(Instr):
    """
    branch type %cond, true_label, false_label
    Conditional branch.
    """
    cond:        Operand
    true_label:  str
    false_label: str

    def emit(self):
        return f"  branch {self.cond.cw_type} {self.cond.name}, {self.true_label}, {self.false_label}"


@dataclass
class Phi(Instr):
    """
    %dest = phi type [%v0, label0], [%v1, label1]
    SSA join point — picks value based on which predecessor was taken.
    """
    dest:    Operand
    sources: list[tuple[Operand, str]]   # (value, from_label)

    def emit(self):
        srcs = ", ".join(f"[{v.name}, {lbl}]" for v, lbl in self.sources)
        return f"  {self.dest.name} = phi {self.dest.cw_type} {srcs}"


@dataclass
class Alloc(Instr):
    """
    %dest = alloc type size
    Stack or heap allocation. @metal: stack only.
    """
    dest:    Operand
    size:    int         # in bits
    on_heap: bool = False

    def emit(self):
        where = "heap" if self.on_heap else "stack"
        return f"  {self.dest.name} = alloc {self.dest.cw_type} {self.size}bit {where}"


@dataclass
class Load(Instr):
    """
    %dest = load type %ptr
    Load value from pointer/address.
    """
    dest: Operand
    ptr:  Operand

    def emit(self):
        return f"  {self.dest.name} = load {self.dest.cw_type} {self.ptr.name}"


@dataclass
class Store(Instr):
    """
    store type %value, %ptr
    Store value to pointer/address.
    """
    value: Operand
    ptr:   Operand

    def emit(self):
        return f"  store {self.value.cw_type} {self.value.name}, {self.ptr.name}"


@dataclass
class BitSlice(Instr):
    """
    %dest = bitslice type %src, start, length
    CW-specific: extract bits from a register.
    """
    dest:   Operand
    src:    Operand
    start:  int
    length: int

    def emit(self):
        return f"  {self.dest.name} = bitslice {self.dest.cw_type} {self.src.name}, {self.start}, {self.length}"


@dataclass
class Cast(Instr):
    """
    %dest = cast dest_type %src
    Type conversion.
    """
    dest: Operand
    src:  Operand

    def emit(self):
        return f"  {self.dest.name} = cast {self.dest.cw_type} {self.src.name}"


@dataclass
class AsmInstr(Instr):
    """
    asm "template" (operands...)
    Inline assembly. @metal and @sys only.
    """
    template: str
    operands: list[Operand]

    def emit(self):
        ops = ", ".join(f"{o.cw_type} {o.name}" for o in self.operands)
        return f'  asm "{self.template}" ({ops})'


# ---------------------------------------------------------------------------
# Basic Block
# ---------------------------------------------------------------------------

@dataclass
class BasicBlock:
    """
    A sequence of instructions with a single entry and single exit.
    The last instruction must be Ret, Jump, or Branch.
    """
    label:  str
    instrs: list[Instr] = field(default_factory=list)

    def add(self, instr: Instr):
        self.instrs.append(instr)

    def is_terminated(self) -> bool:
        return (self.instrs and
                isinstance(self.instrs[-1], (Ret, Jump, Branch)))

    def emit(self) -> str:
        lines = [f"{self.label}:"]
        for instr in self.instrs:
            if not isinstance(instr, Label):
                lines.append(instr.emit())
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# IR Function
# ---------------------------------------------------------------------------

@dataclass
class IRFunction:
    """
    A complete IR representation of a CW function.
    """
    name:        str
    params:      list[tuple[str, str]]   # [(name, type), ...]
    return_type: str
    blocks:      list[BasicBlock] = field(default_factory=list)
    layer:       Optional[str] = None    # "app" | "sys" | "metal"
    is_async:    bool = False

    def add_block(self, block: BasicBlock):
        self.blocks.append(block)

    def emit(self) -> str:
        params_str = ", ".join(f"{t} %{n}" for n, t in self.params)
        layer_str  = f"@{self.layer} " if self.layer else ""
        async_str  = "async " if self.is_async else ""
        lines = [f"{layer_str}{async_str}fn {self.name}({params_str}) -> {self.return_type}:"]
        for block in self.blocks:
            lines.append(block.emit())
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# IR Module
# ---------------------------------------------------------------------------

@dataclass
class IRModule:
    """
    Top-level IR container for a single .cws file.
    """
    name:      str
    layer:     Optional[str]
    functions: list[IRFunction]  = field(default_factory=list)
    globals:   list[tuple[str, str, str]] = field(default_factory=list)
    # globals: [(name, type, initial_value), ...]

    def add_fn(self, fn: IRFunction):
        self.functions.append(fn)

    def add_global(self, name: str, typ: str, value: str):
        self.globals.append((name, typ, value))

    def emit(self) -> str:
        lines = [f"; CW IR Module: {self.name}  layer={self.layer or 'none'}"]
        if self.globals:
            lines.append("\n; globals")
            for name, typ, val in self.globals:
                lines.append(f"  global {typ} @{name} = {val}")
        for fn in self.functions:
            lines.append("")
            lines.append(fn.emit())
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# IR Builder — converts AST → IR
# ---------------------------------------------------------------------------

from .ast_nodes import *
from .type_system import KAYIT, BitHesaplama


class IRBuilder:
    """
    Walks the AST (after semantic analysis) and produces an IRModule.

    Usage:
        module = IRBuilder(layer).build(program_node, symbol_table)
    """

    def __init__(self, layer: Optional[str] = None):
        self.layer        = layer
        self._temp_count  = 0
        self._label_count = 0
        self._current_fn: Optional[IRFunction]    = None
        self._current_blk: Optional[BasicBlock]   = None
        self._module:      Optional[IRModule]      = None
        # Name → Operand mapping for the current function
        self._env: dict[str, Operand] = {}
        # Symbol table from semantic phase (for bit sizes)
        self._symbols: dict = {}

    # ------------------------------------------------------------------
    # Public entry
    # ------------------------------------------------------------------

    def build(self, program: Program, symbols: dict = None) -> IRModule:
        self._symbols = symbols or {}
        self._module  = IRModule(name="module", layer=program.layer)
        self.layer    = program.layer

        for stmt in program.statements:
            self._gen_top(stmt)

        return self._module

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _new_temp(self, typ: str) -> Operand:
        name = f"%{self._temp_count}"
        self._temp_count += 1
        return temp(name, typ)

    def _new_label(self, hint: str = "L") -> str:
        name = f"{hint}_{self._label_count}"
        self._label_count += 1
        return name

    def _emit(self, instr: Instr):
        if self._current_blk is not None:
            self._current_blk.add(instr)

    def _new_block(self, lbl: str) -> BasicBlock:
        blk = BasicBlock(label=lbl)
        if self._current_fn:
            self._current_fn.add_block(blk)
        self._current_blk = blk
        return blk

    def _lookup(self, name: str) -> Optional[Operand]:
        return self._env.get(name)

    def _bind(self, name: str, op: Operand):
        self._env[name] = op

    def _bit_size(self, name: str, typ: str) -> int:
        sym = self._symbols.get(name)
        if sym:
            return KAYIT.boyut_hesapla(typ, sym.assigned_values)
        fixed = KAYIT.boyut_hesapla(typ, [])
        return fixed if fixed > 0 else 32

    # ------------------------------------------------------------------
    # Top-level dispatch
    # ------------------------------------------------------------------

    def _gen_top(self, node: Node):
        if isinstance(node, FnDecl):
            self._gen_fn(node)
        elif isinstance(node, (ConstDecl, VarDecl)):
            self._gen_global(node)
        elif isinstance(node, (LetDecl,)):
            self._gen_global(node)
        elif isinstance(node, (ClassDecl, StructDecl, TraitDecl, ImplDecl)):
            pass  # type declarations — no IR needed (Phase 4 handles types)
        elif isinstance(node, (DocLine, DocBlock)):
            pass  # documentation — no IR

    def _gen_global(self, node):
        name = node.name
        typ  = node.type_hint.name if node.type_hint else "number"
        val  = "0"
        if isinstance(node, (ConstDecl, LetDecl, VarDecl)) and node.value:
            if isinstance(node.value, NumberLit):
                val = node.value.value
            elif isinstance(node.value, StringLit):
                val = f'"{node.value.value}"'
            elif isinstance(node.value, BoolLit):
                val = "true" if node.value.value else "false"
        self._module.add_global(name, typ, val)
        self._bind(name, global_var(name, typ))

    # ------------------------------------------------------------------
    # Function generation
    # ------------------------------------------------------------------

    def _gen_fn(self, node: FnDecl):
        self._temp_count  = 0
        self._label_count = 0
        self._env         = {}

        # Collect params
        params = []
        for p in node.params:
            if p.is_self:
                continue
            typ = p.type_hint.name if p.type_hint else "number"
            params.append((p.name, typ))

        ret_type = node.return_type.name if node.return_type else "void"

        fn = IRFunction(
            name=node.name,
            params=params,
            return_type=ret_type,
            layer=self.layer,
            is_async=node.is_async,
        )
        self._current_fn = fn
        self._module.add_fn(fn)

        # Entry block
        entry = self._new_block("entry")

        # Bind params into env
        for p_name, p_typ in params:
            op = param(p_name, p_typ)
            self._bind(p_name, op)

        # Generate body
        self._gen_block(node.body)

        # If last block not terminated, add implicit void ret
        if self._current_blk and not self._current_blk.is_terminated():
            self._emit(Ret(value=None))

        self._current_fn = None

    # ------------------------------------------------------------------
    # Block and statement generation
    # ------------------------------------------------------------------

    def _gen_block(self, node: Block):
        for stmt in node.stmts:
            self._gen_stmt(stmt)

    def _gen_stmt(self, node: Node):
        if isinstance(node, (ConstDecl, LetDecl)):
            self._gen_local_decl(node)
        elif isinstance(node, VarDecl):
            self._gen_local_decl(node)
        elif isinstance(node, ShadowDecl):
            self._gen_shadow(node)
        elif isinstance(node, ReturnStmt):
            self._gen_return(node)
        elif isinstance(node, ExprStmt):
            self._gen_expr(node.expr)
        elif isinstance(node, IfStmt):
            self._gen_if(node)
        elif isinstance(node, ForStmt):
            self._gen_for(node)
        elif isinstance(node, WhileStmt):
            self._gen_while(node)
        elif isinstance(node, LoopStmt):
            self._gen_loop(node)
        elif isinstance(node, BreakStmt):
            lbl = self._env.get("__break_target__")
            if lbl:
                self._emit(Jump(target=lbl.name))
        elif isinstance(node, ContinueStmt):
            lbl = self._env.get("__continue_target__")
            if lbl:
                self._emit(Jump(target=lbl.name))
        elif isinstance(node, TryStmt):
            self._gen_try(node)
        elif isinstance(node, FnDecl):
            self._gen_fn(node)  # nested fn
        elif isinstance(node, (DocLine, DocBlock)):
            pass

    def _gen_local_decl(self, node):
        """const x = ..., let x = ..., var x = ..."""
        typ = node.type_hint.name if (node.type_hint and
              isinstance(node.type_hint, TypeName)) else "number"
        bits = self._bit_size(node.name, typ)

        # Allocate
        dest = self._new_temp(typ)
        self._emit(Alloc(dest=dest, size=bits, on_heap=False))
        self._bind(node.name, dest)

        if node.value:
            val_op = self._gen_expr(node.value)
            if val_op:
                self._emit(Store(value=val_op, ptr=dest))

    def _gen_shadow(self, node: ShadowDecl):
        """var b: a  — shadow reference"""
        source_op = self._lookup(node.source)
        if source_op:
            # Shadow just binds the same operand — reads go to same location
            shadow_op = Operand(OpKind.TEMP, source_op.name + "_shadow",
                                source_op.cw_type)
            self._emit(Assign(dest=shadow_op, src=source_op))
            self._bind(node.name, shadow_op)

    def _gen_return(self, node: ReturnStmt):
        if node.value:
            val = self._gen_expr(node.value)
            if val:
                self._emit(Ret(value=val))
                return
        self._emit(Ret(value=None))

    # ------------------------------------------------------------------
    # Control flow
    # ------------------------------------------------------------------

    def _gen_if(self, node: IfStmt):
        cond_op    = self._gen_expr(node.condition)
        then_lbl   = self._new_label("then")
        else_lbl   = self._new_label("else")
        merge_lbl  = self._new_label("merge")

        if cond_op:
            self._emit(Branch(cond=cond_op,
                               true_label=then_lbl,
                               false_label=else_lbl if node.else_block else merge_lbl))

        # then block
        self._new_block(then_lbl)
        self._gen_block(node.then_block)
        if not self._current_blk.is_terminated():
            self._emit(Jump(target=merge_lbl))

        # else block
        if node.else_block:
            self._new_block(else_lbl)
            if isinstance(node.else_block, IfStmt):
                self._gen_if(node.else_block)
            else:
                self._gen_block(node.else_block)
            if not self._current_blk.is_terminated():
                self._emit(Jump(target=merge_lbl))

        # merge
        self._new_block(merge_lbl)

    def _gen_for(self, node: ForStmt):
        cond_lbl  = self._new_label("for_cond")
        body_lbl  = self._new_label("for_body")
        merge_lbl = self._new_label("for_end")

        # Break / continue targets
        self._bind("__break_target__",    label(merge_lbl))
        self._bind("__continue_target__", label(cond_lbl))

        # Evaluate iterable (range start)
        iter_op = self._gen_expr(node.iterable)

        # Loop variable
        loop_var = self._new_temp("number")
        if iter_op and isinstance(node.iterable, RangeExpr):
            start_op = self._gen_expr(node.iterable.start)
            if start_op:
                self._emit(Assign(dest=loop_var, src=start_op))
        self._bind(node.var, loop_var)

        self._emit(Jump(target=cond_lbl))

        # Condition block
        self._new_block(cond_lbl)
        if isinstance(node.iterable, RangeExpr):
            end_op = self._gen_expr(node.iterable.end)
            if end_op and iter_op:
                cond = self._new_temp("bool")
                op   = "lte" if node.iterable.inclusive else "lt"
                self._emit(BinOp(dest=cond, op=op, left=loop_var, right=end_op))
                self._emit(Branch(cond=cond,
                                   true_label=body_lbl,
                                   false_label=merge_lbl))

        # Body
        self._new_block(body_lbl)
        self._gen_block(node.body)

        # Increment loop var
        one   = const("1", "number")
        inc   = self._new_temp("number")
        self._emit(BinOp(dest=inc, op="add", left=loop_var, right=one))
        self._emit(Assign(dest=loop_var, src=inc))
        self._emit(Jump(target=cond_lbl))

        self._new_block(merge_lbl)

    def _gen_while(self, node: WhileStmt):
        cond_lbl  = self._new_label("while_cond")
        body_lbl  = self._new_label("while_body")
        merge_lbl = self._new_label("while_end")

        self._bind("__break_target__",    label(merge_lbl))
        self._bind("__continue_target__", label(cond_lbl))

        self._emit(Jump(target=cond_lbl))

        self._new_block(cond_lbl)
        cond_op = self._gen_expr(node.condition)
        if cond_op:
            self._emit(Branch(cond=cond_op,
                               true_label=body_lbl,
                               false_label=merge_lbl))

        self._new_block(body_lbl)
        self._gen_block(node.body)
        if not self._current_blk.is_terminated():
            self._emit(Jump(target=cond_lbl))

        self._new_block(merge_lbl)

    def _gen_loop(self, node: LoopStmt):
        body_lbl  = self._new_label("loop_body")
        merge_lbl = self._new_label("loop_end")

        self._bind("__break_target__",    label(merge_lbl))
        self._bind("__continue_target__", label(body_lbl))

        self._emit(Jump(target=body_lbl))
        self._new_block(body_lbl)
        self._gen_block(node.body)
        if not self._current_blk.is_terminated():
            self._emit(Jump(target=body_lbl))

        self._new_block(merge_lbl)

    def _gen_try(self, node: TryStmt):
        """
        Simplified try/catch — full exception handling in Phase 8 (OS layer).
        For now: generate body, catch blocks are stubs.
        """
        merge_lbl = self._new_label("try_end")
        self._gen_block(node.body)
        if not self._current_blk.is_terminated():
            self._emit(Jump(target=merge_lbl))

        for catch in node.catches:
            catch_lbl = self._new_label("catch")
            self._new_block(catch_lbl)
            err_type = catch.type_hint.name if catch.type_hint else "Hata"
            err_op   = self._new_temp(err_type)
            self._bind(catch.name, err_op)
            self._gen_block(catch.body)
            if not self._current_blk.is_terminated():
                self._emit(Jump(target=merge_lbl))

        if node.finally_block:
            finally_lbl = self._new_label("finally")
            self._new_block(finally_lbl)
            self._gen_block(node.finally_block)
            if not self._current_blk.is_terminated():
                self._emit(Jump(target=merge_lbl))

        self._new_block(merge_lbl)

    # ------------------------------------------------------------------
    # Expression generation — returns Operand
    # ------------------------------------------------------------------

    def _gen_expr(self, node: Node) -> Optional[Operand]:
        if isinstance(node, NumberLit):
            return self._gen_number_lit(node)
        if isinstance(node, StringLit):
            return const(f'"{node.value}"', "alpha")
        if isinstance(node, BoolLit):
            return const("true" if node.value else "false", "bool")
        if isinstance(node, CharLit):
            return const(f"'{node.value}'", "u8")
        if isinstance(node, Identifier):
            return self._gen_ident(node)
        if isinstance(node, SelfExpr):
            return self._lookup("self") or temp("%self", "self")
        if isinstance(node, BinaryExpr):
            return self._gen_binary(node)
        if isinstance(node, UnaryExpr):
            return self._gen_unary(node)
        if isinstance(node, AssignExpr):
            return self._gen_assign(node)
        if isinstance(node, CallExpr):
            return self._gen_call(node)
        if isinstance(node, FieldAccess):
            return self._gen_field(node)
        if isinstance(node, BitSliceExpr):
            return self._gen_bit_slice(node)
        if isinstance(node, RangeExpr):
            return self._gen_range(node)
        if isinstance(node, AwaitExpr):
            return self._gen_expr(node.expr)  # async flattened here
        if isinstance(node, StructLiteralExpr):
            return self._gen_struct_literal(node)
        return None

    def _gen_number_lit(self, node: NumberLit) -> Operand:
        raw = node.value.replace("_", "")
        typ = "decimal" if "." in raw else "number"
        return const(node.value, typ)

    def _gen_ident(self, node: Identifier) -> Operand:
        op = self._lookup(node.name)
        if op:
            # Load from alloc'd variable
            if op.kind == OpKind.TEMP:
                loaded = self._new_temp(op.cw_type)
                self._emit(Load(dest=loaded, ptr=op))
                return loaded
            return op
        # Unknown — return as-is (semantic already caught errors)
        return temp(f"%{node.name}", "unknown")

    def _gen_binary(self, node: BinaryExpr) -> Operand:
        left  = self._gen_expr(node.left)
        right = self._gen_expr(node.right)
        if not left or not right:
            return self._new_temp("unknown")

        op_map = {
            "+": "add", "-": "sub", "*": "mul", "/": "div", "%": "mod",
            "==": "eq", "!=": "neq", "<": "lt", ">": "gt",
            "<=": "lte", ">=": "gte",
            "&&": "and", "||": "or",
            "&": "band", "|": "bor", "^": "xor",
            "<<": "shl", ">>": "shr",
        }
        ir_op  = op_map.get(node.op, node.op)
        result_type = "bool" if ir_op in ("eq","neq","lt","gt","lte","gte","and","or") else left.cw_type
        dest = self._new_temp(result_type)
        self._emit(BinOp(dest=dest, op=ir_op, left=left, right=right))
        return dest

    def _gen_unary(self, node: UnaryExpr) -> Operand:
        src = self._gen_expr(node.operand)
        if not src:
            return self._new_temp("unknown")
        op_map = {"-": "neg", "!": "not", "~": "bnot"}
        ir_op  = op_map.get(node.op, node.op)
        dest   = self._new_temp(src.cw_type)
        self._emit(UnOp(dest=dest, op=ir_op, src=src))
        return dest

    def _gen_assign(self, node: AssignExpr) -> Operand:
        val = self._gen_expr(node.value)
        if isinstance(node.target, Identifier):
            ptr = self._lookup(node.target.name)
            if ptr and val:
                self._emit(Store(value=val, ptr=ptr))
                return val
        return val or self._new_temp("unknown")

    def _gen_call(self, node: CallExpr) -> Operand:
        fn_name = ""
        if isinstance(node.callee, Identifier):
            fn_name = node.callee.name
        elif isinstance(node.callee, FieldAccess):
            obj = self._gen_expr(node.callee.object)
            fn_name = f"{obj.name if obj else 'obj'}.{node.callee.field}"

        args = [op for a in node.args if (op := self._gen_expr(a)) is not None]
        dest = self._new_temp("unknown")
        self._emit(Call(dest=dest, fn_name=fn_name, args=args))
        return dest

    def _gen_field(self, node: FieldAccess) -> Operand:
        obj = self._gen_expr(node.object)
        dest = self._new_temp("unknown")
        field_ptr = temp(f"{obj.name if obj else '%obj'}.{node.field}", "unknown")
        self._emit(Load(dest=dest, ptr=field_ptr))
        return dest

    def _gen_bit_slice(self, node: BitSliceExpr) -> Operand:
        src = self._gen_expr(node.target)
        if not src:
            return self._new_temp("u8")
        # Parse "{start:length}" from raw string
        raw = node.raw.strip("{}")
        parts = raw.split(":")
        start  = int(parts[0]) if len(parts) > 0 else 0
        length = int(parts[1]) if len(parts) > 1 else 8
        dest = self._new_temp("u8")
        self._emit(BitSlice(dest=dest, src=src, start=start, length=length))
        return dest

    def _gen_range(self, node: RangeExpr) -> Operand:
        # Range itself is a composite value — return start for now
        # Full range handling in Phase 6 optimizer
        return self._gen_expr(node.start) or const("0", "number")

    def _gen_struct_literal(self, node) -> Operand:
        dest = self._new_temp(node.type_name)
        bits = self._bit_size(node.type_name, node.type_name)
        self._emit(Alloc(dest=dest, size=bits, on_heap=False))
        for fname, fval in node.fields:
            if fval:
                val_op = self._gen_expr(fval)
                if val_op:
                    field_ptr = temp(f"{dest.name}.{fname}", val_op.cw_type)
                    self._emit(Store(value=val_op, ptr=field_ptr))
        return dest
