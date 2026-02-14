"""
CW Parser Test Suite — Phase 2
Run: python3 tests/test_parser.py
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.ast_nodes import *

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

def parse(src: str) -> Program:
    tokens = Lexer(src).tokenize()
    return Parser(tokens).parse()

def first(src: str) -> Node:
    return parse(src).statements[0]

# ---------------------------------------------------------------------------
# 1. Layer directive
# ---------------------------------------------------------------------------

print("\n── 1. Layer Directive ───────────────────────")

def t_app_layer():
    p = parse("@app\nprint(1)")
    assert p.layer == "app"
test("@app sets layer", t_app_layer)

def t_metal_layer():
    p = parse("@metal\norigin 0x7C00")
    assert p.layer == "metal"
test("@metal sets layer", t_metal_layer)

def t_no_layer():
    p = parse("print(1)")
    assert p.layer is None
test("no directive → layer is None", t_no_layer)

# ---------------------------------------------------------------------------
# 2. Variable declarations
# ---------------------------------------------------------------------------

print("\n── 2. Variable Declarations ─────────────────")

def t_const():
    n = first("const PI = 3.14")
    assert isinstance(n, ConstDecl)
    assert n.name == "PI"
    assert isinstance(n.value, NumberLit)
    assert n.value.value == "3.14"
test("const PI = 3.14", t_const)

def t_let():
    n = first("let x = 42")
    assert isinstance(n, LetDecl)
    assert n.name == "x"
test("let x = 42", t_let)

def t_var():
    n = first("var sayac = 0")
    assert isinstance(n, VarDecl)
    assert n.name == "sayac"
test("var sayac = 0", t_var)

def t_type_hint():
    n = first("let port: u16 = 0x3F8")
    assert isinstance(n, LetDecl)
    assert isinstance(n.type_hint, TypeName)
    assert n.type_hint.name == "u16"
test("let port: u16 = 0x3F8 — type hint", t_type_hint)

def t_shadow_var():
    n = first("var b: a")
    assert isinstance(n, ShadowDecl)
    assert n.name == "b"
    assert n.source == "a"
test("var b: a → ShadowDecl", t_shadow_var)

def t_shadow_let():
    n = first("let c: b")
    assert isinstance(n, ShadowDecl)
    assert n.source == "b"
test("let c: b → ShadowDecl", t_shadow_let)

def t_no_shadow_with_type():
    n = first("let x: number = 5")
    assert isinstance(n, LetDecl)   # NOT ShadowDecl
    assert isinstance(n.type_hint, TypeName)
test("let x: number = 5 → LetDecl (not shadow)", t_no_shadow_with_type)

# ---------------------------------------------------------------------------
# 3. Functions
# ---------------------------------------------------------------------------

print("\n── 3. Functions ─────────────────────────────")

def t_fn_basic():
    n = first("fn selamla() { }")
    assert isinstance(n, FnDecl)
    assert n.name == "selamla"
    assert n.params == []
test("fn selamla() { }", t_fn_basic)

def t_fn_params():
    n = first("fn topla(a: number, b: number) -> number { return a + b }")
    assert isinstance(n, FnDecl)
    assert len(n.params) == 2
    assert n.params[0].name == "a"
    assert isinstance(n.return_type, TypeName)
    assert n.return_type.name == "number"
test("fn topla(a: number, b: number) -> number", t_fn_params)

def t_fn_self():
    n = first("fn area(self) -> decimal { return 0.0 }")
    assert isinstance(n, FnDecl)
    assert n.params[0].is_self
test("fn area(self) — self parameter", t_fn_self)

def t_fn_no_return_type():
    n = first("fn yaz(x: alpha) { }")
    assert isinstance(n, FnDecl)
    assert n.return_type is None
test("fn without return type", t_fn_no_return_type)

def t_fn_async():
    n = first("async fn indir(url: alpha) -> alpha { }")
    assert isinstance(n, FnDecl)
    assert n.is_async
test("async fn", t_fn_async)

def t_fn_operator():
    src = """
