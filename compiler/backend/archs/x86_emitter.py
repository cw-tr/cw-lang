from __future__ import annotations
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from compiler.ir import IRModule, IRFunction, Instr, Operand, BinOp, UnOp, LoadConst, Assign, Call, Ret, Load, Store, Branch, Jump
from ..arch import Arch, Register
from ..opcode_set import OpcodeSet
from .reg_alloc import GreedyRegisterAllocator

@dataclass
class X86Instr:
    mnemonic: str
    operands: List[Any] = field(default_factory=list)
    comment: str = ""

    def __str__(self) -> str:
        ops = ", ".join(str(op) for op in self.operands)
        s = f"    {self.mnemonic:<8} {ops}"
        if self.comment:
            s += f" ; {self.comment}"
        return s

class X86_64Emitter:
    """
    Transforms a list of X86Instr into a final assembly string (NASM/YASM format).
    """
    def __init__(self, arch: Arch, os_target: Any):
        self.arch = arch
        self.os_target = os_target

    def emit(self, functions_code: Dict[str, List[X86Instr]]) -> str:
        asm = f"; Target: {self.os_target.name} (x86_64)\n"
        asm += f"global {self.os_target.get_entry_point_label()}\n\n"
        asm += "section .text\n"

        for func_name, instrs in functions_code.items():
            asm += f"\n{func_name}:\n"
            for instr in instrs:
                asm += str(instr) + "\n"
        
        return asm

