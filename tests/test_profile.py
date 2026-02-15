"""
CW CompilerProfile Test Suite — Phase 16
Taxonomik konum: FAMİLYA seviyesi — Çok-Hedefli Configurable Diller.
"CW bir insandır — config onun hangi dili konuştuğunu belirler."
Run: python3 tests/test_profile.py
"""
import sys, os, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.profile import (
    CompilerProfile, PRESETS,
    MemoryModel, BinaryFormat, IntDefault,
    OverflowBehavior, OptLevel, TypeInference,
    PackStrategy
)
from compiler.optimizer  import Optimizer
from compiler.lexer      import Lexer
from compiler.parser     import Parser
from compiler.semantic   import SemanticAnalyzer
from compiler.ir         import IRBuilder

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

# ── 1. Varsayılan — "Mukan" ───────────────────────────────────────
print("\n── 1. Varsayılan Profil (Tam CW Karakteri) ──")

def t_default_is_bit():
    p = CompilerProfile.default()
    assert p.memory.model == MemoryModel.BIT
test("default → memory.model = BIT", t_default_is_bit)

def t_default_is_native():
    p = CompilerProfile.default()
    assert p.binary.format == BinaryFormat.CW_NATIVE
test("default → binary.format = CW_NATIVE", t_default_is_native)

def t_default_is_auto_int():
    p = CompilerProfile.default()
    assert p.types.int_default == IntDefault.AUTO
test("default → types.int_default = AUTO", t_default_is_auto_int)

def t_default_is_full_opt():
    p = CompilerProfile.default()
    assert p.optimizer.level == OptLevel.FULL
test("default → optimizer.level = FULL", t_default_is_full_opt)

def t_default_is_default():
    p = CompilerProfile.default()
    assert p.is_default
test("default → is_default = True", t_default_is_default)

def t_default_describe():
    p = CompilerProfile.default()
    desc = p.describe()
    assert "Tam CW karakteri" in desc
    assert "bit" in desc
test("default → describe() 'Tam CW karakteri' içeriyor", t_default_describe)

# ── 2. Preset'ler ─────────────────────────────────────────────────
print("\n── 2. Named Presets ─────────────────────────")

def t_all_presets_loadable():
    for name in PRESETS:
        p = CompilerProfile.from_preset(name)
        assert p is not None
test("tüm preset'ler yüklenebilir", t_all_presets_loadable)

def t_bootloader_preset():
    p = CompilerProfile.from_preset("bootloader")
    assert p.binary.format  == BinaryFormat.RAW
    assert p.target.os      == "none"
    assert p.binary.strip   == True
test("bootloader → format=RAW, os=none, strip=True", t_bootloader_preset)

def t_linux_sys_preset():
    p = CompilerProfile.from_preset("linux-sys")
    assert p.memory.model    == MemoryModel.BYTE
    assert p.binary.format   == BinaryFormat.ELF
    assert p.types.int_default == IntDefault.I64
test("linux-sys → model=BYTE, format=ELF, int=i64", t_linux_sys_preset)

def t_blockchain_preset():
    p = CompilerProfile.from_preset("blockchain")
    assert p.memory.model     == MemoryModel.BIT
    assert p.types.overflow   == OverflowBehavior.WRAP
    assert p.types.int_default== IntDefault.U64
test("blockchain → model=BIT, overflow=WRAP, int=u64", t_blockchain_preset)

def t_embedded_preset():
    p = CompilerProfile.from_preset("embedded")
    assert p.types.overflow   == OverflowBehavior.SATURATE
    assert p.optimizer.level  == OptLevel.SIZE
    assert p.types.inference  == TypeInference.EXPLICIT
test("embedded → overflow=SATURATE, opt=SIZE, inference=EXPLICIT", t_embedded_preset)

def t_aerospace_preset():
    p = CompilerProfile.from_preset("aerospace")
    assert p.optimizer.level          == OptLevel.NONE
    assert p.optimizer.constant_folding == False
    assert p.binary.debug_info        == True
    assert p.types.strict_cast        == True
test("aerospace → opt=NONE, no-fold, debug_info, strict_cast", t_aerospace_preset)

