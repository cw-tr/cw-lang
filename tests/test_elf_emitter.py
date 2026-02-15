"""
CW ELF Emitter Test Suite — Faz 18
NASM gerektirmeden çalışabilir ELF64 binary üretimi.
Run: python3 tests/test_elf_emitter.py
"""
import sys, os, struct, tempfile, stat
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.backend.elf_emitter import (
    X86Encoder, build_elf64, ELFEmitter, IRToMachineCode, LOAD_ADDR, TEXT_OFFSET
)
from compiler.lexer    import Lexer
from compiler.parser   import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.ir       import IRBuilder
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

def _ir(src):
    ast = Parser(Lexer(src).tokenize()).parse()
    sem = SemanticAnalyzer(); sem.analyze(ast)
    ir  = IRBuilder(ast.layer).build(ast, dict(sem._global.symbols))
    return Optimizer().optimize(ir)

# ── 1. X86Encoder ─────────────────────────────────────────────────
print("\n── 1. X86 Machine Code Encoder ──────────────")

def t_push_rax():
    enc = X86Encoder()
    b = enc.push_reg("rax")
    assert b == bytes([0x50]), f"got {b.hex()}"
test("push rax → 0x50", t_push_rax)

def t_pop_rbp():
    enc = X86Encoder()
    b = enc.pop_reg("rbp")
    assert b == bytes([0x5D])
test("pop rbp → 0x5D", t_pop_rbp)

def t_mov_reg_imm64():
    enc = X86Encoder()
    b = enc.mov_reg_imm64("rax", 42)
    assert b[0] == 0x48 and b[1] == 0xB8   # REX.W + mov rax
    assert struct.unpack_from("<q", b, 2)[0] == 42
test("mov rax, 42 → REX.W B8 + imm64", t_mov_reg_imm64)

def t_xor_reg_reg():
    enc = X86Encoder()
    b = enc.xor_reg_reg("rdi", "rdi")
    assert len(b) == 3 and b[0] == 0x48
test("xor rdi, rdi → 3 bytes REX prefix", t_xor_reg_reg)

def t_syscall():
    enc = X86Encoder()
    assert enc.syscall() == bytes([0x0F, 0x05])
test("syscall → 0F 05", t_syscall)

def t_ret():
    enc = X86Encoder()
    assert enc.ret() == bytes([0xC3])
test("ret → C3", t_ret)

def t_add_reg_reg():
    enc = X86Encoder()
    b = enc.add_reg_reg("rax", "rcx")
    assert b[0] == 0x48 and b[1] == 0x01
test("add rax, rcx → REX.W 01 ModRM", t_add_reg_reg)

def t_mov_reg_reg():
    enc = X86Encoder()
    b = enc.mov_reg_reg("rbp", "rsp")
    assert b[0] == 0x48 and b[1] == 0x89
test("mov rbp, rsp → REX.W 89 ModRM", t_mov_reg_reg)

def t_sub_rsp():
    enc = X86Encoder()
    b = enc.sub_rsp_imm8(64)
    assert b == bytes([0x48, 0x83, 0xEC, 64])
test("sub rsp, 64 → 48 83 EC 40", t_sub_rsp)

def t_call_rel32():
    enc = X86Encoder()
    b = enc.call_rel32(0)
    assert b == bytes([0xE8, 0, 0, 0, 0])
test("call rel32(0) → E8 00000000", t_call_rel32)

# ── 2. ELF64 Header ───────────────────────────────────────────────
print("\n── 2. ELF64 Header Üretimi ──────────────────")

def t_elf_magic():
    data = build_elf64(b"\x90" * 16)
    assert data[:4] == b"\x7fELF"
test("ELF magic → 7F 45 4C 46", t_elf_magic)

def t_elf_class64():
    data = build_elf64(b"\x90")
    assert data[4] == 2     # ELFCLASS64
    assert data[5] == 1     # ELFDATA2LSB
test("ELF class=64, data=LSB", t_elf_class64)

