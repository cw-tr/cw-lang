"""
CW IR Test Suite — Phase 5
Run: python3 tests/test_ir.py
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.ir import (
    IRBuilder, IRModule, IRFunction, BasicBlock,
    BinOp, UnOp, Assign, LoadConst, Call, Ret, Label, Jump, Branch,
    Alloc, Load, Store, BitSlice, Cast, AsmInstr, Phi,
    Operand, OpKind, temp, const, param, global_var,
)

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

def build(src: str) -> tuple[IRModule, SemanticAnalyzer]:
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer()
    sem.analyze(ast)
    symbols = {name: sym for scope in [sem._global]
               for name, sym in scope.symbols.items()}
    module = IRBuilder(ast.layer).build(ast, symbols)
    return module, sem

def first_fn(src: str) -> IRFunction:
    mod, _ = build(src)
    assert mod.functions, "No functions in module"
    return mod.functions[0]

def all_instrs(fn: IRFunction) -> list:
    return [i for blk in fn.blocks for i in blk.instrs]

def instr_types(fn: IRFunction) -> list:
    return [type(i).__name__ for blk in fn.blocks for i in blk.instrs]

# ---------------------------------------------------------------------------
# 1. Operand types
# ---------------------------------------------------------------------------

print("\n── 1. Operand Tipleri ───────────────────────")

def t_temp():
    op = temp("%0", "number")
    assert op.kind == OpKind.TEMP
    assert op.name == "%0"
    assert op.cw_type == "number"
test("temp operand", t_temp)

def t_const_op():
    op = const("42", "number")
    assert op.is_const()
    assert op.name == "42"
test("const operand", t_const_op)

def t_param_op():
    op = param("x", "u16")
    assert op.kind == OpKind.PARAM
    assert op.name == "%x"
test("param operand", t_param_op)

def t_global_op():
    op = global_var("sayac", "number")
    assert op.kind == OpKind.GLOBAL
    assert op.name == "@sayac"
test("global_var operand", t_global_op)

# ---------------------------------------------------------------------------
# 2. Instruction emit()
# ---------------------------------------------------------------------------

print("\n── 2. Instruction emit() ────────────────────")

def t_binop_emit():
    dest  = temp("%0", "number")
    left  = temp("%a", "number")
    right = temp("%b", "number")
    instr = BinOp(dest=dest, op="add", left=left, right=right)
    assert "add" in instr.emit()
    assert "%0" in instr.emit()
test("BinOp.emit()", t_binop_emit)

def t_ret_emit():
    val   = temp("%0", "number")
    instr = Ret(value=val)
    assert "ret" in instr.emit()
    assert "number" in instr.emit()
test("Ret.emit()", t_ret_emit)

def t_ret_void():
    instr = Ret(value=None)
    assert "void" in instr.emit()
test("Ret(void).emit()", t_ret_void)

def t_branch_emit():
    cond  = temp("%c", "bool")
    instr = Branch(cond=cond, true_label="then_0", false_label="else_0")
    s = instr.emit()
    assert "branch" in s
    assert "then_0" in s
    assert "else_0" in s
test("Branch.emit()", t_branch_emit)

def t_bitslice_emit():
    dest = temp("%0", "u8")
    src  = temp("%rax", "u64")
    instr = BitSlice(dest=dest, src=src, start=0, length=8)
    s = instr.emit()
    assert "bitslice" in s
    assert "0" in s
    assert "8" in s
test("BitSlice.emit()", t_bitslice_emit)

def t_call_emit():
    dest = temp("%0", "void")
    instr = Call(dest=None, fn_name="print", args=[const("42", "number")])
    s = instr.emit()
    assert "call" in s
    assert "print" in s
test("Call.emit()", t_call_emit)

def t_alloc_emit():
    dest  = temp("%0", "number")
    instr = Alloc(dest=dest, size=8, on_heap=False)
    s = instr.emit()
    assert "alloc" in s
    assert "8bit" in s
    assert "stack" in s
test("Alloc.emit() — stack", t_alloc_emit)

# ---------------------------------------------------------------------------
# 3. BasicBlock
# ---------------------------------------------------------------------------

print("\n── 3. BasicBlock ────────────────────────────")

def t_block_terminated():
    blk = BasicBlock("entry")
    assert not blk.is_terminated()
    blk.add(Ret(value=None))
    assert blk.is_terminated()
test("BasicBlock.is_terminated()", t_block_terminated)

def t_block_emit():
    blk = BasicBlock("entry")
    blk.add(Ret(value=None))
    s = blk.emit()
    assert "entry:" in s
    assert "ret void" in s
test("BasicBlock.emit()", t_block_emit)

# ---------------------------------------------------------------------------
# 4. IRFunction ve IRModule
# ---------------------------------------------------------------------------

print("\n── 4. IRFunction & IRModule ─────────────────")

def t_fn_emit():
    fn  = IRFunction(name="topla", params=[("a","number"),("b","number")],
                     return_type="number", layer="app")
    blk = BasicBlock("entry")
    blk.add(Ret(value=temp("%0","number")))
    fn.add_block(blk)
    s = fn.emit()
    assert "fn topla" in s
    assert "number %a" in s
    assert "@app" in s
test("IRFunction.emit()", t_fn_emit)

def t_module_emit():
    mod = IRModule(name="test", layer="app")
    mod.add_global("PI", "decimal", "3.14")
    s = mod.emit()
    assert "CW IR Module" in s
    assert "global" in s
    assert "PI" in s
test("IRModule.emit()", t_module_emit)

# ---------------------------------------------------------------------------
# 5. IRBuilder — basit fonksiyonlar
# ---------------------------------------------------------------------------

print("\n── 5. IRBuilder — Fonksiyonlar ──────────────")

def t_build_empty_fn():
    fn = first_fn("fn selamla() { }")
    assert fn.name == "selamla"
    assert fn.return_type == "void"
test("fn selamla() { } → void fn", t_build_empty_fn)

def t_build_return():
    fn = first_fn("fn sifir() -> number { return 0 }")
    types = instr_types(fn)
    assert "Ret" in types
test("fn → return üretir", t_build_return)

def t_build_params():
    fn = first_fn("fn topla(a: number, b: number) -> number { return a + b }")
    assert ("a","number") in fn.params
    assert ("b","number") in fn.params
    types = instr_types(fn)
    assert "BinOp" in types
    assert "Ret" in types
test("fn topla(a, b) → params + BinOp + Ret", t_build_params)

def t_build_const_decl():
    fn = first_fn("fn f() { const X = 42 }")
    types = instr_types(fn)
    assert "Alloc" in types
test("const X = 42 → Alloc", t_build_const_decl)

def t_build_let_decl():
    fn = first_fn("fn f() { let x = 100 }")
    types = instr_types(fn)
    assert "Alloc" in types
    assert "Store" in types
test("let x = 100 → Alloc + Store", t_build_let_decl)

def t_build_assign():
    fn = first_fn("fn f() { let x = 5\n x = 10 }")
    types = instr_types(fn)
    assert "Store" in types
test("x = 10 → Store", t_build_assign)

def t_build_call():
    fn = first_fn("fn f() { print(42) }")
    types = instr_types(fn)
    assert "Call" in types
test("print(42) → Call", t_build_call)

def t_build_async():
    fn = first_fn("async fn indir(url: alpha) { }")
    assert fn.is_async
test("async fn → is_async=True", t_build_async)

# ---------------------------------------------------------------------------
# 6. IRBuilder — kontrol akışı
# ---------------------------------------------------------------------------

print("\n── 6. Kontrol Akışı ─────────────────────────")

def t_build_if():
    fn = first_fn("fn f(x: number) { if x > 0 { print(x) } }")
    types = instr_types(fn)
    assert "Branch" in types
    assert "Jump" in types
test("if → Branch + Jump", t_build_if)

def t_build_if_else():
    fn = first_fn("""
