"""
PatternLearner — Kaynak Koddan Örüntü Çıkarma
Bir veya birden fazla .cws dosyasını analiz ederek
kullanım örüntülerini, sık yapılan hataları ve kod stilini öğrenir.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from collections import Counter
from typing import Optional
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


@dataclass
class CodePattern:
    name:        str
    frequency:   int   = 0
    examples:    list  = field(default_factory=list)
    confidence:  float = 0.0


@dataclass
class SourceProfile:
    """Bir kaynak dosyadan çıkarılan profil."""
    layer:         str
    fn_count:      int
    async_ratio:   float        # async fn / toplam fn
    avg_fn_length: float        # ortalama fonksiyon uzunluğu (satır)
    uses:          list[str]    # import edilen modüller
    top_calls:     list[str]    # en sık çağrılan fonksiyonlar
    has_classes:   bool
    has_structs:   bool
    bit_ops_count: int          # bitsel işlem sayısı
    complexity:    str          # "low" | "medium" | "high"


class PatternLearner:
    """
    .cws kaynak kodlarını analiz eder.
    AST üzerinde çalışır — ham metin analizi değil.
    """

    def __init__(self):
        self._corpus: list[SourceProfile] = []
        self._call_counter  = Counter()
        self._layer_counter = Counter()
        self._error_counter = Counter()

    def learn_from_source(self, source: str,
                          filename: str = "<unknown>") -> SourceProfile:
        """Tek bir kaynak dosyayı analiz et."""
        from compiler.lexer   import Lexer
        from compiler.parser  import Parser
        from compiler.ast_nodes import (FnDecl, ClassDecl, StructDecl,
                                         UseDecl, CallExpr, BinaryExpr)

        tokens = Lexer(source).tokenize()
        ast    = Parser(tokens).parse()
        layer  = ast.layer or "app"

        # AST'yi gezerek metrikleri topla
        fn_count = async_count = 0
        fn_lines = []
        uses     = []
        calls    = Counter()
        bit_ops  = 0
        has_cls  = has_str = False

        def walk(node):
            nonlocal async_count, bit_ops, has_cls, has_str
            if node is None: return
            t = type(node).__name__
            if t == "FnDecl":
                nonlocal fn_count
                fn_count += 1
                if getattr(node, "is_async", False):
                    async_count += 1
                if node.body:
                    fn_lines.append(
                        getattr(node.body, "line", 0) or 0
                    )
                for s in (getattr(node.body, "stmts", None) or []):
                    walk(s)
            elif t == "UseDecl":
                uses.append(getattr(node, "path", ""))
            elif t == "CallExpr":
                # CallExpr.callee = Identifier(name=...) veya direkt name
                callee = getattr(node, "callee", None)
                fn = ""
                if callee:
                    fn = getattr(callee, "name", "") or str(callee)
                fn = fn or getattr(node, "fn_name", "") or getattr(node, "name", "")
                if fn:
                    calls[fn] += 1
                    self._call_counter[fn] += 1
                for a in (getattr(node, "args", None) or []):
                    walk(a)
            elif t == "ExprStmt":
                # ExprStmt.expr içindeki ifadeyi de gez
                inner = getattr(node, "expr", None)
                if inner:
                    walk(inner)
            elif t == "ClassDecl":
                has_cls = True
            elif t == "StructDecl":
                has_str = True
            elif t == "BitSlice":
                bit_ops += 1
            # Genel çocuk gezme
            for attr in ("body", "stmts", "left", "right", "value",
                         "then_body", "else_body", "methods"):
                child = getattr(node, attr, None)
                if child is None: continue
                if isinstance(child, list):
                    for c in child:
                        if hasattr(c, "__class__"):
                            walk(c)
                elif hasattr(child, "__class__"):
                    walk(child)

        for stmt in ast.statements:
            walk(stmt)

        self._layer_counter[layer] += 1

        async_ratio = async_count / fn_count if fn_count > 0 else 0.0
        avg_len     = sum(fn_lines) / len(fn_lines) if fn_lines else 0.0
        top_calls   = [f for f, _ in calls.most_common(5)]

        # Karmaşıklık tahmini
        score = fn_count * 0.3 + bit_ops * 0.5 + (1 if has_cls else 0)
        complexity = "low" if score < 3 else ("high" if score > 10 else "medium")

        profile = SourceProfile(
            layer         = layer,
            fn_count      = fn_count,
            async_ratio   = async_ratio,
            avg_fn_length = avg_len,
            uses          = uses,
            top_calls     = top_calls,
            has_classes   = has_cls,
            has_structs   = has_str,
            bit_ops_count = bit_ops,
            complexity    = complexity,
        )
        self._corpus.append(profile)
        return profile

    def learn_from_errors(self, errors: list[str]):
        """Hataları sayaçlara ekle — örüntü tespiti için."""
        for e in errors:
            self._error_counter[e[:60]] += 1

    def most_common_errors(self, n: int = 5) -> list[tuple[str, int]]:
        return self._error_counter.most_common(n)

    def most_used_functions(self, n: int = 10) -> list[tuple[str, int]]:
        return self._call_counter.most_common(n)

    def corpus_summary(self) -> dict:
        """Tüm öğrenilen corpus'un özeti."""
        if not self._corpus:
            return {"status": "boş corpus"}
        layers      = Counter(p.layer for p in self._corpus)
        avg_fns     = sum(p.fn_count for p in self._corpus) / len(self._corpus)
        async_heavy = sum(1 for p in self._corpus if p.async_ratio > 0.5)
        bit_heavy   = sum(1 for p in self._corpus if p.bit_ops_count > 3)
        return {
            "dosya_sayisi":     len(self._corpus),
            "katmanlar":        dict(layers),
            "ort_fn_sayisi":    round(avg_fns, 1),
            "async_agir":       async_heavy,
            "bitsel_agir":      bit_heavy,
            "top_fonksiyonlar": self.most_used_functions(5),
            "top_hatalar":      self.most_common_errors(3),
        }
