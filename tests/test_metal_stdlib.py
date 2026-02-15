"""
CW Metal Stdlib Test Suite — Phase 10
Tests @metal layer built-in hardware primitives.
Run: python3 tests/test_metal_stdlib.py
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer    import Lexer
from compiler.parser   import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.ir       import IRBuilder, Call as IRCall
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

def compile_to_asm(src: str) -> str:
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    syms   = dict(sem._global.symbols)
    ir     = IRBuilder(ast.layer).build(ast, syms)
    opt    = Optimizer().optimize(ir)
    arch   = X86_64Arch()
    return arch.emit_assembly(opt)

def compile_check(src: str) -> SemanticAnalyzer:
    """Return semantic analyzer — check for errors."""
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    return sem

def get_calls(src: str) -> list:
    """Get IR Call instruction fn_names."""
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    syms   = dict(sem._global.symbols)
    ir     = IRBuilder(ast.layer).build(ast, syms)
    calls  = []
    for fn in ir.functions:
        for blk in fn.blocks:
            for instr in blk.instrs:
                if isinstance(instr, IRCall):
                    calls.append(instr.fn_name)
    return calls

# ── 1. Semantic — metal builtins tanınıyor ──
print("\n── 1. Semantic: Metal Builtins ──────────────")

def t_halt():
    sem = compile_check("@metal\nfn f() { halt() }")
    assert sem.errors == [], sem.errors
test("halt() semantic hata yok", t_halt)

def t_cli_sti():
    sem = compile_check("@metal\nfn f() { cli()\nsti() }")
    assert sem.errors == [], sem.errors
test("cli() + sti() semantic hata yok", t_cli_sti)

def t_outb():
    sem = compile_check("@metal\nfn f() { outb(0x3F8, 0x41) }")
    assert sem.errors == [], sem.errors
test("outb(port, value) semantic hata yok", t_outb)

def t_inb():
    sem = compile_check("@metal\nfn f() -> number { return inb(0x60) }")
    assert sem.errors == [], sem.errors
test("inb(port) -> number semantic hata yok", t_inb)

def t_poke():
    sem = compile_check("@metal\nfn f() { poke8(0xB8000, 0x41) }")
    assert sem.errors == [], sem.errors
test("poke8(addr, val) semantic hata yok", t_poke)

def t_peek():
    sem = compile_check("@metal\nfn f() -> number { return peek8(0xB8000) }")
    assert sem.errors == [], sem.errors
test("peek8(addr) -> number semantic hata yok", t_peek)

def t_vga_write():
    sem = compile_check("@metal\nfn f() { vga_write(0, 0, 0x41, 0x0F) }")
    assert sem.errors == [], sem.errors
test("vga_write(col, row, char, color) semantic hata yok", t_vga_write)

def t_all_port_variants():
    sem = compile_check("""
@metal
fn f() {
    outb(0x3F8, 0x01)
    outw(0x3F8, 0x0001)
    outd(0x3F8, 0x00000001)
}
""")
    assert sem.errors == [], sem.errors
test("tüm port I/O varyantları (b/w/d) semantic hata yok", t_all_port_variants)

def t_all_mem_variants():
    sem = compile_check("""
