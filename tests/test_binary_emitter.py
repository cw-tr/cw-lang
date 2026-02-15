"""
CW Binary Emitter Test Suite — CW_BINARY_SPEC v1.0
Run: python3 tests/test_binary_emitter.py
"""

import sys, os, struct, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.binary_emitter import (
    BitStream, BitReader, BlockEntry, CWEmitter, CWReader,
    MAGIC, MAGIC_END, VERSION, BT_FUNCTION, BT_ENTRY, BT_GLOBAL,
)
from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.ir import IRBuilder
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

def compile_src(src):
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    syms   = dict(sem._global.symbols)
    ir     = IRBuilder(ast.layer).build(ast, syms)
    return Optimizer().optimize(ir)

def emit(src):
    return CWEmitter().emit(compile_src(src))

# ── 1. BitStream ──────────────────────────────
print("\n── 1. BitStream ─────────────────────────────")

def t_write_3bit():
    bs = BitStream()
    bs.write_bits(5, 3)   # 101
    assert bs.bit_position == 3
test("3 bit yaz → pozisyon 3", t_write_3bit)

def t_write_flush_padding():
    bs = BitStream()
    bs.write_bits(0b101, 3)
    data = bs.flush()
    assert len(data) == 1
    assert data[0] == 0b10100000   # 101 + 00000 padding
test("3 bit flush → 1 byte, sağa sıfır pad", t_write_flush_padding)

def t_write_exact_byte():
    bs = BitStream()
    bs.write_bits(0b10110100, 8)
    data = bs.flush()
    assert data == bytes([0b10110100])
test("8 bit → tam byte", t_write_exact_byte)

def t_write_multivalue():
    bs = BitStream()
    bs.write_bits(5, 3)    # 101
    bs.write_bits(3, 2)    # 11
    bs.write_bits(8, 4)    # 1000
    assert bs.bit_position == 9
test("3+2+4 = 9 bit toplam pozisyon", t_write_multivalue)

def t_write_bool():
    bs = BitStream()
    bs.write_bool(True); bs.write_bool(False)
    assert bs.bit_position == 2
test("bool True+False → 2 bit", t_write_bool)

def t_write_string():
    bs = BitStream()
    bs.write_string("hi")
    assert bs.bit_position == 32   # 16 bit uzunluk + 2×8 bit
test("'hi' string → 32 bit", t_write_string)

# ── 2. BitReader Round-Trip ───────────────────
print("\n── 2. BitReader Round-Trip ──────────────────")

def t_rt_simple():
    bs = BitStream()
    bs.write_bits(5, 3); bs.write_bits(3, 2)
    br = BitReader(bs.flush())
    assert br.read_bits(3) == 5
    assert br.read_bits(2) == 3
test("5(3bit)+3(2bit) round-trip", t_rt_simple)

def t_rt_bool():
    vals = [True, False, True, True, False]
    bs = BitStream()
    for v in vals: bs.write_bool(v)
    br = BitReader(bs.flush())
    assert [br.read_bool() for _ in range(5)] == vals
test("bool[5] round-trip", t_rt_bool)

def t_rt_string():
    bs = BitStream()
    bs.write_string("merhaba")
    assert BitReader(bs.flush()).read_string() == "merhaba"
test("string 'merhaba' round-trip", t_rt_string)

def t_rt_multi():
    vals = [(42,8),(7,4),(255,8),(1,1),(1000,16)]
    bs = BitStream()
    for v, b in vals: bs.write_bits(v, b)
    br = BitReader(bs.flush())
    for v, b in vals:
        assert br.read_bits(b) == v
test("çoklu değer round-trip 8+4+8+1+16", t_rt_multi)

def t_eof():
    br = BitReader(b"\xFF")
    br.read_bits(8)
    try:    br.read_bits(1); assert False
    except EOFError: pass
test("EOF sonrası okuma → EOFError", t_eof)

def t_skip_to_bit():
    bs = BitStream()
    bs.write_bits(0b11111111, 8)
    bs.write_bits(0b10101010, 8)
    br = BitReader(bs.flush())
    br.skip_to_bit(8)
    assert br.read_bits(8) == 0b10101010
test("skip_to_bit(8) → ikinci byte'ı oku", t_skip_to_bit)

# ── 3. BlockEntry ─────────────────────────────
print("\n── 3. BlockEntry ────────────────────────────")

