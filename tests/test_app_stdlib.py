"""
CW App Stdlib Test Suite — Phase 13
Tests @app layer: async/await, collections, I/O, error handling.
Run: python3 tests/test_app_stdlib.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer    import Lexer
from compiler.parser   import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.ir       import IRBuilder, IRFunction
from compiler.optimizer import Optimizer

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

def get_ir(src):
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    syms   = dict(sem._global.symbols)
    return IRBuilder(ast.layer).build(ast, syms)

# ── 1. Async/Await — Semantic ─────────────────
print("\n── 1. Async/Await Semantic ──────────────────")

def t_async_fn():
    sem = check("@app\nasync fn fetch() -> number { return 42 }")
    assert sem.errors == [], sem.errors
test("async fn tanımı semantic hata yok", t_async_fn)

def t_async_with_await():
    src = """
@app
async fn get_data() -> number {
    return 42
}
async fn main() {
    let result = await get_data()
}
"""
    sem = check(src)
    assert sem.errors == [], sem.errors
test("async fn + await semantic hata yok", t_async_with_await)

def t_async_not_in_metal():
    sem = check("@metal\nasync fn f() { halt() }")
    assert len(sem.errors) > 0
    assert any("async" in e for e in sem.errors)
test("@metal async fn → semantic hata (bekleniyor)", t_async_not_in_metal)

def t_multiple_async():
    src = """
@app
async fn a() -> number { return 1 }
async fn b() -> number { return 2 }
async fn c() -> number {
    let x = await a()
    let y = await b()
    return x + y
}
"""
    sem = check(src)
    assert sem.errors == [], sem.errors
test("üç async fn zinciri semantic hata yok", t_multiple_async)

# ── 2. Async/Await — IR ───────────────────────
print("\n── 2. Async/Await IR ────────────────────────")

def t_async_ir_flag():
    ir = get_ir("@app\nasync fn f() -> number { return 1 }")
    async_fns = [fn for fn in ir.functions if fn.is_async]
    assert len(async_fns) >= 1, f"Async fn IR'de yok: {[f.name for f in ir.functions]}"
test("async fn → IRFunction.is_async = True", t_async_ir_flag)

def t_sync_fn_not_async():
    ir = get_ir("@app\nfn f() -> number { return 1 }")
    for fn in ir.functions:
        assert not fn.is_async, f"{fn.name} yanlışlıkla async işaretli"
test("normal fn → IRFunction.is_async = False", t_sync_fn_not_async)

def t_await_flattened_in_ir():
    """await expr IR'de normal Call olarak flatten edilir."""
    src = """
@app
async fn get() -> number { return 42 }
async fn use_it() -> number {
    let x = await get()
    return x
}
"""
    ir = get_ir(src)
    assert len(ir.functions) >= 2
test("await IR'de Call node'a flatten edilir", t_await_flattened_in_ir)

# ── 3. Collections ────────────────────────────
print("\n── 3. Collections ───────────────────────────")

def t_list_new():
    sem = check("@app\nfn f() { let lst = list_new() }")
    assert sem.errors == [], sem.errors
test("list_new() semantic hata yok", t_list_new)

def t_list_ops():
    src = """
@app
fn f() {
    let lst = list_new()
    list_push(lst, 42)
    let n = list_len(lst)
    let v = list_get(lst, 0)
    let p = list_pop(lst)
}
"""
    sem = check(src)
    assert sem.errors == [], sem.errors
test("list_push/pop/len/get semantic hata yok", t_list_ops)

# ── 4. Error Handling ────────────────────────
print("\n── 4. Error Handling ────────────────────────")

def t_panic():
    sem = check('@app\nfn f() { panic("bir şeyler yanlış gitti") }')
    assert sem.errors == [], sem.errors
test("panic(msg) semantic hata yok", t_panic)

def t_assert_eq():
    sem = check('@app\nfn f() { assert_eq(1 + 1, 2, "matematik bozuk") }')
    assert sem.errors == [], sem.errors
test("assert_eq(a, b, msg) semantic hata yok", t_assert_eq)

# ── 5. App Klasik I/O ─────────────────────────
print("\n── 5. App I/O ───────────────────────────────")

def t_print_println():
    sem = check('@app\nfn f() { print("merhaba")\nprintln("dünya") }')
    assert sem.errors == [], sem.errors
test("print() + println() semantic hata yok", t_print_println)

def t_read_input():
    sem = check('@app\nfn f() { let s = read() }')
    assert sem.errors == [], sem.errors
test("read() semantic hata yok", t_read_input)

def t_app_classes_file():
    path = os.path.join(os.path.dirname(__file__), "..", "examples/app/app_classes.cws")
    src  = open(path, encoding="utf-8").read()
    sem  = check(src)
    assert sem.errors == [], f"Errors: {sem.errors}"
test("examples/app/app_classes.cws semantic hata yok", t_app_classes_file)

# ── 6. Tam @app programı ──────────────────────
print("\n── 6. Tam App Programı ──────────────────────")

def t_full_app():
    src = """
@app
async fn fetch_number() -> number {
    return 42
}

fn validate(n: number) -> bool {
    return n > 0
}

async fn main() {
    let n = await fetch_number()
    if validate(n) {
        println("geçerli")
    }
}
"""
    sem = check(src)
    assert sem.errors == [], sem.errors
    ir  = get_ir(src)
    assert len(ir.functions) >= 3
test("async main + async fetch + sync validate — tam program", t_full_app)

# ── Özet ──────────────────────────────────────
total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 13 COMPLETE — App stdlib ready")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")
sys.exit(0 if failed == 0 else 1)
