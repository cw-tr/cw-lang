"""
CW Type System Test Suite — Phase 4
Run: python3 tests/test_type_system.py
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.type_system import (
    KAYIT, BitHesaplama,
    Tip, EsnekSayi, EsnekOndalik, PositifSayi, TekBasamak,
    U8, U16, U32, U64, I8, I16, I32, I64, F32, F64,
    EsnekMetin, EsnekAlnum, TekKarakter,
    BoolTip, ByteTip, AnyTip,
    HataTip, DosyaHatasi, TipHatasi, ArizaTip,
)

# ---------------------------------------------------------------------------
# Test runner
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

# ---------------------------------------------------------------------------
# 1. Tip base contract
# ---------------------------------------------------------------------------

print("\n── 1. Tip Base Contract ─────────────────────")

def t_tip_abstract():
    t = Tip()
    try:
        t.dogrula(5)
        assert False, "should raise"
    except NotImplementedError:
        pass
    try:
        t.boyut()
        assert False, "should raise"
    except NotImplementedError:
        pass
test("Tip.dogrula() and boyut() raise NotImplementedError", t_tip_abstract)

def t_tip_izin():
    t = EsnekSayi()
    assert t.izin_var_mi("app") == True
    assert t.izin_var_mi("metal") == False
    assert t.izin_var_mi("sys") == False
test("EsnekSayi — app only, not metal/sys", t_tip_izin)

def t_tip_repr():
    t = U8()
    assert "u8" in repr(t)
test("Tip repr includes name", t_tip_repr)

# ---------------------------------------------------------------------------
# 2. Sayı tipleri — dogrula()
# ---------------------------------------------------------------------------

print("\n── 2. Sayı Tipleri — dogrula() ──────────────")

def t_esnek_sayi():
    t = EsnekSayi()
    assert t.dogrula(42) == True
    assert t.dogrula(3.14) == True
    assert t.dogrula("x") == False
test("EsnekSayi: int ve float geçer, string geçmez", t_esnek_sayi)

def t_positif_sayi():
    t = PositifSayi()
    assert t.dogrula(1) == True
    assert t.dogrula(0) == False
    assert t.dogrula(-5) == False
test("PositifSayi: 1 geçer, 0 ve negatif geçmez", t_positif_sayi)

def t_tek_basamak():
    t = TekBasamak()
    for i in range(10):
        assert t.dogrula(i) == True
    assert t.dogrula(10) == False
    assert t.dogrula(-1) == False
test("TekBasamak: 0-9 geçer, 10 ve negatif geçmez", t_tek_basamak)

def t_tek_basamak_boyut():
    assert TekBasamak().boyut() == 4
test("TekBasamak.boyut() == 4 bit", t_tek_basamak_boyut)

def t_u8():
    t = U8()
    assert t.dogrula(0) == True
    assert t.dogrula(255) == True
    assert t.dogrula(256) == False
    assert t.dogrula(-1) == False
    assert t.boyut() == 8
test("U8: 0-255 geçer, 256 ve negatif geçmez, 8 bit", t_u8)

def t_u16():
    t = U16()
    assert t.dogrula(65535) == True
    assert t.dogrula(65536) == False
    assert t.boyut() == 16
test("U16: 0-65535 geçer, 65536 geçmez, 16 bit", t_u16)

def t_i8():
    t = I8()
    assert t.dogrula(-128) == True
    assert t.dogrula(127) == True
    assert t.dogrula(128) == False
    assert t.dogrula(-129) == False
    assert t.boyut() == 8
test("I8: -128..127 geçer, sınır dışı geçmez, 8 bit", t_i8)

def t_i32():
    t = I32()
    assert t.dogrula(-2147483648) == True
    assert t.dogrula(2147483647) == True
    assert t.dogrula(2147483648) == False
    assert t.boyut() == 32
test("I32: tam 32-bit signed aralık", t_i32)

def t_f32():
    t = F32()
    assert t.dogrula(3.14) == True
    assert t.dogrula(0) == True
    assert t.boyut() == 32
test("F32: sayısal değerleri kabul eder, 32 bit", t_f32)

def t_f64():
    assert F64().boyut() == 64
test("F64.boyut() == 64", t_f64)

# ---------------------------------------------------------------------------
# 3. Metin tipleri
# ---------------------------------------------------------------------------

print("\n── 3. Metin Tipleri ─────────────────────────")

def t_esnek_metin():
    t = EsnekMetin()
    assert t.dogrula("merhaba") == True
    assert t.dogrula(42) == False
    assert t.boyut() == -1
    assert t.izin_var_mi("app") == True
    assert t.izin_var_mi("metal") == False
test("EsnekMetin (alpha): string kabul, -1 boyut, app only", t_esnek_metin)

def t_esnek_alnum():
    t = EsnekAlnum()
    assert t.dogrula("abc123") == True
    assert t.dogrula("abc!") == False   # özel karakter geçmez
test("EsnekAlnum: sadece harf+rakam geçer", t_esnek_alnum)

def t_tek_karakter():
    t = TekKarakter()
    assert t.dogrula("A") == True
    assert t.dogrula("AB") == False     # iki karakter geçmez
    assert t.boyut() == 8
    assert t.izin_var_mi("metal") == True
test("TekKarakter: tek char, 8 bit, tüm katmanlar", t_tek_karakter)

# ---------------------------------------------------------------------------
# 4. Bool ve Byte
# ---------------------------------------------------------------------------

print("\n── 4. Bool ve Byte ──────────────────────────")

def t_bool():
    t = BoolTip()
    assert t.dogrula(True) == True
    assert t.dogrula(False) == True
    assert t.dogrula(1) == False    # int kabul etmez — sadece gerçek bool
    assert t.boyut() == 1
    assert t.izin_var_mi("metal") == True
test("BoolTip: sadece True/False, 1 bit, tüm katmanlar", t_bool)

def t_byte():
    t = ByteTip()
    assert t.dogrula(0) == True
    assert t.dogrula(255) == True
    assert t.dogrula(256) == False
    assert t.boyut() == 8
test("ByteTip: 0-255, 8 bit", t_byte)

# ---------------------------------------------------------------------------
# 5. Hata tipleri
# ---------------------------------------------------------------------------

print("\n── 5. Hata Tipleri ──────────────────────────")

def t_hata_mirasi():
    assert issubclass(DosyaHatasi, HataTip)
    assert issubclass(TipHatasi, HataTip)
    assert issubclass(ArizaTip, HataTip)
test("DosyaHatasi, TipHatasi, ArizaTip → HataTip'ten türüyor", t_hata_mirasi)

def t_hata_dogrula():
    t = HataTip()
    assert t.dogrula(ValueError("test")) == True
    assert t.dogrula("hata degil") == False
test("HataTip.dogrula(): Exception geçer, string geçmez", t_hata_dogrula)

def t_custom_hata():
    """Kullanıcı kendi hata tipini tanımlayabilir."""
    class AğHatası(HataTip):
        isim = "AğHatası"
        aciklama = "Network error."
        def dogrula(self, deger):
            return isinstance(deger, ConnectionError)

    t = AğHatası()
    assert t.dogrula(ConnectionError("zaman aşımı")) == True
    assert t.dogrula(ValueError("tip hatası")) == False
test("Kullanıcı tanımlı hata tipi — HataTip'ten türetme", t_custom_hata)

# ---------------------------------------------------------------------------
# 6. AnyTip
# ---------------------------------------------------------------------------

print("\n── 6. AnyTip ────────────────────────────────")

def t_any_kabul():
    t = AnyTip()
    assert t.dogrula(42) == True
    assert t.dogrula("metin") == True
    assert t.dogrula(True) == True
    assert t.dogrula(None) == True
    assert t.izin_var_mi("metal") == False
    assert t.izin_var_mi("app") == True
test("AnyTip: her şeyi kabul eder, sadece @app", t_any_kabul)

# ---------------------------------------------------------------------------
# 7. Kullanıcı tanımlı tip
# ---------------------------------------------------------------------------

print("\n── 7. Kullanıcı Tanımlı Tip ─────────────────")

def t_custom_tip():
    """CW'nin gücü: kullanıcı kendi tipini tanımlar."""
    from compiler.type_system import Sayi

    class YasAraligi(Sayi):
        isim      = "YasAraligi"
        katmanlar = ["app", "sys"]
        aciklama  = "Geçerli yaş: 0-150."

        def dogrula(self, deger):
            return isinstance(deger, int) and 0 <= deger <= 150

        def boyut(self):
            return 8   # 0-150 sığar — 7 bit yeter ama 8'e yuvarlarız

    t = YasAraligi()
    assert t.dogrula(25) == True
    assert t.dogrula(200) == False
    assert t.boyut() == 8
    assert t.izin_var_mi("app") == True
    assert t.izin_var_mi("metal") == False
