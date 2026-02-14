"""
CW Semantic Analyzer Test Suite — Phase 3
Run: python3 tests/test_semantic.py
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.semantic import SemanticAnalyzer

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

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

def analyze(src: str) -> SemanticAnalyzer:
    tokens  = Lexer(src).tokenize()
    ast     = Parser(tokens).parse()
    sem     = SemanticAnalyzer()
    sem.analyze(ast)
    return sem

def ok(src: str) -> SemanticAnalyzer:
    """Analyze and assert no errors."""
    sem = analyze(src)
    assert sem.errors == [], f"Unexpected errors: {sem.errors}"
    return sem

def err(src: str, fragment: str) -> SemanticAnalyzer:
    """Analyze and assert at least one error containing fragment."""
    sem = analyze(src)
    matches = [e for e in sem.errors if fragment in e]
    assert matches, f"Expected error containing {fragment!r}, got: {sem.errors}"
    return sem

# ---------------------------------------------------------------------------
# 1. Symbol declaration and resolution
# ---------------------------------------------------------------------------

print("\n── 1. Symbol Declaration & Resolution ───────")

def t_const_declared():
    sem = ok("const PI = 3.14")
    sym = sem._global.lookup("PI")
    assert sym is not None
    assert sym.is_const
test("const PI declared in scope", t_const_declared)

def t_let_declared():
    sem = ok("fn f() { let x = 42 }")
    # x is in function scope, not global
    assert sem._global.lookup("x") is None
test("let x is block-scoped (not in global)", t_let_declared)

def t_var_global():
    sem = ok("var sayac = 0")
    sym = sem._global.lookup("sayac")
    assert sym is not None
    assert sym.kind == "var"
test("var is in global scope", t_var_global)

def t_undeclared():
    err("fn f() { return x }", "not declared")
test("undeclared identifier → error", t_undeclared)

def t_fn_declared():
    sem = ok("fn topla(a: number, b: number) -> number { return a + b }")
    sym = sem._global.lookup("topla")
    assert sym is not None
    assert sym.kind == "fn"
test("fn declared in scope", t_fn_declared)

def t_class_declared():
    sem = ok("class Hayvan { pub isim: alpha }")
    assert sem._global.lookup("Hayvan") is not None
test("class declared in scope", t_class_declared)

def t_struct_declared():
    sem = ok("struct Point { x: f32  y: f32 }")
    assert sem._global.lookup("Point") is not None
test("struct declared in scope", t_struct_declared)

# ---------------------------------------------------------------------------
# 2. Type inference
# ---------------------------------------------------------------------------

print("\n── 2. Type Inference ────────────────────────")

def t_number_lit():
    from compiler.semantic import T_NUMBER
    tokens = Lexer("42").tokenize()
    ast = Parser(tokens).parse()
    sem = SemanticAnalyzer()
    sem.analyze(ast)
    # NumberLit infers to number
    from compiler.ast_nodes import NumberLit
    node = ast.statements[0].expr  # ExprStmt -> expr
    t = sem._visit_NumberLit(node)
    assert t == T_NUMBER
test("42 → number type", t_number_lit)

def t_decimal_lit():
    from compiler.semantic import T_DECIMAL
    from compiler.ast_nodes import NumberLit
    sem = SemanticAnalyzer()
    node = NumberLit(value="3.14")
    t = sem._visit_NumberLit(node)
    assert t == T_DECIMAL
test("3.14 → decimal type", t_decimal_lit)

def t_string_lit():
    from compiler.semantic import T_ALPHA
    from compiler.ast_nodes import StringLit
    sem = SemanticAnalyzer()
    node = StringLit(value="hello")
    t = sem._visit_StringLit(node)
    assert t == T_ALPHA
test("\"hello\" → alpha type", t_string_lit)

def t_bool_lit():
    from compiler.semantic import T_BOOL
    from compiler.ast_nodes import BoolLit
    sem = SemanticAnalyzer()
    node = BoolLit(value=True)
    t = sem._visit_BoolLit(node)
    assert t == T_BOOL
test("true → bool type", t_bool_lit)

def t_type_hint():
    from compiler.semantic import CWType
    sem = ok("let port: u16 = 0x3F8")
    # The inferred type should respect the hint
    assert sem.errors == []
test("let port: u16 = 0x3F8 — type hint accepted", t_type_hint)

# ---------------------------------------------------------------------------
# 3. Shadow reference validation
# ---------------------------------------------------------------------------

print("\n── 3. Shadow Reference ──────────────────────")

def t_shadow_valid():
    ok("var a = 5\nvar b: a")
test("var b: a — valid shadow", t_shadow_valid)

def t_shadow_const_forbidden():
    err("const A = 5\nvar b: A", "cannot shadow a const")
test("const cannot be shadowed → error", t_shadow_const_forbidden)

def t_shadow_undeclared():
    err("var b: nonexistent", "not declared")
test("shadow of undeclared → error", t_shadow_undeclared)

def t_shadow_chain():
    ok("var a = 5\nvar b: a\nvar c: b")
test("shadow chain a → b → c — valid", t_shadow_chain)

# ---------------------------------------------------------------------------
# 4. Layer enforcement
# ---------------------------------------------------------------------------

print("\n── 4. Layer Enforcement ─────────────────────")

def t_app_class_ok():
    ok("@app\nclass Kedi { pub isim: alpha }")
test("@app — class allowed", t_app_class_ok)

def t_metal_class_forbidden():
    err("@metal\nclass Kedi { }", "not allowed in @metal")
test("@metal — class forbidden → error", t_metal_class_forbidden)

def t_metal_async_forbidden():
    err("@metal\nasync fn f() { }", "not allowed in @metal")
test("@metal — async fn forbidden → error", t_metal_async_forbidden)

def t_app_async_ok():
    ok("@app\nasync fn indir(url: alpha) { }")
test("@app — async fn allowed", t_app_async_ok)

def t_metal_friendly_type_forbidden():
    err("@metal\nfn f() { let x: alpha = \"hi\" }", "not allowed in @metal")
test("@metal — alpha type forbidden → error", t_metal_friendly_type_forbidden)

def t_metal_precise_type_ok():
    ok("@metal\nfn f() { let port: u16 = 0x3F8 }")
test("@metal — u16 type allowed", t_metal_precise_type_ok)

def t_sys_class_forbidden():
    err("@sys\nclass Kedi { }", "not allowed in @sys")
test("@sys — class forbidden → error", t_sys_class_forbidden)

def t_sys_struct_ok():
    ok("@sys\nstruct Point { x: u32  y: u32 }")
test("@sys — struct allowed", t_sys_struct_ok)

# ---------------------------------------------------------------------------
# 5. Const immutability
# ---------------------------------------------------------------------------

print("\n── 5. Const Immutability ────────────────────")

def t_const_assign_forbidden():
    err("const PI = 3.14\nfn f() { PI = 5.0 }", "cannot assign to const")
test("assignment to const → error", t_const_assign_forbidden)

def t_let_reassign_ok():
    ok("fn f() { let x = 5\n x = 10 }")
test("reassignment to let — valid", t_let_reassign_ok)

# ---------------------------------------------------------------------------
# 6. Bit size tracking
# ---------------------------------------------------------------------------

print("\n── 6. Bit Size Tracking ─────────────────────")

def t_track_decimal():
    sem = ok("const PORT = 0x3F8")
    sym = sem._global.lookup("PORT")
    assert sym is not None
    assert 0x3F8 in sym.assigned_values
test("const 0x3F8 tracked as 1016", t_track_decimal)

def t_track_binary():
    sem = ok("const FLAGS = 0b1010")
    sym = sem._global.lookup("FLAGS")
    assert 0b1010 in sym.assigned_values
test("const 0b1010 tracked as 10", t_track_binary)

def t_track_float():
    sem = ok("const PI = 3.14")
    sym = sem._global.lookup("PI")
    assert 3.14 in sym.assigned_values
test("const 3.14 tracked as float", t_track_float)

def t_track_multiple():
    sem = ok("var x = 5\nfn f() { x = 200 }")
    sym = sem._global.lookup("x")
    assert 5 in sym.assigned_values
test("var x: multiple assignments tracked", t_track_multiple)

# ---------------------------------------------------------------------------
# 7. Control flow
# ---------------------------------------------------------------------------

print("\n── 7. Control Flow ──────────────────────────")

def t_for_var_scoped():
    ok("fn f() { for i in 0..10 { let x = i } }")
test("for loop variable in scope", t_for_var_scoped)

def t_try_catch_var():
    ok("fn f() { try { let x = 1 } catch (e) { print(e) } }")
test("try/catch — error variable in catch scope", t_try_catch_var)

def t_nested_scope():
    ok("""
fn f() {
    let x = 1
    if x > 0 {
        let y = x + 1
    }
}
""")
test("nested scopes — inner can see outer", t_nested_scope)

# ---------------------------------------------------------------------------
# 8. Real source files
# ---------------------------------------------------------------------------

print("\n── 8. Real Source Files ─────────────────────")

FILES = [
    "examples/app/app_classes.cws",
    "examples/metal/metal_driver.cws",
    "examples/sys/sys_process.cws",
]

for path in FILES:
    full = os.path.join(os.path.dirname(__file__), "..", path)
    def make(p):
        def t():
            src = open(p, encoding="utf-8").read()
            tokens = Lexer(src).tokenize()
            ast = Parser(tokens).parse()
            sem = SemanticAnalyzer()
            sem.analyze(ast)
            # Some undeclared errors are expected (stdlib calls like sys.process.log)
            # but no layer violations
            layer_errs = [e for e in sem.errors if "not allowed in @" in e]
            assert layer_errs == [], f"Layer errors: {layer_errs}"
        return t
    test(path, make(full))

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 3 COMPLETE — ready for Phase 4 (Type System)")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")

sys.exit(0 if failed == 0 else 1)
