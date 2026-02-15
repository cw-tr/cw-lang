"""
CW CompilerProfile — Faz 16
"CW bir insandır. Config, onun hangi dili konuştuğunu belirler."

Boş config → tam CW karakteri (Mukan).
Kısmi config → belirtilen özellikler override edilir, gerisi CW varsayılanı.
Tam config → farklı kültürde büyümüş ama aynı insan.

Taxonomik konum: FAMİLYA seviyesi — Çok-Hedefli Configurable Diller.

Author: Mukan Erkin TÖRÜK / cw.tr
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Optional
import json, os


# ── Enum'lar — her eksen için geçerli değerler ──────────────────────────────

class MemoryModel(Enum):
    BIT         = "bit"         # CW varsayılanı — bit-precise
    BYTE        = "byte"        # klasik C/Rust davranışı
    WORD        = "word"        # 32-bit hizalı, embedded
    CUSTOM      = "custom"      # aşağıdaki parametreler devreye girer

class PackStrategy(Enum):
    GREEDY      = "greedy"      # minimum bit kullan (CW varsayılanı)
    CONSERVATIVE= "conservative"# hizalamayı koru, boyutu koru
    NONE        = "none"        # paketleme yok, ham boyut

class BinaryFormat(Enum):
    CW_NATIVE   = "cw"          # CW varsayılanı — Orhun saf bit akışı
    ELF         = "elf"         # Linux — mevcut toolchain uyumu
    PE          = "pe"          # Windows PE
    RAW         = "raw"         # bare-metal, bootloader
    WASM        = "wasm"        # WebAssembly

class SeparatorMode(Enum):
    ESCAPE_FREE = "escape_free" # CW varsayılanı — Block Table ile
    FIXED_WIDTH = "fixed_width" # sabit genişlik, basit parser
    DELIMITER   = "delimiter"   # ayırıcı byte, eski format

class IntDefault(Enum):
    AUTO        = "auto"        # CW varsayılanı — değere göre min boyut
    I64         = "i64"         # klasik — her int 64 bit
    I32         = "i32"         # embedded için 32 bit
    U64         = "u64"         # işaretsiz 64
    EXPLICIT    = "explicit"    # her tip açıkça belirtilmeli

class OverflowBehavior(Enum):
    PANIC       = "panic"       # CW varsayılanı — güvenli
    WRAP        = "wrap"        # modüler aritmetik (blockchain)
    SATURATE    = "saturate"    # sinyaller için
    UNDEFINED   = "undefined"   # C/C++ uyumu (tehlikeli ama geçerli tercih)

class TypeInference(Enum):
    STRICT      = "strict"      # CW varsayılanı — metal/sys için
    LOOSE       = "loose"       # app için esnek
    EXPLICIT    = "explicit"    # her tip açık, çıkarım yok

class OptLevel(Enum):
    FULL        = "full"        # CW varsayılanı — tüm geçitler
    SIZE        = "size"        # binary boyutunu minimize (bootloader)
    SPEED       = "speed"       # inlining agresif, boyut önemsiz
    DEBUG       = "debug"       # optimizasyon yok, hata ayıklama tam
    NONE        = "none"        # ham IR, test için


# ── Alt-profil dataclass'ları ────────────────────────────────────────────────

@dataclass
class MemoryProfile:
    model:       MemoryModel    = MemoryModel.BIT
    alignment:   int            = 1        # bit cinsinden minimum (1 = tam bit-precise)
    pack:        PackStrategy   = PackStrategy.GREEDY
    custom_word: int            = 0        # CUSTOM modda temel sözcük boyutu (bit)

    def is_default(self) -> bool:
        return (self.model      == MemoryModel.BIT and
                self.alignment  == 1 and
                self.pack       == PackStrategy.GREEDY)


@dataclass
class BinaryProfile:
    format:    BinaryFormat     = BinaryFormat.CW_NATIVE
    separator: SeparatorMode    = SeparatorMode.ESCAPE_FREE
    compress:  bool             = False
    debug_info:bool             = False
    strip:     bool             = False

    def is_default(self) -> bool:
        return (self.format    == BinaryFormat.CW_NATIVE and
                self.separator == SeparatorMode.ESCAPE_FREE and
                not self.compress)


@dataclass
class TypeProfile:
    inference:   TypeInference  = TypeInference.STRICT
    int_default: IntDefault     = IntDefault.AUTO
    overflow:    OverflowBehavior = OverflowBehavior.PANIC
    null_safety: bool           = True
    strict_cast: bool           = True     # örtülü cast yok

    def is_default(self) -> bool:
        return (self.inference   == TypeInference.STRICT and
                self.int_default == IntDefault.AUTO and
                self.overflow    == OverflowBehavior.PANIC)


@dataclass
class OptimizerProfile:
    level:                OptLevel = OptLevel.FULL
    constant_folding:     bool     = True
    dead_code_elim:       bool     = True
    inlining:             bool     = True
    bit_packing:          bool     = True   # bitsel öntanım
    loop_unroll:          bool     = False  # varsayılan kapalı (boyut)

    def is_default(self) -> bool:
        return (self.level            == OptLevel.FULL and
                self.constant_folding == True and
                self.dead_code_elim   == True and
                self.bit_packing      == True)


@dataclass
class TargetProfile:
    arch:   str = "x86_64"
    os:     str = "linux"
    abi:    str = "sysv"     # sysv | win64 | none

    def is_default(self) -> bool:
        return self.arch == "x86_64" and self.os == "linux"


# ── Named Presets ────────────────────────────────────────────────────────────
# "hangi config'i seçeceğimi nasıl bileceğim?" sorusunun cevabı

PRESETS: dict[str, dict] = {

    # ── Tam CW karakteri — varsayılan ──────────────────────────────
    "default": {},   # boş = tam Mukan

    # ── Bootloader / bare-metal ──────────────────────────────────
    "bootloader": {
        "memory":    {"model": "bit", "alignment": 1, "pack": "greedy"},
        "binary":    {"format": "raw", "strip": True},
        "types":     {"overflow": "panic"},
        "optimizer": {"level": "size", "bit_packing": True, "loop_unroll": False},
        "target":    {"os": "none", "abi": "none"},
    },

    # ── Linux sistem programlama — C mühendisine tanıdık ─────────
    "linux-sys": {
        "memory":    {"model": "byte", "alignment": 8, "pack": "conservative"},
        "binary":    {"format": "elf"},
        "types":     {"int_default": "i64", "overflow": "wrap"},
        "optimizer": {"level": "full"},
        "target":    {"arch": "x86_64", "os": "linux", "abi": "sysv"},
    },

    # ── Windows sistem programlama ─────────────────────────────────
    "windows-sys": {
        "memory":    {"model": "byte", "alignment": 8, "pack": "conservative"},
        "binary":    {"format": "pe"},
        "types":     {"int_default": "i64"},
        "optimizer": {"level": "full"},
        "target":    {"arch": "x86_64", "os": "windows", "abi": "win64"},
    },

    # ── Blockchain / kriptografi ─────────────────────────────────
    "blockchain": {
        "memory":    {"model": "bit", "pack": "greedy"},
        "binary":    {"format": "cw", "separator": "escape_free"},
        "types":     {"int_default": "u64", "overflow": "wrap"},
        "optimizer": {"level": "speed", "bit_packing": True},
    },

    # ── WebAssembly ───────────────────────────────────────────────
    "wasm": {
        "memory":    {"model": "byte", "alignment": 8},
        "binary":    {"format": "wasm"},
        "types":     {"int_default": "i32", "overflow": "wrap"},
        "optimizer": {"level": "size"},
        "target":    {"arch": "wasm32", "os": "browser", "abi": "wasm"},
    },

    # ── Gömülü / RTOS ─────────────────────────────────────────────
    "embedded": {
        "memory":    {"model": "word", "alignment": 32, "pack": "conservative"},
        "binary":    {"format": "raw", "strip": True},
        "types":     {"int_default": "i32", "overflow": "saturate",
                      "inference": "explicit"},
        "optimizer": {"level": "size", "loop_unroll": False},
        "target":    {"os": "none"},
    },

    # ── AI / ML — model eğitimi ───────────────────────────────────
    "ml": {
        "memory":    {"model": "bit", "pack": "greedy"},
        "binary":    {"format": "cw"},
        "types":     {"int_default": "auto", "overflow": "saturate",
                      "inference": "loose"},
        "optimizer": {"level": "speed", "bit_packing": True,
                      "loop_unroll": True},
    },

    # ── Havacılık / DO-178C uyumu ────────────────────────────────
    "aerospace": {
        "memory":    {"model": "bit", "alignment": 8, "pack": "conservative"},
        "binary":    {"format": "elf", "debug_info": True},
        "types":     {"int_default": "explicit", "overflow": "panic",
                      "inference": "explicit", "strict_cast": True},
        "optimizer": {"level": "none",  # sertifikasyon: optimizasyon kapalı
                      "constant_folding": False,
                      "dead_code_elim": False,
                      "bit_packing": True},
    },

    # ── Debug / geliştirme ────────────────────────────────────────
    "debug": {
        "binary":    {"debug_info": True, "strip": False},
        "optimizer": {"level": "debug", "constant_folding": False,
                      "dead_code_elim": False, "inlining": False},
    },
}


# ── CompilerProfile — ana sınıf ──────────────────────────────────────────────

@dataclass
class CompilerProfile:
    """
    CW'nin 'kişilik belgesi'.
    Boş config → tam CW karakteri.
    Her alan override edilebilir — gerisi varsayılan kalır.
    """
    memory:    MemoryProfile    = field(default_factory=MemoryProfile)
    binary:    BinaryProfile    = field(default_factory=BinaryProfile)
    types:     TypeProfile      = field(default_factory=TypeProfile)
    optimizer: OptimizerProfile = field(default_factory=OptimizerProfile)
    target:    TargetProfile    = field(default_factory=TargetProfile)
    preset:    str              = "default"
    source:    str              = "<default>"  # config dosyası yolu

    # ── Fabrika metodları ──────────────────────────────────────────

    @classmethod
    def default(cls) -> "CompilerProfile":
        """Tam CW karakteri. Config yok = Mukan."""
        p = cls()
        p.source = "<default>"
        return p

    @classmethod
    def from_preset(cls, name: str) -> "CompilerProfile":
        """Named preset'ten profil oluştur."""
        if name not in PRESETS:
            raise ValueError(f"Bilinmeyen preset: '{name}'. "
                             f"Geçerliler: {list(PRESETS)}")
        p = cls.default()
        p.preset = name
        p._apply_dict(PRESETS[name])
        p.source = f"<preset:{name}>"
        return p

    @classmethod
    def from_file(cls, path: str) -> "CompilerProfile":
        """JSON config dosyasından profil oluştur."""
        if not os.path.exists(path):
            raise FileNotFoundError(f"Config dosyası bulunamadı: {path}")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        p = cls.default()
        # Preset varsa önce onu uygula, sonra dosyadaki override'lar
        if "preset" in data:
            preset_name = data.pop("preset")
            if preset_name in PRESETS:
                p._apply_dict(PRESETS[preset_name])
            p.preset = preset_name
        p._apply_dict(data)
        p.source = path
        return p

    @classmethod
    def from_dict(cls, data: dict) -> "CompilerProfile":
        """Dict'ten profil — test ve programatik kullanım için."""
        p = cls.default()
        p._apply_dict(data)
        p.source = "<dict>"
        return p

    # ── Override uygulama ──────────────────────────────────────────

    def _apply_dict(self, data: dict):
        """
        Dict'teki değerleri mevcut profile uygula.
        Belirtilmeyen alanlar varsayılan kalır — PHP default parametresi gibi.
        """
        if "memory" in data:
            self._apply_sub(self.memory, data["memory"], {
                "model":     (MemoryModel,    "model"),
                "alignment": (int,            "alignment"),
                "pack":      (PackStrategy,   "pack"),
                "custom_word":(int,           "custom_word"),
            })
        if "binary" in data:
            self._apply_sub(self.binary, data["binary"], {
                "format":    (BinaryFormat,   "format"),
                "separator": (SeparatorMode,  "separator"),
                "compress":  (bool,           "compress"),
                "debug_info":(bool,           "debug_info"),
                "strip":     (bool,           "strip"),
            })
        if "types" in data:
            self._apply_sub(self.types, data["types"], {
                "inference":  (TypeInference,    "inference"),
                "int_default":(IntDefault,        "int_default"),
                "overflow":   (OverflowBehavior,  "overflow"),
                "null_safety":(bool,              "null_safety"),
                "strict_cast":(bool,              "strict_cast"),
            })
        if "optimizer" in data:
            self._apply_sub(self.optimizer, data["optimizer"], {
                "level":             (OptLevel, "level"),
                "constant_folding":  (bool,     "constant_folding"),
                "dead_code_elim":    (bool,     "dead_code_elim"),
                "inlining":          (bool,     "inlining"),
                "bit_packing":       (bool,     "bit_packing"),
                "loop_unroll":       (bool,     "loop_unroll"),
            })
        if "target" in data:
            self._apply_sub(self.target, data["target"], {
                "arch": (str, "arch"),
                "os":   (str, "os"),
                "abi":  (str, "abi"),
            })

    @staticmethod
    def _apply_sub(obj, data: dict, schema: dict):
        """Alt-profile dict değerlerini tip-güvenli uygula."""
        for key, (typ, attr) in schema.items():
            if key in data:
                val = data[key]
                if isinstance(typ, type) and issubclass(typ, Enum):
                    val = typ(val)   # "bit" → MemoryModel.BIT
                elif typ == bool and isinstance(val, str):
                    val = val.lower() in ("true", "1", "yes")
                elif typ == int:
                    val = int(val)
                setattr(obj, attr, val)

    # ── Sorgulama API'si ───────────────────────────────────────────

    @property
    def is_default(self) -> bool:
        return (self.memory.is_default() and
                self.binary.is_default() and
                self.types.is_default() and
                self.optimizer.is_default())

    @property
    def is_bit_precise(self) -> bool:
        return self.memory.model == MemoryModel.BIT

    @property
    def is_bare_metal(self) -> bool:
        return self.target.os in ("none", "bare", "")

    @property
    def optimize_for_size(self) -> bool:
        return self.optimizer.level == OptLevel.SIZE

    @property
    def abi_compatible(self) -> str:
        """Hangi ABI'yi hedefliyoruz?"""
        if self.target.abi == "win64":  return "win64"
        if self.target.abi == "wasm":   return "wasm"
        if self.target.abi == "none":   return "none"
        return "sysv"

    # ── İnsan-okunabilir özet ─────────────────────────────────────

    def describe(self) -> str:
        lines = [f"CW CompilerProfile [{self.source}]"]
        if self.preset != "default":
            lines.append(f"  preset      : {self.preset}")
        lines.append(f"  memory      : {self.memory.model.value}"
                     f" / align={self.memory.alignment}bit"
                     f" / pack={self.memory.pack.value}")
        lines.append(f"  binary      : {self.binary.format.value}"
                     f" / sep={self.binary.separator.value}")
        lines.append(f"  types       : int={self.types.int_default.value}"
                     f" / overflow={self.types.overflow.value}"
                     f" / inference={self.types.inference.value}")
        lines.append(f"  optimizer   : {self.optimizer.level.value}"
                     f" / bits={self.optimizer.bit_packing}"
                     f" / dce={self.optimizer.dead_code_elim}")
        lines.append(f"  target      : {self.target.arch}"
                     f" / {self.target.os}"
                     f" / {self.target.abi}")
        if self.is_default:
            lines.append("  → Tam CW karakteri (varsayılan)")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        """Config'i tekrar dict'e dönüştür — kaydetmek için."""
        return {
            "preset": self.preset,
            "memory": {
                "model":      self.memory.model.value,
                "alignment":  self.memory.alignment,
                "pack":       self.memory.pack.value,
            },
            "binary": {
                "format":     self.binary.format.value,
                "separator":  self.binary.separator.value,
                "compress":   self.binary.compress,
                "debug_info": self.binary.debug_info,
                "strip":      self.binary.strip,
            },
            "types": {
                "inference":   self.types.inference.value,
                "int_default": self.types.int_default.value,
                "overflow":    self.types.overflow.value,
                "null_safety": self.types.null_safety,
                "strict_cast": self.types.strict_cast,
            },
            "optimizer": {
                "level":            self.optimizer.level.value,
                "constant_folding": self.optimizer.constant_folding,
                "dead_code_elim":   self.optimizer.dead_code_elim,
                "inlining":         self.optimizer.inlining,
                "bit_packing":      self.optimizer.bit_packing,
                "loop_unroll":      self.optimizer.loop_unroll,
            },
            "target": {
                "arch": self.target.arch,
                "os":   self.target.os,
                "abi":  self.target.abi,
            },
        }
