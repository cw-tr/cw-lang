"""
CW Language Lexer — Phase 1
Part of the CyberWorld (CW) compiler pipeline.

Pipeline: Lexer → Parser → Semantic → IR → Optimizer → Backend

Reads CW source (.cws) and produces a flat list of Token objects.
The parser consumes this list in Phase 2.

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from enum import Enum, auto


# ---------------------------------------------------------------------------
# Token Types
# ---------------------------------------------------------------------------

class TT(Enum):
    """All token types produced by the CW lexer."""

    # --- Keywords ---
    FN          = auto()    # fn
    CONST       = auto()    # const   — universal constant, never changes
    LET         = auto()    # let     — block-scoped, mutable within block
    VAR         = auto()    # var     — global-scoped, mutable everywhere
    IF          = auto()    # if
    ELSE        = auto()    # else
    FOR         = auto()    # for
    WHILE       = auto()    # while
    LOOP        = auto()    # loop    — infinite loop, use break to exit
    MATCH       = auto()    # match
    RETURN      = auto()    # return
    BREAK       = auto()    # break
    CONTINUE    = auto()    # continue
    IN          = auto()    # in      — for x in collection
    USE         = auto()    # use     — module import
    AS          = auto()    # as      — type cast / import alias
    TRY         = auto()    # try
    CATCH       = auto()    # catch
    FINALLY     = auto()    # finally
    ASYNC       = auto()    # async
    AWAIT       = auto()    # await
    CLASS       = auto()    # class   — @app only
    STRUCT      = auto()    # struct  — all layers
    TRAIT       = auto()    # trait   — @app and @sys
    IMPL        = auto()    # impl    — @app and @sys
    EXTENDS     = auto()    # extends — @app only
    PUB         = auto()    # pub
    PRIVATE     = auto()    # private
    PROTECTED   = auto()    # protected
    SELF        = auto()    # self
    TRUE        = auto()    # true
    FALSE       = auto()    # false
    ABSTRACT    = auto()    # abstract

    # --- Layer Directives ---
    APP         = auto()    # @app
    SYS         = auto()    # @sys
    METAL       = auto()    # @metal
    ANNOTATION  = auto()    # @anything_else  (e.g. @inline, @static)

    # --- Friendly Type Names (@app) ---
    NUMBER      = auto()    # number
    DECIMAL     = auto()    # decimal
    ALPHA       = auto()    # alpha   — dynamic string
    ALNUM       = auto()    # alnum
    BOOL_TYPE   = auto()    # bool    (type keyword, distinct from true/false)
    BYTE        = auto()    # byte

    # --- Precise Type Names (@metal / @sys) ---
    U8          = auto()    # u8
    U16         = auto()    # u16
    U32         = auto()    # u32
    U64         = auto()    # u64
    I8          = auto()    # i8
    I16         = auto()    # i16
    I32         = auto()    # i32
    I64         = auto()    # i64
    F32         = auto()    # f32
    F64         = auto()    # f64
    PTR         = auto()    # ptr

    # --- Literals ---
    LIT_NUMBER  = auto()    # 42, 3.14, 0xFF, 0b1010, 1_000
    LIT_STRING  = auto()    # "hello"
    LIT_CHAR    = auto()    # 'A'

    # --- Identifier ---
    IDENT       = auto()    # any name not matched above

    # --- Operators ---
    PLUS        = auto()    # +
    MINUS       = auto()    # -
    STAR        = auto()    # *
    SLASH       = auto()    # /
    PERCENT     = auto()    # %
    ASSIGN      = auto()    # =
    EQ          = auto()    # ==
    NEQ         = auto()    # !=
    LT          = auto()    # <
    GT          = auto()    # >
    LTE         = auto()    # <=
    GTE         = auto()    # >=
    AND         = auto()    # &&
    OR          = auto()    # ||
    NOT         = auto()    # !
    BIT_AND     = auto()    # &
    BIT_OR      = auto()    # |
    BIT_XOR     = auto()    # ^
    BIT_NOT     = auto()    # ~
    LSHIFT      = auto()    # <<
    RSHIFT      = auto()    # >>
    ARROW       = auto()    # ->   (function return type)
    FAT_ARROW   = auto()    # =>   (match arm)
    COLON       = auto()    # :    (type annotation AND shadow reference)
    DOT         = auto()    # .
    RANGE       = auto()    # ..
    RANGE_INC   = auto()    # ..=

    # --- Delimiters ---
    LPAREN      = auto()    # (
    RPAREN      = auto()    # )
    LBRACE      = auto()    # {
    RBRACE      = auto()    # }
    LBRACKET    = auto()    # [
    RBRACKET    = auto()    # ]
    COMMA       = auto()    # ,
    SEMICOLON   = auto()    # ;   (optional, not required by grammar)

    # --- CW Special ---
    BIT_SLICE   = auto()    # reg{start:length}  e.g. rax{0:8}
    DOC_LINE    = auto()    # !: single line documentation
    DOC_BLOCK   = auto()    # !:{ multi-line documentation }

    # --- End ---
    EOF         = auto()


# ---------------------------------------------------------------------------
# Keyword map
# ---------------------------------------------------------------------------

KEYWORDS: dict[str, TT] = {
    # Control flow
    "fn":           TT.FN,
    "const":        TT.CONST,
    "let":          TT.LET,
    "var":          TT.VAR,
    "if":           TT.IF,
    "else":         TT.ELSE,
    "for":          TT.FOR,
    "while":        TT.WHILE,
    "loop":         TT.LOOP,
    "match":        TT.MATCH,
    "return":       TT.RETURN,
    "break":        TT.BREAK,
    "continue":     TT.CONTINUE,
    "in":           TT.IN,
    "use":          TT.USE,
    "as":           TT.AS,
    # Error handling
    "try":          TT.TRY,
    "catch":        TT.CATCH,
    "finally":      TT.FINALLY,
    # Async
    "async":        TT.ASYNC,
    "await":        TT.AWAIT,
    # OOP
    "class":        TT.CLASS,
    "struct":       TT.STRUCT,
    "trait":        TT.TRAIT,
    "impl":         TT.IMPL,
    "extends":      TT.EXTENDS,
    "abstract":     TT.ABSTRACT,
    # Access modifiers
    "pub":          TT.PUB,
    "private":      TT.PRIVATE,
    "protected":    TT.PROTECTED,
    # Special
    "self":         TT.SELF,
    "true":         TT.TRUE,
    "false":        TT.FALSE,
    # Friendly types (@app)
    "number":       TT.NUMBER,
    "decimal":      TT.DECIMAL,
    "alpha":        TT.ALPHA,
    "alnum":        TT.ALNUM,
    "bool":         TT.BOOL_TYPE,
    "byte":         TT.BYTE,
    # Precise types (@metal / @sys)
    "u8":           TT.U8,
    "u16":          TT.U16,
    "u32":          TT.U32,
    "u64":          TT.U64,
    "i8":           TT.I8,
    "i16":          TT.I16,
    "i32":          TT.I32,
    "i64":          TT.I64,
    "f32":          TT.F32,
    "f64":          TT.F64,
    "ptr":          TT.PTR,
}


# ---------------------------------------------------------------------------
# Token
# ---------------------------------------------------------------------------

class Token:
    """A single token with type, value, and source position."""

    __slots__ = ("type", "value", "line", "col")

    def __init__(self, type: TT, value: str, line: int, col: int):
        self.type  = type
        self.value = value
        self.line  = line
        self.col   = col

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r}, {self.line}:{self.col})"


# ---------------------------------------------------------------------------
# Lexer
# ---------------------------------------------------------------------------

class Lexer:
    """
    CW source → flat Token list.

    Usage:
        tokens = Lexer(source_code).tokenize()
    """

    def __init__(self, source: str):
        self.source  = source
        self.pos     = 0
        self.line    = 1
        self.col     = 1
        self.tokens: list[Token] = []

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def tokenize(self) -> list[Token]:
        """Scan the entire source and return the token list."""
        while not self._at_end():
            self._scan_token()
        self._add(TT.EOF, "")
        return self.tokens

    # ------------------------------------------------------------------
    # Core helpers
    # ------------------------------------------------------------------

    def _at_end(self) -> bool:
        return self.pos >= len(self.source)

    def _cur(self) -> str:
        """Current character."""
        return self.source[self.pos] if not self._at_end() else "\0"

    def _peek(self, offset: int = 1) -> str:
        """Look ahead without consuming."""
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else "\0"

    def _advance(self) -> str:
        """Consume and return the current character."""
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _match(self, expected: str) -> bool:
        """Consume next char if it matches expected."""
        if self._at_end() or self._cur() != expected:
            return False
        self._advance()
        return True

    def _add(self, tt: TT, value: str, line: int = -1, col: int = -1):
        """Append a token to the list."""
        self.tokens.append(Token(
            tt, value,
            line if line != -1 else self.line,
            col  if col  != -1 else self.col
        ))

    def _error(self, msg: str):
        raise SyntaxError(f"Error [{self.line}:{self.col}]: {msg}")

    # ------------------------------------------------------------------
    # Main dispatcher
    # ------------------------------------------------------------------

    def _scan_token(self):
        """Dispatch on the current character."""
        start_line = self.line
        start_col  = self.col
        ch = self._advance()

        # --- Whitespace ---
        if ch in " \t\r\n":
            return

        # --- Documentation blocks  !: and !:{ ---
        if ch == "!" and self._cur() == ":":
            self._advance()                      # consume ':'
            if self._cur() == "{":
                self._advance()                  # consume '{'
                self._doc_block(start_line, start_col)
            else:
                self._doc_line(start_line, start_col)
            return

        # --- Comments  # and ### ---
        if ch == "#":
            if self._cur() == "#" and self._peek(1) == "#":
                self._advance(); self._advance()  # consume ##
                self._multiline_comment()
            else:
                self._line_comment()
            return

        # --- Layer / other annotations  @ ---
        if ch == "@":
            self._annotation(start_line, start_col)
            return

        # --- String literal ---
        if ch == '"':
            self._string(start_line, start_col)
            return

        # --- Char literal ---
        if ch == "'":
            self._char(start_line, start_col)
            return

        # --- Numbers ---
        if ch.isdigit():
            self._number(ch, start_line, start_col)
            return

        # --- Identifiers and keywords ---
        if ch.isalpha() or ch == "_":
            self._identifier(ch, start_line, start_col)
            return

        # --- Brace: could be bit-slice {start:len} or LBRACE ---
        if ch == "{":
            if self._is_bit_slice():
                self._bit_slice(start_line, start_col)
            else:
                self._add(TT.LBRACE, "{", start_line, start_col)
            return

        # --- Operators and delimiters ---
        self._operator(ch, start_line, start_col)

    # ------------------------------------------------------------------
    # Comments
    # ------------------------------------------------------------------

    def _line_comment(self):
        """Skip to end of line (single # comment)."""
        while not self._at_end() and self._cur() != "\n":
            self._advance()

    def _multiline_comment(self):
        """Skip until closing ### ."""
        while not self._at_end():
            if self._cur() == "#" and self._peek(1) == "#" and self._peek(2) == "#":
                self._advance(); self._advance(); self._advance()
                return
            self._advance()
        self._error("Unterminated multi-line comment (missing ###)")

    # ------------------------------------------------------------------
    # Documentation
    # ------------------------------------------------------------------

    def _doc_line(self, line: int, col: int):
        """!: single line — collect until newline."""
        start = self.pos
        while not self._at_end() and self._cur() != "\n":
            self._advance()
        self._add(TT.DOC_LINE, self.source[start:self.pos].strip(), line, col)

    def _doc_block(self, line: int, col: int):
        """!:{ multi-line } — collect until closing }."""
        start = self.pos
        depth = 1
        while not self._at_end():
            ch = self._advance()
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    value = self.source[start : self.pos - 1].strip()
                    self._add(TT.DOC_BLOCK, value, line, col)
                    return
        self._error("Unterminated documentation block (missing })")

    # ------------------------------------------------------------------
    # Annotations
    # ------------------------------------------------------------------

    def _annotation(self, line: int, col: int):
        """@name → APP | SYS | METAL | ANNOTATION."""
        start = self.pos
        while not self._at_end() and (self._cur().isalnum() or self._cur() == "_"):
            self._advance()
        name = self.source[start:self.pos]
        tt = {"app": TT.APP, "sys": TT.SYS, "metal": TT.METAL}.get(name, TT.ANNOTATION)
        self._add(tt, "@" + name, line, col)

    # ------------------------------------------------------------------
    # Literals
    # ------------------------------------------------------------------

    def _string(self, line: int, col: int):
        """Double-quoted string."""
        parts = []
        while not self._at_end() and self._cur() != '"':
            ch = self._advance()
            if ch == "\\" and not self._at_end():
                esc = self._advance()
                parts.append({"n": "\n", "t": "\t", "r": "\r",
                               "\\": "\\", '"': '"'}.get(esc, "\\" + esc))
            else:
                parts.append(ch)
        if self._at_end():
            self._error("Unterminated string literal")
        self._advance()  # closing "
        self._add(TT.LIT_STRING, "".join(parts), line, col)

    def _char(self, line: int, col: int):
        """Single-quoted character literal."""
        if self._at_end():
            self._error("Unterminated character literal")
        ch = self._advance()
        if ch == "\\" and not self._at_end():
            esc = self._advance()
            ch = {"n": "\n", "t": "\t", "r": "\r",
                  "\\": "\\", "'": "'"}.get(esc, esc)
        if self._at_end() or self._cur() != "'":
            self._error("Unterminated character literal")
        self._advance()  # closing '
        self._add(TT.LIT_CHAR, ch, line, col)

    def _number(self, first: str, line: int, col: int):
        """Decimal, float, 0xFF hex, 0b binary."""
        buf = [first]
        if first == "0" and self._cur() in "xX":
            buf.append(self._advance())  # x
            while not self._at_end() and (self._cur().isalnum() or self._cur() == "_"):
                buf.append(self._advance())
        elif first == "0" and self._cur() in "bB":
            buf.append(self._advance())  # b
            while not self._at_end() and self._cur() in "01_":
                buf.append(self._advance())
        else:
            while not self._at_end() and (self._cur().isdigit() or self._cur() == "_"):
                buf.append(self._advance())
            # Decimal point — but not range (..)
            if self._cur() == "." and self._peek(1) != ".":
                buf.append(self._advance())  # .
                while not self._at_end() and (self._cur().isdigit() or self._cur() == "_"):
                    buf.append(self._advance())
        self._add(TT.LIT_NUMBER, "".join(buf), line, col)

    # ------------------------------------------------------------------
    # Identifiers / keywords
    # ------------------------------------------------------------------

    def _identifier(self, first: str, line: int, col: int):
        """Word → keyword token or IDENT."""
        buf = [first]
        while not self._at_end() and (self._cur().isalnum() or self._cur() == "_"):
            buf.append(self._advance())
        word = "".join(buf)
        self._add(KEYWORDS.get(word, TT.IDENT), word, line, col)

    # ------------------------------------------------------------------
    # Bit slice  {start:length}
    # ------------------------------------------------------------------

    def _is_bit_slice(self) -> bool:
        """
        Look ahead: is this '{' the start of a bit-slice {N:M}?
        Pattern: { <digits> : <digits> }
        """
        i = self.pos
        src = self.source
        n = len(src)
        # skip optional spaces
        while i < n and src[i] == " ": i += 1
        if i >= n or not src[i].isdigit(): return False
        while i < n and src[i].isdigit(): i += 1
        while i < n and src[i] == " ": i += 1
        if i >= n or src[i] != ":": return False
        i += 1
        while i < n and src[i] == " ": i += 1
        if i >= n or not src[i].isdigit(): return False
        return True

    def _bit_slice(self, line: int, col: int):
        """Consume {start:length} as a single BIT_SLICE token."""
        start = self.pos - 1  # include the '{'
        depth = 1
        while not self._at_end():
            ch = self._advance()
            if ch == "{": depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    self._add(TT.BIT_SLICE, self.source[start:self.pos], line, col)
                    return
        self._error("Unterminated bit-slice")

    # ------------------------------------------------------------------
    # Operators and delimiters
    # ------------------------------------------------------------------

    def _operator(self, ch: str, line: int, col: int):
        """Match single and multi-character operators."""
        # Two-character operators — check longest first
        two = ch + self._cur()
        TWO = {
            "==": TT.EQ,    "!=": TT.NEQ,
            "<=": TT.LTE,   ">=": TT.GTE,
            "->": TT.ARROW, "=>": TT.FAT_ARROW,
            "&&": TT.AND,   "||": TT.OR,
            "<<": TT.LSHIFT,">>": TT.RSHIFT,
            "..": None,     # needs further check for ..=
        }
        if two == "..":
            self._advance()
            if self._cur() == "=":
                self._advance()
                self._add(TT.RANGE_INC, "..=", line, col)
            else:
                self._add(TT.RANGE, "..", line, col)
            return
        if two in TWO and TWO[two] is not None:
            self._advance()
            self._add(TWO[two], two, line, col)
            return

        # Single-character operators
        ONE = {
            "+": TT.PLUS,     "-": TT.MINUS,
            "*": TT.STAR,     "/": TT.SLASH,
            "%": TT.PERCENT,  "=": TT.ASSIGN,
            "<": TT.LT,       ">": TT.GT,
            "!": TT.NOT,      "&": TT.BIT_AND,
            "|": TT.BIT_OR,   "^": TT.BIT_XOR,
            "~": TT.BIT_NOT,  ":": TT.COLON,
            ".": TT.DOT,      ",": TT.COMMA,
            ";": TT.SEMICOLON,"(": TT.LPAREN,
            ")": TT.RPAREN,   "}": TT.RBRACE,
            "[": TT.LBRACKET, "]": TT.RBRACKET,
        }
        if ch in ONE:
            self._add(ONE[ch], ch, line, col)
            return

        self._error(f"Unexpected character: {ch!r}")