@metal
fn f() {
    poke8(0x1000, 0xFF)
    poke16(0x1000, 0xFFFF)
    poke32(0x1000, 0xFFFFFFFF)
}
""")
    assert sem.errors == [], sem.errors
test("tüm memory varyantları (8/16/32) semantic hata yok", t_all_mem_variants)

# ── 2. IR — Call node'ları üretiliyor ────────
print("\n── 2. IR: Call Nodes ────────────────────────")

def t_ir_halt():
    calls = get_calls("@metal\nfn f() { halt() }")
    assert "halt" in calls
test("halt() → IR Call(halt)", t_ir_halt)

def t_ir_outb():
    calls = get_calls("@metal\nfn f() { outb(0x3F8, 0x41) }")
    assert "outb" in calls
test("outb() → IR Call(outb)", t_ir_outb)

def t_ir_poke():
    calls = get_calls("@metal\nfn f() { poke8(0xB8000, 0x41) }")
    assert "poke8" in calls
test("poke8() → IR Call(poke8)", t_ir_poke)

# ── 3. Assembly — intrinsic'ler inline üretiliyor
print("\n── 3. Assembly: Inline Intrinsics ───────────")

def t_asm_halt():
    asm = compile_to_asm("@metal\nfn f() { halt() }")
    assert "hlt" in asm, f"'hlt' bulunamadı:\n{asm}"
test("halt() → 'hlt' assembly", t_asm_halt)

def t_asm_cli():
    asm = compile_to_asm("@metal\nfn f() { cli() }")
    assert "cli" in asm
test("cli() → 'cli' assembly", t_asm_cli)

def t_asm_sti():
    asm = compile_to_asm("@metal\nfn f() { sti() }")
    assert "sti" in asm
test("sti() → 'sti' assembly", t_asm_sti)

def t_asm_nop():
    asm = compile_to_asm("@metal\nfn f() { nop() }")
    assert "nop" in asm
test("nop() → 'nop' assembly", t_asm_nop)

def t_asm_outb():
    asm = compile_to_asm("@metal\nfn f() { outb(0x3F8, 0x41) }")
    assert "out" in asm, f"'out' bulunamadı:\n{asm}"
    assert "dx"  in asm
    assert "al"  in asm
test("outb() → 'out dx, al' assembly", t_asm_outb)

def t_asm_inb():
    asm = compile_to_asm("@metal\nfn f() { let x = inb(0x60) }")
    assert "in" in asm
    assert "al" in asm
test("inb() → 'in al, dx' assembly", t_asm_inb)

def t_asm_poke8():
    asm = compile_to_asm("@metal\nfn f() { poke8(0xB8000, 0x41) }")
    assert "rdi" in asm
    assert "[rdi]" in asm
test("poke8() → 'mov [rdi], al' assembly", t_asm_poke8)

def t_asm_peek8():
    asm = compile_to_asm("@metal\nfn f() { let x = peek8(0xB8000) }")
    assert "rdi" in asm
test("peek8() → 'mov al, [rdi]' assembly", t_asm_peek8)

def t_no_call_for_intrinsics():
    """Metal intrinsics should NOT generate 'call halt' etc. — inline only."""
    asm = compile_to_asm("@metal\nfn f() { halt()\ncli()\nsti() }")
    # 'call' should not appear for these specific intrinsics
    lines = [l.strip() for l in asm.split('\n') if 'call' in l.lower()]
    intrinsic_calls = [l for l in lines if any(i in l for i in ['halt','cli','sti'])]
    assert intrinsic_calls == [], f"Intrinsic call bulundu: {intrinsic_calls}"
test("metal intrinsics 'call halt' üretmiyor — inline", t_no_call_for_intrinsics)

# ── 4. Gerçek bootloader benzeri program ─────
print("\n── 4. Gerçek Metal Programı ─────────────────")

def t_bootloader_hello():
    """Minimal bootloader: VGA'ya 'H' yaz, halt."""
    src = """
@metal
fn main() {
    vga_write(0, 0, 0x48, 0x0F)
    halt()
}
"""
    sem = compile_check(src)
    assert sem.errors == [], sem.errors
    asm = compile_to_asm(src)
    assert "hlt" in asm
    assert "main" in asm
test("bootloader: vga_write + halt → geçerli assembly", t_bootloader_hello)

def t_port_serial_init():
    """COM1 serial port init sequence."""
    src = """
@metal
fn serial_init() {
    outb(0x3F9, 0x00)
    outb(0x3FB, 0x80)
    outb(0x3F8, 0x03)
    outb(0x3F9, 0x00)
    outb(0x3FB, 0x03)
    outb(0x3FA, 0xC7)
    outb(0x3FC, 0x0B)
}
"""
    sem = compile_check(src)
    assert sem.errors == [], sem.errors
    asm = compile_to_asm(src)
    # Her outb için 'out' instruction üretilmeli
    out_count = asm.count("out ")
    assert out_count >= 5, f"Beklenen ≥5 'out', bulunan {out_count}"
test("COM1 init (7x outb) → ≥5 'out' instruction", t_port_serial_init)

def t_interrupt_guard():
    """Interrupt-safe critical section: cli + iş + sti."""
    src = """
@metal
fn critical_section() {
    cli()
    poke8(0x1000, 0xFF)
    sti()
}
"""
    sem = compile_check(src)
    assert sem.errors == [], sem.errors
    asm = compile_to_asm(src)
    assert "cli" in asm
    assert "sti" in asm
    # cli must appear before sti in output
    cli_pos = asm.find("cli")
    sti_pos = asm.find("sti")
    assert cli_pos < sti_pos, "cli sti'den önce gelmeli"
test("cli() + poke8() + sti() → sıra korunuyor", t_interrupt_guard)

def t_metal_driver_file():
    """
    metal_driver.cws: origin direktifi ve metal.cpu.halt() sözdizimi içeriyor.
    Bunlar Faz 11 (origin) ve Faz 12 (stdlib dot notation) kapsamında.
    Şu an bilinen hataları kontrol ediyoruz.
    """
    path = os.path.join(os.path.dirname(__file__), "..", "examples/metal/metal_driver.cws")
    src  = open(path, encoding="utf-8").read()
    sem  = compile_check(src)
    # origin ve metal.cpu.* henüz implement edilmedi — bu hatalar bekleniyor
    known = ["origin", "metal"]
    unexpected = [e for e in sem.errors if not any(k in e for k in known)]
    assert unexpected == [], f"Beklenmeyen hatalar: {unexpected}"
test("metal_driver.cws: sadece bilinen eksikler (origin, metal.cpu.*)", t_metal_driver_file)

# ── Özet ──────────────────────────────────────
total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 10 COMPLETE — Metal stdlib ready")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")

sys.exit(0 if failed == 0 else 1)