fn f(x: number) -> number {
    if x > 0 { return 1 }
    else { return 0 }
}
""")
    types = instr_types(fn)
    assert "Branch" in types
test("if/else → Branch", t_build_if_else)

def t_build_for():
    fn = first_fn("fn f() { for i in 0..10 { print(i) } }")
    types = instr_types(fn)
    assert "Branch" in types
    assert "Jump" in types
test("for i in 0..10 → Branch + Jump (loop)", t_build_for)

def t_build_while():
    fn = first_fn("fn f(x: number) { while x > 0 { x = x - 1 } }")
    types = instr_types(fn)
    assert "Branch" in types
test("while → Branch", t_build_while)

def t_build_loop():
    fn = first_fn("fn f() { loop { break } }")
    types = instr_types(fn)
    assert "Jump" in types
test("loop { break } → Jump", t_build_loop)

# ---------------------------------------------------------------------------
# 7. IRBuilder — CW özgün özellikler
# ---------------------------------------------------------------------------

print("\n── 7. CW Özgün Özellikler ───────────────────")

def t_bit_slice():
    fn = first_fn("""
@metal
fn init(port: u16) {
    outb(port, port{0:8})
}
""")
    types = instr_types(fn)
    assert "BitSlice" in types
test("port{0:8} → BitSlice", t_bit_slice)

def t_shadow_decl():
    fn = first_fn("fn f() { let a = 5\n let b: a }")
    types = instr_types(fn)
    assert "Assign" in types
test("let b: a → Assign (shadow)", t_shadow_decl)

def t_global_decl():
    mod, _ = build("var sayac = 0")
    names = [g[0] for g in mod.globals]
    assert "sayac" in names
test("var sayac = 0 → global", t_global_decl)

def t_bit_size_tracking():
    """
    Semantic phase tracks values, IR uses them for Alloc sizes.
    const MAX = 150 → 8 bit alloc (not 32)
    """
    fn = first_fn("fn f() { const MAX = 150 }")
    allocs = [i for blk in fn.blocks for i in blk.instrs if isinstance(i, Alloc)]
    assert allocs, "No Alloc found"
    assert allocs[0].size == 8, f"Expected 8 bit, got {allocs[0].size}"
test("const MAX = 150 → 8 bit Alloc (bit tasarrufu)", t_bit_size_tracking)

# ---------------------------------------------------------------------------
# 8. IR metin çıktısı
# ---------------------------------------------------------------------------

print("\n── 8. IR Metin Çıktısı ──────────────────────")

def t_ir_text_output():
    mod, _ = build("""
