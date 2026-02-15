"""
SmartCompletion — Akıllı Kod Tamamlama
Eksik veya hatalı koda tamamlama önerileri üretir.
Kural + örüntü tabanlı — ML gelmeden önce deterministik temel.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import re


@dataclass
class CompletionItem:
    text:        str            # tamamlama metni
    kind:        str            # "snippet" | "keyword" | "function" | "type"
    description: str
    priority:    int = 0        # yüksek = önce göster


# ── Bağlam-duyarlı tamamlama tabloları ──────────────────────────────────────

_LAYER_COMPLETIONS: dict[str, list[CompletionItem]] = {
    "metal": [
        CompletionItem("halt()", "function", "CPU'yu durdur", 100),
        CompletionItem("cli()",  "function", "Kesmeleri devre dışı bırak", 95),
        CompletionItem("sti()",  "function", "Kesmeleri etkinleştir", 95),
        CompletionItem("outb(port, value)", "function", "Port'a byte yaz", 90),
        CompletionItem("inb(port)", "function", "Port'tan byte oku", 90),
        CompletionItem("poke8(addr, val)", "function", "Belleğe byte yaz", 85),
        CompletionItem("peek8(addr)", "function", "Bellekten byte oku", 85),
        CompletionItem("vga_write(col, row, char, color)", "function", "VGA'ya karakter yaz", 80),
        CompletionItem("asm(\"...\")", "snippet", "Inline assembly", 75),
        CompletionItem("u8",  "type", "8-bit işaretsiz tam sayı", 70),
        CompletionItem("u16", "type", "16-bit işaretsiz tam sayı", 70),
        CompletionItem("u32", "type", "32-bit işaretsiz tam sayı", 70),
        CompletionItem("u64", "type", "64-bit işaretsiz tam sayı", 70),
    ],
    "sys": [
        CompletionItem("exit(code)", "function", "Programı sonlandır", 100),
        CompletionItem("write(fd, buf, count)", "function", "Dosyaya yaz", 95),
        CompletionItem("read(fd, buf, count)", "function", "Dosyadan oku", 95),
        CompletionItem("getpid()", "function", "Süreç ID'sini al", 90),
        CompletionItem("fork()", "function", "Süreç klonla", 85),
        CompletionItem("syscall(nr, a1, a2, a3)", "function", "Ham syscall", 80),
        CompletionItem("brk(addr)", "function", "Bellek sınırını ayarla", 75),
    ],
    "app": [
        CompletionItem("println(msg)", "function", "Satır yazdır", 100),
        CompletionItem("print(msg)", "function", "Yazdır", 95),
        CompletionItem("read()", "function", "Girdi oku", 90),
        CompletionItem("min(a, b)", "function", "Minimum değer", 85),
        CompletionItem("max(a, b)", "function", "Maksimum değer", 85),
        CompletionItem("len(s)", "function", "Uzunluk", 85),
        CompletionItem("list_new()", "function", "Yeni liste oluştur", 80),
        CompletionItem("async fn name() -> type {\n    \n}", "snippet", "Async fonksiyon şablonu", 75),
        CompletionItem("await expr", "keyword", "Async bekleme", 75),
        CompletionItem("panic(msg)", "function", "Hata fırlat", 70),
    ],
}

_KEYWORD_COMPLETIONS = [
    CompletionItem("fn name(params) -> type {\n    \n}", "snippet", "Fonksiyon tanımı", 90),
    CompletionItem("class Name {\n    \n}", "snippet", "Sınıf tanımı", 85),
    CompletionItem("struct Name {\n    \n}", "snippet", "Yapı tanımı", 85),
    CompletionItem("if condition {\n    \n}", "snippet", "Koşul bloğu", 80),
    CompletionItem("for item in iter {\n    \n}", "snippet", "For döngüsü", 80),
    CompletionItem("loop {\n    \n}", "snippet", "Sonsuz döngü", 75),
    CompletionItem("while condition {\n    \n}", "snippet", "While döngüsü", 75),
    CompletionItem("try {\n    \n} catch e {\n    \n}", "snippet", "Try/catch bloğu", 70),
    CompletionItem("use module.path", "keyword", "Modül import", 85),
    CompletionItem("const NAME: type = value", "keyword", "Sabit tanımı", 80),
    CompletionItem("let name = value", "keyword", "Değişmez değişken", 80),
    CompletionItem("var name = value", "keyword", "Değişken", 78),
]

_LAYER_DECLARATIONS = [
    CompletionItem("@metal", "keyword", "Donanım katmanı", 100),
    CompletionItem("@sys",   "keyword", "Sistem katmanı", 95),
    CompletionItem("@app",   "keyword", "Uygulama katmanı", 90),
]

_USE_COMPLETIONS: dict[str, list[str]] = {
    "metal":   ["metal", "metal.cpu", "metal.port", "metal.mem", "metal.vga"],
    "sys":     ["sys", "sys.process", "sys.file", "sys.mem"],
    "core":    ["core", "core.math", "core.string"],
    "app":     ["app", "app.collections"],
}


class SmartCompletion:
    """
    Bir kaynak kodun mevcut bağlamına göre tamamlama önerileri üretir.
    Cursor pozisyonu veya son satır bağlamı kullanılır.
    """

    def complete_at(self, source: str, line: int,
                    col: int = 0) -> list[CompletionItem]:
        """
        Verilen konumda tamamlama önerileri üret.
        line: 1-indexed satır numarası
        """
        lines = source.splitlines()
        layer = self._detect_layer(source)
        current_line = lines[line - 1].strip() if 0 < line <= len(lines) else ""
        prefix = current_line[:col].strip() if col else current_line

        return self._get_completions(source, layer, prefix)

    def complete_after(self, source: str) -> list[CompletionItem]:
        """Son satırın ardından tamamlama önerileri üret."""
        layer = self._detect_layer(source)
        # Layer deklarasyonu (@metal vb.) ve use satırları hariç son kod satırı
        lines = [l.strip() for l in source.splitlines() if l.strip()]
        code_lines = [l for l in lines
                      if not l.startswith("@") and not l.startswith("!:")]
        last = code_lines[-1] if code_lines else ""
        return self._get_completions(source, layer, last)

    def _get_completions(self, source: str,
                         layer: str, prefix: str) -> list[CompletionItem]:
        results = []

        # Katman henüz tanımlanmamışsa → layer öner
        if not layer:
            return sorted(_LAYER_DECLARATIONS,
                          key=lambda x: -x.priority)

        # "use " ile başlıyorsa modül öner
        # "use" ile başlıyorsa modül öner
        if prefix.startswith("use") or prefix.strip() == "use":
            partial = prefix[3:].strip() if len(prefix) > 3 else ""
            for mod_ns, mods in _USE_COMPLETIONS.items():
                if not partial or mod_ns.startswith(partial) or partial.startswith(mod_ns):
                    for m in mods:
                        results.append(CompletionItem(m, "module",
                                                       f"Modül: {m}", 90))
            return sorted(results, key=lambda x:-x.priority)[:8]

        # Katmana özgü fonksiyonlar
        layer_items = _LAYER_COMPLETIONS.get(layer, [])
        results.extend(layer_items)

        # Genel keyword'ler
        results.extend(_KEYWORD_COMPLETIONS)

        # Prefix filtresi
        if prefix and not prefix.endswith("{") and not prefix.endswith("}"):
            word = re.split(r'[\s\(]', prefix)[-1]
            if word:
                results = [r for r in results
                           if r.text.lower().startswith(word.lower())
                           or word.lower() in r.text.lower()]

        # Önceliğe göre sırala, tekrarsız
        seen = set()
        unique = []
        for r in sorted(results, key=lambda x: -x.priority):
            if r.text not in seen:
                seen.add(r.text)
                unique.append(r)

        return unique[:10]

    def _detect_layer(self, source: str) -> str:
        for line in source.splitlines():
            s = line.strip()
            if s == "@metal": return "metal"
            if s == "@sys":   return "sys"
            if s == "@app":   return "app"
        return ""

    def suggest_fixes(self, source: str,
                      errors: list[str]) -> list[CompletionItem]:
        """
        Hata listesine göre düzeltme önerileri üret.
        DiagnosticEngine ile birlikte kullanılır.
        """
        fixes = []
        for err in errors:
            if "not declared" in err:
                # Hangi sembol eksik?
                m = re.search(r"'(.+)' is not declared", err)
                if m:
                    sym = m.group(1)
                    # Stdlib'de var mı?
                    for ns, mods in _USE_COMPLETIONS.items():
                        for mod in mods:
                            fixes.append(CompletionItem(
                                f"use {mod}",
                                "fix",
                                f"'{sym}' için modül import et",
                                95
                            ))
                            break
            elif "@metal" in err and "number" in err:
                fixes.append(CompletionItem(
                    "u8",  "fix", "number yerine u8 kullan", 90))
                fixes.append(CompletionItem(
                    "u16", "fix", "number yerine u16 kullan", 85))
        return fixes[:5]
