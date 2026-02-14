"""
CW Language Type System — Phase 4
Part of the CyberWorld (CW) compiler pipeline.

Pipeline: Lexer → Parser → Semantic → TypeSystem → IR → Optimizer → Backend

CW's most unique feature: every type is a class.
Users can define their own types by extending the abstract Tip base.

Architecture:
    Tip (abstract)
    ├── Sayi (abstract)
    │   ├── EsnekSayi      [app]         — any number, compiler calculates size
    │   ├── PositifSayi    [app, sys]    — must be > 0
    │   ├── TekBasamak     [app,sys,metal]— 0..9 exactly, 4 bits
    │   ├── U8/U16/U32/U64 [metal,sys]   — precise, fixed size
    │   └── I8/I16/I32/I64 [metal,sys]   — precise signed, fixed size
    ├── Metin (abstract)
    │   ├── EsnekMetin     [app]         — dynamic string
    │   └── TekKarakter    [all]         — single char, 8 bits
    ├── Bool               [all]         — 1 bit
    ├── HataTip (abstract)               — error types
    │   ├── DosyaHatasi
    │   ├── TipHatasi
    │   └── ... (user-defined)
    └── AnyTip             [app]         — accepts everything (compiler warns)

Key methods on every Tip:
    dogrula(value)  → bool     Does this value satisfy the type's rules?
    boyut()         → int      Fixed bit size, or -1 for compiler-calculated
    katmanlar       → list     Which layers allow this type

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
from typing import Optional, Any


# ---------------------------------------------------------------------------
# Abstract base: Tip
# ---------------------------------------------------------------------------

class Tip:
    """
    Abstract base for all CW types.
    Every type — built-in or user-defined — extends this class.
    """

    # Subclasses set these class attributes
    isim:     str        = "Tip"       # type name
    katmanlar: list[str] = ["app", "sys", "metal"]  # allowed layers
    aciklama: str        = ""          # human-readable description

    def dogrula(self, deger: Any) -> bool:
        """Return True if deger is a valid value for this type."""
        raise NotImplementedError(f"{self.__class__.__name__}.dogrula() not implemented")

    def boyut(self) -> int:
        """
        Return fixed bit size, or -1 if the compiler should calculate
        the minimum bits needed from actual assigned values.
        """
        raise NotImplementedError(f"{self.__class__.__name__}.boyut() not implemented")

    def donustur(self, deger: Any, hedef: "Tip") -> Any:
        """Convert deger to hedef type. Raises TypeError if impossible."""
        raise TypeError(f"Cannot convert {self.isim} to {hedef.isim}")

    def izin_var_mi(self, katman: Optional[str]) -> bool:
        """Is this type usable in the given layer?"""
        if katman is None:
            return True
        return katman in self.katmanlar

    def __repr__(self):
        return f"<Tip:{self.isim}>"


# ---------------------------------------------------------------------------
# Sayi family
# ---------------------------------------------------------------------------

class Sayi(Tip):
    """Abstract: all numeric types."""
    isim      = "Sayi"
    katmanlar = ["app", "sys", "metal"]

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, (int, float))

    def boyut(self) -> int:
        return -1  # subclasses override for fixed sizes


class EsnekSayi(Sayi):
    """
    Any number. Compiler calculates minimum bit size from actual usage.
    Only in @app — too flexible for lower layers.
    """
    isim      = "number"
    katmanlar = ["app"]
    aciklama  = "Any numeric value. Compiler determines bit size automatically."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, (int, float))

    def boyut(self) -> int:
        return -1   # compiler calculates


class EsnekOndalik(Sayi):
    """Decimal (floating point). @app only."""
    isim      = "decimal"
    katmanlar = ["app"]
    aciklama  = "Floating point number. Compiler determines precision."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, float) or (isinstance(deger, int))

    def boyut(self) -> int:
        return -1


class PositifSayi(Sayi):
    """Must be > 0. @app and @sys."""
    isim      = "PositifSayi"
    katmanlar = ["app", "sys"]
    aciklama  = "Positive number (> 0)."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, (int, float)) and deger > 0

    def boyut(self) -> int:
        return -1


class TekBasamak(Sayi):
    """Single digit: 0..9. Fixed 4 bits. All layers."""
    isim      = "TekBasamak"
    katmanlar = ["app", "sys", "metal"]
    aciklama  = "Single decimal digit (0-9). Always 4 bits."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, int) and 0 <= deger <= 9

    def boyut(self) -> int:
        return 4   # 4 bits exactly: 0000..1001


# Precise numeric types — fixed size, all layers

class _PreciseInt(Sayi):
    """Base for u8/u16/u32/u64/i8/i16/i32/i64."""
    _bits:   int  = 8
    _signed: bool = False
    katmanlar     = ["app", "sys", "metal"]

    def dogrula(self, deger: Any) -> bool:
        if not isinstance(deger, int): return False
        if self._signed:
            lo = -(1 << (self._bits - 1))
            hi =  (1 << (self._bits - 1)) - 1
        else:
            lo, hi = 0, (1 << self._bits) - 1
        return lo <= deger <= hi

    def boyut(self) -> int:
        return self._bits


class U8(_PreciseInt):
    isim = "u8";  _bits = 8;  _signed = False
class U16(_PreciseInt):
    isim = "u16"; _bits = 16; _signed = False
class U32(_PreciseInt):
    isim = "u32"; _bits = 32; _signed = False
class U64(_PreciseInt):
    isim = "u64"; _bits = 64; _signed = False
class I8(_PreciseInt):
    isim = "i8";  _bits = 8;  _signed = True
class I16(_PreciseInt):
    isim = "i16"; _bits = 16; _signed = True
class I32(_PreciseInt):
    isim = "i32"; _bits = 32; _signed = True
class I64(_PreciseInt):
    isim = "i64"; _bits = 64; _signed = True


class _PreciseFloat(Sayi):
    """Base for f32/f64."""
    _bits: int    = 32
    katmanlar     = ["app", "sys", "metal"]

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, (int, float))

    def boyut(self) -> int:
        return self._bits


class F32(_PreciseFloat):
    isim = "f32"; _bits = 32
class F64(_PreciseFloat):
    isim = "f64"; _bits = 64


# ---------------------------------------------------------------------------
# Metin family
# ---------------------------------------------------------------------------

class Metin(Tip):
    """Abstract: all text types."""
    isim      = "Metin"
    katmanlar = ["app", "sys", "metal"]

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, str)

    def boyut(self) -> int:
        return -1


class EsnekMetin(Metin):
    """Dynamic string. @app only."""
    isim      = "alpha"
    katmanlar = ["app"]
    aciklama  = "Dynamic text. Compiler determines storage size."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, str)

    def boyut(self) -> int:
        return -1


class EsnekAlnum(Metin):
    """Alphanumeric mixed. @app only."""
    isim      = "alnum"
    katmanlar = ["app"]
    aciklama  = "Alphanumeric text (letters + digits)."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, str) and all(c.isalnum() for c in deger)

    def boyut(self) -> int:
        return -1


class TekKarakter(Metin):
    """Single character. Fixed 8 bits. All layers."""
    isim      = "TekKarakter"
    katmanlar = ["app", "sys", "metal"]
    aciklama  = "Single character. Always 8 bits."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, str) and len(deger) == 1

    def boyut(self) -> int:
        return 8


# ---------------------------------------------------------------------------
# Bool
# ---------------------------------------------------------------------------

class BoolTip(Tip):
    """Boolean. 1 bit. All layers."""
    isim      = "bool"
    katmanlar = ["app", "sys", "metal"]
    aciklama  = "Boolean value (true/false). Always 1 bit."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, bool)

    def boyut(self) -> int:
        return 1


# ---------------------------------------------------------------------------
# Error types — Hata is itself a Tip
# ---------------------------------------------------------------------------

class HataTip(Tip):
    """Abstract base for all error types."""
    isim      = "Hata"
    katmanlar = ["app", "sys", "metal"]
    aciklama  = "Base error type. Extend to define custom errors."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, Exception)

    def boyut(self) -> int:
        return -1


class DosyaHatasi(HataTip):
    isim     = "DosyaHatasi"
    aciklama = "File system error."

class TipHatasi(HataTip):
    isim     = "TipHatasi"
    aciklama = "Type mismatch error."

class ArizaTip(HataTip):
    isim     = "Ariza"
    aciklama = "General runtime error."


# ---------------------------------------------------------------------------
# AnyTip — escape hatch
# ---------------------------------------------------------------------------

class AnyTip(Tip):
    """
    Accepts any value. @app only.
    Compiler emits a warning when used — encourages explicit types.
    """
    isim      = "any"
    katmanlar = ["app"]
    aciklama  = "Accepts any value. Use sparingly — compiler will warn."

    def dogrula(self, deger: Any) -> bool:
        return True   # always valid

    def boyut(self) -> int:
        return -1


# ---------------------------------------------------------------------------
# Byte
# ---------------------------------------------------------------------------

class ByteTip(Tip):
    """8-bit byte. Shorthand for u8. All layers."""
    isim      = "byte"
    katmanlar = ["app", "sys", "metal"]
    aciklama  = "8-bit byte. Equivalent to u8."

    def dogrula(self, deger: Any) -> bool:
        return isinstance(deger, int) and 0 <= deger <= 255

    def boyut(self) -> int:
        return 8


# ---------------------------------------------------------------------------
# Bit size calculator
# ---------------------------------------------------------------------------

class BitHesaplama:
    """
    Determines the minimum number of bits needed to store a set of values.
    Used by the optimizer (Phase 6) for bit-packing.

    This is the core of CW's "bit surgery" feature:
    when boyut() == -1, the compiler reads ALL assigned values
    and allocates the exact minimum bits needed.
    """

    @staticmethod
    def minimum_bit(degerler: list) -> int:
        """
        Given a list of values assigned to a variable over its lifetime,
        return the minimum bit count needed to represent all of them.

        Examples:
            [5]          → 3 bits  (101)
            [5, 200]     → 8 bits  (11001000)
            [5, 99999]   → 32 bits (next power of 2 above 17)
            [3.14]       → 32 bits (f32 minimum for floats)
        """
        if not degerler:
            return 8  # default minimum

        has_float   = any(isinstance(v, float) for v in degerler)
        has_negative = any(isinstance(v, (int, float)) and v < 0 for v in degerler)

        if has_float:
            return 64  # f64 for any float

        int_vals = [v for v in degerler if isinstance(v, (int, float))]
        if not int_vals:
            return 8

        maks = max(abs(v) for v in int_vals)

        if has_negative:
            # Signed integer — need extra bit for sign
            return BitHesaplama._sonraki_kuvvet(int(maks).bit_length() + 1)
        else:
            return BitHesaplama._sonraki_kuvvet(int(maks).bit_length())

    @staticmethod
    def _sonraki_kuvvet(bit_sayisi: int) -> int:
        """Round up to next standard size: 1, 8, 16, 32, 64."""
        if bit_sayisi <= 1:  return 1
        if bit_sayisi <= 8:  return 8
        if bit_sayisi <= 16: return 16
        if bit_sayisi <= 32: return 32
        return 64


# ---------------------------------------------------------------------------
# Type Registry
# ---------------------------------------------------------------------------

class TipKayit:
    """
    Global registry of all known types.
    Built-in types are registered at startup.
    User-defined types are registered when their class definition is analyzed.
    """

    def __init__(self):
        self._tipler: dict[str, Tip] = {}
        self._kaydet_varsayilanlar()

    def _kaydet_varsayilanlar(self):
        """Register all built-in types."""
        built_ins = [
            # Numeric
            EsnekSayi(), EsnekOndalik(), PositifSayi(), TekBasamak(),
            U8(), U16(), U32(), U64(),
            I8(), I16(), I32(), I64(),
            F32(), F64(),
            # Text
            EsnekMetin(), EsnekAlnum(), TekKarakter(),
            # Other
            BoolTip(), ByteTip(), AnyTip(),
            # Errors
            HataTip(), DosyaHatasi(), TipHatasi(), ArizaTip(),
        ]
        for tip in built_ins:
            self._tipler[tip.isim] = tip

    def kaydet(self, tip: Tip):
        """Register a user-defined type."""
        self._tipler[tip.isim] = tip

    def bul(self, isim: str) -> Optional[Tip]:
        """Look up a type by name."""
        return self._tipler.get(isim)

    def dogrula(self, tip_isim: str, deger: Any) -> bool:
        """Validate a value against a named type."""
        tip = self.bul(tip_isim)
        if tip is None:
            raise TypeError(f"Unknown type: {tip_isim!r}")
        return tip.dogrula(deger)

    def boyut_hesapla(self, tip_isim: str, degerler: list) -> int:
        """
        Calculate bit size for a variable of the given type.
        If boyut() == -1, uses BitHesaplama to find minimum bits.
        """
        tip = self.bul(tip_isim)
        if tip is None:
            return 32  # safe default
        sabit = tip.boyut()
        if sabit != -1:
            return sabit
        return BitHesaplama.minimum_bit(degerler)

    def katman_izni(self, tip_isim: str, katman: Optional[str]) -> bool:
        """Check if type is allowed in the given layer."""
        tip = self.bul(tip_isim)
        if tip is None:
            return True  # unknown types pass through (caught by semantic)
        return tip.izin_var_mi(katman)

    def liste(self) -> list[str]:
        """Return all registered type names."""
        return sorted(self._tipler.keys())


# ---------------------------------------------------------------------------
# Global registry instance
# ---------------------------------------------------------------------------

KAYIT = TipKayit()
