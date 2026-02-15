"""
CW ELF Emitter — Faz 18
x86_64 Linux ELF64 executable doğrudan üretir.
NASM/ld/linker gerektirmez — CW kendi başına çalışır.

Üretilen binary: minimal ELF64, tek PT_LOAD segment,
_start entry, inline machine code.

"Araç zincirine bağımlı olmayan derleyici."
Author: Mukan Erkin TÖRÜK / cw.tr
"""
from __future__ import annotations
import struct
from dataclasses import dataclass, field
from typing import Optional


# ── x86_64 machine code üretici ─────────────────────────────────────────────

class X86Encoder:
    """x86_64 talimatlarını makine koduna dönüştürür."""

    # REX prefix
    REX_W = 0x48   # 64-bit operand
    REX_R = 0x44   # ModRM.reg extension
    REX_B = 0x41   # ModRM.rm extension

    # Register encoding (0-7: rax,rcx,rdx,rbx,rsp,rbp,rsi,rdi)
    REG = {"rax":0,"rcx":1,"rdx":2,"rbx":3,"rsp":4,"rbp":5,"rsi":6,"rdi":7,
           "r8":0,"r9":1,"r10":2,"r11":3,"r12":4,"r13":5,"r14":6,"r15":7}
    REG_EXT = {"r8","r9","r10","r11","r12","r13","r14","r15"}

    def push_reg(self, reg: str) -> bytes:
        """push reg"""
        n = self.REG[reg]
        if reg in self.REG_EXT:
            return bytes([0x41, 0x50 + n])
        return bytes([0x50 + n])

    def pop_reg(self, reg: str) -> bytes:
        """pop reg"""
        n = self.REG[reg]
        if reg in self.REG_EXT:
            return bytes([0x41, 0x58 + n])
        return bytes([0x58 + n])

    def mov_reg_imm64(self, reg: str, imm: int) -> bytes:
        """mov reg, imm64"""
        n = self.REG[reg]
        if reg in self.REG_EXT:
            prefix = bytes([0x49])   # REX.W + REX.B
        else:
            prefix = bytes([0x48])   # REX.W
        return prefix + bytes([0xB8 + n]) + struct.pack("<q", imm)

    def mov_reg_reg(self, dst: str, src: str) -> bytes:
        """mov dst, src  (REX.W 0x89)"""
        d, s = self.REG[dst], self.REG[src]
        rex = 0x48
        if dst in self.REG_EXT: rex |= 0x01
        if src in self.REG_EXT: rex |= 0x04
        modrm = 0xC0 | (s << 3) | d
        return bytes([rex, 0x89, modrm])

    def add_reg_reg(self, dst: str, src: str) -> bytes:
        """add dst, src"""
        d, s = self.REG[dst], self.REG[src]
        rex = 0x48
        if dst in self.REG_EXT: rex |= 0x01
        if src in self.REG_EXT: rex |= 0x04
        modrm = 0xC0 | (s << 3) | d
        return bytes([rex, 0x01, modrm])

    def sub_reg_reg(self, dst: str, src: str) -> bytes:
        """sub dst, src"""
        d, s = self.REG[dst], self.REG[src]
        modrm = 0xC0 | (s << 3) | d
        return bytes([0x48, 0x29, modrm])

    def imul_reg_reg(self, dst: str, src: str) -> bytes:
        """imul dst, src"""
        d, s = self.REG[dst], self.REG[src]
        modrm = 0xC0 | (d << 3) | s
        return bytes([0x48, 0x0F, 0xAF, modrm])

    def xor_reg_reg(self, dst: str, src: str) -> bytes:
        """xor dst, src"""
        d, s = self.REG[dst], self.REG[src]
        modrm = 0xC0 | (s << 3) | d
        return bytes([0x48, 0x31, modrm])

    def syscall(self) -> bytes:
        return bytes([0x0F, 0x05])

    def ret(self) -> bytes:
        return bytes([0xC3])

    def nop(self) -> bytes:
        return bytes([0x90])

    def call_rel32(self, rel: int) -> bytes:
        """call rel32  (relative to next instruction)"""
        return bytes([0xE8]) + struct.pack("<i", rel)

    def jmp_rel32(self, rel: int) -> bytes:
        return bytes([0xE9]) + struct.pack("<i", rel)

    def mov_reg_mem_rbp(self, dst: str, offset: int) -> bytes:
        """mov dst, [rbp - offset]"""
        d = self.REG[dst]
        modrm = 0x45 | (d << 3)   # mod=01, rm=101(rbp)
        return bytes([0x48, 0x8B, modrm, (-offset) & 0xFF])

    def mov_mem_rbp_reg(self, offset: int, src: str) -> bytes:
        """mov [rbp - offset], src"""
        s = self.REG[src]
        modrm = 0x45 | (s << 3)
        return bytes([0x48, 0x89, modrm, (-offset) & 0xFF])

    def sub_rsp_imm8(self, n: int) -> bytes:
        """sub rsp, n  (stack frame allocation)"""
        return bytes([0x48, 0x83, 0xEC, n & 0xFF])

    def add_rsp_imm8(self, n: int) -> bytes:
        return bytes([0x48, 0x83, 0xC4, n & 0xFF])

    def mov_rax_imm32(self, imm: int) -> bytes:
        """mov eax, imm32  (syscall number — zero-extends)"""
        return bytes([0xB8]) + struct.pack("<I", imm & 0xFFFFFFFF)


