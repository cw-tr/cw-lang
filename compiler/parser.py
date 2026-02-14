"""
CW Language Parser — Phase 2
Part of the CyberWorld (CW) compiler pipeline.

Pipeline: Lexer → Parser → Semantic → IR → Optimizer → Backend

Consumes the Token list from the Lexer and produces an AST.
Uses recursive descent — one method per grammar rule.

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
from typing import Optional

from .lexer import Lexer, Token, TT
from .ast_nodes import *


class Parser:
    """
    Recursive descent parser for CW.

    Usage:
        tokens = Lexer(source).tokenize()
        ast    = Parser(tokens).parse()
    """

    def __init__(self, tokens: list[Token]):
        self.tokens  = tokens
        self.pos     = 0

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def parse(self) -> Program:
        """Parse the full token list into a Program node."""
        line, col = self._cur().line, self._cur().col

        # Optional layer directive at the top of the file
        layer = self._parse_layer_directive()

        statements: list[Node] = []
        while not self._at_end():
            stmt = self._parse_top_level()
            if stmt is not None:
                statements.append(stmt)

        return Program(statements=statements, layer=layer, line=line, col=col)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _at_end(self) -> bool:
        return self._cur().type == TT.EOF

    def _cur(self) -> Token:
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def _advance(self) -> Token:
        tok = self.tokens[self.pos]
        if not self._at_end():
            self.pos += 1
        return tok

    def _check(self, *types: TT) -> bool:
        return self._cur().type in types

    def _match(self, *types: TT) -> bool:
        """Consume and return True if current token matches any type."""
        if self._check(*types):
            self._advance()
            return True
        return False

    def _expect(self, tt: TT, msg: str = "") -> Token:
        """Consume expected token or raise SyntaxError."""
        if self._cur().type != tt:
            got = self._cur()
            hint = msg or f"expected {tt.name}"
            raise SyntaxError(
                f"Error [{got.line}:{got.col}]: {hint}, got {got.type.name} ({got.value!r})"
            )
        return self._advance()

    def _pos(self) -> tuple[int, int]:
        return self._cur().line, self._cur().col

    # ------------------------------------------------------------------
    # Layer directive
    # ------------------------------------------------------------------

    def _parse_layer_directive(self) -> Optional[str]:
        """@app | @sys | @metal at the start of the file (optional)."""
        if self._check(TT.APP, TT.SYS, TT.METAL):
            tok = self._advance()
            return tok.value[1:]    # strip '@' → "app" | "sys" | "metal"
        return None

    # ------------------------------------------------------------------
    # Top-level declarations
    # ------------------------------------------------------------------

    def _parse_top_level(self) -> Optional[Node]:
        """Dispatch on current token to the right declaration parser."""
        tok = self._cur()

        # Skip doc tokens — attach to next node in semantic phase
        if self._check(TT.DOC_LINE, TT.DOC_BLOCK):
            doc = self._advance()
            if tok.type == TT.DOC_LINE:
                return DocLine(text=doc.value, line=doc.line, col=doc.col)
            return DocBlock(text=doc.value, line=doc.line, col=doc.col)

        # Collect method/function annotations (e.g. @inline, @static)
        # Do NOT consume layer directives here — they are handled at file level
        annotations: list[str] = []
        while self._check(TT.ANNOTATION):
            annotations.append(self._advance().value)

        # Handle stray layer directives (multi-layer files, per-block markers)
        if self._check(TT.APP, TT.SYS, TT.METAL):
            self._advance()   # consume and continue
            return self._parse_top_level()

        if self._check(TT.FN):
            return self._parse_fn(annotations)
        if self._check(TT.ASYNC):
            return self._parse_async_fn(annotations)
        if self._check(TT.CLASS):
            return self._parse_class()
        if self._check(TT.STRUCT):
            return self._parse_struct()
        if self._check(TT.TRAIT):
            return self._parse_trait()
        if self._check(TT.IMPL):
            return self._parse_impl()
        if self._check(TT.IF):
            return self._parse_if_stmt()
        if self._check(TT.USE):
            return self._parse_use()
        if self._check(TT.CONST):
            return self._parse_const()
        if self._check(TT.LET):
            return self._parse_let()
        if self._check(TT.VAR):
            return self._parse_var()

        # Fallback: expression statement
        return self._parse_expr_stmt()

    # ------------------------------------------------------------------
    # Variable declarations
    # ------------------------------------------------------------------

    def _parse_const(self) -> ConstDecl:
        line, col = self._pos()
        self._expect(TT.CONST)
        name = self._expect(TT.IDENT, "expected constant name").value
        type_hint = self._parse_optional_type()
        self._expect(TT.ASSIGN, "expected '=' after const name")
        value = self._parse_expr()
        self._match(TT.SEMICOLON)
        return ConstDecl(name=name, type_hint=type_hint, value=value,
                         line=line, col=col)

    def _parse_let(self) -> LetDecl:
        line, col = self._pos()
        self._expect(TT.LET)
        name = self._expect(TT.IDENT, "expected variable name").value

        # Shadow reference: let b: a  (COLON followed by IDENT, no type keyword)
        if self._check(TT.COLON) and self._is_shadow():
            self._advance()   # consume ':'
            source = self._expect(TT.IDENT, "expected source variable name").value
            self._match(TT.SEMICOLON)
            return ShadowDecl(name=name, source=source, line=line, col=col)

        type_hint = self._parse_optional_type()
        value = None
        if self._match(TT.ASSIGN):
            value = self._parse_expr()
        self._match(TT.SEMICOLON)
        return LetDecl(name=name, type_hint=type_hint, value=value,
                       line=line, col=col)

    def _parse_var(self) -> VarDecl | ShadowDecl:
        line, col = self._pos()
        self._expect(TT.VAR)
        name = self._expect(TT.IDENT, "expected variable name").value

        # Shadow reference: var b: a
        if self._check(TT.COLON) and self._is_shadow():
            self._advance()
            source = self._expect(TT.IDENT).value
            self._match(TT.SEMICOLON)
            return ShadowDecl(name=name, source=source, line=line, col=col)

        type_hint = self._parse_optional_type()
        value = None
        if self._match(TT.ASSIGN):
            value = self._parse_expr()
        self._match(TT.SEMICOLON)
        return VarDecl(name=name, type_hint=type_hint, value=value,
                       line=line, col=col)

    def _is_shadow(self) -> bool:
        """
        Peek ahead: is 'COLON IDENT' a shadow reference (not a type annotation)?
        Shadow:          var b: a        — COLON then plain IDENT
        Type annotation: var b: number   — COLON then type keyword or known type
        """
        next_tok = self._peek(1)
        return next_tok.type == TT.IDENT  # plain identifier = shadow source

    # ------------------------------------------------------------------
    # Function declaration
    # ------------------------------------------------------------------

    def _parse_fn(self, annotations: list[str] = None) -> FnDecl:
        line, col = self._pos()
        self._expect(TT.FN)

        # Operator overloading: fn +(self, other: T) — name is the operator
        if self._check(TT.PLUS, TT.MINUS, TT.STAR, TT.SLASH):
            name = self._advance().value
        else:
            name = self._expect(TT.IDENT, "expected function name").value

        params      = self._parse_params()
        return_type = self._parse_optional_return_type()
        body        = self._parse_block()

        return FnDecl(
            name=name, params=params, return_type=return_type,
            body=body, annotations=annotations or [], is_async=False,
            line=line, col=col
        )

    def _parse_async_fn(self, annotations: list[str] = None) -> FnDecl:
        line, col = self._pos()
        self._expect(TT.ASYNC)
        fn = self._parse_fn(annotations)
        fn.is_async = True
        fn.line = line
        fn.col  = col
        return fn

    def _parse_params(self) -> list[Param]:
        params = []
        self._expect(TT.LPAREN)
        while not self._check(TT.RPAREN) and not self._at_end():
            params.append(self._parse_param())
            if not self._match(TT.COMMA):
                break
        self._expect(TT.RPAREN, "expected ')' after parameters")
        return params

    def _parse_param(self) -> Param:
        line, col = self._pos()
        # self parameter
        if self._check(TT.SELF):
            self._advance()
            return Param(name="self", type_hint=None, is_self=True,
                         line=line, col=col)
        name = self._expect(TT.IDENT, "expected parameter name").value
        type_hint = None
        if self._match(TT.COLON):
            type_hint = self._parse_type()
        return Param(name=name, type_hint=type_hint, is_self=False, line=line, col=col)

    def _parse_optional_return_type(self) -> Optional[Node]:
        if self._match(TT.ARROW):
            return self._parse_type()
        return None

    # ------------------------------------------------------------------
    # Class / Struct / Trait / Impl
    # ------------------------------------------------------------------

    def _parse_class(self) -> ClassDecl:
        line, col = self._pos()
        self._expect(TT.CLASS)
        name = self._expect(TT.IDENT, "expected class name").value
        parent = None
        if self._match(TT.EXTENDS):
            parent = self._expect(TT.IDENT, "expected parent class name").value
        members = self._parse_class_body()
        return ClassDecl(name=name, parent=parent, members=members,
                         line=line, col=col)

    def _parse_class_body(self) -> list[Node]:
        members = []
        self._expect(TT.LBRACE)
        while not self._check(TT.RBRACE) and not self._at_end():
            tok = self._cur()

            # Skip docs
            if self._check(TT.DOC_LINE, TT.DOC_BLOCK):
                d = self._advance()
                members.append(
                    DocLine(text=d.value, line=d.line, col=d.col)
                    if d.type == TT.DOC_LINE
                    else DocBlock(text=d.value, line=d.line, col=d.col)
                )
                continue

            # Access modifier or field/method
            access = "pub"
            if self._check(TT.PUB, TT.PRIVATE, TT.PROTECTED):
                access = self._advance().value

            annotations = []
            while self._check(TT.ANNOTATION):
                annotations.append(self._advance().value)

            if self._check(TT.FN):
                fn = self._parse_fn(annotations)
                members.append(fn)
            elif self._check(TT.ASYNC):
                fn = self._parse_async_fn(annotations)
                members.append(fn)
            else:
                # Field: name : Type
                field_line, field_col = self._pos()
                fname = self._expect(TT.IDENT, "expected field name").value
                self._expect(TT.COLON, "expected ':' after field name")
                ftype = self._parse_type()
                self._match(TT.SEMICOLON)
                members.append(FieldDecl(
                    name=fname, type_hint=ftype, access=access,
                    line=field_line, col=field_col
                ))
        self._expect(TT.RBRACE)
        return members

    def _parse_struct(self) -> StructDecl:
        line, col = self._pos()
        self._expect(TT.STRUCT)
        name = self._expect(TT.IDENT, "expected struct name").value
        fields = []
        self._expect(TT.LBRACE)
        while not self._check(TT.RBRACE) and not self._at_end():
            access = "pub"
            if self._check(TT.PUB, TT.PRIVATE, TT.PROTECTED):
                access = self._advance().value
            fl, fc = self._pos()
            fname = self._expect(TT.IDENT, "expected field name").value
            self._expect(TT.COLON)
            ftype = self._parse_type()
            self._match(TT.SEMICOLON)
            fields.append(FieldDecl(name=fname, type_hint=ftype,
                                    access=access, line=fl, col=fc))
        self._expect(TT.RBRACE)
        return StructDecl(name=name, fields=fields, line=line, col=col)

    def _parse_trait(self) -> TraitDecl:
        line, col = self._pos()
        self._expect(TT.TRAIT)
        name = self._expect(TT.IDENT, "expected trait name").value
        methods = []
        self._expect(TT.LBRACE)
        while not self._check(TT.RBRACE) and not self._at_end():
            if self._check(TT.DOC_LINE, TT.DOC_BLOCK):
                self._advance()
                continue
            if self._check(TT.FN):
                fn = self._parse_trait_fn()
                methods.append(fn)
            else:
                break
        self._expect(TT.RBRACE)
        return TraitDecl(name=name, methods=methods, line=line, col=col)

    def _parse_trait_fn(self) -> FnDecl:
        """Parse a trait method — body is optional (abstract if missing)."""
        line, col = self._pos()
        self._expect(TT.FN)
        name = self._expect(TT.IDENT, "expected method name").value
        params = self._parse_params()
        return_type = self._parse_optional_return_type()
        if self._check(TT.LBRACE):
            body = self._parse_block()
        else:
            # Abstract method — empty body
            body = Block(stmts=[], line=line, col=col)
        return FnDecl(name=name, params=params, return_type=return_type,
                      body=body, annotations=[], is_async=False,
                      line=line, col=col)

    def _parse_impl(self) -> ImplDecl:
        line, col = self._pos()
        self._expect(TT.IMPL)
        first = self._expect(TT.IDENT, "expected trait or type name").value
        trait_name, target = None, first
        if self._cur().value == "for":
            self._advance()
            trait_name = first
            target = self._expect(TT.IDENT, "expected target type").value
        methods = []
        self._expect(TT.LBRACE)
        while not self._check(TT.RBRACE) and not self._at_end():
            if self._check(TT.DOC_LINE, TT.DOC_BLOCK):
                self._advance(); continue
            if self._check(TT.FN):
                methods.append(self._parse_fn())
            elif self._check(TT.ASYNC):
                methods.append(self._parse_async_fn())
            else:
                break
        self._expect(TT.RBRACE)
        return ImplDecl(trait_name=trait_name, target=target,
                        methods=methods, line=line, col=col)

    def _parse_struct_literal(self, type_ident: Identifier) -> Node:
        """TypeName { field: expr, shorthand, ... }"""
        line, col = type_ident.line, type_ident.col
        self._expect(TT.LBRACE)
        fields = []
        while not self._check(TT.RBRACE) and not self._at_end():
            fname = self._expect(TT.IDENT, "expected field name").value
            if self._match(TT.COLON):
                fval = self._parse_expr()
            else:
                fval = None   # shorthand: field name == variable name
            fields.append((fname, fval))
            if not self._match(TT.COMMA):
                break
        self._expect(TT.RBRACE, "expected '}' after struct fields")
        return StructLiteralExpr(type_name=type_ident.name, fields=fields,
                                  line=line, col=col)

    def _parse_use(self) -> UseDecl:
        line, col = self._pos()
        self._expect(TT.USE)
        parts = [self._expect(TT.IDENT, "expected module path").value]
        while self._check(TT.DOT):
            self._advance()
            parts.append(self._expect(TT.IDENT).value)
        self._match(TT.SEMICOLON)
        return UseDecl(path=".".join(parts), line=line, col=col)

    # ------------------------------------------------------------------
    # Statements
    # ------------------------------------------------------------------

    def _parse_block(self) -> Block:
        line, col = self._pos()
        self._expect(TT.LBRACE, "expected '{'")
        stmts = []
        while not self._check(TT.RBRACE) and not self._at_end():
            s = self._parse_statement()
            if s: stmts.append(s)
        self._expect(TT.RBRACE, "expected '}'")
        return Block(stmts=stmts, line=line, col=col)

    def _parse_statement(self) -> Optional[Node]:
        tok = self._cur()

        if self._check(TT.DOC_LINE, TT.DOC_BLOCK):
            d = self._advance()
            return (DocLine(text=d.value, line=d.line, col=d.col)
                    if d.type == TT.DOC_LINE
                    else DocBlock(text=d.value, line=d.line, col=d.col))

        if self._check(TT.CONST):   return self._parse_const()
        if self._check(TT.LET):     return self._parse_let()
        if self._check(TT.VAR):     return self._parse_var()
        if self._check(TT.RETURN):  return self._parse_return()
        if self._check(TT.BREAK):
            self._advance(); self._match(TT.SEMICOLON)
            return BreakStmt(line=tok.line, col=tok.col)
        if self._check(TT.CONTINUE):
            self._advance(); self._match(TT.SEMICOLON)
            return ContinueStmt(line=tok.line, col=tok.col)
        if self._check(TT.IF):      return self._parse_if_stmt()
        if self._check(TT.FOR):     return self._parse_for()
        if self._check(TT.WHILE):   return self._parse_while()
        if self._check(TT.LOOP):    return self._parse_loop()
        if self._check(TT.MATCH):   return self._parse_match()
        if self._check(TT.TRY):     return self._parse_try()
        if self._check(TT.FN):      return self._parse_fn()
        if self._check(TT.ASYNC):   return self._parse_async_stmt()

        return self._parse_expr_stmt()

    def _parse_return(self) -> ReturnStmt:
        line, col = self._pos()
        self._expect(TT.RETURN)
        value = None
        if not self._check(TT.RBRACE, TT.SEMICOLON, TT.EOF):
            value = self._parse_expr()
        self._match(TT.SEMICOLON)
        return ReturnStmt(value=value, line=line, col=col)

    def _parse_if_stmt(self) -> IfStmt:
        line, col = self._pos()
        self._expect(TT.IF)
        cond       = self._parse_expr()
        then_block = self._parse_block()
        else_block = None
        if self._match(TT.ELSE):
            if self._check(TT.IF):
                else_block = self._parse_if_stmt()
            else:
                else_block = self._parse_block()
        return IfStmt(condition=cond, then_block=then_block,
                      else_block=else_block, line=line, col=col)

    def _parse_for(self) -> ForStmt:
        line, col = self._pos()
        self._expect(TT.FOR)
        var = self._expect(TT.IDENT, "expected loop variable").value
        self._expect(TT.IN, "expected 'in'")
        iterable = self._parse_expr()
        body = self._parse_block()
        return ForStmt(var=var, iterable=iterable, body=body,
                       line=line, col=col)

    def _parse_while(self) -> WhileStmt:
        line, col = self._pos()
        self._expect(TT.WHILE)
        cond = self._parse_expr()
        body = self._parse_block()
        return WhileStmt(condition=cond, body=body, line=line, col=col)

    def _parse_loop(self) -> LoopStmt:
        line, col = self._pos()
        self._expect(TT.LOOP)
        body = self._parse_block()
        return LoopStmt(body=body, line=line, col=col)

    def _parse_match(self) -> MatchStmt:
        line, col = self._pos()
        self._expect(TT.MATCH)
        value = self._parse_expr()
        arms = []
        self._expect(TT.LBRACE)
        while not self._check(TT.RBRACE) and not self._at_end():
            arms.append(self._parse_match_arm())
            self._match(TT.COMMA)
        self._expect(TT.RBRACE)
        return MatchStmt(value=value, arms=arms, line=line, col=col)

    def _parse_match_arm(self) -> MatchArm:
        line, col = self._pos()
        pattern = self._parse_expr()
        guard = None
        if self._cur().value == "if":
            self._advance()
            guard = self._parse_expr()
        self._expect(TT.FAT_ARROW, "expected '=>' in match arm")
        body = self._parse_block() if self._check(TT.LBRACE) else self._parse_expr()
        return MatchArm(pattern=pattern, guard=guard, body=body,
                        line=line, col=col)

    def _parse_try(self) -> TryStmt:
        line, col = self._pos()
        self._expect(TT.TRY)
        body = self._parse_block()
        catches = []
        while self._check(TT.CATCH):
            catches.append(self._parse_catch())
        finally_block = None
        if self._match(TT.FINALLY):
            finally_block = self._parse_block()
        return TryStmt(body=body, catches=catches,
                       finally_block=finally_block, line=line, col=col)

    def _parse_catch(self) -> CatchClause:
        line, col = self._pos()
        self._expect(TT.CATCH)
        self._expect(TT.LPAREN)
        name = self._expect(TT.IDENT, "expected error variable name").value
        type_hint = None
        if self._match(TT.COLON):
            type_hint = self._parse_type()
        self._expect(TT.RPAREN)
        body = self._parse_block()
        return CatchClause(name=name, type_hint=type_hint,
                           body=body, line=line, col=col)

    def _parse_async_stmt(self) -> Node:
        line, col = self._pos()
        self._expect(TT.ASYNC)
        if self._check(TT.FN):
            fn = self._parse_fn()
            fn.is_async = True
            return fn
        # async { block }
        body = self._parse_block()
        return AsyncBlock(body=body, line=line, col=col)

    def _parse_expr_stmt(self) -> ExprStmt:
        line, col = self._pos()
        expr = self._parse_expr()
        self._match(TT.SEMICOLON)
        return ExprStmt(expr=expr, line=line, col=col)

    # ------------------------------------------------------------------
    # Expressions  (Pratt / precedence climbing)
    # ------------------------------------------------------------------

    def _parse_expr(self) -> Node:
        return self._parse_assignment()

    def _parse_assignment(self) -> Node:
        line, col = self._pos()
        left = self._parse_range()
        if self._match(TT.ASSIGN):
            value = self._parse_assignment()
            return AssignExpr(target=left, value=value, line=line, col=col)
        return left

    def _parse_range(self) -> Node:
        line, col = self._pos()
        left = self._parse_or()
        if self._check(TT.RANGE, TT.RANGE_INC):
            inclusive = self._cur().type == TT.RANGE_INC
            self._advance()
            right = self._parse_or()
            return RangeExpr(start=left, end=right, inclusive=inclusive,
                             line=line, col=col)
        return left

    def _parse_or(self) -> Node:
        left = self._parse_and()
        while self._check(TT.OR):
            op = self._advance().value
            right = self._parse_and()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_and(self) -> Node:
        left = self._parse_equality()
        while self._check(TT.AND):
            op = self._advance().value
            right = self._parse_equality()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_equality(self) -> Node:
        left = self._parse_comparison()
        while self._check(TT.EQ, TT.NEQ):
            op = self._advance().value
            right = self._parse_comparison()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_comparison(self) -> Node:
        left = self._parse_bitwise()
        while self._check(TT.LT, TT.GT, TT.LTE, TT.GTE):
            op = self._advance().value
            right = self._parse_bitwise()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_bitwise(self) -> Node:
        left = self._parse_shift()
        while self._check(TT.BIT_AND, TT.BIT_OR, TT.BIT_XOR):
            op = self._advance().value
            right = self._parse_shift()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_shift(self) -> Node:
        left = self._parse_additive()
        while self._check(TT.LSHIFT, TT.RSHIFT):
            op = self._advance().value
            right = self._parse_additive()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_additive(self) -> Node:
        left = self._parse_multiplicative()
        while self._check(TT.PLUS, TT.MINUS):
            op = self._advance().value
            right = self._parse_multiplicative()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_multiplicative(self) -> Node:
        left = self._parse_unary()
        while self._check(TT.STAR, TT.SLASH, TT.PERCENT):
            op = self._advance().value
            right = self._parse_unary()
            left = BinaryExpr(left=left, op=op, right=right,
                               line=left.line, col=left.col)
        return left

    def _parse_unary(self) -> Node:
        line, col = self._pos()
        if self._check(TT.NOT, TT.MINUS, TT.BIT_NOT):
            op = self._advance().value
            operand = self._parse_unary()
            return UnaryExpr(op=op, operand=operand, line=line, col=col)
        return self._parse_postfix()

    def _parse_postfix(self) -> Node:
        """Handle call(), index[], field.access, bit{slice}, await."""
        node = self._parse_primary()
        while True:
            line, col = self._pos()
            if self._check(TT.LPAREN):
                # Function call
                args = self._parse_args()
                node = CallExpr(callee=node, args=args, line=line, col=col)
            elif self._check(TT.DOT):
                self._advance()
                field = self._expect(TT.IDENT, "expected field name").value
                node = FieldAccess(object=node, field=field,
                                   line=line, col=col)
            elif self._check(TT.LBRACKET):
                self._advance()
                idx = self._parse_expr()
                self._expect(TT.RBRACKET)
                node = IndexExpr(collection=node, index=idx,
                                 line=line, col=col)
            elif self._check(TT.BIT_SLICE):
                raw = self._advance().value
                node = BitSliceExpr(target=node, raw=raw,
                                    line=line, col=col)
            elif self._check(TT.AWAIT):
                self._advance()
                node = AwaitExpr(expr=node, line=line, col=col)
            elif self._check(TT.LBRACE) and isinstance(node, Identifier) and node.name[0].isupper():
                # Struct literal: TypeName { field: value, field2, ... }
                # Only for PascalCase identifiers (CW type naming convention)
                node = self._parse_struct_literal(node)
            else:
                break
        return node

    def _parse_primary(self) -> Node:
        line, col = self._pos()
        tok = self._cur()

        # Literals
        if self._check(TT.LIT_NUMBER):
            return NumberLit(value=self._advance().value, line=line, col=col)
        if self._check(TT.LIT_STRING):
            return StringLit(value=self._advance().value, line=line, col=col)
        if self._check(TT.LIT_CHAR):
            return CharLit(value=self._advance().value, line=line, col=col)
        if self._check(TT.TRUE):
            self._advance()
            return BoolLit(value=True, line=line, col=col)
        if self._check(TT.FALSE):
            self._advance()
            return BoolLit(value=False, line=line, col=col)

        # self
        if self._check(TT.SELF):
            self._advance()
            return SelfExpr(line=line, col=col)

        # await expr  (prefix form)
        if self._check(TT.AWAIT):
            self._advance()
            expr = self._parse_unary()
            return AwaitExpr(expr=expr, line=line, col=col)

        # Grouped expression  (expr)
        if self._check(TT.LPAREN):
            self._advance()
            expr = self._parse_expr()
            self._expect(TT.RPAREN, "expected ')'")
            return expr

        # if expression
        if self._check(TT.IF):
            return self._parse_if_expr()

        # Identifier
        if self._check(TT.IDENT):
            return Identifier(name=self._advance().value, line=line, col=col)

        # Type keywords used as identifiers (e.g. fn call: number(x))
        TYPE_KW = {TT.NUMBER, TT.DECIMAL, TT.ALPHA, TT.ALNUM,
                   TT.BOOL_TYPE, TT.BYTE, TT.U8, TT.U16, TT.U32, TT.U64,
                   TT.I8, TT.I16, TT.I32, TT.I64, TT.F32, TT.F64, TT.PTR}
        if tok.type in TYPE_KW:
            return Identifier(name=self._advance().value, line=line, col=col)

        raise SyntaxError(
            f"Error [{line}:{col}]: unexpected token {tok.type.name} ({tok.value!r})"
        )

    def _parse_if_expr(self) -> IfExpr:
        line, col = self._pos()
        self._expect(TT.IF)
        cond = self._parse_expr()
        self._expect(TT.LBRACE)
        then_expr = self._parse_expr()
        self._expect(TT.RBRACE)
        self._expect(TT.ELSE, "if expression requires else branch")
        self._expect(TT.LBRACE)
        else_expr = self._parse_expr()
        self._expect(TT.RBRACE)
        return IfExpr(condition=cond, then_expr=then_expr,
                      else_expr=else_expr, line=line, col=col)

    def _parse_args(self) -> list[Node]:
        args = []
        self._expect(TT.LPAREN)
        while not self._check(TT.RPAREN) and not self._at_end():
            args.append(self._parse_expr())
            if not self._match(TT.COMMA):
                break
        self._expect(TT.RPAREN, "expected ')' after arguments")
        return args

    # ------------------------------------------------------------------
    # Type parsing
    # ------------------------------------------------------------------

    def _parse_optional_type(self) -> Optional[Node]:
        """Parse ': Type' if present."""
        if self._check(TT.COLON) and not self._is_shadow():
            self._advance()
            return self._parse_type()
        return None

    def _parse_type(self) -> Node:
        line, col = self._pos()
        tok = self._cur()

        # ptr<T>
        if self._check(TT.PTR):
            self._advance()
            if self._match(TT.LT):
                inner = self._parse_type()
                self._expect(TT.GT)
                return PtrType(inner=inner, line=line, col=col)
            return TypeName(name="ptr", line=line, col=col)

        # []T  slice
        if self._check(TT.LBRACKET):
            self._advance()
            self._expect(TT.RBRACKET)
            inner = self._parse_type()
            return SliceType(inner=inner, line=line, col=col)

        # (T1, T2) tuple
        if self._check(TT.LPAREN):
            self._advance()
            types = [self._parse_type()]
            while self._match(TT.COMMA):
                types.append(self._parse_type())
            self._expect(TT.RPAREN)
            return TupleType(types=types, line=line, col=col)

        # Named type — keyword or identifier
        TYPE_NAMES = {
            TT.NUMBER, TT.DECIMAL, TT.ALPHA, TT.ALNUM,
            TT.BOOL_TYPE, TT.BYTE,
            TT.U8, TT.U16, TT.U32, TT.U64,
            TT.I8, TT.I16, TT.I32, TT.I64,
            TT.F32, TT.F64, TT.IDENT,
        }
        if tok.type in TYPE_NAMES:
            return TypeName(name=self._advance().value, line=line, col=col)

        raise SyntaxError(
            f"Error [{line}:{col}]: expected type, got {tok.type.name} ({tok.value!r})"
        )