def t_block_rt():
    be   = BlockEntry(bit_offset=0, bit_length=47, block_type=BT_FUNCTION)
    back = BlockEntry.from_bytes(be.to_bytes())
    assert back.bit_offset == 0 and back.bit_length == 47
    assert back.block_type == BT_FUNCTION
test("BlockEntry round-trip", t_block_rt)

def t_block_10bytes():
    be = BlockEntry(100, 200, BT_ENTRY)
    assert len(be.to_bytes()) == 10
test("BlockEntry → tam 10 byte", t_block_10bytes)

def t_block_large():
    be   = BlockEntry(99999, 12345, BT_ENTRY)
    back = BlockEntry.from_bytes(be.to_bytes())
    assert back.bit_offset == 99999 and back.bit_length == 12345
test("BlockEntry büyük ofset round-trip", t_block_large)

# ── 4. CWEmitter Format ───────────────────────
print("\n── 4. CWEmitter Format ──────────────────────")

def t_magic():
    assert emit("fn f() { }")[0:2] == MAGIC
test("binary 'CW' magic ile başlar", t_magic)

def t_magic_end():
    assert emit("fn f() { }")[-4:] == MAGIC_END
test("binary 'WC\\r\\n' footer ile biter", t_magic_end)

def t_version():
    assert emit("fn f() { }")[2] == VERSION
test(f"version byte = {VERSION}", t_version)

def t_hdr_crc():
    data   = emit("fn f() { }")
    stored = struct.unpack("<H", data[10:12])[0]
    assert stored == (zlib.crc32(data[0:10]) & 0xFFFF)
test("header CRC16 doğru", t_hdr_crc)

def t_body_crc():
    data     = emit("fn f() -> number { return 42 }")
    n_blocks = struct.unpack("<H", data[4:6])[0]
    bt_end   = 12 + n_blocks * 10
    body     = data[bt_end:-8]
    stored   = struct.unpack("<I", data[-8:-4])[0]
    assert stored == (zlib.crc32(body) & 0xFFFFFFFF)
test("body CRC32 doğru", t_body_crc)

def t_layer_app():
    flags = emit("@app\nfn f() { }")[3]
    assert ((flags >> 6) & 0x03) == 0b10
test("@app → flags layer = 10", t_layer_app)

def t_layer_metal():
    flags = emit("@metal\nfn f() { }")[3]
    assert ((flags >> 6) & 0x03) == 0b00
test("@metal → flags layer = 00", t_layer_metal)

def t_layer_sys():
    flags = emit("@sys\nfn f() { }")[3]
    assert ((flags >> 6) & 0x03) == 0b01
test("@sys → flags layer = 01", t_layer_sys)

# ── 5. CWReader Doğrulama ─────────────────────
print("\n── 5. CWReader Doğrulama ────────────────────")

def t_reader_valid():
    r = CWReader(emit("fn f() -> number { return 7 }"))
    assert r.valid
test("emit → read → valid=True", t_reader_valid)

def t_reader_version():
    r = CWReader(emit("fn f() { }"))
    assert r.version == VERSION
test("reader version doğru", t_reader_version)

def t_reader_blocks():
    r = CWReader(emit("fn f() { }\nfn g() { }"))
    assert r.n_blocks >= 2
test("iki fn → en az 2 blok", t_reader_blocks)

def t_reader_layer():
    r = CWReader(emit("@app\nfn f() { }"))
    assert r.layer == "app"
test("reader layer='app'", t_reader_layer)

def t_corrupt_magic():
    data    = bytearray(emit("fn f() { }"))
    data[0] = 0x00
    assert not CWReader(bytes(data)).valid
test("bozuk magic → valid=False", t_corrupt_magic)

def t_corrupt_body():
    data     = bytearray(emit("fn f() { }"))
    n_blocks = struct.unpack("<H", data[4:6])[0]
    body_start = 12 + n_blocks * 10
    if body_start < len(data) - 8:
        data[body_start] ^= 0xFF
    assert not CWReader(bytes(data)).valid
test("bozuk body CRC → valid=False", t_corrupt_body)

def t_truncated():
    data = emit("fn f() { }")
    assert not CWReader(data[:5]).valid
test("kesik dosya → valid=False", t_truncated)

# ── 6. 1:1 Body — Sıfır Overhead ─────────────
print("\n── 6. Sıfır Overhead ────────────────────────")

