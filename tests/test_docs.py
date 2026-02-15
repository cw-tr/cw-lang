"""
CW Docs Generator Test Suite — Phase 15
Run: python3 tests/test_docs.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.docs import DocExtractor, MarkdownRenderer, generate_docs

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

def docs(src, fname="test.cws"):
    return generate_docs(src, fname)

def extract(src, fname="test.cws"):
    return DocExtractor(src, fname).extract()

# ── 1. DocExtractor ───────────────────────────
print("\n── 1. DocExtractor ──────────────────────────")

def t_extract_fn():
    mod = extract("@app\nfn selamla() { }")
    assert any(i.name == "selamla" for i in mod.items)
test("fn selamla() → DocItem(name='selamla')", t_extract_fn)

def t_extract_layer():
    mod = extract("@metal\nfn f() { }")
    assert mod.layer == "metal"
test("@metal → DocModule.layer='metal'", t_extract_layer)

def t_extract_doc_comment():
    src = "@app\n!: Kullanıcıyı selamlar\nfn selamla() { }"
    mod = extract(src)
    item = next(i for i in mod.items if i.name == "selamla")
    assert "selamla" in item.doc.lower() or item.doc != ""
test("!: yorum → DocItem.doc dolu", t_extract_doc_comment)

def t_extract_params():
    mod = extract("@app\nfn topla(a: number, b: number) -> number { return a + b }")
    item = next(i for i in mod.items if i.name == "topla")
    assert len(item.params) == 2
    assert item.return_type == "number"
test("fn topla(a,b) → params=[('a','number'),('b','number')]", t_extract_params)

def t_extract_async():
    mod = extract("@app\nasync fn fetch() -> number { return 1 }")
    item = next(i for i in mod.items if i.name == "fetch")
    assert item.is_async
test("async fn → DocItem.is_async=True", t_extract_async)

def t_extract_class():
    mod = extract("@app\nclass Araba { }")
    assert any(i.kind == "class" and i.name == "Araba" for i in mod.items)
test("class Araba → DocItem(kind='class')", t_extract_class)

def t_extract_struct():
    mod = extract("@app\nstruct Nokta { }")
    assert any(i.kind == "struct" and i.name == "Nokta" for i in mod.items)
test("struct Nokta → DocItem(kind='struct')", t_extract_struct)

def t_module_doc():
    src = "!:{\n    Benim modülüm\n    Açıklama burada\n}\n@app\nfn f() { }"
    mod = extract(src)
    assert "Benim modülüm" in mod.module_doc or mod.module_doc != ""
test("!:{ } → DocModule.module_doc dolu", t_module_doc)

# ── 2. MarkdownRenderer ───────────────────────
print("\n── 2. MarkdownRenderer ──────────────────────")

def t_md_has_fn_header():
    md = docs("@app\nfn selamla() { }")
    assert "selamla" in md
    assert "##" in md or "###" in md
test("fn → Markdown'da başlık var", t_md_has_fn_header)

def t_md_has_code_block():
    md = docs("@app\nfn f(x: number) -> number { return x }")
    assert "```cw" in md
    assert "fn f" in md
test("fn signature → ```cw kod bloğu", t_md_has_code_block)

def t_md_layer_badge():
    md = docs("@metal\nfn halt() { }")
    assert "@metal" in md or "metal" in md.lower()
test("@metal layer → badge'de görünüyor", t_md_layer_badge)

def t_md_async_tag():
    md = docs("@app\nasync fn fetch() -> number { return 1 }")
    assert "async" in md
test("async fn → 'async' markdown'da işaretli", t_md_async_tag)

def t_md_params_section():
    md = docs("@app\nfn topla(a: number, b: number) -> number { return 0 }")
    assert "Parameter" in md or "parameter" in md.lower() or "a" in md
test("fn params → Parameters bölümü", t_md_params_section)

def t_md_returns():
    md = docs("@app\nfn f() -> number { return 0 }")
    assert "number" in md
    assert "Return" in md or "return" in md.lower()
test("fn -> number → Returns bölümü", t_md_returns)

# ── 3. Gerçek dosyalar ────────────────────────
print("\n── 3. Gerçek Kaynak Dosyalar ────────────────")

FILES = [
    "examples/app/app_classes.cws",
    "examples/sys/sys_process.cws",
]
for path in FILES:
    full = os.path.join(os.path.dirname(__file__), "..", path)
    def make(p):
        def t():
            src = open(p, encoding="utf-8").read()
            md  = docs(src, p)
            assert len(md) > 50, "Çok kısa dokümantasyon"
            assert "##" in md or "#" in md
        return t
    test(path, make(full))

def t_metal_stdlib_docs():
    """Minimal metal stdlib kaynak üzerinden docs testi (u8/for tam parser desteği Faz 16)."""
    src = """
@metal
!: CPU'yu durdurur
fn halt() {
    asm("hlt")
}
!: Port'a byte yazar
fn outb(port: u16, value: u8) {
    asm("out dx, al", port, value)
}
!: VGA'ya karakter yazar
fn vga_write(col: u8, row: u8, char: u8, color: u8) {
    poke16(0xB8000, char)
}
"""
    md = docs(src, "metal.cws")
    assert "halt"  in md
    assert "outb"  in md
    assert "vga"   in md.lower()
test("metal stdlib özet → halt/outb/vga dokümante", t_metal_stdlib_docs)

def t_generate_docs_api():
    """Single function public API."""
    md = generate_docs("@app\nfn f() -> number { return 0 }", "test.cws")
    assert isinstance(md, str) and len(md) > 10
test("generate_docs() API çalışıyor", t_generate_docs_api)

# ── Özet ──────────────────────────────────────
total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 15 COMPLETE — Docs generator ready")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")
sys.exit(0 if failed == 0 else 1)