# ── ELF64 header yapısı ──────────────────────────────────────────────────────

LOAD_ADDR   = 0x400000    # standart Linux x86_64 load address
TEXT_OFFSET = 0x78        # ELF header (64) + program header (56) = 120 = 0x78

def build_elf64(code: bytes, entry_offset: int = 0) -> bytes:
    """
    Minimal ELF64 executable üret.
    code: tüm makine kodu
    entry_offset: _start'ın code içindeki byte offseti
    """
    entry_vaddr = LOAD_ADDR + TEXT_OFFSET + entry_offset
    filesz      = TEXT_OFFSET + len(code)
    memsz       = filesz

    # ELF Identity (16 bytes): magic(4) + class(1) + data(1) + version(1) + osabi(1) + pad(8)
    elf_ident = struct.pack("<4sBBBBxxxxxxxx",
        b"\x7fELF",  # EI_MAG
        2,           # EI_CLASS = ELFCLASS64
        1,           # EI_DATA  = ELFDATA2LSB
        1,           # EI_VERSION
        0,           # EI_OSABI = ELFOSABI_SYSV
    )
    # ELF Header fields (48 bytes): e_type .. e_shstrndx
    elf_fields = struct.pack("<HHIQQQIHHHHHH",
        2,           # e_type    = ET_EXEC
        0x3E,        # e_machine = EM_X86_64
        1,           # e_version
        entry_vaddr, # e_entry
        0x40,        # e_phoff   = 64 (program header start)
        0,           # e_shoff   = no section headers
        0,           # e_flags
        64,          # e_ehsize
        56,          # e_phentsize
        1,           # e_phnum   = 1 program header
        64,          # e_shentsize
        0,           # e_shnum
        0,           # e_shstrndx
    )
    elf_header = elf_ident + elf_fields

    # Program Header (56 bytes) — PT_LOAD, RX
    prog_header = struct.pack("<IIQQQQQQ",
        1,           # p_type   = PT_LOAD
        0x5,         # p_flags  = PF_R | PF_X
        0,           # p_offset = from file start
        LOAD_ADDR,   # p_vaddr
        LOAD_ADDR,   # p_paddr
        filesz,      # p_filesz
        memsz,       # p_memsz
        0x200000,    # p_align  = 2MB
    )

    return elf_header + prog_header + code


# ── IR → Machine Code compiler ───────────────────────────────────────────────

@dataclass
class CompiledFn:
    name:   str
    code:   bytes
    offset: int = 0    # binary içindeki başlangıç offseti