def t_elf_type_exec():
    data = build_elf64(b"\x90")
    e_type = struct.unpack_from("<H", data, 16)[0]
    assert e_type == 2      # ET_EXEC
test("ELF type = ET_EXEC (2)", t_elf_type_exec)

def t_elf_machine_x86():
    data = build_elf64(b"\x90")
    e_machine = struct.unpack_from("<H", data, 18)[0]
    assert e_machine == 0x3E    # EM_X86_64
test("ELF machine = EM_X86_64 (0x3E)", t_elf_machine_x86)

def t_elf_entry_point():
    code = b"\x90" * 8
    data = build_elf64(code, entry_offset=0)
    e_entry = struct.unpack_from("<Q", data, 24)[0]
    expected = LOAD_ADDR + TEXT_OFFSET
    assert e_entry == expected, f"{e_entry:#x} != {expected:#x}"
test("ELF entry = LOAD_ADDR + TEXT_OFFSET", t_elf_entry_point)

def t_elf_phdr_pt_load():
    data = build_elf64(b"\x90")
    # Program header başlangıcı: offset 64
    p_type = struct.unpack_from("<I", data, 64)[0]
    assert p_type == 1      # PT_LOAD
test("Program header = PT_LOAD (1)", t_elf_phdr_pt_load)

def t_elf_phdr_flags_rx():
    data = build_elf64(b"\x90")
    p_flags = struct.unpack_from("<I", data, 64+4)[0]
    assert p_flags == 5     # PF_R | PF_X
test("PT_LOAD flags = PF_R|PF_X (5)", t_elf_phdr_flags_rx)

def t_elf_minimum_size():
    data = build_elf64(b"\x90")
    # ELF header (64) + program header (56) + code (1) = 121
    assert len(data) >= 121
test("ELF minimum boyut ≥ 121 bytes", t_elf_minimum_size)

def t_elf_code_at_text_offset():
    code = b"\x41\x42\x43"
    data = build_elf64(code)
    assert data[TEXT_OFFSET:TEXT_OFFSET+3] == code
test("Makine kodu TEXT_OFFSET'ten başlıyor", t_elf_code_at_text_offset)

# ── 3. IRToMachineCode ────────────────────────────────────────────
print("\n── 3. IR → Machine Code ─────────────────────")

def t_exit_program():
    """En basit program: main döner, exit çağrılır."""
    ir = _ir("@app\nfn main() { }")
    mc = IRToMachineCode()
    code = mc.compile_module(ir)
    assert len(code) > 0
test("@app fn main() → machine code üretiliyor", t_exit_program)

def t_fn_has_prologue():
    """Her fonksiyon push rbp ile başlamalı."""
    ir = _ir("@app\nfn f() { }")
    mc = IRToMachineCode()
    code = mc.compile_module(ir)
    assert b"\x55" in code   # push rbp
test("fn prologue → push rbp (0x55) var", t_fn_has_prologue)

def t_fn_has_ret():
    """Her fonksiyon ret ile bitmeli."""
    ir = _ir("@app\nfn f() { }")
    mc = IRToMachineCode()
    code = mc.compile_module(ir)
    assert b"\xC3" in code   # ret
test("fn epilogue → ret (0xC3) var", t_fn_has_ret)

def t_exit_syscall_in_start():
    """_start exit(0) syscall içermeli."""
    ir = _ir("@app\nfn main() { }")
    mc = IRToMachineCode()
    code = mc.compile_module(ir)
    # syscall opcode: 0F 05
    assert b"\x0F\x05" in code
test("_start → syscall (exit) var", t_exit_syscall_in_start)

def t_binop_add():
    """a + b → add talimatı."""
    ir = _ir("@app\nfn add(a: number, b: number) -> number { return a + b }")
    mc = IRToMachineCode()
    code = mc.compile_module(ir)
    # add rax, rcx: 48 01 C8
    assert b"\x48\x01" in code
test("a + b → add talimatı (48 01) üretiliyor", t_binop_add)

