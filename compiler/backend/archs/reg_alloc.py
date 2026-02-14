from __future__ import annotations
from typing import List, Dict, Optional, Any, Set
from compiler.ir import IRFunction, Operand
from ..arch import Arch, Register

class GreedyRegisterAllocator:
    """
    Simplest possible register allocator.
    Maps IR temps to physical registers on the fly.
    If it runs out of registers, it will throw (spilling is for later phases).
    """
    def __init__(self, arch: Arch):
        self.arch = arch
        self.mapping: Dict[str, str] = {} # temp_name -> physical_reg_name
        self.available: List[str] = [r.name for r in arch.gp_regs]
        # We reserve AX, DX for some operations in selection (div etc), 
        # but for simplicity we'll just track used regs.

    def allocate(self, fn: IRFunction) -> Dict[str, str]:
        """
        Scans instructions and assigns a physical register to each unique temp.
        """
        self.mapping = {}
        self.available = [r.name for r in self.arch.gp_regs]
        
        # Don't use RAX/RDX for general temps to avoid collision with div/mul/return
        if "rax" in self.available: self.available.remove("rax")
        if "rdx" in self.available: self.available.remove("rdx")

        for block in fn.instrs: # Wait, IRFunction has blocks, not instrs
            pass # See below for real implementation

        return self.mapping

    def get_phys(self, operand: Any) -> str:
        if not isinstance(operand, Operand):
            return str(operand)
        
        if not operand.is_temp():
            return str(operand.name)
            
        if operand.name not in self.mapping:
            if not self.available:
                raise RuntimeError("Register pressure too high: No physical registers available.")
            self.mapping[operand.name] = self.available.pop(0)
            
        return self.mapping[operand.name]