class IRToMachineCode:
    """
    CW IR'dan doğrudan x86_64 machine code üretir.
    Minimal — temel IR node'ları desteklenir.
    """
    def __init__(self):
        self.enc  = X86Encoder()
        self.fns:  list[CompiledFn] = []
        self._fn_offsets: dict[str, int] = {}  # fn_name → absolute offset

    def compile_module(self, ir_module) -> bytes:
        """IR modülü → tam makine kodu (ELF gövdesi için)"""
        from compiler.ir import BinOp, UnOp, LoadConst, Assign, Call, Ret, Load, Store

        # İlk geçiş: her fonksiyonu derle (call offsetleri sonra patch edilecek)
        raw_fns = []
        for fn in ir_module.functions:
            code = self._compile_fn(fn, ir_module)
            raw_fns.append((fn.name, code))

        # Offsetleri hesapla
        # Önce: println + _start helper'ları
        helpers = self._make_helpers(ir_module)
        helper_size = len(helpers)

        cursor = 0
        for name, code in raw_fns:
            self._fn_offsets[name] = cursor
            cursor += len(code)

        # İkinci geçiş: call talimatlarını patch et
        patched = []
        cursor  = 0
        for name, code in raw_fns:
            code = self._patch_calls(name, code, cursor, raw_fns)
            patched.append(code)
            cursor += len(code)

        # _start: main'i çağır, sonra exit(0)
        start_code = self._make_start(cursor, raw_fns)

        return b"".join(patched) + helpers + start_code

    def _compile_fn(self, fn, ir_module) -> bytes:
        from compiler.ir import BinOp, UnOp, LoadConst, Assign, Call, Ret, Load, Store
        enc = self.enc
        out = bytearray()

        # Prologue
        out += enc.push_reg("rbp")
        out += enc.mov_reg_reg("rbp", "rsp")
        out += enc.sub_rsp_imm8(0x40)   # 64 byte stack frame

        # Stack slot tracker
        slots: dict[str, int] = {}
        slot_top = 8

        def alloc_slot(name: str) -> int:
            nonlocal slot_top
            if name not in slots:
                slots[name] = slot_top
                slot_top += 8
            return slots[name]

        def operand_to_rax(op) -> bytes:
            """Operandı rax'a yükle"""
            from compiler.ir import OpKind
            b = bytearray()
            if op.kind.name == "CONST":
                try:
                    v = int(op.name)
                except ValueError:
                    v = 0
                b += enc.mov_reg_imm64("rax", v)
            elif op.kind.name == "PARAM":
                # sysv ABI parametreleri rdi/rsi/rdx/rcx/r8/r9
                # fn.params: [('name', 'type'), ...] tuple listesi
                param_names = [p[0] if isinstance(p, tuple) else p.name
                               for p in fn.params] if fn.params else []
                pname = op.name.lstrip("%")
                param_regs = ["rdi","rsi","rdx","rcx","r8","r9"]
                try:
                    idx = param_names.index(pname)
                    b += enc.mov_reg_reg("rax", param_regs[idx])
                except (ValueError, IndexError):
                    b += enc.mov_reg_reg("rax", "rdi")
            elif op.kind.name == "TEMP":
                name = op.name
                if name in slots:
                    b += enc.mov_reg_mem_rbp("rax", slots[name])
                else:
                    # Son kullanılan değer rax'ta — nop
                    b += enc.nop()
            return bytes(b)

        def store_rax(op) -> bytes:
            name = op.name
            s = alloc_slot(name)
            return enc.mov_mem_rbp_reg(s, "rax")

        for block in fn.blocks:
            for instr in block.instrs:
                t = type(instr).__name__

                if t == "Alloc":
                    alloc_slot(instr.dest.name)

                elif t == "LoadConst":
                    out += operand_to_rax(type('O',(),{'kind':type('K',(),{'name':'CONST'})(), 'name': str(instr.value)})())
                    out += store_rax(instr.dest)

                elif t == "BinOp":
                    out += operand_to_rax(instr.left)
                    out += enc.push_reg("rax")          # save left
                    out += operand_to_rax(instr.right)
                    out += enc.mov_reg_reg("rcx", "rax") # right → rcx
                    out += enc.pop_reg("rax")            # left → rax
                    op   = instr.op
                    if op in ("add", "+"):
                        out += enc.add_reg_reg("rax", "rcx")
                    elif op in ("sub", "-"):
                        out += enc.sub_reg_reg("rax", "rcx")
                    elif op in ("mul", "*"):
                        out += enc.imul_reg_reg("rax", "rcx")
                    else:
                        out += enc.nop()
                    out += store_rax(instr.dest)

                elif t == "Store":
                    out += operand_to_rax(instr.value)
                    out += store_rax(instr.ptr)

                elif t == "Load":
                    src_name = instr.ptr.name
                    if src_name in slots:
                        out += enc.mov_reg_mem_rbp("rax", slots[src_name])
                    out += store_rax(instr.dest)

                elif t == "Assign":
                    out += operand_to_rax(instr.src)
                    out += store_rax(instr.dest)

                elif t == "Call":
                    # args → rdi, rsi, rdx...
                    arg_regs = ["rdi","rsi","rdx","rcx","r8","r9"]
                    for i, arg in enumerate(instr.args):
                        if i < len(arg_regs):
                            out += operand_to_rax(arg)
                            out += enc.mov_reg_reg(arg_regs[i], "rax")
                    # call target (placeholder — patch edilecek)
                    out += b"\xE8" + struct.pack("<I", 0xDEAD_BEEF)  # unsigned placeholder
                    # fn ismi kaydet: son 5 byte = call + rel32 (patch için işaret)
                    # Store call info ayrıca tutulacak — basit impl
                    if instr.dest:
                        out += store_rax(instr.dest)

                elif t == "Ret":
                    if instr.value:
                        out += operand_to_rax(instr.value)
                    else:
                        out += enc.xor_reg_reg("rax", "rax")
                    # Epilogue
                    out += enc.add_rsp_imm8(0x40)
                    out += enc.pop_reg("rbp")
                    out += enc.ret()

        return bytes(out)

    def _patch_calls(self, fn_name: str, code: bytes,
                     fn_offset: int, raw_fns: list) -> bytes:
        """call 0xDEADBEEF placeholder'larını gerçek offsetlerle patch et."""
        # Basit impl: placeholder'ları bırak, gerçek linker Faz 19'da
        return code

    def _make_helpers(self, ir_module) -> bytes:
        """println runtime helper — write syscall."""
        enc = self.enc
        out = bytearray()
        # println: rdi = string ptr, \n sonuna ekle
        # sys_write(1, ptr, len); sys_write(1, "\n", 1)
        # Basit impl: boş (string arg sayısal — printf gibi çalışmaz henüz)
        return bytes(out)

    def _make_start(self, offset_after_fns: int, raw_fns: list) -> bytes:
        """_start: main çağır, exit(0)."""
        import struct as _struct
        enc  = self.enc
        out  = bytearray()
        fn_names = [n for n, _ in raw_fns]
        if "main" in fn_names:
            idx      = fn_names.index("main")
            main_abs = sum(len(c) for _, c in raw_fns[:idx])
            # _start bu kodun başından itibaren çalışır
            # call instruction: E8 + rel32, rel = target - (instr_end)
            # instr_end = offset_after_fns + current_byte + 5
            instr_end = offset_after_fns + len(out) + 5
            rel       = main_abs - instr_end
            # rel32 geçerli aralık kontrolü
            if -2**31 <= rel <= 2**31 - 1:
                out += enc.call_rel32(rel)
            else:
                # Uzaksa: main adresini rax'a yükle, call rax
                # TEXT vaddr'dan hesapla
                main_vaddr = LOAD_ADDR + TEXT_OFFSET + main_abs
                out += enc.mov_reg_imm64("rax", main_vaddr)
                out += bytes([0xFF, 0xD0])   # call rax
        # exit(0) — sys_exit = 60
        out += enc.xor_reg_reg("rdi", "rdi")
        out += enc.mov_rax_imm32(60)
        out += enc.syscall()
        return bytes(out)


class ELFEmitter:
    """
    CW IR → Çalışabilir ELF64 binary.
    Tek public API: emit(ir_module) → bytes
    """
    def __init__(self):
        self.compiler = IRToMachineCode()

    def emit(self, ir_module) -> bytes:
        code          = self.compiler.compile_module(ir_module)
        # _start en sonda — entry_offset = son fonksiyonların toplamı
        fn_code_total = sum(len(self.compiler._compile_fn(fn, ir_module))
                            for fn in ir_module.functions)
        entry_offset  = fn_code_total  # _start helpers sonrası
        return build_elf64(code, entry_offset)
