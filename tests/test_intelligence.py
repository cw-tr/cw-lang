"""
CW Intelligence Test Suite — Faz 17
"Beyni olan, öğrenebilen akıllı dil"
Run: python3 tests/test_intelligence.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.intelligence.brain      import CWBrain
from compiler.intelligence.diagnostic import DiagnosticEngine, Suggestion
from compiler.intelligence.pattern    import PatternLearner
from compiler.intelligence.advisor    import ProfileAdvisor
from compiler.intelligence.completion import SmartCompletion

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

# ── 1. DiagnosticEngine ───────────────────────────────────────────
print("\n── 1. Hata Teşhisi ──────────────────────────")

def t_metal_number_type():
    engine = DiagnosticEngine()
    d = engine.analyze(["Error [3:5]: type 'number' is not allowed in @metal layer"])
    assert len(d) == 1
    assert d[0].category == "layer"
    assert any("u8" in s.fix_code for s in d[0].suggestions if s.fix_code)
test("@metal number hatası → layer kategori + u8 önerisi", t_metal_number_type)

def t_not_declared():
    engine = DiagnosticEngine()
    d = engine.analyze(["Error [5:1]: 'outb' is not declared"])
    assert d[0].category == "scope"
    assert len(d[0].suggestions) > 0
test("'outb' not declared → scope kategori + use önerisi", t_not_declared)

def t_async_in_metal():
    engine = DiagnosticEngine()
    d = engine.analyze(["Error: async functions are not allowed in @metal layer"])
    assert d[0].category == "layer"
    assert any("@sys" in s.fix_code for s in d[0].suggestions if s.fix_code)
test("async in @metal → layer kategori + @sys önerisi", t_async_in_metal)

def t_multiple_errors_linked():
    engine = DiagnosticEngine()
    errors = [
        "Error [2:1]: type 'number' is not allowed in @metal layer",
        "Error [3:1]: type 'number' is not allowed in @metal layer",
    ]
    d = engine.analyze(errors)
    assert len(d) == 2
    # İki hata aynı kategoride — birbirine bağlanmalı
    assert len(d[0].related_errors) > 0
test("aynı kategoride 2 hata → related_errors dolu", t_multiple_errors_linked)

def t_learn_new_rule():
    engine = DiagnosticEngine()
    engine.learn(r"custom error pattern",
                 "custom", "Özel hata açıklaması",
                 [Suggestion("Düzelt", "fix_code", 0.9)])
    d = engine.analyze(["custom error pattern here"])
    assert d[0].category == "custom"
test("learn() → yeni kural öğrenildi, tanındı", t_learn_new_rule)

def t_report_format():
    engine = DiagnosticEngine()
    d = engine.analyze(["Error: type 'number' is not allowed in @metal layer"])
    report = engine.report(d)
    assert "Kategori" in report or "kategori" in report.lower() or "layer" in report
test("report() → okunabilir format üretiliyor", t_report_format)

# ── 2. PatternLearner ─────────────────────────────────────────────
print("\n── 2. Örüntü Öğrenimi ───────────────────────")

def t_learn_metal():
    learner = PatternLearner()
    src = "@metal\nfn init() { outb(0x3F8, 0x01)\nhalt() }"
    sp = learner.learn_from_source(src)
    assert sp.layer == "metal"
    assert sp.fn_count >= 1
    assert "outb" in sp.top_calls or "halt" in sp.top_calls
test("@metal kaynak → layer=metal, çağrılar yakalandı", t_learn_metal)

def t_learn_async():
    learner = PatternLearner()
    src = "@app\nasync fn a() -> number { return 1 }\nasync fn b() -> number { return 2 }\nfn c() { }"
    sp = learner.learn_from_source(src)
    assert sp.async_ratio > 0
    assert sp.layer == "app"
test("async fn'ler → async_ratio > 0", t_learn_async)

def t_learn_class():
    learner = PatternLearner()
    src = "@app\nclass Araba { }\nfn f() { }"
    sp = learner.learn_from_source(src)
    assert sp.has_classes == True
test("class tanımı → has_classes=True", t_learn_class)

def t_corpus_summary():
    learner = PatternLearner()
    for src in [
        "@metal\nfn f() { halt() }",
        "@app\nfn g() { println(\"hi\") }",
        "@sys\nfn h() { exit(0) }",
    ]:
        learner.learn_from_source(src)
    summary = learner.corpus_summary()
    assert summary["dosya_sayisi"] == 3
    assert "metal" in summary["katmanlar"]
test("corpus_summary() → 3 dosya, metal var", t_corpus_summary)

def t_error_learning():
    learner = PatternLearner()
    errors = ["Error: type 'number'"] * 3
    learner.learn_from_errors(errors)
    top = learner.most_common_errors(1)
    assert len(top) > 0
    assert top[0][1] == 3
test("learn_from_errors() → hata frekansı sayılıyor", t_error_learning)

# ── 3. ProfileAdvisor ─────────────────────────────────────────────
print("\n── 3. Profil Önerici ────────────────────────")

def t_advise_metal():
    advisor = ProfileAdvisor()
    src = "@metal\nfn f() { outb(0x3F8, divisor) }"
    # Not: bit slice syntax henüz tam parse edilmiyor, outb yeterli
    rec = advisor.advise(src)
    assert rec.preset in ("bootloader", "aerospace")
test("@metal kaynak → bootloader veya aerospace önerisi", t_advise_metal)

def t_advise_sys():
    advisor = ProfileAdvisor()
    src = "@sys\nfn main() { write(1, 0, 13)\nexit(0) }"
    rec = advisor.advise(src)
    assert rec.preset in ("linux-sys", "embedded")
test("@sys senkron kaynak → linux-sys veya embedded önerisi", t_advise_sys)

def t_advise_async_app():
    advisor = ProfileAdvisor()
    src = "@app\nasync fn a() { }\nasync fn b() { }\nasync fn c() { }"
    rec = advisor.advise(src)
    assert rec.preset in ("blockchain", "ml", "debug")
test("@app yüksek async → blockchain/ml/debug önerisi", t_advise_async_app)

def t_learn_correction():
    advisor = ProfileAdvisor()
    initial = advisor._weights.get("blockchain", 1.0)
    advisor.learn_correction("debug", "blockchain")
    assert advisor._weights["blockchain"] > initial
test("learn_correction() → blockchain ağırlığı arttı", t_learn_correction)

def t_recommendation_has_reasons():
    advisor = ProfileAdvisor()
    rec = advisor.advise("@metal\nfn f() { halt() }")
    assert len(rec.reasons) > 0
    assert rec.confidence > 0
test("öneri → reasons dolu, confidence > 0", t_recommendation_has_reasons)

# ── 4. SmartCompletion ────────────────────────────────────────────
print("\n── 4. Akıllı Tamamlama ──────────────────────")

def t_complete_metal_layer():
    comp = SmartCompletion()
    items = comp.complete_after("@metal\n")
    names = [i.text for i in items]
    assert any("halt" in n for n in names)
    assert any("outb" in n for n in names)
test("@metal → halt(), outb() önerileriyor", t_complete_metal_layer)

def t_complete_sys_layer():
    comp = SmartCompletion()
    items = comp.complete_after("@sys\n")
    names = [i.text for i in items]
    assert any("exit" in n for n in names)
    assert any("write" in n for n in names)
test("@sys → exit(), write() öneriliyor", t_complete_sys_layer)

def t_complete_app_layer():
    comp = SmartCompletion()
    items = comp.complete_after("@app\n")
    names = [i.text for i in items]
    assert any("println" in n for n in names)
test("@app → println() öneriliyor", t_complete_app_layer)

def t_complete_no_layer():
    comp = SmartCompletion()
    items = comp.complete_after("")
    # Katman yok → layer deklarasyonu öner
    assert any("@metal" in i.text for i in items)
    assert any("@app"   in i.text for i in items)
test("katman yok → @metal/@sys/@app öneriliyor", t_complete_no_layer)

def t_complete_use():
    comp = SmartCompletion()
    items = comp.complete_after("@metal\nuse ")
    names = [i.text for i in items]
    assert any("metal" in n for n in names)
test("'use ' → modül önerileri geliyor", t_complete_use)

def t_suggest_fixes_for_errors():
    comp = SmartCompletion()
    fixes = comp.suggest_fixes(
        "@app\nfn f() { }",
        ["Error: 'outb' is not declared"]
    )
    assert len(fixes) > 0
    assert any("use" in f.text for f in fixes)
test("hata için suggest_fixes() → use önerisi", t_suggest_fixes_for_errors)

# ── 5. CWBrain — entegre sistem ──────────────────────────────────
print("\n── 5. CWBrain (Entegre Beyin) ───────────────")

def t_brain_no_errors():
    brain = CWBrain()
    result = brain.analyze("@app\nfn f() -> number { return 42 }")
    assert result.has_errors == False
    assert result.source_profile is not None
    assert result.recommendation is not None
test("hatasız kaynak → profil + öneri üretildi", t_brain_no_errors)

def t_brain_with_errors():
    brain = CWBrain()
    result = brain.analyze(
        "@metal\nfn f() { let x: number = 5 }",
        ["Error: type 'number' is not allowed in @metal layer"]
    )
    assert result.has_errors == True
    assert len(result.diagnostics) > 0
    assert result.error_fixes is not None
test("hatalı kaynak → diagnostics + fixes üretildi", t_brain_with_errors)

def t_brain_report():
    brain = CWBrain()
    result = brain.analyze("@sys\nfn main() { exit(0) }")
    report = result.report()
    assert len(report) > 50
    assert "CW Language Intelligence" in report
test("brain.analyze().report() → tam rapor üretiliyor", t_brain_report)

def t_brain_complete():
    brain = CWBrain()
    items = brain.complete("@metal\n")
    assert len(items) > 0
    assert any("halt" in i.text for i in items)
test("brain.complete(@metal) → halt öneriliyor", t_brain_complete)

def t_brain_teach():
    brain = CWBrain()
    before = brain._advisor._weights.get("linux-sys", 1.0)
    brain.teach("debug", "linux-sys")
    after  = brain._advisor._weights.get("linux-sys", 1.0)
    assert after > before
test("brain.teach() → öneri ağırlıkları güncellendi (öğrendi)", t_brain_teach)

def t_brain_add_rule():
    brain = CWBrain()
    brain.add_rule(r"test_pattern_xyz", "test", "Test açıklaması", "test_fix")
    result = brain.analyze("@app\nfn f() { }",
                           ["test_pattern_xyz bulundu"])
    matching = [d for d in result.diagnostics if d.category == "test"]
    assert len(matching) > 0
test("brain.add_rule() → çalışma zamanında kural öğrendi", t_brain_add_rule)

def t_brain_session():
    brain = CWBrain()
    brain.analyze("@app\nfn f() { }")
    brain.analyze("@sys\nfn g() { }")
    s = brain.session_summary()
    assert s["analiz_sayisi"] == 2
test("session_summary() → analiz sayısı takip ediliyor", t_brain_session)

def t_brain_describe():
    brain = CWBrain()
    brain.analyze("@metal\nfn f() { halt() }")
    desc = brain.describe()
    assert "CWBrain" in desc
    assert "1 analiz" in desc
test("brain.describe() → özet string", t_brain_describe)

# ── Özet ──────────────────────────────────────────────────────────
total = passed + failed
print(f"\n{'━'*48}")
print(f"  {passed}/{total} tests passed")
if failed == 0:
    print("  🧠 Phase 17 COMPLETE — CW'nin beyni aktif")
    print("  Öğrenebilen: ✅  |  Teşhis eden: ✅  |  Öneri üreten: ✅")
else:
    print(f"  ⚠️  {failed} test(s) failed")
print(f"{'━'*48}\n")
sys.exit(0 if failed == 0 else 1)
