"""
ProfileAdvisor — Akıllı Profil Önerici
Kaynak kodu analiz ederek en uygun CompilerProfile'ı önerir.
"Koda bakarak hangi kıyafeti giyeceğini söyler."
"""
from __future__ import annotations
from dataclasses import dataclass
from .pattern import PatternLearner, SourceProfile


@dataclass
class ProfileRecommendation:
    preset:      str
    confidence:  float       # 0.0 - 1.0
    reasons:     list[str]
    warnings:    list[str]
    alternative: str | None = None


# ── Karar kuralları ──────────────────────────────────────────────────────────
# Her kural: (koşul_fn, preset, güven, gerekçe)
_RULES: list[tuple] = [
    # @metal + bit işlemleri → bootloader
    (lambda p: p.layer == "metal" and p.bit_ops_count > 0,
     "bootloader", 0.9,
     "@metal katmanı + bitsel işlemler → bare-metal firmware"),

    # @metal ama bit işlemi yok → aerospace (güvenli, sertifikasyon)
    (lambda p: p.layer == "metal" and p.bit_ops_count == 0,
     "aerospace", 0.75,
     "@metal + sıfır bitsel op → güvenlik-kritik firmware"),

    # @sys + async yok → linux-sys
    (lambda p: p.layer == "sys" and p.async_ratio == 0.0,
     "linux-sys", 0.85,
     "@sys + senkron → sistem programlama"),

    # @sys + async var → embedded (gerçek zamanlı)
    (lambda p: p.layer == "sys" and p.async_ratio > 0,
     "embedded", 0.7,
     "@sys + async → gömülü/RTOS"),

    # @app + class ağırlıklı + async → ml
    (lambda p: p.layer == "app" and p.has_classes and p.async_ratio > 0.3,
     "ml", 0.65,
     "@app + OOP + async → ML/veri bilimi"),

    # @app + yüksek async + basit → blockchain
    (lambda p: p.layer == "app" and p.async_ratio > 0.5 and not p.has_classes,
     "blockchain", 0.70,
     "@app + yüksek async + fonksiyonel → blockchain"),

    # @app + karmaşık değil + debug → debug preset
    (lambda p: p.layer == "app" and p.complexity == "low",
     "debug", 0.6,
     "Basit @app → geliştirme/debug modu"),

    # Genel @app → varsayılan
    (lambda p: p.layer == "app",
     "default", 0.5,
     "@app genel kullanım → CW varsayılanı"),
]


class ProfileAdvisor:
    """
    SourceProfile'dan CompilerProfile preset önerir.
    Kural tabanlı çalışır — corpus büyüdükçe ağırlıklar güncellenir.
    """

    def __init__(self):
        self._learner = PatternLearner()
        # Ağırlık tablosu: preset → bonus multiplier (öğrenmeden gelir)
        self._weights: dict[str, float] = {p: 1.0 for p in
            ["default","bootloader","linux-sys","windows-sys",
             "blockchain","wasm","embedded","ml","aerospace","debug"]}

    def advise(self, source: str,
               filename: str = "<source>") -> ProfileRecommendation:
        """Kaynak koddan profil önerisi üret."""
        sp = self._learner.learn_from_source(source, filename)
        return self._recommend(sp)

    def advise_from_profile(self, sp: SourceProfile) -> ProfileRecommendation:
        return self._recommend(sp)

    def _recommend(self, sp: SourceProfile) -> ProfileRecommendation:
        scores: list[tuple[float, str, str]] = []

        for cond, preset, base_conf, reason in _RULES:
            try:
                if cond(sp):
                    score = base_conf * self._weights.get(preset, 1.0)
                    scores.append((score, preset, reason))
            except Exception:
                pass

        if not scores:
            return ProfileRecommendation(
                preset="default", confidence=0.5,
                reasons=["Hiçbir kural eşleşmedi — CW varsayılanı"],
                warnings=[]
            )

        # En yüksek skorlu preset
        scores.sort(reverse=True)
        best_score, best_preset, best_reason = scores[0]

        reasons  = [best_reason]
        warnings = []
        alt      = scores[1][1] if len(scores) > 1 else None

        # Ek gerekçeler
        if sp.bit_ops_count > 5:
            reasons.append(f"Yüksek bitsel işlem yoğunluğu ({sp.bit_ops_count} op)")
        if sp.async_ratio > 0.7:
            reasons.append(f"Çoğunlukla async (%{sp.async_ratio*100:.0f})")
        if sp.has_classes:
            reasons.append("OOP kullanımı var (class)")
        if sp.complexity == "high":
            warnings.append("Karmaşık kod yapısı — debug preset düşünülebilir")
        if best_preset == "aerospace" and sp.async_ratio > 0:
            warnings.append("⚠️  Aerospace preset: async fonksiyonlar yasak!")

        # Güven düşükse uyar
        if best_score < 0.6:
            warnings.append(f"Düşük güven ({best_score:.0%}) — manuel kontrol önerilir")

        return ProfileRecommendation(
            preset      = best_preset,
            confidence  = round(min(best_score, 1.0), 2),
            reasons     = reasons,
            warnings    = warnings,
            alternative = alt,
        )

    def learn_correction(self, was_preset: str, correct_preset: str):
        """
        Kullanıcı öneriyi reddedip başka bir preset seçti → öğren.
        Seçilen preset'in ağırlığını artır, reddedilenin ağırlığını azalt.
        """
        if correct_preset in self._weights:
            self._weights[correct_preset] = min(
                2.0, self._weights[correct_preset] * 1.15
            )
        if was_preset in self._weights and was_preset != correct_preset:
            self._weights[was_preset] = max(
                0.3, self._weights[was_preset] * 0.9
            )

    def format_recommendation(self, rec: ProfileRecommendation) -> str:
        lines = [f"\n🎯  Önerilen preset: {rec.preset}  "
                 f"(güven: {rec.confidence:.0%})"]
        for r in rec.reasons:
            lines.append(f"   ✓ {r}")
        for w in rec.warnings:
            lines.append(f"   ⚠️  {w}")
        if rec.alternative:
            lines.append(f"   💡 Alternatif: {rec.alternative}")
        lines.append(f"\n   Kullan: cw compile <dosya> --preset {rec.preset}")
        return "\n".join(lines)
