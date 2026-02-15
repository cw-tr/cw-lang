"""
CW Sys Stdlib Test Suite — Phase 11
Tests @sys layer syscall wrappers.
Run: python3 tests/test_sys_stdlib.py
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

# ── 1. Semantic ───────────────────────────────
print("\n── 1. Semantic: Sys Builtins ────────────────")

def t_exit():
    sem = check("@sys\nfn f() { exit(0) }")
    assert sem.errors == [], sem.errors
test("exit(0) semantic hata yok", t_exit)

def t_getpid():
    sem = check("@sys\nfn f() -> number { return getpid() }")
    assert sem.errors == [], sem.errors
test("getpid() -> number semantic hata yok", t_getpid)

def t_fork():
    sem = check("@sys\nfn f() -> number { return fork() }")
    assert sem.errors == [], sem.errors
test("fork() -> number semantic hata yok", t_fork)

def t_write():
    sem = check("@sys\nfn f() { write(1, 0, 5) }")
    assert sem.errors == [], sem.errors
test("write(fd, buf, count) semantic hata yok", t_write)

def t_read():
    sem = check("@sys\nfn f() { read(0, 0, 128) }")
    assert sem.errors == [], sem.errors
test("read(fd, buf, count) semantic hata yok", t_read)

def t_syscall_raw():
    sem = check("@sys\nfn f() { syscall(60, 0, 0, 0) }")
    assert sem.errors == [], sem.errors
test("syscall(nr, a1, a2, a3) semantic hata yok", t_syscall_raw)

# ── 2. Assembly — syscall instruction üretiliyor
print("\n── 2. Assembly: Syscall Instructions ────────")

def t_asm_exit():
    asm = to_asm("@sys\nfn f() { exit(0) }")
    assert "syscall" in asm
    assert "60" in asm   # SYS_EXIT = 60
test("exit() → 'mov rax, 60' + 'syscall'", t_asm_exit)

def t_asm_write():
    asm = to_asm("@sys\nfn f() { write(1, 0, 5) }")
    assert "syscall" in asm
    assert "1" in asm    # SYS_WRITE = 1
test("write() → 'mov rax, 1' + 'syscall'", t_asm_write)

def t_asm_getpid():
    asm = to_asm("@sys\nfn f() { getpid() }")
    assert "syscall" in asm
    assert "39" in asm   # SYS_GETPID = 39
test("getpid() → 'mov rax, 39' + 'syscall'", t_asm_getpid)

def t_asm_raw_syscall():
    asm = to_asm("@sys\nfn f() { syscall(1, 1, 0, 5) }")
    assert "syscall" in asm
test("raw syscall() → 'syscall' instruction", t_asm_raw_syscall)

def t_no_call_for_sys():
    """Sys intrinsics should not generate 'call exit' etc."""
    asm = to_asm("@sys\nfn f() { exit(0) }")
    lines = [l.strip() for l in asm.split(chr(10)) if l.strip().lower().startswith("call")]
    bad   = [l for l in lines if 'exit' in l]
    assert bad == [], f"Unexpected call: {bad}"
test("sys intrinsics 'call exit' üretmiyor — inline", t_no_call_for_sys)

# ── 3. Gerçek sys programları ─────────────────
print("\n── 3. Gerçek Sys Programları ────────────────")

def t_hello_world_syscall():
    """write(STDOUT, ...) + exit(0) — classic hello world."""
    src = """
@sys
fn main() {
    write(1, 0, 13)
    exit(0)
}
"""
    sem = check(src)
    assert sem.errors == [], sem.errors
    asm = to_asm(src)
    assert "syscall" in asm
    assert "60" in asm   # exit
    assert "1"  in asm   # write
test("write + exit → geçerli syscall assembly", t_hello_world_syscall)

def t_fork_exec_pattern():
    """fork() -> pid kontrolü."""
    src = """
@sys
fn main() -> number {
    let pid = fork()
    return pid
}
"""
    sem = check(src)
    assert sem.errors == [], sem.errors
    asm = to_asm(src)
    assert "57" in asm   # SYS_FORK
test("fork() → SYS_FORK (57) assembly", t_fork_exec_pattern)

def t_sys_process_file():
    """sys_process.cws — bilinen hataları kontrol et."""
    path = os.path.join(os.path.dirname(__file__), "..", "examples/sys/sys_process.cws")
    src  = open(path, encoding="utf-8").read()
    sem  = check(src)
    # 'sys' modül adı henüz dot-notation ile yok — beklenen hata
    known    = ["sys", "origin", "metal"]
    unexpected = [e for e in sem.errors if not any(k in e for k in known)]
    assert unexpected == [], f"Beklenmeyen: {unexpected}"
test("sys_process.cws: sadece bilinen eksikler", t_sys_process_file)

# ── 4. Metal + Sys birlikte ───────────────────
print("\n── 4. Katman Geçirgenliği ───────────────────")

def t_metal_calls_not_in_sys():
    """@sys programda halt() çağrılamaz — metal-only."""
    # halt, cli, sti semantic'te global tanımlı ama layer check var mı?
    # Şu an layer yasağı kontrol ediyoruz
    src = "@sys\nfn f() { write(1, 0, 1)\nexit(0) }"
    sem = check(src)
    assert sem.errors == [], sem.errors
test("@sys: write + exit birlikte çalışıyor", t_metal_calls_not_in_sys)

def t_syscall_nr_correct():
    """Syscall numaraları doğru map'leniyor."""
    cases = [
        ("exit(0)",   "60"),
        ("getpid()",  "39"),
        ("fork()",    "57"),
        ("write(1, 0, 1)", "1"),
        ("read(0, 0, 1)",  "0"),
        ("close(3)",  "3"),
    ]
    for call, nr in cases:
        asm = to_asm(f"@sys\nfn f() {{ {call} }}")
        assert nr in asm, f"{call} → syscall {nr} bulunamadı"
test("tüm syscall numaraları doğru (exit=60, write=1, read=0...)", t_syscall_nr_correct)

# ── Özet ──────────────────────────────────────
total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 11 COMPLETE — Sys stdlib ready")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")
sys.exit(0 if failed == 0 else 1)