def t_debug_preset():
    p = CompilerProfile.from_preset("debug")
    assert p.binary.debug_info == True
    assert p.optimizer.inlining == False
test("debug → debug_info=True, inlining=False", t_debug_preset)

def t_preset_not_default():
    p = CompilerProfile.from_preset("bootloader")
    assert not p.is_default
test("preset → is_default = False", t_preset_not_default)

def t_unknown_preset_raises():
    try:
        CompilerProfile.from_preset("uzay-preseti-yok")
        assert False, "Exception bekleniyor"
    except ValueError:
        pass
test("bilinmeyen preset → ValueError", t_unknown_preset_raises)

# ── 3. Kısmi override — PHP default parametresi mantığı ──────────
print("\n── 3. Kısmi Override (Vatandaş Mantığı) ─────")

def t_single_override():
    """Sadece binary format değişti, gerisi CW karakteri."""
    p = CompilerProfile.from_dict({"binary": {"format": "elf"}})
    assert p.binary.format   == BinaryFormat.ELF
    assert p.memory.model    == MemoryModel.BIT     # değişmedi
    assert p.types.int_default == IntDefault.AUTO   # değişmedi
test("tek override → gerisi varsayılan kalır (Ali adı, Mukan ruhu)", t_single_override)

def t_memory_only_override():
    p = CompilerProfile.from_dict({"memory": {"model": "byte"}})
    assert p.memory.model  == MemoryModel.BYTE
    assert p.binary.format == BinaryFormat.CW_NATIVE  # dokunulmadı
test("memory.model=byte → binary hâlâ cw-native", t_memory_only_override)

def t_overflow_only_override():
    p = CompilerProfile.from_dict({"types": {"overflow": "wrap"}})
    assert p.types.overflow    == OverflowBehavior.WRAP
    assert p.types.int_default == IntDefault.AUTO    # dokunulmadı
    assert p.memory.model      == MemoryModel.BIT    # dokunulmadı
test("types.overflow=wrap → memory hâlâ bit-precise", t_overflow_only_override)

def t_preset_plus_override():
    """Preset + ek override: bootloader al, debug_info ekle."""
    p = CompilerProfile.from_preset("bootloader")
    # Manuel override — sadece debug_info değişiyor
    p.binary.debug_info = True
    assert p.binary.format     == BinaryFormat.RAW   # bootloader'dan
    assert p.binary.debug_info == True               # override
test("preset + override → bootloader format, debug_info açık", t_preset_plus_override)

# ── 4. Dosyadan yükleme ───────────────────────────────────────────
print("\n── 4. Config Dosyası ────────────────────────")

def t_from_file():
    data = {"memory": {"model": "byte"}, "binary": {"format": "elf"}}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".config",
                                     delete=False, encoding="utf-8") as f:
        json.dump(data, f)
        fname = f.name
    try:
        p = CompilerProfile.from_file(fname)
        assert p.memory.model  == MemoryModel.BYTE
        assert p.binary.format == BinaryFormat.ELF
        assert p.source        == fname
    finally:
        os.unlink(fname)
test("from_file() → config dosyasından yükleme", t_from_file)

def t_file_not_found():
    try:
        CompilerProfile.from_file("/yok/boyle/bir/dosya.config")
        assert False
    except FileNotFoundError:
        pass
test("from_file() → dosya yoksa FileNotFoundError", t_file_not_found)

def t_to_dict_roundtrip():
    """Profile → dict → Profile round-trip."""
    original = CompilerProfile.from_preset("blockchain")
    d        = original.to_dict()
    restored = CompilerProfile.from_dict(d)
    assert restored.memory.model    == original.memory.model
    assert restored.types.overflow  == original.types.overflow
    assert restored.binary.format   == original.binary.format
test("to_dict() → from_dict() round-trip", t_to_dict_roundtrip)

# ── 5. Optimizer entegrasyonu ─────────────────────────────────────
print("\n── 5. Optimizer Entegrasyonu ────────────────")

def t_debug_profile_disables_opt():
    p    = CompilerProfile.from_preset("debug")
    opt  = Optimizer(profile=p)
    # debug → constant_folding=False, inlining=False → pas sayısı azalır
    assert len(opt.passes) < 4  # full'da 5 pass var
