"""
CW Module System Test Suite — Phase 14
Tests 'use' import, stdlib module loading, dot-notation.
Run: python3 tests/test_module_system.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.lexer    import Lexer
from compiler.parser   import Parser
from compiler.semantic import SemanticAnalyzer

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

def ok(src):
    sem = check(src)
    assert sem.errors == [], sem.errors

def has_error(src, keyword):
    sem = check(src)
    assert any(keyword in e for e in sem.errors), f"'{keyword}' hatası bekleniyor, gelen: {sem.errors}"

# ── 1. use sözdizimi ──────────────────────────
print("\n── 1. Use Sözdizimi ─────────────────────────")

def t_use_metal():
    ok("@metal\nuse metal\nfn f() { halt() }")
test("use metal → halt() tanınıyor", t_use_metal)

def t_use_metal_cpu():
    ok("@metal\nuse metal.cpu\nfn f() { halt()\ncli()\nsti() }")
test("use metal.cpu → halt/cli/sti tanınıyor", t_use_metal_cpu)

def t_use_metal_port():
    ok("@metal\nuse metal.port\nfn f() { outb(0x3F8, 0x41) }")
test("use metal.port → outb tanınıyor", t_use_metal_port)

def t_use_metal_mem():
    ok("@metal\nuse metal.mem\nfn f() { poke8(0xB8000, 0x41) }")
test("use metal.mem → poke8 tanınıyor", t_use_metal_mem)

def t_use_metal_vga():
    ok("@metal\nuse metal.vga\nfn f() { vga_write(0, 0, 0x41, 0x0F) }")
test("use metal.vga → vga_write tanınıyor", t_use_metal_vga)

def t_use_sys():
    ok("@sys\nuse sys\nfn f() { exit(0) }")
test("use sys → exit() tanınıyor", t_use_sys)

def t_use_sys_process():
    ok("@sys\nuse sys.process\nfn f() -> number { return getpid() }")
test("use sys.process → getpid() tanınıyor", t_use_sys_process)

def t_use_sys_file():
    ok("@sys\nuse sys.file\nfn f() { write(1, 0, 5) }")
test("use sys.file → write() tanınıyor", t_use_sys_file)

def t_use_core_math():
    ok("@app\nuse core.math\nfn f() -> number { return min(3, 7) }")
test("use core.math → min() tanınıyor", t_use_core_math)

def t_use_core_string():
    ok('@app\nuse core.string\nfn f() -> number { return len("merhaba") }')
test("use core.string → len() tanınıyor", t_use_core_string)

def t_use_app_collections():
    ok("@app\nuse app.collections\nfn f() { let lst = list_new() }")
test("use app.collections → list_new() tanınıyor", t_use_app_collections)

# ── 2. Çoklu use ──────────────────────────────
print("\n── 2. Çoklu Use ─────────────────────────────")

def t_multi_use():
    ok("@app\nuse core.math\nuse core.string\nfn f() -> number { return min(len(\"hi\"), 5) }")
test("use core.math + use core.string birlikte", t_multi_use)

def t_use_then_define():
    ok("@app\nuse core.math\nfn clamp2(v: number) -> number { return min(max(v, 0), 100) }")
test("use + kendi fn tanımı çakışmıyor", t_use_then_define)

# ── 3. Parser — use path'i doğru parse ediyor ─
print("\n── 3. Parser: Use Path ──────────────────────")

def t_parse_dotpath():
    tokens = Lexer("@app\nuse core.math\nfn f() { }").tokenize()
    ast    = Parser(tokens).parse()
    uses   = [n for n in ast.statements if hasattr(n, 'path')]
    assert len(uses) >= 1
    assert uses[0].path == "core.math"
test("use core.math → path='core.math' parse edildi", t_parse_dotpath)

def t_parse_simple_use():
    tokens = Lexer("@sys\nuse sys\nfn f() { }").tokenize()
    ast    = Parser(tokens).parse()
    uses   = [n for n in ast.statements if hasattr(n, 'path')]
    assert uses[0].path == "sys"
test("use sys → path='sys' parse edildi", t_parse_simple_use)

# ── 4. Modül kaydı ────────────────────────────
print("\n── 4. Modül Kayıt ───────────────────────────")

def t_module_symbol_registered():
    sem = check("@app\nuse core.math\nfn f() { }")
    # 'core' modül sembolü olarak kayıtlı olmalı
    sym = sem._global.lookup("core")
    assert sym is not None, "core sembolü kayıt edilmedi"
    assert sym.kind == "module"
test("'use core.math' → 'core' modül sembolü kayıtlı", t_module_symbol_registered)

# ── 5. Gerçek program senaryosu ───────────────
print("\n── 5. Gerçek Senaryo ────────────────────────")

def t_bootloader_with_use():
    ok("""
@metal
use metal.cpu
use metal.vga

fn main() {
    vga_write(0, 0, 0x48, 0x0F)
    vga_write(1, 0, 0x69, 0x0F)
    halt()
}
""")
test("bootloader: use metal.cpu + use metal.vga + main()", t_bootloader_with_use)

def t_sys_program_with_use():
    ok("""
@sys
use sys.process
use sys.file

fn main() {
    write(1, 0, 13)
    exit(0)
}
""")
test("sys program: use sys.process + use sys.file", t_sys_program_with_use)

def t_app_with_use():
    ok("""
@app
use core.math
use core.string
use app.collections

fn main() {
    let lst = list_new()
    let n   = min(len("merhaba"), 10)
    list_push(lst, n)
}
""")
test("app: use core.math + core.string + app.collections", t_app_with_use)

# ── Özet ──────────────────────────────────────
total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 14 COMPLETE — Module system ready")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")
sys.exit(0 if failed == 0 else 1)
