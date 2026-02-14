"""
CW Backend Infrastructure Tests — Phase 7
Verifies abstract contracts and MockArch flow.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compiler.backend.arch import Arch, Register, RegisterKind
from compiler.backend.opcode_set import OpcodeSet, OpcodeTemplate
from compiler.backend.os_target import OSTarget, BinaryFormat, CallingConvention
from compiler.ir import IRModule, IRFunction

import unittest

class MockOpcodeSet(OpcodeSet):
    def get_template(self, mnemonic):
        if mnemonic == "mov":
            return OpcodeTemplate("mov", "mov {0}, {1}")
        return None
    
    def calculate_prefix(self, mnemonic, operands):
        return b""
    
    def encode(self, mnemonic, operands):
        return b"\x90" # NOP

class MockArch(Arch):
    @property
    def name(self): return "mock_isa"
    
    @property
    def word_size(self): return 64

    def _init_registers(self):
        return [
            Register("r0", RegisterKind.GENERAL_PURPOSE, 64, 0),
            Register("r1", RegisterKind.GENERAL_PURPOSE, 64, 1),
            Register("sp", RegisterKind.SPECIAL, 64, 2, is_reserved=True)
        ]

    def select_instructions(self, ir_module):
        return ["mock_instr"]

    def allocate_registers(self, fn):
        pass

    def gen_prologue(self, fn):
        return ["push rbp"]

    def gen_epilogue(self, fn):
        return ["pop rbp", "ret"]

class MockOS(OSTarget):
    @property
    def name(self): return "mock_os"
    
    @property
    def preferred_format(self): return BinaryFormat.RAW_BINARY
    
    @property
    def default_calling_convention(self): return CallingConvention.CDECL
    
    def get_syscall_id(self, name):
        return 1 if name == "exit" else None
        
    def get_entry_point_label(self):
        return "_start"

class TestBackendInfra(unittest.TestCase):
    def test_arch_init(self):
        arch = MockArch()
        self.assertEqual(arch.name, "mock_isa")
        self.assertEqual(len(arch.gp_regs), 2)
        self.assertEqual(arch.gp_regs[0].name, "r0")
        self.assertEqual(arch.gp_regs[0].size_bits, 64)

    def test_reserved_registers(self):
        arch = MockArch()
        # sp is reserved, should not be in gp_regs
        gp_names = [r.name for r in arch.gp_regs]
        self.assertNotIn("sp", gp_names)
        self.assertTrue(any(r.name == "sp" and r.is_reserved for r in arch.registers))

    def test_os_init(self):
        os_target = MockOS()
        self.assertEqual(os_target.name, "mock_os")
        self.assertEqual(os_target.get_syscall_id("exit"), 1)
        self.assertEqual(os_target.get_entry_point_label(), "_start")
        self.assertEqual(os_target.preferred_format, BinaryFormat.RAW_BINARY)

    def test_calling_convention(self):
        os_target = MockOS()
        self.assertEqual(os_target.default_calling_convention, CallingConvention.CDECL)

    def test_opcode_set(self):
        opcodes = MockOpcodeSet()
        tpl = opcodes.get_template("mov")
        self.assertIsNotNone(tpl)
        if tpl:
            self.assertEqual(tpl.mnemonic, "mov")
            self.assertEqual(tpl.pattern, "mov {0}, {1}")

    def test_binary_format_enum(self):
        self.assertEqual(BinaryFormat.PE.name, "PE")
        self.assertEqual(BinaryFormat.ELF.name, "ELF")

    def test_register_kind_enum(self):
        self.assertEqual(RegisterKind.GENERAL_PURPOSE.name, "GENERAL_PURPOSE")
        self.assertEqual(RegisterKind.SPECIAL.name, "SPECIAL")

    def test_abstract_instantiation_fails(self):
        # Base classes should not be instantiable directly
        with self.assertRaises(TypeError):
            Arch()
        with self.assertRaises(TypeError):
            OSTarget()
        with self.assertRaises(TypeError):
            OpcodeSet()

    def test_opcode_template_defaults(self):
        tpl = OpcodeTemplate("nop", "nop")
        self.assertEqual(tpl.opcode_bytes, b"")
        self.assertFalse(tpl.supports_vex)
        self.assertFalse(tpl.supports_evex)

if __name__ == "__main__":
    unittest.main()
