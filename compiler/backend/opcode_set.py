from __future__ import annotations
from typing import List, Dict, Optional, Any
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class OpcodeTemplate:
    mnemonic: str
    pattern: str  # e.g., "mov {dest}, {src}" or "add {0}, {1}"
    opcode_bytes: bytes = b""
    supports_vex: bool = False
    supports_evex: bool = False

class OpcodeSet(ABC):
    """
    Abstract Base Class for instruction sets (x86_64, ARM, etc.)
    Handles mapping mnemonics to physical opcodes and prefixes.
    """

    @abstractmethod
    def get_template(self, mnemonic: str) -> Optional[OpcodeTemplate]:
        """Retrieve the template for a given instruction mnemonic."""
        pass

    @abstractmethod
    def calculate_prefix(self, mnemonic: str, operands: List[Any]) -> bytes:
        """
        Calculate necessary instruction prefixes (VEX/EVEX for x86, etc.)
        based on operands and instruction type.
        """
        pass

    @abstractmethod
    def encode(self, mnemonic: str, operands: List[Any]) -> bytes:
        """Encode an instruction into its binary representation."""
        pass