class InstructionSelector:
    """
    Translates CW IR into x86_64 instructions.
    Currently implements a simple 1:1 or 1:N mapping (Tiling).
    """
    def __init__(self, arch: Arch, target: Any = None):
        self.arch = arch
        self.target = target
        self.allocator = GreedyRegisterAllocator(arch)

    def _reg(self, op: Any) -> str:
        return self.allocator.get_phys(op)

    def select(self, ir_func: IRFunction) -> List[X86Instr]:
        x86_instrs = []
        self.allocator.mapping = {} # Reset for new function
        self.allocator.available = [r.name for r in self.arch.gp_regs]
        # Reserve RAX for return values, RDX for division
        if "rax" in self.allocator.available: self.allocator.available.remove("rax")
        if "rdx" in self.allocator.available: self.allocator.available.remove("rdx")
        
        # Prologue
        for p in self.arch.gen_prologue(ir_func):
            parts = p.split()
            x86_instrs.append(X86Instr(parts[0], parts[1:]))

        # Translate blocks
        for block in ir_func.blocks:
            x86_instrs.append(X86Instr(f".{block.label}:")) # Label
            for instr in block.instrs:
                x86_instrs.extend(self._translate_instr(instr))

        # Epilogue
        for e in self.arch.gen_epilogue(ir_func):
            parts = e.split()
            x86_instrs.append(X86Instr(parts[0], parts[1:]))

        return x86_instrs

    def _translate_instr(self, instr: Instr) -> List[X86Instr]:
        res = []
        if isinstance(instr, BinOp):
            # Optimized x86: mov dest, left; op dest, right
            dest = self._reg(instr.dest)
            left = self._reg(instr.left)
            right = self._reg(instr.right)

            res.append(X86Instr("mov", [dest, left]))
            
            # Math and Logic
            op_map = {
                "+": "add", "-": "sub", "*": "imul", "/": "idiv", "%": "idiv",
                "&": "and", "|": "or", "^": "xor",
                "<<": "shl", ">>": "shr"
            }
            
            # Comparison mapping (used with cmp + setCC or jumps)
            cmp_map = {
                "eq": "sete", "neq": "setne",
                "lt": "setl", "gt": "setg", 
                "lte": "setle", "gte": "setge"
            }

            if instr.op in op_map:
                mnemonic = op_map[instr.op]
                if instr.op == "/":
                    # idiv always uses rax/rdx. Result in rax.
                    res.append(X86Instr("mov", ["rax", left]))
                    res.append(X86Instr("cdq", [], "sign extend rax into rdx"))
                    res.append(X86Instr("idiv", [right]))
                    res.append(X86Instr("mov", [dest, "rax"]))
                elif instr.op == "%":
                    # idiv always uses rax/rdx. Remainder in rdx.
                    res.append(X86Instr("mov", ["rax", left]))
                    res.append(X86Instr("cdq", [], "sign extend rax into rdx"))
                    res.append(X86Instr("idiv", [right]))
                    res.append(X86Instr("mov", [dest, "rdx"]))
                else:
                    res.append(X86Instr(mnemonic, [dest, right]))
            elif instr.op in cmp_map:
                # Comparison: cmp left, right; setCC dest
                # Special: x86 setXX only works on 8-bit registers (al, bl, etc)
                # For simplicity in this phase, we'll use a temporary if needed
                # and then move it to the destination.
                res.append(X86Instr("cmp", [left, right]))
                set_mnemonic = cmp_map[instr.op]
                
                # setXX requires 8-bit registers.
                # Mapping of 64-bit GP registers to their 8-bit (low byte) counterparts.
                low_byte_map = {
                    "rax": "al", "rbx": "bl", "rcx": "cl", "rdx": "dl",
                    "rsi": "sil", "rdi": "dil", "rbp": "bpl", "rsp": "spl",
                    "r8": "r8b", "r9": "r9b", "r10": "r10b", "r11": "r11b",
                    "r12": "r12b", "r13": "r13b", "r14": "r14b", "r15": "r15b"
                }
                low_reg = low_byte_map.get(dest, dest + "b") # Fallback for unexpected names
                
                res.append(X86Instr("xor", [dest, dest]))
                res.append(X86Instr(set_mnemonic, [low_reg]))
            else:
                res.append(X86Instr("nop", [], f"Unknown operator: {instr.op}"))

        elif isinstance(instr, UnOp):
            dest = self._reg(instr.dest)
            src = self._reg(instr.src)
            res.append(X86Instr("mov", [dest, src]))
            if instr.op == "-":
                res.append(X86Instr("neg", [dest]))
            elif instr.op == "!":
                res.append(X86Instr("xor", [dest, 1])) # Basic boolean NOT (assuming 0/1)
            else:
                res.append(X86Instr("nop", [], f"Unknown unary operator: {instr.op}"))

        elif isinstance(instr, LoadConst):
            res.append(X86Instr("mov", [self._reg(instr.dest), instr.value]))

        elif isinstance(instr, Assign):
            res.append(X86Instr("mov", [self._reg(instr.dest), self._reg(instr.src)]))

        elif isinstance(instr, Ret):
            if instr.value:
                res.append(X86Instr("mov", ["rax", self._reg(instr.value)], "return value in rax"))

        elif isinstance(instr, Jump):
            res.append(X86Instr("jmp", [f".{instr.target}"]))

        elif isinstance(instr, Branch):
            # cmp cond, 1; je true; jmp false
            res.append(X86Instr("cmp", [self._reg(instr.cond), 1]))
            res.append(X86Instr("je", [f".{instr.true_label}"]))
            res.append(X86Instr("jmp", [f".{instr.false_label}"]))

        elif isinstance(instr, Load):
            # mov dest, [ptr]
            res.append(X86Instr("mov", [self._reg(instr.dest), f"[{self._reg(instr.ptr)}]"]))

        elif isinstance(instr, Store):
            # mov [ptr], value
            res.append(X86Instr("mov", [f"[{self._reg(instr.ptr)}]", self._reg(instr.value)]))

        elif isinstance(instr, Call):
            # Calling Conventions:
            # Linux (SysV): RDI, RSI, RDX, RCX, R8, R9
            # Win64: RCX, RDX, R8, R9
            is_win = "windows" in str(getattr(self.target, "name", "")).lower()
            regs = ["rcx", "rdx", "r8", "r9"] if is_win else ["rdi", "rsi", "rdx", "rcx", "r8", "r9"]
            
            # Map args to registers
            for i, arg in enumerate(instr.args):
                if i < len(regs):
                    res.append(X86Instr("mov", [regs[i], self._reg(arg)]))
                else:
                    res.append(X86Instr("push", [self._reg(arg)], "arg on stack"))
            
            res.append(X86Instr("call", [instr.fn_name]))
            # Clean up stack if needed (not strictly required for x64 because of caller-cleanup usually)
            # Actually, Win64 needs shadow space but we'll keep it simple.
            res.append(X86Instr("mov", [self._reg(instr.dest), "rax"]))

        return res