test("debug preset → optimizer pass sayısı azalır", t_debug_profile_disables_opt)

def t_full_profile_enables_bitpacking():
    p   = CompilerProfile.default()
    opt = Optimizer(profile=p)
    names = [type(x).__name__ for x in opt.passes]
    assert "BitPacking" in names
test("default preset → BitPacking pass aktif", t_full_profile_enables_bitpacking)

def t_aerospace_no_optimization():
    p   = CompilerProfile.from_preset("aerospace")
    opt = Optimizer(profile=p)
    assert len(opt.passes) == 0  # hiç pass yok
test("aerospace preset → sıfır optimizasyon pass", t_aerospace_no_optimization)

def t_size_preset_no_bitpacking_pass_count():
    """bootloader: size level → ConstantFolding + DCE, no inlining."""
    p   = CompilerProfile.from_preset("bootloader")
    opt = Optimizer(profile=p)
    # size = level 2: ConstantFolding + DCE + ConstantPropagation
    assert len(opt.passes) >= 1
test("bootloader preset → size optimizer çalışıyor", t_size_preset_no_bitpacking_pass_count)

# ── 6. Pipeline entegrasyonu ──────────────────────────────────────
print("\n── 6. Pipeline Entegrasyonu ─────────────────")

def _compile(src, profile):
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer(); sem.analyze(ast)
    syms   = dict(sem._global.symbols)
    ir     = IRBuilder(ast.layer).build(ast, syms)
    return Optimizer(profile=profile).optimize(ir)

def t_default_pipeline():
    src = "@app\nfn f() -> number { return 42 }"
    ir  = _compile(src, CompilerProfile.default())
    assert len(ir.functions) >= 1
test("default profile → pipeline çalışıyor", t_default_pipeline)

def t_linux_sys_pipeline():
    src = "@sys\nfn f() { exit(0) }"
    ir  = _compile(src, CompilerProfile.from_preset("linux-sys"))
    assert len(ir.functions) >= 1
test("linux-sys profile → pipeline çalışıyor", t_linux_sys_pipeline)

def t_bootloader_pipeline():
    src = "@metal\nfn f() { halt() }"
    ir  = _compile(src, CompilerProfile.from_preset("bootloader"))
    assert len(ir.functions) >= 1
test("bootloader profile → pipeline çalışıyor", t_bootloader_pipeline)

def t_profile_source_tracked():
    p = CompilerProfile.from_preset("blockchain")
    assert "blockchain" in p.source
test("from_preset() → source 'blockchain' içeriyor", t_profile_source_tracked)

# ── 7. Özellik sorguları ──────────────────────────────────────────
print("\n── 7. Özellik Sorguları ─────────────────────")

def t_is_bit_precise():
    assert CompilerProfile.default().is_bit_precise
    assert not CompilerProfile.from_preset("linux-sys").is_bit_precise
test("is_bit_precise: default=True, linux-sys=False", t_is_bit_precise)

def t_is_bare_metal():
    assert CompilerProfile.from_preset("bootloader").is_bare_metal
    assert not CompilerProfile.default().is_bare_metal
test("is_bare_metal: bootloader=True, default=False", t_is_bare_metal)

def t_optimize_for_size():
    assert CompilerProfile.from_preset("bootloader").optimize_for_size
    assert not CompilerProfile.default().optimize_for_size
test("optimize_for_size: bootloader=True, default=False", t_optimize_for_size)

def t_abi_compatible():
    assert CompilerProfile.default().abi_compatible == "sysv"
    assert CompilerProfile.from_preset("wasm").abi_compatible == "wasm"
test("abi_compatible: default=sysv, wasm=wasm", t_abi_compatible)

# ── Özet ──────────────────────────────────────────────────────────
total = passed + failed
print(f"\n{'━'*47}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 16 COMPLETE")
    print("  FAMİLYA seviyesi aktif — Çok-Hedefli Configurable Dil")
    print("  CW kimliği: bit-precise sistem dili")
    print("  CW yeteneği: her ekosisteme konuşabilir")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*47}\n")
sys.exit(0 if failed == 0 else 1)
