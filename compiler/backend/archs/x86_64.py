from __future__ import annotations
from typing import List, Dict, Optional, Any
from ..arch import Arch, Register, RegisterKind
from compiler.ir import IRModule, IRFunction
from .x86_emitter import InstructionSelector, X86_64Emitter
from .targets import LinuxX64 # Default for now

class X86_64Arch(Arch):
    """
    x86_64 Architecture Implementation.
    Uses Intel syntax and standard x64 register set.
    """
    def __init__(self, target: Any = None, profile=None):
        super().__init__()
        self.profile = profile   # CompilerProfile — None = CW varsayılanı
        # Profile'dan hedef belirle
        if profile is not None and target is None:
            from compiler.profile import BinaryFormat
            if profile.target.os == "windows":
                from compiler.backend.targets.windows_x64 import WindowsX64
                target = WindowsX64()
            # diğer hedefler ilerleyen fazlarda
        self.target = target or LinuxX64()

    @property
    def name(self) -> str:
        return "x86_64"

    @property
    def word_size(self) -> int:
        return 64

    def _init_registers(self) -> List[Register]:
        """
        Initialize the 16 general-purpose registers of x86_64.
        """
        regs = []
        # General Purpose Registers (64-bit)
        gp_names = ["rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp", 
                    "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"]
        
        for i, name in enumerate(gp_names):
            kind = RegisterKind.GENERAL_PURPOSE
            is_reserved = False
            
            # RSP and RBP are typically reserved for stack management
            if name in ["rsp", "rbp"]:
                kind = RegisterKind.SPECIAL
                is_reserved = True
            
            regs.append(Register(
                name=name,
                kind=kind,
                size_bits=64,
                id=i,
                is_reserved=is_reserved
            ))
            
        return regs

    def select_instructions(self, ir_module: IRModule) -> Dict[str, List[Any]]:
        selector = InstructionSelector(self, self.target)
        results = {}
        for fn in ir_module.functions:
            results[fn.name] = selector.select(fn)
        return results

    def allocate_registers(self, fn: IRFunction):
        # Placeholder for now, simple register allocation
        pass

    def gen_prologue(self, fn: IRFunction) -> List[str]:
        """Standard x64 prologue."""
        return [
            "push rbp",
            "mov rbp, rsp"
        ]

    def gen_epilogue(self, fn: IRFunction) -> List[str]:
        """Standard x64 epilogue."""
        return [
            "mov rsp, rbp",
            "pop rbp",
            "ret"
        ]

    def emit_assembly(self, ir_module: IRModule) -> str:
        emitter  = X86_64Emitter(self, self.target)
        selector = InstructionSelector(self, self.target)
        results  = {}
        for fn in ir_module.functions:
            results[fn.name] = selector.select(fn)
        # String pool'u emitter'a aktar
        emitter._shared_pool = selector.string_pool
        return emitter.emit(results)
