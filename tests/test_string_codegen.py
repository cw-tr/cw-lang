"""
CW String Code Generation Tests — Faz 19
.data section + string literals + lea [rel] emission.
Run: python3 tests/test_string_codegen.py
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
        print(f"  ❌  {name}: {e}")
        failed += 1

def asm(src):
    ast = Parser(Lexer(src).tokenize()).parse()
    sem = SemanticAnalyzer(); sem.analyze(ast)
    ir  = IRBuilder(ast.layer).build(ast, dict(sem._global.symbols))
    opt = Optimizer().optimize(ir)
    return X86_64Arch().emit_assembly(opt)

print("\n── String Code Generation ───────────────────")

def t_rodata_section():
    out = asm('@app\nfn main() { println("hello") }')
    assert "section .rodata" in out
test("println(str) → section .rodata üretiliyor", t_rodata_section)

def t_string_label():
    out = asm('@app\nfn main() { println("hello") }')
    assert "__str0:" in out
test("string label __str0: tanımlanıyor", t_string_label)

def t_db_directive():
    out = asm('@app\nfn main() { println("hello") }')
    assert 'db "hello", 0' in out
test('db "hello", 0 — null-terminated', t_db_directive)

def t_lea_rdi():
    out = asm('@app\nfn main() { println("hello") }')
    assert "lea" in out and "rdi" in out and "__str" in out
test("lea rdi, [rel __str0] — RIP-relative adres", t_lea_rdi)

def t_no_bare_mov_string():
    out = asm('@app\nfn main() { println("test string") }')
    # mov rdi, "test string" artık üretilmemeli
    assert 'mov      rdi, "test string"' not in out
    assert 'mov      rdi, __str' not in out or 'lea' in out
test("mov rdi, literal string artık üretilmiyor", t_no_bare_mov_string)

def t_two_strings_two_labels():
    out = asm('@app\nfn main() { println("aaa")\nprintln("bbb") }')
    assert "__str0:" in out and "__str1:" in out
    assert 'db "aaa", 0' in out and 'db "bbb", 0' in out
test("iki farklı string → iki ayrı label (__str0, __str1)", t_two_strings_two_labels)

def t_dedup_same_string():
    out = asm('@app\nfn main() { println("same")\nprintln("same") }')
    # Aynı string sadece bir kez .rodata'ya yazılmalı
    assert out.count('db "same", 0') == 1
test("aynı string → tek label (dedup)", t_dedup_same_string)

def t_empty_no_rodata():
    out = asm('@app\nfn main() { }')
    assert "section .rodata" not in out
test("string yoksa .rodata section yok", t_empty_no_rodata)

def t_rel_keyword():
    out = asm('@app\nfn main() { println("x") }')
    assert "[rel __str" in out
test("[rel __str...] — PIC-safe RIP-relative format", t_rel_keyword)

def t_rodata_after_text():
    out = asm('@app\nfn main() { println("hi") }')
    text_pos   = out.find("section .text")
    rodata_pos = out.find("section .rodata")
    assert text_pos < rodata_pos
test(".rodata section .text'ten sonra geliyor", t_rodata_after_text)

def t_global_start_present():
    out = asm('@app\nfn main() { println("boot") }')
    assert "global _start" in out
    assert "_start:" in out
test("global _start + _start: entry point var", t_global_start_present)

def t_exit_syscall():
    out = asm('@app\nfn main() { println("x") }')
    assert "syscall" in out
    assert "mov      rax, 60" in out or "mov rax, 60" in out.replace("      "," ")
test("exit(0) syscall (rax=60) var", t_exit_syscall)

def t_println_helper():
    out = asm('@app\nfn main() { println("x") }')
    assert "println:" in out
    assert "sys_write" in out or "write(1" in out or "rax, 1" in out.replace("      "," ")
test("println helper → write syscall içeriyor", t_println_helper)

total = passed + failed
print(f"\n{'━'*48}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  ✅  Faz 19 — String codegen + .data section")
    print("  println(\"hello\") artık gerçek assembly üretiyor.")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*48}\n")
sys.exit(0 if failed == 0 else 1)