class Circle {
    fn +(self, other: Circle) -> Circle { return self }
}
"""
    n = first(src)
    assert isinstance(n, ClassDecl)
    method = n.members[0]
    assert isinstance(method, FnDecl)
    assert method.name == "+"
test("fn + operator overloading", t_fn_operator)

# ---------------------------------------------------------------------------
# 4. Classes and structs
# ---------------------------------------------------------------------------

print("\n── 4. Classes & Structs ─────────────────────")

def t_class():
    n = first("class Hayvan { pub isim: alpha }")
    assert isinstance(n, ClassDecl)
    assert n.name == "Hayvan"
    assert n.parent is None
test("class Hayvan { }", t_class)

def t_class_extends():
    n = first("class Kedi extends Hayvan { }")
    assert isinstance(n, ClassDecl)
    assert n.parent == "Hayvan"
test("class Kedi extends Hayvan", t_class_extends)

def t_class_access():
    n = first("class T { private x: number  protected y: number  pub z: number }")
    fields = [m for m in n.members if isinstance(m, FieldDecl)]
    assert fields[0].access == "private"
    assert fields[1].access == "protected"
    assert fields[2].access == "pub"
test("private / protected / pub fields", t_class_access)

def t_struct():
    n = first("struct Point { x: f32  y: f32 }")
    assert isinstance(n, StructDecl)
    assert n.name == "Point"
    assert len(n.fields) == 2
test("struct Point { x: f32  y: f32 }", t_struct)

def t_trait():
    n = first("trait Surucu { fn oku(self) -> number  fn yaz(self, v: byte) -> number }")
    assert isinstance(n, TraitDecl)
    assert n.name == "Surucu"
    assert len(n.methods) == 2
test("trait with two methods", t_trait)

def t_impl():
    src = "impl Surucu for Disk { fn oku(self) -> number { return 0 } }"
    n = first(src)
    assert isinstance(n, ImplDecl)
    assert n.trait_name == "Surucu"
    assert n.target == "Disk"
test("impl Surucu for Disk", t_impl)

# ---------------------------------------------------------------------------
# 5. Control flow
# ---------------------------------------------------------------------------

print("\n── 5. Control Flow ──────────────────────────")

def t_if():
    n = first("if x > 0 { return 1 }")
    assert isinstance(n, ExprStmt) or isinstance(n, IfStmt)
test("if x > 0 { }", t_if)

def t_if_else():
    src = "fn f() { if x > 0 { return 1 } else { return 0 } }"
    fn = first(src)
    if_stmt = fn.body.stmts[0]
    assert isinstance(if_stmt, IfStmt)
    assert if_stmt.else_block is not None
test("if / else", t_if_else)

def t_for():
    src = "fn f() { for i in 0..10 { print(i) } }"
    fn = first(src)
    stmt = fn.body.stmts[0]
    assert isinstance(stmt, ForStmt)
    assert stmt.var == "i"
test("for i in 0..10", t_for)

def t_while():
    src = "fn f() { while x < 10 { x = x + 1 } }"
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt, WhileStmt)
test("while x < 10", t_while)

def t_loop():
    src = "fn f() { loop { break } }"
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt, LoopStmt)
test("loop { break }", t_loop)

def t_match():
    src = """
fn f() {
    match x {
        0 => print("sifir"),
        _ => print("diger")
    }
}
"""
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt, MatchStmt)
    assert len(stmt.arms) == 2
test("match with two arms", t_match)

def t_try_catch():
    src = """
fn f() {
    try { riskyOp() }
    catch (e) { print(e) }
}
"""
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt, TryStmt)
    assert len(stmt.catches) == 1
test("try / catch", t_try_catch)

def t_try_finally():
    src = """
fn f() {
    try { op() }
    catch (e) { log(e) }
    finally { cleanup() }
}
"""
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt, TryStmt)
    assert stmt.finally_block is not None
test("try / catch / finally", t_try_finally)

# ---------------------------------------------------------------------------
# 6. Expressions
# ---------------------------------------------------------------------------

print("\n── 6. Expressions ───────────────────────────")

def t_binary():
    src = "fn f() { return a + b * c }"
    ret = first(src).body.stmts[0]
    assert isinstance(ret, ReturnStmt)
    assert isinstance(ret.value, BinaryExpr)
test("a + b * c → BinaryExpr", t_binary)

def t_call():
    src = "fn f() { print(42) }"
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt, ExprStmt)
    assert isinstance(stmt.expr, CallExpr)
test("print(42) → CallExpr", t_call)

def t_field_access():
    src = "fn f() { return self.radius }"
    ret = first(src).body.stmts[0]
    fa = ret.value
    assert isinstance(fa, FieldAccess)
    assert fa.field == "radius"
test("self.radius → FieldAccess", t_field_access)

def t_range():
    src = "fn f() { for i in 0..10 { } }"
    fr = first(src).body.stmts[0]
    assert isinstance(fr.iterable, RangeExpr)
    assert not fr.iterable.inclusive
test("0..10 → RangeExpr (exclusive)", t_range)

def t_range_inc():
    src = "fn f() { for i in 1..=5 { } }"
    fr = first(src).body.stmts[0]
    assert fr.iterable.inclusive
test("1..=5 → RangeExpr (inclusive)", t_range_inc)

def t_assign():
    src = "fn f() { x = 10 }"
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt.expr, AssignExpr)
test("x = 10 → AssignExpr", t_assign)

def t_bit_slice():
    src = "fn f() { outb(rax{0:8}) }"
    stmt = first(src).body.stmts[0]
    call = stmt.expr
    assert isinstance(call, CallExpr)
    arg = call.args[0]
    assert isinstance(arg, BitSliceExpr)
    assert arg.raw == "{0:8}"
test("rax{0:8} → BitSliceExpr", t_bit_slice)

def t_await():
    src = "fn f() { let r = await fetch(url) }"
    stmt = first(src).body.stmts[0]
    assert isinstance(stmt, LetDecl)
    assert isinstance(stmt.value, AwaitExpr)
test("await fetch(url) → AwaitExpr", t_await)

# ---------------------------------------------------------------------------
# 7. Real source files
# ---------------------------------------------------------------------------

print("\n── 7. Real Source Files ─────────────────────")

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
            prog = parse(src)
            assert len(prog.statements) > 0
        return t
    test(path, make(full))

# ---------------------------------------------------------------------------
# 8. Error recovery
# ---------------------------------------------------------------------------

print("\n── 8. Error Cases ───────────────────────────")

def t_missing_brace():
    try:
        parse("fn f() { return 1 ")
        assert False, "Should have raised"
    except SyntaxError as e:
        assert "Error [" in str(e)
test("missing closing brace → SyntaxError", t_missing_brace)

def t_missing_paren():
    try:
        parse("fn f( { }")
        assert False
    except SyntaxError as e:
        assert "Error [" in str(e)
test("missing ) in params → SyntaxError", t_missing_paren)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 2 COMPLETE — ready for Phase 3 (Semantic)")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")

sys.exit(0 if failed == 0 else 1)
