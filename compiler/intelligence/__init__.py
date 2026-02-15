"""
CW Language Intelligence — Faz 17
CW'nin "beyni": öğrenen, tahmin eden, öneri üreten sistem.

MVP kapsamı:
  1. DiagnosticEngine  — hataları sınıflandır, çözüm öner
  2. PatternLearner    — kaynak koddan örüntü çıkar
  3. ProfileAdvisor    — koda bakarak en iyi profil öner
  4. SmartCompletion   — eksik kodu tamamla

"Nasıl olur?" — kural tabanlı + istatistiksel hibrit.
Şu an: kural tabanlı (ML altyapısı hazır, veri gelince öğrenir).
"""
from .diagnostic   import DiagnosticEngine
from .pattern      import PatternLearner
from .advisor      import ProfileAdvisor
from .completion   import SmartCompletion