fn topla(a: number, b: number) -> number {
    return a + b
}
""")
    ir_text = mod.emit()
    assert "fn topla" in ir_text
    assert "add" in ir_text
    assert "ret" in ir_text
test("fn topla IR metin çıktısı", t_ir_text_output)

def t_ir_readable():
    mod, _ = build("""
@app
fn selamla(isim: alpha) {
    print(isim)
}
""")
    ir_text = mod.emit()
    assert "@app" in ir_text
    assert "selamla" in ir_text
    assert "call" in ir_text
    print(f"\n--- IR Çıktısı ---\n{ir_text}\n---")
test("@app fn IR çıktısı okunabilir", t_ir_readable)

# ---------------------------------------------------------------------------
# 9. Gerçek kaynak dosyalar
# ---------------------------------------------------------------------------

print("\n── 9. Gerçek Kaynak Dosyalar ────────────────")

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
            ast    = Parser(tokens).parse()
            sem    = SemanticAnalyzer()
            sem.analyze(ast)
            syms   = {n: s for n, s in sem._global.symbols.items()}
            module = IRBuilder(ast.layer).build(ast, syms)
            assert module is not None
        return t
    test(path, make(full))

# ---------------------------------------------------------------------------
# Özet
# ---------------------------------------------------------------------------

total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 5 COMPLETE — ready for Phase 6 (Optimizer)")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")

sys.exit(0 if failed == 0 else 1)
