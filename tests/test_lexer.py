"""
CW Lexer Test Suite — Phase 1
Run: python3 tests/test_lexer.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer import Lexer, TT

# ---------------------------------------------------------------------------
# Test runner
# ---------------------------------------------------------------------------

passed = 0
failed = 0

def test(name: str, fn):
    global passed, failed
    try:
        fn()
        print(f"  ✅  {name}")
        passed += 1
    except Exception as e:
        print(f"  ❌  {name}")
        print(f"       {e}")
        failed += 1

def tokens(src: str):
    return Lexer(src).tokenize()

def types(src: str):
    return [t.type for t in tokens(src) if t.type != TT.EOF]

def values(src: str):
    return [t.value for t in tokens(src) if t.type != TT.EOF]

# ---------------------------------------------------------------------------
# 1. Keywords
# ---------------------------------------------------------------------------

print("\n── 1. Keywords ──────────────────────────────")

def t_fn():
    assert types("fn") == [TT.FN]
test("fn", t_fn)

def t_const():
    assert types("const") == [TT.CONST]
test("const", t_const)

def t_let():
    assert types("let") == [TT.LET]
test("let", t_let)

def t_var():
    assert types("var") == [TT.VAR]
test("var", t_var)

def t_all_keywords():
    src = "fn const let var if else for while loop match return break continue"
    ts = types(src)
    expected = [TT.FN, TT.CONST, TT.LET, TT.VAR, TT.IF, TT.ELSE,
                TT.FOR, TT.WHILE, TT.LOOP, TT.MATCH, TT.RETURN,
                TT.BREAK, TT.CONTINUE]
    assert ts == expected
test("all control-flow keywords", t_all_keywords)

def t_access():
    assert types("pub private protected") == [TT.PUB, TT.PRIVATE, TT.PROTECTED]
test("access modifiers", t_access)

def t_self():
    ts = types("self.x")
    assert ts[0] == TT.SELF
test("self → SELF (not IDENT)", t_self)

def t_true_false():
    assert types("true false") == [TT.TRUE, TT.FALSE]
test("true / false", t_true_false)

# ---------------------------------------------------------------------------
# 2. Type keywords
# ---------------------------------------------------------------------------

print("\n── 2. Type Keywords ─────────────────────────")

def t_friendly_types():
    assert types("number decimal alpha alnum bool byte") == [
        TT.NUMBER, TT.DECIMAL, TT.ALPHA, TT.ALNUM, TT.BOOL_TYPE, TT.BYTE
    ]
test("friendly types (number decimal alpha...)", t_friendly_types)

def t_precise_types():
    assert types("u8 u16 u32 u64 i8 i16 i32 i64 f32 f64 ptr") == [
        TT.U8, TT.U16, TT.U32, TT.U64,
        TT.I8, TT.I16, TT.I32, TT.I64,
        TT.F32, TT.F64, TT.PTR
    ]
test("precise types (u8 u16 ... f64 ptr)", t_precise_types)

# ---------------------------------------------------------------------------
# 3. Layer directives
# ---------------------------------------------------------------------------

print("\n── 3. Layer Directives ──────────────────────")

def t_app():
    assert types("@app") == [TT.APP]
    assert values("@app") == ["@app"]
test("@app → APP", t_app)

def t_sys():
    assert types("@sys") == [TT.SYS]
test("@sys → SYS", t_sys)

def t_metal():
    assert types("@metal") == [TT.METAL]
test("@metal → METAL", t_metal)

def t_annotation():
    assert types("@inline") == [TT.ANNOTATION]
    assert values("@inline") == ["@inline"]
test("@inline → ANNOTATION", t_annotation)

# ---------------------------------------------------------------------------
# 4. Number literals
# ---------------------------------------------------------------------------

print("\n── 4. Number Literals ───────────────────────")

def t_decimal():
    assert types("42") == [TT.LIT_NUMBER]
    assert values("42") == ["42"]
test("decimal integer", t_decimal)

def t_float():
    assert types("3.14") == [TT.LIT_NUMBER]
    assert values("3.14") == ["3.14"]
test("float", t_float)

def t_hex():
    assert values("0xFF") == ["0xFF"]
test("hex 0xFF", t_hex)

def t_binary():
    assert values("0b1010") == ["0b1010"]
test("binary 0b1010", t_binary)

def t_underscore():
    assert values("1_000_000") == ["1_000_000"]
test("underscored number 1_000_000", t_underscore)

def t_zero_edge():
    # '0' at end of file — the bug that was in the old lexer
    assert types("0") == [TT.LIT_NUMBER]
test("lone 0 at EOF (edge case)", t_zero_edge)

# ---------------------------------------------------------------------------
# 5. String and char literals
# ---------------------------------------------------------------------------

print("\n── 5. String & Char Literals ────────────────")

def t_string():
    assert types('"hello"') == [TT.LIT_STRING]
    assert values('"hello"') == ["hello"]
test("string literal", t_string)

def t_string_escape():
    ts = tokens('"line1\\nline2"')
    assert ts[0].type == TT.LIT_STRING
test("string with escape sequence", t_string_escape)

def t_char():
    assert types("'A'") == [TT.LIT_CHAR]
    assert values("'A'") == ["A"]
test("char literal", t_char)

def t_unterminated_string():
    try:
        tokens('"unterminated')
        assert False, "Should have raised"
    except SyntaxError as e:
        assert "Unterminated" in str(e)
test("unterminated string → SyntaxError", t_unterminated_string)

# ---------------------------------------------------------------------------
# 6. Comments (produce no tokens)
# ---------------------------------------------------------------------------

print("\n── 6. Comments ──────────────────────────────")

def t_line_comment():
    assert types("# this is a comment") == []
test("# line comment → no tokens", t_line_comment)

def t_multiline_comment():
    src = "###\nthis is\na comment\n###"
    assert types(src) == []
test("### multi-line comment ### → no tokens", t_multiline_comment)

def t_comment_before_code():
    src = "# comment\nfn main() {}"
    ts = types(src)
    assert TT.FN in ts
test("comment before code", t_comment_before_code)

def t_unterminated_multiline():
    try:
        tokens("### unterminated")
        assert False, "Should have raised"
    except SyntaxError as e:
        assert "Unterminated" in str(e)
test("unterminated ### → SyntaxError", t_unterminated_multiline)

# ---------------------------------------------------------------------------
# 7. Documentation blocks
# ---------------------------------------------------------------------------

print("\n── 7. Documentation ─────────────────────────")

def t_doc_line():
    ts = types("!: single line doc")
    assert ts == [TT.DOC_LINE]
test("!: single line doc → DOC_LINE", t_doc_line)

def t_doc_block():
    ts = types("!:{\n  multi line\n  doc\n}")
    assert ts == [TT.DOC_BLOCK]
test("!:{ } multi-line doc → DOC_BLOCK", t_doc_block)

def t_doc_value():
    tok = tokens("!: hello world")[0]
    assert tok.value == "hello world"
test("!: value is trimmed content", t_doc_value)

def t_doc_unterminated():
    try:
        tokens("!:{ unterminated")
        assert False
    except SyntaxError as e:
        assert "Unterminated" in str(e)
test("unterminated !:{ → SyntaxError", t_doc_unterminated)

# ---------------------------------------------------------------------------
# 8. Bit slicing
# ---------------------------------------------------------------------------

print("\n── 8. Bit Slicing ───────────────────────────")

def t_bit_slice():
    src = "rax{0:8}"
    ts = types(src)
    assert TT.BIT_SLICE in ts
test("rax{0:8} contains BIT_SLICE", t_bit_slice)

def t_bit_slice_value():
    tok = [t for t in tokens("rax{0:8}") if t.type == TT.BIT_SLICE][0]
    assert tok.value == "{0:8}"
test("{0:8} value correct", t_bit_slice_value)

def t_bit_slice_not_confused():
    # Normal brace should NOT be a bit slice
    ts = types("{ x: number }")
    assert TT.BIT_SLICE not in ts
    assert TT.LBRACE in ts
test("{ x: number } is LBRACE not BIT_SLICE", t_bit_slice_not_confused)

# ---------------------------------------------------------------------------
# 9. Shadow reference
# ---------------------------------------------------------------------------

print("\n── 9. Shadow Reference ──────────────────────")

def t_shadow():
    # var b: a  — the COLON is the shadow operator
    # Parser will distinguish type annotation from shadow reference
    ts = types("var b: a")
    assert ts == [TT.VAR, TT.IDENT, TT.COLON, TT.IDENT]
test("var b: a → VAR IDENT COLON IDENT", t_shadow)

# ---------------------------------------------------------------------------
# 10. Operators
# ---------------------------------------------------------------------------

print("\n── 10. Operators ────────────────────────────")

def t_range():
    assert types("0..5") == [TT.LIT_NUMBER, TT.RANGE, TT.LIT_NUMBER]
test("0..5 → RANGE", t_range)

def t_range_inc():
    assert types("0..=5") == [TT.LIT_NUMBER, TT.RANGE_INC, TT.LIT_NUMBER]
test("0..=5 → RANGE_INC", t_range_inc)

def t_arrow():
    assert types("->") == [TT.ARROW]
test("-> → ARROW", t_arrow)

def t_fat_arrow():
    assert types("=>") == [TT.FAT_ARROW]
test("=> → FAT_ARROW", t_fat_arrow)

def t_comparison():
    assert types("== != <= >=") == [TT.EQ, TT.NEQ, TT.LTE, TT.GTE]
test("== != <= >= comparison ops", t_comparison)

# ---------------------------------------------------------------------------
# 11. Real source files
# ---------------------------------------------------------------------------

print("\n── 11. Real Source Files ────────────────────")

EXAMPLES = [
    "examples/app/app_classes.cws",
    "examples/metal/metal_driver.cws",
    "examples/sys/sys_process.cws",
]

for path in EXAMPLES:
    full = os.path.join(os.path.dirname(__file__), "..", path)
    def make_test(p):
        def t():
            src = open(p, encoding="utf-8").read()
            ts = Lexer(src).tokenize()
            count = len([t for t in ts if t.type != TT.EOF])
            assert count > 0, "No tokens produced"
        return t
    test(path, make_test(full))

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 1 COMPLETE — ready for Phase 2 (Parser)")
else:
    print(f"  ⚠️  {failed} test(s) failed — fix before proceeding")
print(f"{'━'*45}\n")

sys.exit(0 if failed == 0 else 1)
