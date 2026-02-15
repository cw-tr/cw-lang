"""
CWBrain — Akıllı Dil Motoru
Tüm intelligence bileşenlerini birleştiren ana API.

Kullanım:
    brain = CWBrain()
    result = brain.analyze("@metal\nfn f() { halt() }")
    print(result.report())
"""
from __future__ import annotations
from dataclasses import dataclass, field
from .diagnostic import DiagnosticEngine, Diagnostic
from .pattern    import PatternLearner, SourceProfile
from .advisor    import ProfileAdvisor, ProfileRecommendation
from .completion import SmartCompletion, CompletionItem


@dataclass
class BrainResult:
    """Tek bir analiz sonucu — tüm intelligence çıktıları."""
    source:          str
    diagnostics:     list[Diagnostic]        = field(default_factory=list)
    source_profile:  SourceProfile | None    = None
    recommendation:  ProfileRecommendation | None = None
    completions:     list[CompletionItem]    = field(default_factory=list)
    error_fixes:     list[CompletionItem]    = field(default_factory=list)
    has_errors:      bool                    = False

    def report(self) -> str:
        """Tam rapor — tüm bileşenlerden."""
        lines = ["=" * 50, "CW Language Intelligence Raporu", "=" * 50]

        # Hatalar
        if self.diagnostics:
            engine = DiagnosticEngine()
            lines.append(engine.report(self.diagnostics))
        else:
            lines.append("✅  Hata yok.\n")

        # Profil önerisi
        if self.recommendation:
            adv = ProfileAdvisor()
            lines.append(adv.format_recommendation(self.recommendation))

        # Hata düzeltmeleri
        if self.error_fixes:
            lines.append("\n🔧  Önerilen düzeltmeler:")
            for fix in self.error_fixes[:3]:
                lines.append(f"   → {fix.text}  ({fix.description})")

        lines.append("=" * 50)
        return "\n".join(lines)


class CWBrain:
    """
    CW'nin merkezi zekâ sistemi.
    Derleyiciden bağımsız çalışabilir, derleyiciyle entegre de.
    """

    def __init__(self):
        self._diagnostic = DiagnosticEngine()
        self._learner    = PatternLearner()
        self._advisor    = ProfileAdvisor()
        self._completion = SmartCompletion()
        self._session_errors: list[str] = []
        self._session_count:  int       = 0

    # ── Ana analiz API'si ────────────────────────────────────────────────────

    def analyze(self, source: str,
                errors: list[str] | None = None,
                filename: str = "<source>") -> BrainResult:
        """
        Kaynak kodu tam analiz et.
        errors: semantic analyzer'dan gelen hatalar (opsiyonel)
        """
        result = BrainResult(source=source, has_errors=bool(errors))
        self._session_count += 1

        # 1. Hata teşhisi
        if errors:
            result.diagnostics = self._diagnostic.analyze(errors)
            self._learner.learn_from_errors(errors)
            self._session_errors.extend(errors)

        # 2. Kaynak kod profili
        try:
            result.source_profile = self._learner.learn_from_source(
                source, filename
            )
        except Exception:
            pass  # parse hatası varsa atla

        # 3. Profil önerisi
        if result.source_profile:
            result.recommendation = self._advisor.advise_from_profile(
                result.source_profile
            )

        # 4. Hata düzeltmeleri
        if errors:
            result.error_fixes = self._completion.suggest_fixes(source, errors)

        return result

    def complete(self, source: str,
                 line: int | None = None) -> list[CompletionItem]:
        """Belirtilen konumda tamamlama önerileri."""
        if line:
            return self._completion.complete_at(source, line)
        return self._completion.complete_after(source)

    def teach(self, was_preset: str, correct_preset: str):
        """
        Kullanıcı düzeltmesinden öğren.
        "Bu öneri yanlıştı, doğrusu şuydu" — pekiştirmeli öğrenme temeli.
        """
        self._advisor.learn_correction(was_preset, correct_preset)

    def add_rule(self, pattern: str, category: str,
                 explanation: str, fix: str | None = None):
        """
        Yeni teşhis kuralı ekle — dil büyüdükçe çağrılır.
        Çalışma zamanında öğrenme kapısı.
        """
        from .diagnostic import Suggestion
        suggestions = [Suggestion(explanation, fix, 0.85)] if fix else []
        self._diagnostic.learn(pattern, category, explanation, suggestions)

    # ── Oturum özeti ─────────────────────────────────────────────────────────

    def session_summary(self) -> dict:
        return {
            "analiz_sayisi":    self._session_count,
            "toplam_hata":      len(self._session_errors),
            "corpus_durumu":    self._learner.corpus_summary(),
            "advisor_agirliklari": dict(self._advisor._weights),
        }

    def describe(self) -> str:
        s = self.session_summary()
        return (f"CWBrain — {s['analiz_sayisi']} analiz, "
                f"{s['toplam_hata']} hata işlendi")
