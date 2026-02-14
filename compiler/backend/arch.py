from __future__ import annotations
from typing import List, Dict, Optional, Any
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto

from compiler.ir import IRModule, IRFunction, Instr, Operand

class RegisterKind(Enum):
    GENERAL_PURPOSE = auto()
    FLOATING_POINT = auto()
    VECTOR = auto()
    SPECIAL = auto()

@dataclass
class Register:
    name: str
    kind: RegisterKind
    size_bits: int
    id: int
    aliases: List[str] = field(default_factory=list)
    is_reserved: bool = False

    def __repr__(self):
        return f"Reg({self.name}, {self.size_bits}b)"

class Arch(ABC):
    """
    Abstract Base Class for CPU Architectures (x86_64, ARM64, etc.)
    Responsible for instruction selection, register allocation, 
    and assembly generation.
    """
    
    def __init__(self):
        self.registers: List[Register] = self._init_registers()
        self.gp_regs = [r for r in self.registers if r.kind == RegisterKind.GENERAL_PURPOSE and not r.is_reserved]
        
    @abstractmethod
    def _init_registers(self) -> List[Register]:
        """Initialize the machine registers."""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Architecture name (e.g., 'x86_64')."""
        pass

    @property
    @abstractmethod
    def word_size(self) -> int:
        """Native word size in bits (e.g., 64)."""
        pass

    @abstractmethod
    def select_instructions(self, ir_module: IRModule) -> Any:
        """
        Translate IR instructions into machine-specific instructions/opcodes.
        This is the core of code generation.
        """
        pass

    @abstractmethod
    def allocate_registers(self, fn: IRFunction):
        """
        Assign physical registers to virtual registers (temp operands).
        Usually implemented using Graph Coloring or Linear Scan.
        """
        pass

    @abstractmethod
    def gen_prologue(self, fn: IRFunction) -> List[str]:
        """Generate function entry code (stack setup, reg saving)."""
        pass

    @abstractmethod
    def gen_epilogue(self, fn: IRFunction) -> List[str]:
        """Generate function exit code (stack cleanup, reg restoring)."""
        pass

    def emit_assembly(self, ir_module: IRModule) -> str:
        """Higher level entry point to generate an assembly file string."""
        # Generic flow: Select -> Allocate -> Format
        # Concrete architectures will likely override this or call sub-methods.
        return f"; Assembly generated for {self.name}\n"
