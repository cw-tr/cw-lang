"""
CW Language AST Nodes — Phase 2
Part of the CyberWorld (CW) compiler pipeline.

Pipeline: Lexer → Parser → Semantic → IR → Optimizer → Backend

Every construct in CW source maps to one of these node classes.
The Semantic Analyzer (Phase 3) walks this tree.

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
from typing import Optional


# ---------------------------------------------------------------------------
# Base — NOT a dataclass (avoids Python inheritance default-field conflict)
# ---------------------------------------------------------------------------

class Node:
    """Base class for all AST nodes. Carries source position."""
    __slots__ = ("line", "col")

    def __init__(self, line: int = 0, col: int = 0):
        self.line = line
        self.col  = col

    def __repr__(self):
        fields = []
        for slot in self.__slots__:
            if slot not in ("line", "col"):
                fields.append(f"{slot}={getattr(self, slot)!r}")
        return f"{self.__class__.__name__}({', '.join(fields)})"


def _node(cls):
    """
    Decorator: auto-generates __init__ from __slots__ (excluding line/col).
    Usage: @_node on any Node subclass.
    """
    slots = [s for s in cls.__slots__ if s not in ("line", "col")]

    def __init__(self, *args, line=0, col=0, **kwargs):
        super(cls, self).__init__(line=line, col=col)
        for i, slot in enumerate(slots):
            if i < len(args):
                setattr(self, slot, args[i])
            elif slot in kwargs:
                setattr(self, slot, kwargs[slot])
            else:
                raise TypeError(f"{cls.__name__}.__init__() missing argument: {slot!r}")

    cls.__init__ = __init__
    return cls


# ---------------------------------------------------------------------------
# Top-level
# ---------------------------------------------------------------------------

@_node
class Program(Node):
    __slots__ = ("statements", "layer")
    # statements: list[Node]
    # layer: Optional[str]  — "app" | "sys" | "metal" | None


# ---------------------------------------------------------------------------
# Declarations
# ---------------------------------------------------------------------------

@_node
class ConstDecl(Node):
    __slots__ = ("name", "type_hint", "value")

@_node
class LetDecl(Node):
    __slots__ = ("name", "type_hint", "value")

@_node
class VarDecl(Node):
    __slots__ = ("name", "type_hint", "value")

@_node
class ShadowDecl(Node):
    """var b: a  — shadow reference"""
    __slots__ = ("name", "source")

@_node
class FnDecl(Node):
    __slots__ = ("name", "params", "return_type", "body", "annotations", "is_async")

@_node
class Param(Node):
    __slots__ = ("name", "type_hint", "is_self")

@_node
class ClassDecl(Node):
    __slots__ = ("name", "parent", "members")

@_node
class StructDecl(Node):
    __slots__ = ("name", "fields")

@_node
class FieldDecl(Node):
    __slots__ = ("name", "type_hint", "access")

@_node
class TraitDecl(Node):
    __slots__ = ("name", "methods")

@_node
class ImplDecl(Node):
    __slots__ = ("trait_name", "target", "methods")


# ---------------------------------------------------------------------------
# Statements
# ---------------------------------------------------------------------------

@_node
class Block(Node):
    __slots__ = ("stmts",)

@_node
class ReturnStmt(Node):
    __slots__ = ("value",)

class BreakStmt(Node):
    __slots__ = ()
    def __init__(self, line=0, col=0):
        super().__init__(line=line, col=col)

class ContinueStmt(Node):
    __slots__ = ()
    def __init__(self, line=0, col=0):
        super().__init__(line=line, col=col)

@_node
class ExprStmt(Node):
    __slots__ = ("expr",)

@_node
class IfStmt(Node):
    __slots__ = ("condition", "then_block", "else_block")

@_node
class ForStmt(Node):
    __slots__ = ("var", "iterable", "body")

@_node
class WhileStmt(Node):
    __slots__ = ("condition", "body")

@_node
class LoopStmt(Node):
    __slots__ = ("body",)

@_node
class MatchStmt(Node):
    __slots__ = ("value", "arms")

@_node
class MatchArm(Node):
    __slots__ = ("pattern", "guard", "body")

@_node
class TryStmt(Node):
    __slots__ = ("body", "catches", "finally_block")

@_node
class CatchClause(Node):
    __slots__ = ("name", "type_hint", "body")

@_node
class AsyncBlock(Node):
    __slots__ = ("body",)

@_node
class UseDecl(Node):
    __slots__ = ("path",)


# ---------------------------------------------------------------------------
# Expressions
# ---------------------------------------------------------------------------

@_node
class BinaryExpr(Node):
    __slots__ = ("left", "op", "right")

@_node
class UnaryExpr(Node):
    __slots__ = ("op", "operand")

@_node
class AssignExpr(Node):
    __slots__ = ("target", "value")

@_node
class CallExpr(Node):
    __slots__ = ("callee", "args")

@_node
class FieldAccess(Node):
    __slots__ = ("object", "field")

@_node
class IndexExpr(Node):
    __slots__ = ("collection", "index")

@_node
class BitSliceExpr(Node):
    """reg{start:length}  e.g. rax{0:8}"""
    __slots__ = ("target", "raw")

@_node
class RangeExpr(Node):
    __slots__ = ("start", "end", "inclusive")

@_node
class IfExpr(Node):
    __slots__ = ("condition", "then_expr", "else_expr")

@_node
class AwaitExpr(Node):
    __slots__ = ("expr",)


# ---------------------------------------------------------------------------
# Literals
# ---------------------------------------------------------------------------

@_node
class NumberLit(Node):
    __slots__ = ("value",)

@_node
class StringLit(Node):
    __slots__ = ("value",)

@_node
class CharLit(Node):
    __slots__ = ("value",)

@_node
class BoolLit(Node):
    __slots__ = ("value",)

@_node
class Identifier(Node):
    __slots__ = ("name",)

class SelfExpr(Node):
    __slots__ = ()
    def __init__(self, line=0, col=0):
        super().__init__(line=line, col=col)


# ---------------------------------------------------------------------------
# Type nodes
# ---------------------------------------------------------------------------

@_node
class TypeName(Node):
    __slots__ = ("name",)

@_node
class PtrType(Node):
    __slots__ = ("inner",)

@_node
class SliceType(Node):
    __slots__ = ("inner",)

@_node
class ArrayType(Node):
    __slots__ = ("inner", "size")

@_node
class TupleType(Node):
    __slots__ = ("types",)


# ---------------------------------------------------------------------------
# Documentation
# ---------------------------------------------------------------------------

@_node
class DocLine(Node):
    __slots__ = ("text",)

@_node
class DocBlock(Node):
    __slots__ = ("text",)


@_node
class StructLiteralExpr(Node):
    """TypeName { field: value, shorthand_field, ... }"""
    __slots__ = ("type_name", "fields")
    # type_name: str
    # fields: list[tuple[str, Node|None]]  — (name, value) or (name, None) for shorthand
