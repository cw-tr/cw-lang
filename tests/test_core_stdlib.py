"""
CW Core Stdlib Test Suite — Phase 12
Tests core math, type conversion, string builtins (all layers).
Run: python3 tests/test_core_stdlib.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer    import Lexer
from compiler.parser   import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.ir       import IRBuilder
from compiler.optimizer import Optimizer
from compiler.backend.archs.x86_64 import X86_64Arch

passed = failed = 0

def test(name, fn):
    global passed, failed
    try:
        fn()
        print(f"  ✅  {name}")
        passed += 1
    except Exception as e:
        print(f"  ❌  {name}")
        print(f"       {e}")
        failed += 1

def check(src):
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    return sem

def to_asm(src):
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    syms   = dict(sem._global.symbols)
    ir     = IRBuilder(ast.layer).build(ast, syms)
    opt    = Optimizer().optimize(ir)
    return X86_64Arch().emit_assembly(opt)

# ── 1. Semantic — her katta tanınıyor ─────────
print("\n── 1. Semantic: Core Builtins ───────────────")

for layer in ["@app", "@sys", "@metal"]:
    def make_math(l):
        def t():
            sem = check(f"{l}\nfn f() -> number {{\n  return min(3, 5)\n}}")
            assert sem.errors == [], sem.errors
        return t
    test(f"min() {layer} semantic hata yok", make_math(layer))

def t_max():
    sem = check("@app\nfn f() -> number { return max(10, 20) }")
    assert sem.errors == [], sem.errors
test("max() semantic hata yok", t_max)

def t_abs():
    sem = check("@app\nfn f() -> number { return abs(42) }")
    assert sem.errors == [], sem.errors
test("abs() semantic hata yok", t_abs)

def t_clamp():
    sem = check("@app\nfn f() -> number { return clamp(15, 0, 10) }")
    assert sem.errors == [], sem.errors
test("clamp() semantic hata yok", t_clamp)

def t_to_number():
    sem = check('@app\nfn f() -> number { return to_number("42") }')
    assert sem.errors == [], sem.errors
test("to_number() semantic hata yok", t_to_number)

def t_len():
    sem = check('@app\nfn f() -> number { return len("merhaba") }')
    assert sem.errors == [], sem.errors
test("len() semantic hata yok", t_len)

def t_concat():
    sem = check('@app\nfn f() -> alpha { return concat("merhaba", " dünya") }')
    assert sem.errors == [], sem.errors
test("concat() semantic hata yok", t_concat)

def t_contains():
    sem = check('@app\nfn f() -> bool { return contains("hello", "ell") }')
    assert sem.errors == [], sem.errors
test("contains() semantic hata yok", t_contains)

def t_upper_lower():
    sem = check('@app\nfn f() {\n  let a = upper("test")\n  let b = lower("TEST")\n}')
    assert sem.errors == [], sem.errors
test("upper() + lower() semantic hata yok", t_upper_lower)

# ── 2. Assembly — min/max/abs inline ──────────
print("\n── 2. Assembly: Math Intrinsics ─────────────")

def t_asm_min():
    asm = to_asm("@app\nfn f() -> number { return min(3, 5) }")
    assert "cmp" in asm
    assert "cmovg" in asm
test("min() → cmp + cmovg (branchless)", t_asm_min)

def t_asm_max():
    asm = to_asm("@app\nfn f() -> number { return max(3, 5) }")
    assert "cmp" in asm
    assert "cmovl" in asm
test("max() → cmp + cmovl (branchless)", t_asm_max)

def t_asm_abs():
    asm = to_asm("@app\nfn f() -> number { return abs(42) }")
    assert "neg" in asm
test("abs() → neg instruction", t_asm_abs)

def t_no_call_for_min():
    asm = to_asm("@app\nfn f() -> number { return min(1, 2) }")
    bad = [l.strip() for l in asm.split('\n')
           if l.strip().lower().startswith('call') and 'min' in l.lower()]
    assert bad == [], f"Unexpected: {bad}"
test("min() 'call min' üretmiyor — inline", t_no_call_for_min)

# ── 3. Metal katmanında math ───────────────────
print("\n── 3. Metal'de Core Math ────────────────────")

def t_metal_min():
    asm = to_asm("@metal\nfn f() -> number { return min(10, 20) }")
    assert "cmp" in asm
test("@metal: min() → branchless assembly", t_metal_min)

def t_metal_clamp():
    sem = check("@metal\nfn f() -> number { return clamp(5, 0, 10) }")
    assert sem.errors == [], sem.errors
test("@metal: clamp() semantic hata yok", t_metal_clamp)

# ── 4. Gerçek kullanım senaryosu ──────────────
print("\n── 4. Gerçek Kullanım ───────────────────────")

def t_minmax_together():
    src = """
@app
fn clamp_value(val: number, lo: number, hi: number) -> number {
    return min(max(val, lo), hi)
}
"""
    sem = check(src)
    assert sem.errors == [], sem.errors
    asm = to_asm(src)
    assert asm.count("cmp") >= 2   # min + max her biri 1 cmp
test("clamp via min+max → ≥2 cmp instructions", t_minmax_together)

def t_abs_negative():
    src = "@app\nfn f() -> number { return abs(0) }"
    sem = check(src)
    assert sem.errors == [], sem.errors
test("abs(0) geçerli", t_abs_negative)

def t_string_pipeline():
    src = '@app\nfn f() -> bool { return contains(upper("hello"), "ELLO") }'
    sem = check(src)
    assert sem.errors == [], sem.errors
test("contains(upper(s), sub) zinciri semantic hata yok", t_string_pipeline)

# ── Özet ──────────────────────────────────────
total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 12 COMPLETE — Core stdlib ready")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")
sys.exit(0 if failed == 0 else 1)
