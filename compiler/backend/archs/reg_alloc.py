"""
CW Register Allocator — Greedy (Linear Scan)
Part of the CW Backend, Phase 7.

Assigns IR temporaries (%0, %1 ...) to physical x86_64 registers.
Uses linear scan — fast, good enough for Phase 7.
Spilling to stack when registers run out.

Author: Mukan Erkin TÖRÜK / cw.tr
License: CyberWorld Core License (CCL) v1.0
"""

from __future__ import annotations
from typing import Dict, List, Optional, Set
from compiler.ir import IRFunction, BasicBlock, Operand, OpKind
from ..arch import Arch, Register


class GreedyRegisterAllocator:
    """
    Linear-scan register allocator.
    Maps IR temps to physical registers; spills to stack when pressure is high.
    """

    def __init__(self, arch: Arch):
        self.arch    = arch
        self.mapping: Dict[str, str] = {}   # temp_name → physical reg name
        self.spilled: Dict[str, int] = {}   # temp_name → stack offset (bytes)
        self._stack_offset = 0

    def allocate(self, fn: IRFunction) -> Dict[str, str]:
        """
        Scan all instructions in all blocks.
        Assign a physical register to each unique temp operand.
        """
        self.mapping       = {}
        self.spilled       = {}
        self._stack_offset = 0

        # Build available register pool — exclude reserved regs
        # rax: return value / div result
        # rdx: div remainder / return high
        # rsp: stack pointer
        # rbp: frame pointer
        reserved = {"rax", "rdx", "rsp", "rbp"}
        available: List[str] = [
            r.name for r in self.arch.gp_regs
            if not r.is_reserved and r.name not in reserved
        ]

        # Collect all temps used in the function (in order of first use)
        seen:    Set[str]  = set()
        ordered: List[str] = []
        for block in fn.blocks:
            for instr in block.instrs:
                for op in self._operands_of(instr):
                    if (isinstance(op, Operand) and
                            op.kind == OpKind.TEMP and
                            op.name not in seen):
                        seen.add(op.name)
                        ordered.append(op.name)

        # Assign registers greedily; spill when pool exhausted
        pool = list(available)
        for temp_name in ordered:
            if pool:
                self.mapping[temp_name] = pool.pop(0)
            else:
                # Spill: allocate stack slot (8 bytes per spilled temp)
                self._stack_offset += 8
                self.spilled[temp_name] = self._stack_offset

        return self.mapping

    def get_phys(self, operand) -> str:
        """
        Resolve an IR operand to its physical representation.
        Returns register name, immediate value, or memory reference.
        """
        if not isinstance(operand, Operand):
            return str(operand)

        if operand.kind == OpKind.CONST:
            return operand.name   # immediate value

        if operand.kind == OpKind.GLOBAL:
            return operand.name   # @name — linker resolves

        if operand.kind == OpKind.PARAM:
            # sysv ABI: ilk 6 parametre rdi/rsi/rdx/rcx/r8/r9
            param_regs = ["rdi", "rsi", "rdx", "rcx", "r8", "r9"]
            pname = operand.name.lstrip("%")
            # param_order mapping'den bak, varsa döndür
            if pname in self.mapping:
                return self.mapping[pname]
            # Mapping'de yoksa param sıralamasından tahmin et
            param_keys = [k for k in self.mapping if not k.startswith("%")]
            idx = len([k for k in self.mapping if k == pname])
            # Doğrudan parametre adını mapping'de ara
            param_idx = list(self.mapping.keys()).index(pname) if pname in self.mapping else -1
            # Fallback: rdi/rsi sırasıyla (basit tahmin)
            if pname not in self.mapping:
                # İlk karşılaşmada otomatik ABI reg ata
                used_param_regs = [v for v in self.mapping.values() 
                                   if v in param_regs]
                for reg in param_regs:
                    if reg not in used_param_regs:
                        self.mapping[pname] = reg
                        return reg
            return self.mapping.get(pname, "rdi")

        # TEMP — check mapping first, then spill slot
        name = operand.name
        if name in self.mapping:
            return self.mapping[name]
        if name in self.spilled:
            offset = self.spilled[name]
            return f"[rbp-{offset}]"

        # Unknown temp — allocate on the fly to rbx as last resort
        return "rbx"

    @property
    def stack_frame_size(self) -> int:
        """How many bytes to reserve in the stack frame (for spilled temps)."""
        # Round up to 16-byte alignment (ABI requirement)
        size = self._stack_offset
        return (size + 15) & ~15

    def _operands_of(self, instr) -> list:
        """Extract all Operand objects from an instruction."""
        ops = []
        for attr in ("dest", "src", "left", "right", "value", "ptr",
                     "operand", "cond"):
            v = getattr(instr, attr, None)
            if isinstance(v, Operand):
                ops.append(v)
        if hasattr(instr, "args"):
            ops.extend(a for a in instr.args if isinstance(a, Operand))
        return ops