test("YasAraligi tipi — Sayi'den türetme", t_custom_tip)

def t_kayda_ekle():
    from compiler.type_system import Sayi, TipKayit
    kayit = TipKayit()

    class IPv4Oktet(Sayi):
        isim = "IPv4Oktet"
        katmanlar = ["app", "sys"]
        def dogrula(self, deger): return isinstance(deger, int) and 0 <= deger <= 255
        def boyut(self): return 8

    kayit.kaydet(IPv4Oktet())
    assert kayit.bul("IPv4Oktet") is not None
    assert kayit.dogrula("IPv4Oktet", 192) == True
    assert kayit.dogrula("IPv4Oktet", 256) == False
test("Kullanıcı tipini kayıt defterine ekle", t_kayda_ekle)

# ---------------------------------------------------------------------------
# 8. BitHesaplama
# ---------------------------------------------------------------------------

print("\n── 8. BitHesaplama ──────────────────────────")

def t_bit_kucuk():
    assert BitHesaplama.minimum_bit([5]) == 8      # 101 → 3 bit → 8'e yuvarla
test("[5] → minimum 8 bit", t_bit_kucuk)

def t_bit_tek_basamak():
    assert BitHesaplama.minimum_bit([7]) == 8      # 111 → 3 bit → 8
test("[7] → 8 bit", t_bit_tek_basamak)

