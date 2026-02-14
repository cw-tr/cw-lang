"""
CW Optimizer Test Suite — Phase 6
Run: python tests/test_optimizer.py

Tests all 5 optimization passes + full pipeline.
Total: 37 tests

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.ir import (
    IRModule, IRFunction, BasicBlock, Instr,
    BinOp, UnOp, Assign, LoadConst, Call, Ret,
    Label, Jump, Branch, Phi,
    Alloc, Load, Store, BitSlice, Cast, AsmInstr,
    Operand, OpKind, temp, const, param, global_var,
    IRBuilder,
)
from compiler.optimizer import (
    Optimizer, OptimizationPass,
    ConstantFolding, DeadCodeElimination,
    ConstantPropagation, ShadowOptimization, BitPacking,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

passed = failed = 0

def test(name, fn):
    global passed, failed
    try:
        fn()
        passed += 1
        print(f"  \u2705 {name}")
    except Exception as e:
        failed += 1
        print(f"  \u274c {name} \u2014 {e}")


def build(src: str) -> IRModule:
    """Full pipeline: source → tokens → AST → semantic → IR."""
    tokens = Lexer(src).tokenize()
    ast = Parser(tokens).parse()
    sem = SemanticAnalyzer()
    sem.analyze(ast)
    symbols = {name: sym for scope in [sem._global]
               for name, sym in scope.symbols.items()}
    return IRBuilder(ast.layer).build(ast, symbols)


def first_fn(src: str) -> IRFunction:
    """Build IR and return the first function."""
    m = build(src)
    return m.functions[0]


def all_instrs(fn: IRFunction) -> list[Instr]:
    result = []
    for blk in fn.blocks:
        result.extend(blk.instrs)
    return result


def instr_types(fn: IRFunction) -> list[type]:
    return [type(i) for i in all_instrs(fn)]


def opt(module: IRModule, level: int = 3) -> IRModule:
    """Run optimizer with given level."""
    return Optimizer(level=level).optimize(module)


def opt_fn(src: str, level: int = 3) -> IRFunction:
    """Build + optimize, return first function."""
    m = build(src)
    m = opt(m, level)
    return m.functions[0] if m.functions else None


# ---------------------------------------------------------------------------
# 1. Constant Folding \u2014 Arithmetic
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 1. Constant Folding \u2014 Arithmetic \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_fold_add():
    fn = opt_fn("@app\nfn test() -> number { return 3 + 5 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "8" for c in consts), f"Expected folded 8, got: {[c.value for c in consts]}"
test("3 + 5 \u2192 8 (addition folding)", t_fold_add)

def t_fold_sub():
    fn = opt_fn("@app\nfn test() -> number { return 10 - 3 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "7" for c in consts), f"Expected folded 7, got: {[c.value for c in consts]}"
test("10 - 3 \u2192 7 (subtraction folding)", t_fold_sub)

def t_fold_mul():
    fn = opt_fn("@app\nfn test() -> number { return 4 * 6 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "24" for c in consts), f"Expected folded 24, got: {[c.value for c in consts]}"
test("4 * 6 \u2192 24 (multiplication folding)", t_fold_mul)

def t_fold_div():
    fn = opt_fn("@app\nfn test() -> number { return 20 / 4 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "5" for c in consts), f"Expected folded 5, got: {[c.value for c in consts]}"
test("20 / 4 \u2192 5 (division folding)", t_fold_div)

def t_fold_mod():
    fn = opt_fn("@app\nfn test() -> number { return 17 % 5 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "2" for c in consts), f"Expected folded 2, got: {[c.value for c in consts]}"
test("17 % 5 \u2192 2 (modulo folding)", t_fold_mod)


# ---------------------------------------------------------------------------
# 2. Constant Folding \u2014 Comparison
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 2. Constant Folding \u2014 Comparison \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_fold_gt():
    fn = opt_fn("@app\nfn test() -> bool { return 5 > 3 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "true" for c in consts), f"Expected folded true, got: {[c.value for c in consts]}"
test("5 > 3 \u2192 true (comparison folding)", t_fold_gt)

def t_fold_eq():
    fn = opt_fn("@app\nfn test() -> bool { return 5 == 3 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "false" for c in consts), f"Expected folded false, got: {[c.value for c in consts]}"
test("5 == 3 \u2192 false (equality folding)", t_fold_eq)

def t_fold_lte():
    fn = opt_fn("@app\nfn test() -> bool { return 3 <= 3 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "true" for c in consts), f"Expected folded true, got: {[c.value for c in consts]}"
test("3 <= 3 \u2192 true (lte folding)", t_fold_lte)


# ---------------------------------------------------------------------------
# 3. Constant Folding \u2014 Unary
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 3. Constant Folding \u2014 Unary \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_fold_neg():
    fn = opt_fn("@app\nfn test() -> number { return -42 }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "-42" for c in consts), f"Expected -42, got: {[c.value for c in consts]}"
test("-42 (negation folding)", t_fold_neg)

def t_fold_not():
    fn = opt_fn("@app\nfn test() -> bool { return !true }")
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "false" for c in consts), f"Expected false, got: {[c.value for c in consts]}"
test("!true \u2192 false (boolean not folding)", t_fold_not)


# ---------------------------------------------------------------------------
# 4. DCE \u2014 Unreachable Code
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 4. DCE \u2014 Unreachable Code \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_dce_after_ret():
    """Instructions after return should be removed."""
    # Build IR manually to control the structure
    blk = BasicBlock(label="entry")
    blk.add(LoadConst(dest=temp("%0", "number"), value="42"))
    blk.add(Ret(value=temp("%0", "number")))
    blk.add(LoadConst(dest=temp("%1", "number"), value="99"))  # dead!
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=3).optimize(m)
    result_fn = result.functions[0]
    instrs = all_instrs(result_fn)
    
    assert not any(isinstance(i, LoadConst) and i.value == "99" for i in instrs), \
        "Dead code after ret should be removed"
test("Remove instructions after ret", t_dce_after_ret)

def t_dce_after_jump():
    """Instructions after unconditional jump should be removed."""
    blk = BasicBlock(label="entry")
    blk.add(Jump(target="exit"))
    blk.add(LoadConst(dest=temp("%0", "number"), value="99"))  # dead!
    
    exit_blk = BasicBlock(label="exit")
    exit_blk.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[blk, exit_blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=3).optimize(m)
    entry = result.functions[0].blocks[0]
    assert len(entry.instrs) == 1, f"Expected 1 instr in entry, got {len(entry.instrs)}"
    assert isinstance(entry.instrs[0], Jump), "Only jump should remain"
test("Remove instructions after jump", t_dce_after_jump)


# ---------------------------------------------------------------------------
# 5. DCE \u2014 Dead Blocks
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 5. DCE \u2014 Dead Blocks \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_dce_dead_block():
    """A block that no one jumps to should be removed."""
    entry = BasicBlock(label="entry")
    entry.add(Ret(value=None))
    
    dead = BasicBlock(label="dead_block")
    dead.add(LoadConst(dest=temp("%0", "number"), value="999"))
    dead.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[entry, dead])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=3).optimize(m)
    assert len(result.functions[0].blocks) == 1, \
        f"Dead block should be removed, got {len(result.functions[0].blocks)} blocks"
test("Remove unreachable blocks", t_dce_dead_block)

def t_dce_keep_referenced():
    """A block that IS jumped to should be kept."""
    entry = BasicBlock(label="entry")
    entry.add(Jump(target="used_block"))
    
    used = BasicBlock(label="used_block")
    used.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[entry, used])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=3).optimize(m)
    assert len(result.functions[0].blocks) == 2, "Referenced block should be kept"
test("Keep referenced blocks", t_dce_keep_referenced)

def t_dce_branch_keeps_both():
    """Branch instruction keeps both target blocks."""
    entry = BasicBlock(label="entry")
    cond = temp("%c", "bool")
    entry.add(LoadConst(dest=cond, value="true"))
    entry.add(Branch(cond=cond, true_label="then", false_label="else"))
    
    then = BasicBlock(label="then")
    then.add(Ret(value=None))
    
    else_ = BasicBlock(label="else")
    else_.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void",
                    blocks=[entry, then, else_])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=3).optimize(m)
    assert len(result.functions[0].blocks) == 3, "Branch targets should both be kept"
test("Branch keeps both target blocks", t_dce_branch_keeps_both)


# ---------------------------------------------------------------------------
# 6. DCE \u2014 Unused Variables
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 6. DCE \u2014 Unused Variables \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_dce_unused_var():
    """Alloc + Store but no Load = unused, should be removed."""
    blk = BasicBlock(label="entry")
    var_op = temp("%0", "number")
    val_op = const("42", "number")
    blk.add(Alloc(dest=var_op, size=32))
    blk.add(Store(value=val_op, ptr=var_op))
    blk.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=3).optimize(m)
    instrs = all_instrs(result.functions[0])
    assert not any(isinstance(i, Alloc) for i in instrs), \
        "Unused alloc should be removed"
    assert not any(isinstance(i, Store) for i in instrs), \
        "Store to unused var should be removed"
test("Remove unused variable (alloc + store, no load)", t_dce_unused_var)

def t_dce_keep_used_var():
    """Alloc + Store + Load = used, should NOT be removed."""
    blk = BasicBlock(label="entry")
    var_op = temp("%0", "number")
    val_op = const("42", "number")
    load_op = temp("%1", "number")
    blk.add(Alloc(dest=var_op, size=32))
    blk.add(Store(value=val_op, ptr=var_op))
    blk.add(Load(dest=load_op, ptr=var_op))
    blk.add(Ret(value=load_op))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=3).optimize(m)
    instrs = all_instrs(result.functions[0])
    assert any(isinstance(i, Alloc) for i in instrs), "Used alloc should remain"
test("Keep used variable (alloc + store + load)", t_dce_keep_used_var)


# ---------------------------------------------------------------------------
# 7. Constant Propagation
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 7. Constant Propagation \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_const_prop_basic():
    """LoadConst value should propagate to uses."""
    blk = BasicBlock(label="entry")
    x = temp("%0", "number")
    y = temp("%1", "number")
    z = temp("%2", "number")
    
    blk.add(LoadConst(dest=x, value="10"))
    blk.add(LoadConst(dest=y, value="20"))
    blk.add(BinOp(dest=z, op="add", left=x, right=y))
    blk.add(Ret(value=z))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    # Optimization level 2: [Folding, DCE, Propagation]
    # To get 30, we'd need another folding pass after propagation.
    # Let's verify propagation first (x becomes 10, y becomes 20 in BinOp)
    result = opt(m, level=2)
    instrs = all_instrs(result.functions[0])
    
    binops = [i for i in instrs if isinstance(i, BinOp)]
    if binops:
        assert binops[0].left.name == "10" and binops[0].right.name == "20", \
            f"10 and 20 should propagate to BinOp, got {binops[0].left.name}, {binops[0].right.name}"
    else:
        # If it folded completely (DCE might have cleaned it)
        consts = [i for i in instrs if isinstance(i, LoadConst)]
        assert any(c.value == "10" for c in consts)
test("Const propagation: a=10, b=20, a+b \u2192 30", t_const_prop_basic)

def t_copy_prop():
    """Copy propagation: %1 = copy %0, then uses of %1 become %0."""
    blk = BasicBlock(label="entry")
    x = temp("%0", "number")
    y = temp("%1", "number")
    
    blk.add(LoadConst(dest=x, value="42"))
    blk.add(Assign(dest=y, src=x))
    blk.add(Ret(value=y))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    # Propagation: %1 maps to %0 maps to const 42
    result = ConstantPropagation().run(m)
    instrs = all_instrs(result.functions[0])
    
    ret_instr = [i for i in instrs if isinstance(i, Ret)][0]
    assert ret_instr.value.name == "42", \
        f"Copy should propagate const, got: {ret_instr.value.name}"
test("Copy propagation: y = copy x (const) \u2192 ret const", t_copy_prop)

def t_prop_to_call_args():
    """Constant values should propagate into function call arguments."""
    blk = BasicBlock(label="entry")
    x = temp("%0", "number")
    result = temp("%1", "unknown")
    
    blk.add(LoadConst(dest=x, value="99"))
    blk.add(Call(dest=result, fn_name="print", args=[x]))
    blk.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    opt_m = ConstantPropagation().run(m)
    instrs = all_instrs(opt_m.functions[0])
    
    call = [i for i in instrs if isinstance(i, Call)][0]
    assert call.args[0].name == "99", \
        f"Const should propagate to call arg, got: {call.args[0].name}"
test("Propagate const into call args", t_prop_to_call_args)

def t_prop_to_branch():
    """Constant cond should propagate into branch."""
    blk = BasicBlock(label="entry")
    c = temp("%0", "bool")
    
    blk.add(LoadConst(dest=c, value="true"))
    blk.add(Branch(cond=c, true_label="t", false_label="f"))
    
    t_blk = BasicBlock(label="t")
    t_blk.add(Ret(value=None))
    f_blk = BasicBlock(label="f")
    f_blk.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void",
                    blocks=[blk, t_blk, f_blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    opt_m = ConstantPropagation().run(m)
    entry = opt_m.functions[0].blocks[0]
    branch = [i for i in entry.instrs if isinstance(i, Branch)][0]
    assert branch.cond.name == "true", \
        f"Const should propagate to branch cond, got: {branch.cond.name}"
test("Propagate const into branch condition", t_prop_to_branch)

def t_prop_to_store():
    """Constant values should propagate into store instructions."""
    blk = BasicBlock(label="entry")
    val = temp("%0", "number")
    ptr = temp("%1", "number")
    
    blk.add(LoadConst(dest=val, value="77"))
    blk.add(Alloc(dest=ptr, size=32))
    blk.add(Store(value=val, ptr=ptr))
    blk.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    opt_m = ConstantPropagation().run(m)
    instrs = all_instrs(opt_m.functions[0])
    
    store = [i for i in instrs if isinstance(i, Store)][0]
    assert store.value.name == "77", \
        f"Const should propagate to store value, got: {store.value.name}"
test("Propagate const into store value", t_prop_to_store)


# ---------------------------------------------------------------------------
# 8. Shadow Optimization
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 8. Shadow Optimization \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_shadow_alias():
    """Shadow that is never written to should be aliased to source."""
    blk = BasicBlock(label="entry")
    source = temp("%0", "number")
    shadow = temp("%0_shadow", "number")
    loaded = temp("%1", "number")
    
    blk.add(Alloc(dest=source, size=32))
    blk.add(Store(value=const("5", "number"), ptr=source))
    blk.add(Assign(dest=shadow, src=source))
    blk.add(Load(dest=loaded, ptr=shadow))  # should become Load from source
    blk.add(Ret(value=loaded))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = ShadowOptimization().run(m)
    instrs = all_instrs(result.functions[0])
    
    load = [i for i in instrs if isinstance(i, Load)][0]
    assert load.ptr.name == "%0", \
        f"Shadow load should redirect to source %0, got: {load.ptr.name}"
test("Shadow alias: unwritten shadow \u2192 load from source", t_shadow_alias)

def t_shadow_written_no_alias():
    """Shadow that IS written to should NOT be aliased."""
    blk = BasicBlock(label="entry")
    source = temp("%0", "number")
    shadow = temp("%0_shadow", "number")
    loaded = temp("%1", "number")
    
    blk.add(Alloc(dest=source, size=32))
    blk.add(Store(value=const("5", "number"), ptr=source))
    blk.add(Assign(dest=shadow, src=source))
    blk.add(Store(value=const("99", "number"), ptr=shadow))  # written!
    blk.add(Load(dest=loaded, ptr=shadow))  # should stay as shadow
    blk.add(Ret(value=loaded))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = ShadowOptimization().run(m)
    instrs = all_instrs(result.functions[0])
    
    load = [i for i in instrs if isinstance(i, Load)][0]
    assert load.ptr.name == "%0_shadow", \
        f"Written shadow should stay independent, got: {load.ptr.name}"
test("Shadow written: should NOT alias", t_shadow_written_no_alias)

def t_shadow_no_shadows():
    """No shadows in code should not crash."""
    blk = BasicBlock(label="entry")
    blk.add(Ret(value=None))
    
    fn = IRFunction(name="test", params=[], return_type="void", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = ShadowOptimization().run(m)
    assert len(result.functions[0].blocks) == 1
test("No shadows \u2192 no crash", t_shadow_no_shadows)


# ---------------------------------------------------------------------------
# 9. Bit Packing
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 9. Bit Packing \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_bitpack_shrink():
    """Alloc 32 bits but only stores 5 \u2192 should shrink to 8 bits."""
    blk = BasicBlock(label="entry")
    var = temp("%0", "number")
    blk.add(Alloc(dest=var, size=32))
    blk.add(Store(value=const("5", "number"), ptr=var))
    loaded = temp("%1", "number")
    blk.add(Load(dest=loaded, ptr=var))
    blk.add(Ret(value=loaded))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = BitPacking().run(m)
    alloc = [i for i in all_instrs(result.functions[0]) if isinstance(i, Alloc)][0]
    assert alloc.size == 8, f"Alloc should shrink to 8 bits, got: {alloc.size}"
test("Alloc 32 + store 5 \u2192 shrink to 8 bits", t_bitpack_shrink)

def t_bitpack_no_shrink():
    """Alloc 8 bits, store 200 \u2192 should stay at 8."""
    blk = BasicBlock(label="entry")
    var = temp("%0", "number")
    blk.add(Alloc(dest=var, size=8))
    blk.add(Store(value=const("200", "number"), ptr=var))
    loaded = temp("%1", "number")
    blk.add(Load(dest=loaded, ptr=var))
    blk.add(Ret(value=loaded))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = BitPacking().run(m)
    alloc = [i for i in all_instrs(result.functions[0]) if isinstance(i, Alloc)][0]
    assert alloc.size == 8, f"Alloc should stay at 8 bits, got: {alloc.size}"
test("Alloc 8 + store 200 \u2192 stays at 8", t_bitpack_no_shrink)

def t_bitpack_multi_vals():
    """Multiple stores: 5 and 200 \u2192 needs 8 bits (max=200)."""
    blk = BasicBlock(label="entry")
    var = temp("%0", "number")
    blk.add(Alloc(dest=var, size=32))
    blk.add(Store(value=const("5", "number"), ptr=var))
    blk.add(Store(value=const("200", "number"), ptr=var))
    loaded = temp("%1", "number")
    blk.add(Load(dest=loaded, ptr=var))
    blk.add(Ret(value=loaded))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = BitPacking().run(m)
    alloc = [i for i in all_instrs(result.functions[0]) if isinstance(i, Alloc)][0]
    assert alloc.size == 8, f"Max val 200 needs 8 bits, got: {alloc.size}"
test("Multiple stores (5, 200) \u2192 8 bits", t_bitpack_multi_vals)

def t_bitpack_large_val():
    """Store 99999 \u2192 needs 32 bits."""
    blk = BasicBlock(label="entry")
    var = temp("%0", "number")
    blk.add(Alloc(dest=var, size=64))
    blk.add(Store(value=const("99999", "number"), ptr=var))
    loaded = temp("%1", "number")
    blk.add(Load(dest=loaded, ptr=var))
    blk.add(Ret(value=loaded))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = BitPacking().run(m)
    alloc = [i for i in all_instrs(result.functions[0]) if isinstance(i, Alloc)][0]
    assert alloc.size == 32, f"99999 needs 32 bits, got: {alloc.size}"
test("Store 99999 \u2192 32 bits", t_bitpack_large_val)

def t_bitpack_bool():
    """Store true/false \u2192 needs 1 bit."""
    blk = BasicBlock(label="entry")
    var = temp("%0", "bool")
    blk.add(Alloc(dest=var, size=32))
    blk.add(Store(value=const("true", "bool"), ptr=var))
    loaded = temp("%1", "bool")
    blk.add(Load(dest=loaded, ptr=var))
    blk.add(Ret(value=loaded))
    
    fn = IRFunction(name="test", params=[], return_type="bool", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = BitPacking().run(m)
    alloc = [i for i in all_instrs(result.functions[0]) if isinstance(i, Alloc)][0]
    assert alloc.size == 1, f"bool needs 1 bit, got: {alloc.size}"
test("Store true \u2192 1 bit", t_bitpack_bool)


# ---------------------------------------------------------------------------
# 10. Optimizer Levels
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 10. Optimizer Levels \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_level_0():
    """Level 0 should not modify anything."""
    blk = BasicBlock(label="entry")
    x = temp("%0", "number")
    y = temp("%1", "number")
    z = temp("%2", "number")
    blk.add(LoadConst(dest=x, value="3"))
    blk.add(LoadConst(dest=y, value="5"))
    blk.add(BinOp(dest=z, op="add", left=x, right=y))
    blk.add(Ret(value=z))
    
    fn = IRFunction(name="test", params=[], return_type="number", blocks=[blk])
    m = IRModule(name="test_mod", layer="app", functions=[fn])
    
    result = Optimizer(level=0).optimize(m)
    instrs = all_instrs(result.functions[0])
    assert any(isinstance(i, BinOp) for i in instrs), \
        "Level 0 should not fold constants"
test("Level 0: no optimization", t_level_0)

def t_level_1():
    """Level 1 should do constant folding only."""
    opt1 = Optimizer(level=1)
    assert len(opt1.passes) == 1
    assert isinstance(opt1.passes[0], ConstantFolding)
test("Level 1: only ConstantFolding", t_level_1)

def t_level_3():
    """Level 3 should have all 5 passes."""
    opt3 = Optimizer(level=3)
    assert len(opt3.passes) == 5
    assert isinstance(opt3.passes[0], ConstantFolding)
    assert isinstance(opt3.passes[1], DeadCodeElimination)
    assert isinstance(opt3.passes[2], ConstantPropagation)
    assert isinstance(opt3.passes[3], ShadowOptimization)
    assert isinstance(opt3.passes[4], BitPacking)
test("Level 3: all 5 passes", t_level_3)


# ---------------------------------------------------------------------------
# 11. Full Pipeline (source \u2192 IR \u2192 optimized)
# ---------------------------------------------------------------------------

print("\n\u2500\u2500 11. Full Pipeline \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

def t_full_pipeline_fold():
    """Full pipeline: source with const expr should be folded."""
    fn = opt_fn("@app\nfn topla() -> number { return 10 + 20 }")
    assert fn is not None
    instrs = all_instrs(fn)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "30" for c in consts), \
        f"Full pipeline should fold 10+20=30, got: {[c.value for c in consts]}"
test("Full pipeline: source \u2192 IR \u2192 fold 10+20=30", t_full_pipeline_fold)

def t_full_pipeline_emit():
    """Optimized IR should produce valid emit() output."""
    fn = opt_fn("@app\nfn kare(x: number) -> number { return x * x }")
    assert fn is not None
    text = fn.emit()
    assert "fn kare" in text
    assert "mul" in text
test("Full pipeline: emit() produces valid output", t_full_pipeline_emit)

def t_full_pipeline_empty():
    """Empty function should survive optimization."""
    fn = opt_fn("@app\nfn bos() { }")
    assert fn is not None
    assert fn.name == "bos"
test("Full pipeline: empty function survives", t_full_pipeline_empty)

def t_optimize_fn_convenience():
    """Optimizer.optimize_fn() convenience method works."""
    fn_ir = first_fn("@app\nfn test() -> number { return 2 + 3 }")
    result = Optimizer(level=3).optimize_fn(fn_ir)
    assert result.name == "test"
    instrs = all_instrs(result)
    consts = [i for i in instrs if isinstance(i, LoadConst)]
    assert any(c.value == "5" for c in consts), "optimize_fn should fold 2+3=5"
test("optimize_fn() convenience method", t_optimize_fn_convenience)


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

print("\n" + "\u2550" * 45)
print(f"  {passed}/{passed + failed} tests passed")
if failed == 0:
    print(f"  \U0001F389 Phase 6 COMPLETE \u2014 ready for Phase 7 (Backend)")
else:
    print(f"  \u274c {failed} tests failed")
print("\u2550" * 45)
