"""
DiagnosticEngine — Akıllı Hata Teşhisi
Semantic hatalarını analiz eder, kök neden bulur, çözüm önerir.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import re


@dataclass
class Suggestion:
    """Tek bir düzeltme önerisi."""
    message:   str
    fix_code:  Optional[str] = None   # uygulanabilir düzeltme
    confidence:float = 1.0            # 0.0-1.0
    reference: Optional[str] = None  # dokümantasyon linki


@dataclass
class Diagnostic:
    """Zenginleştirilmiş hata raporu."""
    original_error: str
    category:       str          # "type" | "layer" | "scope" | "syntax" | "pattern"
    severity:       str          # "error" | "warning" | "hint"
    explanation:    str          # "neden?" açıklaması
    suggestions:    list[Suggestion] = field(default_factory=list)
    related_errors: list[str]    = field(default_factory=list)
    learn_from:     Optional[str]= None  # bu hatadan öğrenilecek kural


# ── Hata örüntüsü veritabanı ────────────────────────────────────────────────
# Her entry: (regex, category, explanation, [suggestions])
# Kurallar geldikçe buraya eklenir — öğrenme buradan başlar

_ERROR_PATTERNS: list[tuple] = [

    # Tür hataları
    (r"type 'number' is not allowed in @metal",
     "layer",
     "@metal katmanında 'number' tipi kullanılamaz. Metal katmanı bit-kesin tipler gerektirir: u8, u16, u32, u64, i8, i16, i32, i64.",
     [Suggestion("'number' yerine u8 kullan",   "u8",  0.9),
      Suggestion("'number' yerine u16 kullan",  "u16", 0.7),
      Suggestion("'number' yerine u32 kullan",  "u32", 0.6)]),

    (r"type 'number' is not allowed in @sys",
     "layer",
     "@sys katmanında 'number' tipi kullanılamaz. Hassas tip belirt: u64, i32 vb.",
     [Suggestion("u64 kullan (syscall'lar için standart)", "u64", 0.85)]),

    (r"'(.+)' is not declared",
     "scope",
     "'{0}' sembolü bu kapsamda tanımlı değil. 'use' ile modül import etmeyi unuttun olabilirsin.",
     [Suggestion("'use' ile ilgili modülü import et", "use {module}", 0.8),
      Suggestion("Yazım hatasını kontrol et", None, 0.7)]),

    (r"async functions are not allowed in @metal",
     "layer",
     "@metal katmanında async yasak — donanım kesmeli çalışır, scheduler yok. @sys veya @app kullan.",
     [Suggestion("Fonksiyonu @sys katmanına taşı", "@sys", 0.95),
      Suggestion("async'i kaldır, callback kullan", None, 0.6)]),

    (r"expected '(.+)', got '(.+)'",
     "syntax",
     "Sözdizimi hatası: '{0}' bekleniyor ama '{1}' geldi.",
     [Suggestion("Sözdizimini kontrol et", None, 0.9)]),

    (r"return type mismatch",
     "type",
     "Fonksiyonun dönüş tipi ile return ifadesi uyuşmuyor.",
     [Suggestion("Dönüş tipini güncelle", None, 0.8),
      Suggestion("return ifadesini cast et", None, 0.6)]),

    (r"'origin' is not declared",
     "scope",
     "'origin' direktifi henüz tam desteklenmiyor (Faz 18 kapsamında). @metal bootloader'larda origin 0x7C00 şeklinde kullanılır.",
     [Suggestion("origin direktifini kaldır, linker script kullan", None, 0.7)]),

    (r"'(.+)' is not allowed in @metal layer",
     "layer",
     "'{0}' @metal katmanında yasak. Metal katmanı: GC yok, heap yok, exception yok, async yok.",
     [Suggestion("@sys katmanına geç", "@sys", 0.85),
      Suggestion("Bu özelliği kaldır", None, 0.7)]),
]


class DiagnosticEngine:
    """
    Semantic hata listesini alır, her biri için zengin Diagnostic üretir.
    Kurallar kural tabanlı + geçmiş hatalardan öğrenilen örüntülerle çalışır.
    """

    def __init__(self):
        self._learned_rules: list[tuple] = []   # öğrenilen yeni kurallar
        self._history: list[str]         = []   # görülen hatalar (öğrenme için)

    def analyze(self, errors: list[str]) -> list[Diagnostic]:
        """Hata listesini analiz et, Diagnostic listesi döndür."""
        diagnostics = []
        for err in errors:
            d = self._match_error(err)
            self._history.append(err)
            diagnostics.append(d)
        # İlişkili hataları bul
        self._link_related(diagnostics)
        return diagnostics

    def _match_error(self, error: str) -> Diagnostic:
        """Bir hatayı örüntülerle eşleştir."""
        # Önce öğrenilen kurallara bak
        all_patterns = self._learned_rules + _ERROR_PATTERNS
        for pattern, category, explanation, suggestions in all_patterns:
            m = re.search(pattern, error)
            if m:
                # Gruplanmış değerleri explanation'a yerleştir
                try:
                    exp = explanation.format(*m.groups())
                except (IndexError, KeyError):
                    exp = explanation
                # Suggestion fix_code'larını da güncelle
                enriched_suggestions = []
                for s in suggestions:
                    fix = s.fix_code
                    if fix and m.groups():
                        try:
                            fix = fix.format(module=m.group(1))
                        except (IndexError, KeyError):
                            pass
                    enriched_suggestions.append(Suggestion(
                        s.message, fix, s.confidence, s.reference
                    ))
                return Diagnostic(
                    original_error = error,
                    category       = category,
                    severity       = "error",
                    explanation    = exp,
                    suggestions    = enriched_suggestions,
                )
        # Hiç eşleşme yok — genel hata
        return Diagnostic(
            original_error = error,
            category       = "unknown",
            severity       = "error",
            explanation    = "Bilinmeyen hata. Geliştirici dokümantasyonuna bak.",
            suggestions    = [Suggestion("Sözdizimini ve tipleri kontrol et", None, 0.5)],
        )

    def _link_related(self, diagnostics: list[Diagnostic]):
        """Aynı kategorideki birden fazla hatayı ilişkilendir."""
        by_category: dict[str, list[int]] = {}
        for i, d in enumerate(diagnostics):
            by_category.setdefault(d.category, []).append(i)
        for cat, indices in by_category.items():
            if len(indices) > 1:
                for i in indices:
                    related = [diagnostics[j].original_error
                               for j in indices if j != i]
                    diagnostics[i].related_errors.extend(related[:2])

    def learn(self, error_pattern: str, category: str,
              explanation: str, suggestions: list[Suggestion]):
        """
        Yeni kural öğren — runtime'da çağrılabilir.
        Bir sonraki analyze() çağrısında bu kural da kullanılır.
        """
        self._learned_rules.insert(0, (error_pattern, category,
                                       explanation, suggestions))

    def report(self, diagnostics: list[Diagnostic]) -> str:
        """İnsan-okunabilir rapor üret."""
        if not diagnostics:
            return "✅  Hata yok."
        lines = [f"🔍  {len(diagnostics)} hata analiz edildi:\n"]
        for i, d in enumerate(diagnostics, 1):
            lines.append(f"  [{i}] {d.original_error}")
            lines.append(f"      📂 Kategori: {d.category}")
            lines.append(f"      💡 {d.explanation}")
            if d.suggestions:
                best = max(d.suggestions, key=lambda s: s.confidence)
                fix  = f" → `{best.fix_code}`" if best.fix_code else ""
                lines.append(f"      ✏️  Öneri: {best.message}{fix}")
            if d.related_errors:
                lines.append(f"      🔗 İlişkili: {d.related_errors[0][:60]}...")
            lines.append("")
        return "\n".join(lines)