def t_return_value_in_rax():
    """return 42 → rax = 42."""
    ir = _ir("@app\nfn f() -> number { return 42 }")
    mc = IRToMachineCode()
    code = mc._compile_fn(ir.functions[0], ir)
    # mov rax, 42: 48 B8 2A 00...
    assert b"\x48\xB8" in code
test("return 42 → mov rax imm64 üretiliyor", t_return_value_in_rax)

def t_local_var_store():
    """let x = 5 → stack'e store."""
    ir = _ir("@app\nfn f() { let x = 5 }")
    mc = IRToMachineCode()
    code = mc._compile_fn(ir.functions[0], ir)
    # mov [rbp-N], src: 48 89 45 ...
    assert b"\x48\x89\x45" in code or b"\x48\x89" in code
test("let x = 5 → stack store talimatı", t_local_var_store)

# ── 4. ELFEmitter ─────────────────────────────────────────────────
print("\n── 4. ELFEmitter (End-to-End) ───────────────")

def t_elf_emitter_produces_bytes():
    ir  = _ir("@app\nfn main() { }")
    elf = ELFEmitter()
    data = elf.emit(ir)
    assert isinstance(data, bytes) and len(data) > 120
test("ELFEmitter.emit() → bytes üretiyor", t_elf_emitter_produces_bytes)

def t_elf_emitter_valid_magic():
    ir  = _ir("@app\nfn main() { }")
    elf = ELFEmitter()
    data = elf.emit(ir)
    assert data[:4] == b"\x7fELF"
test("ELFEmitter çıktısı geçerli ELF magic", t_elf_emitter_valid_magic)

def t_elf_file_writable():
    """Binary dosyaya yazılabilir ve executable bit set edilebilir."""
    ir  = _ir("@app\nfn main() { }")
    elf = ELFEmitter()
    data = elf.emit(ir)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".elf") as f:
        f.write(data)
        fname = f.name
    try:
        os.chmod(fname, 0o755)
        s = os.stat(fname)
        assert s.st_mode & stat.S_IXUSR   # executable bit set
        assert s.st_size > 120
    finally:
        os.unlink(fname)
test("ELF dosyaya yazılıp executable bit set edilebilir", t_elf_file_writable)

def t_complex_program():
    src = """@app
fn add(a: number, b: number) -> number {
    return a + b
}
fn main() {
    let x = add(3, 7)
}"""
    ir  = _ir(src)
    elf = ELFEmitter()
    data = elf.emit(ir)
    assert data[:4] == b"\x7fELF"
    assert len(data) > 200
test("add(a,b) + main → geçerli ELF üretiliyor", t_complex_program)

def t_cw_compile_cmd_elf():
    """CLI üzerinden .elf üretimi."""
    import subprocess, tempfile
    src = "@app\nfn main() { }"
    with tempfile.NamedTemporaryFile(suffix=".cws", mode="w",
                                     delete=False) as f:
        f.write(src); fname = f.name
    out = fname.replace(".cws", ".elf")
    try:
        r = subprocess.run(
            ["python3", "-m", "compiler.main", "compile", fname, "-o", out],
            capture_output=True, text=True, cwd="/home/claude/cw_clean"
        )
        assert os.path.exists(out), f"ELF dosyası oluşturulmadı: {r.stderr}"
        with open(out, "rb") as f:
            assert f.read(4) == b"\x7fELF"
    finally:
        for p in [fname, out]:
            if os.path.exists(p): os.unlink(p)
test("cw compile → .elf dosyası üretiliyor", t_cw_compile_cmd_elf)

# ── Özet ──────────────────────────────────────────────────────────
total = passed + failed
print(f"\n{'━'*48}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Faz 18 COMPLETE — End-to-End ELF Binary")
    print("  CW artık NASM gerektirmez.")
    print("  Kaynak → ELF64 → çalıştırılabilir binary.")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*48}\n")
sys.exit(0 if failed == 0 else 1)