def t_bit_buyuk():
    assert BitHesaplama.minimum_bit([1000]) == 16  # 1000 = 10 bit → 16'ya yuvarla
test("[1000] → 16 bit", t_bit_buyuk)

def t_bit_u32():
    assert BitHesaplama.minimum_bit([100000]) == 32
test("[100000] → 32 bit", t_bit_u32)

def t_bit_float():
    assert BitHesaplama.minimum_bit([3.14]) == 64  # float → f64
test("[3.14] → 64 bit (float)", t_bit_float)

def t_bit_negatif():
    result = BitHesaplama.minimum_bit([-5])
    assert result >= 8   # signed → en az 8 bit
test("[-5] → signed → en az 8 bit", t_bit_negatif)

def t_bit_karisik():
    result = BitHesaplama.minimum_bit([5, 200])
    assert result == 8   # 200 = 8 bit max
test("[5, 200] → 8 bit", t_bit_karisik)

def t_bit_bos():
    assert BitHesaplama.minimum_bit([]) == 8  # boş liste → varsayılan 8
test("[] → 8 bit (varsayılan)", t_bit_bos)

# ---------------------------------------------------------------------------
# 9. TipKayit
# ---------------------------------------------------------------------------

print("\n── 9. TipKayit ──────────────────────────────")

def t_kayit_builtin():
    for isim in ["number", "decimal", "alpha", "bool", "u8", "u16", "u32", "u64",
                 "i8", "i16", "i32", "i64", "f32", "f64", "byte", "any"]:
        assert KAYIT.bul(isim) is not None, f"'{isim}' kayıtta yok"
test("Tüm built-in tipler kayıtta mevcut", t_kayit_builtin)

def t_kayit_boyut():
    assert KAYIT.boyut_hesapla("u8",  [100])   == 8
    assert KAYIT.boyut_hesapla("u16", [1000])  == 16
    assert KAYIT.boyut_hesapla("bool",[])      == 1
test("TipKayit.boyut_hesapla() sabit tipler için doğru boyut", t_kayit_boyut)

def t_kayit_esnek_boyut():
    # 'number' boyut() == -1 → BitHesaplama devreye girer
    assert KAYIT.boyut_hesapla("number", [5])     == 8
    assert KAYIT.boyut_hesapla("number", [1000])  == 16
test("TipKayit.boyut_hesapla() esnek tipler için BitHesaplama kullanır", t_kayit_esnek_boyut)

def t_kayit_katman():
    assert KAYIT.katman_izni("number", "app")   == True
    assert KAYIT.katman_izni("number", "metal") == False
    assert KAYIT.katman_izni("u8",     "metal") == True
    assert KAYIT.katman_izni("alpha",  "metal") == False
test("TipKayit.katman_izni() katman denetimi", t_kayit_katman)

# ---------------------------------------------------------------------------
# 10. Pipeline entegrasyonu — Semantic + TypeSystem
# ---------------------------------------------------------------------------

print("\n── 10. Pipeline Entegrasyonu ────────────────")

def t_pipeline():
    from compiler.lexer import Lexer
    from compiler.parser import Parser
    from compiler.semantic import SemanticAnalyzer

    src = """
@app
const MAX_YAS = 150
const MIN_YAS = 0
var kullanici_yasi = 25
fn yas_gecerli(yas: number) -> bool {
    return yas >= MIN_YAS && yas <= MAX_YAS
}
"""
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    sem    = SemanticAnalyzer()
    sem.analyze(ast)

    assert sem.errors == [], f"Errors: {sem.errors}"

    # Bit analizi için semantic'ten gelen değerler tip sistemine aktar
    for sym_name in ["MAX_YAS", "MIN_YAS", "kullanici_yasi"]:
        sym = sem._global.lookup(sym_name)
        assert sym is not None, f"{sym_name} bulunamadı"
        boyut = KAYIT.boyut_hesapla(sym.cw_type.name, sym.assigned_values)
        assert boyut > 0

test("Semantic → TypeSystem pipeline: bit boyutu hesaplama", t_pipeline)

def t_bit_tasarrufu():
    """
    CW'nin özgün özelliği: değerlere göre minimum bit kullanımı.
    MAX_YAS=150 için compiler 8 bit kullanır, 32 değil.
    """
    boyut_geleneksel = 32   # C/Java varsayılan int
    boyut_cw = KAYIT.boyut_hesapla("number", [150])
    assert boyut_cw == 8
    assert boyut_cw < boyut_geleneksel
test(f"Bit tasarrufu: 150 için 8 bit (C'de 32 bit olurdu)", t_bit_tasarrufu)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------

total = passed + failed
print(f"\n{'━'*45}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🎉 Phase 4 COMPLETE — ready for Phase 5 (IR)")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*45}\n")

sys.exit(0 if failed == 0 else 1)
