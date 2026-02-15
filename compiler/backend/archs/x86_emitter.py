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
            # 'mov rbp, rsp' -> mnemonic='mov', ops=['rbp','rsp'] (strip commas)
            parts = p.replace(',', '').split()
            x86_instrs.append(X86Instr(parts[0], parts[1:]))

        # Translate blocks
        for block in ir_func.blocks:
            x86_instrs.append(X86Instr(f".{block.label}:")) # Label
            for instr in block.instrs:
                x86_instrs.extend(self._translate_instr(instr))

        # Epilogue
        for e in self.arch.gen_epilogue(ir_func):
            parts = e.replace(',', '').split()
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
            # Metal stdlib intrinsics — emit inline, no CALL instruction
            metal_result = self._emit_metal_intrinsic(instr)
            if metal_result is not None:
                res.extend(metal_result)
            else:
                # Regular function call — System V AMD64 ABI (Linux) or Win64
                is_win = "windows" in str(getattr(self.target, "name", "")).lower()
                regs = ["rcx", "rdx", "r8", "r9"] if is_win else ["rdi", "rsi", "rdx", "rcx", "r8", "r9"]
                for i, arg in enumerate(instr.args):
                    if i < len(regs):
                        res.append(X86Instr("mov", [regs[i], self._reg(arg)]))
                    else:
                        res.append(X86Instr("push", [self._reg(arg)], "arg on stack"))
                res.append(X86Instr("call", [instr.fn_name]))
                if instr.dest:
                    res.append(X86Instr("mov", [self._reg(instr.dest), "rax"]))

        return res

    def _emit_metal_intrinsic(self, instr) -> 'list | None':
        """
        Translate metal stdlib calls to inline x86_64 instructions.
        Returns list of X86Instr if handled, None if regular call.
        """
        fn = instr.fn_name
        args = instr.args

        def arg(i): return self._reg(args[i]) if i < len(args) else "0"

        # CPU control
        if fn == "halt":   return [X86Instr("hlt", [])]
        if fn == "cli":    return [X86Instr("cli", [])]
        if fn == "sti":    return [X86Instr("sti", [])]
        if fn == "nop":    return [X86Instr("nop", [])]

        # Port I/O — out: port→DX, value→AL/AX/EAX
        if fn == "outb":   return [X86Instr("mov", ["dx", arg(0)]),
                                    X86Instr("mov", ["al", arg(1)]),
                                    X86Instr("out", ["dx", "al"])]
        if fn == "outw":   return [X86Instr("mov", ["dx", arg(0)]),
                                    X86Instr("mov", ["ax", arg(1)]),
                                    X86Instr("out", ["dx", "ax"])]
        if fn == "outd":   return [X86Instr("mov", ["dx", arg(0)]),
                                    X86Instr("mov", ["eax", arg(1)]),
                                    X86Instr("out", ["dx", "eax"])]

        # Port I/O — in: port→DX, result in AL/AX/EAX
        if fn == "inb":    return [X86Instr("mov", ["dx", arg(0)]),
                                    X86Instr("in",  ["al", "dx"])]
        if fn == "inw":    return [X86Instr("mov", ["dx", arg(0)]),
                                    X86Instr("in",  ["ax", "dx"])]
        if fn == "ind":    return [X86Instr("mov", ["dx", arg(0)]),
                                    X86Instr("in",  ["eax", "dx"])]

        # Memory — poke: address→RDI, value→AL/AX/EAX
        if fn == "poke8":  return [X86Instr("mov", ["rdi", arg(0)]),
                                    X86Instr("mov", ["al",  arg(1)]),
                                    X86Instr("mov", ["[rdi]", "al"])]
        if fn == "poke16": return [X86Instr("mov", ["rdi", arg(0)]),
                                    X86Instr("mov", ["ax",  arg(1)]),
                                    X86Instr("mov", ["word [rdi]", "ax"])]
        if fn == "poke32": return [X86Instr("mov", ["rdi", arg(0)]),
                                    X86Instr("mov", ["eax", arg(1)]),
                                    X86Instr("mov", ["dword [rdi]", "eax"])]

        # Memory — peek: address→RDI, result in AL/AX/EAX
        if fn == "peek8":  return [X86Instr("mov", ["rdi", arg(0)]),
                                    X86Instr("mov", ["al", "[rdi]"])]
        if fn == "peek16": return [X86Instr("mov", ["rdi", arg(0)]),
                                    X86Instr("mov", ["ax", "word [rdi]"])]
        if fn == "peek32": return [X86Instr("mov", ["rdi", arg(0)]),
                                    X86Instr("mov", ["eax", "dword [rdi]"])]

        # ── @sys syscall intrinsics ─────────────────────────────────────
        # Linux x86_64 syscall ABI: rax=nr, rdi/rsi/rdx/r10/r8/r9=args
        SYS = {"exit":60, "getpid":39, "fork":57, "execve":59,
               "write":1, "read":0, "close":3, "brk":12}

        if fn == "syscall" and args:
            # syscall(number, a1, a2, a3) — raw
            res = []
            res.append(X86Instr("mov", ["rax", self._reg(args[0])], "syscall nr"))
            arg_regs = ["rdi","rsi","rdx","r10","r8","r9"]
            for i, a in enumerate(args[1:]):
                if i < len(arg_regs):
                    res.append(X86Instr("mov", [arg_regs[i], self._reg(a)]))
            res.append(X86Instr("syscall", []))
            return res

        if fn in SYS:
            res = []
            res.append(X86Instr("mov", ["rax", str(SYS[fn])], f"syscall {fn}"))
            arg_regs = ["rdi","rsi","rdx","r10","r8","r9"]
            for i, a in enumerate(args):
                if i < len(arg_regs):
                    res.append(X86Instr("mov", [arg_regs[i], self._reg(a)]))
            res.append(X86Instr("syscall", []))
            return res

        # ── @core math intrinsics ────────────────────────────────────
        # min(a,b): cmp a,b; cmovl result,a else b
        if fn == "min" and len(args) >= 2:
            a, b = self._reg(args[0]), self._reg(args[1])
            d    = self._reg(instr.dest) if instr.dest else "rax"
            return [X86Instr("mov",  [d, a]),
                    X86Instr("cmp",  [d, b]),
                    X86Instr("cmovg",[d, b])]   # if d>b: d=b

        if fn == "max" and len(args) >= 2:
            a, b = self._reg(args[0]), self._reg(args[1])
            d    = self._reg(instr.dest) if instr.dest else "rax"
            return [X86Instr("mov",  [d, a]),
                    X86Instr("cmp",  [d, b]),
                    X86Instr("cmovl",[d, b])]   # if d<b: d=b

        if fn == "abs" and len(args) >= 1:
            a = self._reg(args[0])
            d = self._reg(instr.dest) if instr.dest else "rax"
            return [X86Instr("mov", [d, a]),
                    X86Instr("neg", [d]),
                    X86Instr("cmovs",["rax", d], "restore if was positive"),
                    X86Instr("cmovns",[d, a])]

        return None   # Not an intrinsic — use regular call

        return res