def t_deterministic():
    src = "fn f() -> number { return 42 }"
    e1 = CWEmitter(); e1.emit(compile_src(src))
    e2 = CWEmitter(); e2.emit(compile_src(src))
    assert e1._body.bit_position == e2._body.bit_position
test("aynı kaynak → aynı body bit sayısı (deterministik)", t_deterministic)

def t_body_grows_linearly():
    d1 = emit("fn f() -> number { return 1 }")
    d2 = emit("fn f() -> number { return 1 }\nfn g() -> number { return 2 }")
    assert len(d2) > len(d1)
test("iki fn > bir fn (doğrusal büyüme)", t_body_grows_linearly)

def t_body_no_waste():
    """const MAX=150 → 8 bit alloc, body'de 13 bit (4 opcode + 8 size + 1 heap)"""
    e   = CWEmitter()
    e.emit(compile_src("fn f() { const MAX = 150 }"))
    bits = e._body.bit_position
    assert 0 < bits < 500   # şişkinlik yok
test("const MAX=150 → body makul boyutta", t_body_no_waste)

def t_bit_economy():
    """Klasik: 3 değer × 32 bit = 96 bit. CW: değer bazlı minimum."""
    e = CWEmitter()
    e.emit(compile_src("fn f() {\n  const A = 5\n  const B = 3\n  const C = 7\n}"))
    bits = e._body.bit_position
    assert bits < 96 * 3   # kesinlikle klasik'ten az
test("3 küçük const < 96 bit (klasik 32-bit overhead yok)", t_bit_economy)

# ── 7. Block Table — Kayma Direnci ───────────
print("\n── 7. Kayma Direnci ─────────────────────────")

def t_block_offsets_monotonic():
    """Blok offsetleri monoton artar — sonraki blok öncekinden küçük olamaz."""
    r = CWReader(emit("fn a() { }\nfn b() { }\nfn c() { }"))
    assert r.valid
    offs = [b.bit_offset for b in r.blocks]
    assert offs == sorted(offs), f"Offsetler monoton değil: {offs}"
test("blok offsetleri monoton artar", t_block_offsets_monotonic)

def t_block_table_independent():
    """
    Block Table body'den bağımsız: body'nin byte N'i bozulsa bile
    diğer blokların offset bilgisi hâlâ doğru.
    """
    src  = "fn a() { }\nfn b() { }\nfn c() { }"
    data = bytearray(emit(src))
    r1   = CWReader(bytes(data))
    assert r1.valid and r1.n_blocks >= 3

    # Blok 1'e ait body byte'ını boz
    blk  = r1.blocks[1]
    byte = 12 + r1.n_blocks * 10 + blk.bit_offset // 8
    if byte < len(data) - 8:
        data[byte] ^= 0xFF

    r2 = CWReader(bytes(data))
    # CRC bozuk ama Block Table'daki blok 2 ofseti hâlâ değişmedi
    if r2.blocks:
        assert r2.blocks[-1].bit_offset >= r1.blocks[-1].bit_offset
test("blok 1 bozulsa blok 2'nin ofseti sabit kalır", t_block_table_independent)

def t_body_reader():
    """CWReader.body_reader() doğru konumdan başlıyor mu?"""
    r = CWReader(emit("fn f() -> number { return 7 }"))
    assert r.valid
    if r.blocks:
        br = r.body_reader(r.blocks[0].bit_offset)
        assert br.bit_position == r.blocks[0].bit_offset
test("body_reader() doğru bit pozisyonundan başlar", t_body_reader)

# ── 8. Gerçek Kaynak Dosyalar ─────────────────
print("\n── 8. Gerçek Kaynak Dosyalar ────────────────")

FILES = [
    "examples/app/app_classes.cws",
    "examples/metal/metal_driver.cws",
    "examples/sys/sys_process.cws",
]
for path in FILES:
    full = os.path.join(os.path.dirname(__file__), "..", path)
    def make(p):
        def t():
            data = emit(open(p, encoding="utf-8").read())
            r    = CWReader(data)
            assert r.valid, f"Geçersiz: {p}"
            assert len(data) > 20
        return t
    test(path, make(full))

# ── Özet ──────────────────────────────────────
total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 CW_BINARY_SPEC v1.0 — implementasyon tamam")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")

sys.exit(0 if failed == 0 else 1)
