"""
CW Binary Emitter — Phase 9
Implements CW_BINARY_SPEC v1.0

Escape-Free Framing:
  - Body contains ZERO markers or separators
  - All block boundaries live in the Block Table
  - Body is a pure bit stream: exactly 1 bit per bit of data

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
import struct, zlib
from typing import Optional
from dataclasses import dataclass, field

from compiler.ir import (
    IRModule, IRFunction, BasicBlock,
    BinOp, UnOp, LoadConst, Assign, Call, Ret,
    Jump, Branch, Alloc, Load, Store, BitSlice, Instr,
)
from compiler.type_system import KAYIT


# ---------------------------------------------------------------------------
# Constants — CW_BINARY_SPEC
# ---------------------------------------------------------------------------

MAGIC     = b"CW"
MAGIC_END = b"WC\r\n"
VERSION   = 0x01

FLAG_LAYER_SHIFT = 6
FLAG_STRIPE      = 0x20
LAYER_METAL, LAYER_SYS, LAYER_APP = 0b00, 0b01, 0b10

BT_FUNCTION, BT_GLOBAL, BT_CONST = 0x01, 0x02, 0x03
BT_LOOP, BT_BRANCH, BT_CATCH     = 0x04, 0x05, 0x06
BT_ENTRY                          = 0xFF


# ---------------------------------------------------------------------------
# BitStream
# ---------------------------------------------------------------------------

class BitStream:
    """Pure bit-level writer — no alignment, no padding mid-stream."""

    def __init__(self):
        self._buf        = bytearray()
        self._cur_byte   = 0
        self._bit_offset = 0

    def write_bits(self, value: int, n_bits: int):
        if n_bits <= 0: return
        value &= (1 << n_bits) - 1
        for i in range(n_bits - 1, -1, -1):
            bit = (value >> i) & 1
            self._cur_byte = (self._cur_byte << 1) | bit
            self._bit_offset += 1
            if self._bit_offset == 8:
                self._buf.append(self._cur_byte)
                self._cur_byte = self._bit_offset = 0

    def write_bool(self, value: bool):
        self.write_bits(1 if value else 0, 1)

    def write_string(self, s: str):
        enc = s.encode("utf-8")
        self.write_bits(len(enc), 16)
        for b in enc:
            self.write_bits(b, 8)

    @property
    def bit_position(self) -> int:
        return len(self._buf) * 8 + self._bit_offset

    def get_bytes(self) -> bytes:
        """Non-destructive snapshot — safe mid-stream. (Antigravity pattern)"""
        import copy
        return copy.copy(self).flush()

    def flush(self) -> bytes:
        """Finalize: pad last partial byte, reset state."""
        if self._bit_offset > 0:
            self._cur_byte <<= (8 - self._bit_offset)
            self._buf.append(self._cur_byte)
            self._cur_byte = self._bit_offset = 0
        return bytes(self._buf)


# ---------------------------------------------------------------------------
# BitReader
# ---------------------------------------------------------------------------

class BitReader:
    """Reads back what BitStream wrote — used for round-trip verification."""

    def __init__(self, data: bytes):
        self._data       = data
        self._byte_pos   = 0
        self._bit_offset = 0

    @property
    def bit_position(self) -> int:
        return self._byte_pos * 8 + self._bit_offset

    def read_bits(self, n_bits: int) -> int:
        result = 0
        for _ in range(n_bits):
            if self._byte_pos >= len(self._data):
                raise EOFError("BitReader: unexpected end of stream")
            bit = (self._data[self._byte_pos] >> (7 - self._bit_offset)) & 1
            result = (result << 1) | bit
            self._bit_offset += 1
            if self._bit_offset == 8:
                self._bit_offset = 0
                self._byte_pos  += 1
        return result

    def read_bool(self) -> bool:
        return bool(self.read_bits(1))

    def read_string(self) -> str:
        length = self.read_bits(16)
        return bytes(self.read_bits(8) for _ in range(length)).decode("utf-8")

    def seek_bit(self, bit_offset: int):
        """Jump to absolute bit position. (seek_bit = Antigravity alias)"""
        self._byte_pos   = bit_offset // 8
        self._bit_offset = bit_offset % 8

    def skip_to_bit(self, bit_offset: int):
        """Alias for seek_bit."""
        self.seek_bit(bit_offset)


# ---------------------------------------------------------------------------
# BlockEntry
# ---------------------------------------------------------------------------

@dataclass
class BlockEntry:
    """One 10-byte row in the Block Table — CW_BINARY_SPEC §5."""
    bit_offset: int
    bit_length: int
    block_type: int
    name:       str = ""

    def to_bytes(self) -> bytes:
        return struct.pack("<IIBB", self.bit_offset, self.bit_length,
                           self.block_type, 0x00)

    @staticmethod
    def from_bytes(data: bytes) -> "BlockEntry":
        bo, bl, bt, _ = struct.unpack("<IIBB", data[:10])
        return BlockEntry(bo, bl, bt)


# ---------------------------------------------------------------------------
# CWEmitter
# ---------------------------------------------------------------------------

_OP_MAP   = {"add":0,"sub":1,"mul":2,"div":3,"mod":4,"eq":5,"neq":6,
             "lt":7,"gt":8,"lte":9,"gte":10,"and":11,"or":12,
             "band":13,"bor":14,"xor":15}
_UNOP_MAP = {"neg":0,"not":1,"bnot":2}


class CWEmitter:
    """IRModule → .cw binary, implementing CW_BINARY_SPEC v1.0."""

    def __init__(self, layer: Optional[str] = None, stripe_mode: bool = False):
        self.layer       = layer
        self.stripe_mode = stripe_mode
        self._body       = BitStream()
        self._blocks:    list[BlockEntry] = []
        self._entry_bit: int = 0

    def emit(self, module: IRModule) -> bytes:
        self.layer = module.layer or self.layer
        for name, typ, value in module.globals:
            self._emit_global(name, typ, value)
        for fn in module.functions:
            self._emit_function(fn)
        return self._assemble()

    # --- globals ---

    def _emit_global(self, name: str, typ: str, value: str):
        start = self._body.bit_position
        bits  = KAYIT.boyut_hesapla(typ, [self._parse_val(value)])
        self._write_value(value, typ, bits)
        length = self._body.bit_position - start
        bt = BT_CONST if typ in ("decimal","f32","f64") else BT_GLOBAL
        self._blocks.append(BlockEntry(start, length, bt, name))

    # --- functions ---

    def _emit_function(self, fn: IRFunction):
        start = self._body.bit_position
        is_entry = fn.name in ("main", "entry", "_start")
        if is_entry:
            self._entry_bit = start
        for block in fn.blocks:
            for instr in block.instrs:
                self._emit_instr(instr)
        length = self._body.bit_position - start
        self._blocks.append(
            BlockEntry(start, length, BT_ENTRY if is_entry else BT_FUNCTION, fn.name)
        )

    # --- instructions ---

    def _emit_instr(self, instr: Instr):
        if isinstance(instr, LoadConst):
            self._body.write_bits(0x1, 4)
            bits = KAYIT.boyut_hesapla(instr.dest.cw_type, [self._parse_val(instr.value)])
            self._write_value(instr.value, instr.dest.cw_type, bits)
        elif isinstance(instr, BinOp):
            self._body.write_bits(0x2, 4)
            self._body.write_bits(_OP_MAP.get(instr.op, 0), 4)
        elif isinstance(instr, UnOp):
            self._body.write_bits(0x3, 4)
            self._body.write_bits(_UNOP_MAP.get(instr.op, 0), 4)
        elif isinstance(instr, Ret):
            self._body.write_bits(0x4, 4)
            self._body.write_bool(instr.value is not None)
        elif isinstance(instr, Jump):
            self._body.write_bits(0x5, 4)
        elif isinstance(instr, Branch):
            self._body.write_bits(0x6, 4)
        elif isinstance(instr, Call):
            self._body.write_bits(0x7, 4)
            self._body.write_bits(min(len(instr.args), 15), 4)
        elif isinstance(instr, Alloc):
            self._body.write_bits(0x8, 4)
            self._body.write_bits(instr.size, 8)
            self._body.write_bool(instr.on_heap)
        elif isinstance(instr, Load):
            self._body.write_bits(0x9, 4)
        elif isinstance(instr, Store):
            self._body.write_bits(0xA, 4)
        elif isinstance(instr, BitSlice):
            self._body.write_bits(0xB, 4)
            self._body.write_bits(instr.start,  6)
            self._body.write_bits(instr.length, 6)
        elif isinstance(instr, Assign):
            self._body.write_bits(0xC, 4)

    # --- value encoding ---

    def _write_value(self, value_str: str, typ: str, bits: int):
        if typ == "alpha":
            self._body.write_string(value_str.strip('"'))
            return
        if typ == "bool":
            self._body.write_bool(value_str == "true")
            return
        try:
            raw = value_str.replace("_", "").strip('"')
            if "." in raw:
                v = float(raw)
                packed = struct.pack("<f" if bits <= 32 else "<d", v)
                for byte in packed:
                    self._body.write_bits(byte, 8)
            elif raw.startswith("0x"):
                self._body.write_bits(int(raw, 16), bits)
            elif raw.startswith("0b"):
                self._body.write_bits(int(raw, 2), bits)
            else:
                self._body.write_bits(int(raw), bits)
        except (ValueError, struct.error):
            self._body.write_bits(0, max(bits, 1))

    def _parse_val(self, value_str: str):
        raw = value_str.strip('"').replace("_", "")
        try:
            if "." in raw:          return float(raw)
            if raw.startswith("0x"): return int(raw, 16)
            if raw.startswith("0b"): return int(raw, 2)
            if raw in ("true","false"): return int(raw == "true")
            return int(raw)
        except ValueError:
            return 0

    # --- assemble ---

    def _assemble(self) -> bytes:
        body = self._body.flush()
        layer_bits = {"metal": LAYER_METAL, "sys": LAYER_SYS}.get(
            self.layer or "app", LAYER_APP)
        flags = (layer_bits << FLAG_LAYER_SHIFT)
        if self.stripe_mode:
            flags |= FLAG_STRIPE

        header_core = struct.pack("<2sBBHI",
                                  MAGIC, VERSION, flags,
                                  len(self._blocks), self._entry_bit)
        crc_hdr = zlib.crc32(header_core) & 0xFFFF
        header  = header_core + struct.pack("<H", crc_hdr)

        block_table = b"".join(b.to_bytes() for b in self._blocks)
        crc_body    = zlib.crc32(body) & 0xFFFFFFFF
        footer      = struct.pack("<I", crc_body) + MAGIC_END

        return header + block_table + body + footer


# ---------------------------------------------------------------------------
# CWReader
# ---------------------------------------------------------------------------

class CWReader:
    """Reads and verifies a .cw binary file."""

    def __init__(self, data: bytes):
        self._data        = data
        self.valid        = False
        self.version:  int = 0
        self.flags:    int = 0
        self.layer:    str = "app"
        self.n_blocks: int = 0
        self.entry_bit:int = 0
        self.blocks:   list[BlockEntry] = []
        self._body_bytes: bytes = b""
        self._parse()

    def _parse(self):
        if len(self._data) < 12:                return
        if self._data[0:2] != MAGIC:            return

        self.version  = self._data[2]
        self.flags    = self._data[3]
        self.n_blocks, self.entry_bit = struct.unpack("<HI", self._data[4:10])

        stored_crc = struct.unpack("<H", self._data[10:12])[0]
        if (zlib.crc32(self._data[0:10]) & 0xFFFF) != stored_crc: return

        layer_bits = (self.flags >> FLAG_LAYER_SHIFT) & 0x03
        self.layer = ["metal","sys","app","app"][layer_bits]

        bt_end = 12 + self.n_blocks * 10
        for i in range(self.n_blocks):
            off = 12 + i * 10
            self.blocks.append(BlockEntry.from_bytes(self._data[off:off+10]))

        self._body_bytes = self._data[bt_end:-8]

        stored_bcrc = struct.unpack("<I", self._data[-8:-4])[0]
        if (zlib.crc32(self._body_bytes) & 0xFFFFFFFF) != stored_bcrc: return
        if self._data[-4:] != MAGIC_END: return

        self.valid = True

    def body_reader(self, bit_offset: int = 0) -> BitReader:
        r = BitReader(self._body_bytes)
        r.skip_to_bit(bit_offset)
        return r

    def read_block(self, block: BlockEntry) -> BitReader:
        return self.body_reader(block.bit_offset)
