"""
CW Backend Infrastructure Tests — Phase 7 (Expanded)
Verifies abstract contracts, MockArch, and concrete Target implementations.
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import unittest
from compiler.backend.arch import Arch, Register, RegisterKind
from compiler.backend.opcode_set import OpcodeSet, OpcodeTemplate
from compiler.backend.os_target import OSTarget, BinaryFormat, CallingConvention
from compiler.backend.archs.targets import LinuxX64, WindowsX64
from compiler.ir import IRModule, IRFunction

class MockOpcodeSet(OpcodeSet):
    def get_template(self, mnemonic):
        templates = {
            "mov": OpcodeTemplate("mov", "mov {0}, {1}"),
            "add": OpcodeTemplate("add", "add {0}, {1}"),
            "nop": OpcodeTemplate("nop", "nop")
        }
        return templates.get(mnemonic)
    
    def calculate_prefix(self, mnemonic, operands):
        return b"\x48" if mnemonic == "mov" else b""
    
    def encode(self, mnemonic, operands):
        if mnemonic == "nop": return b"\x90"
        return b"\xcc" # INT3 for unknown

class MockArch(Arch):
    @property
    def name(self): return "mock_isa"
    
    @property
    def word_size(self): return 64

    def _init_registers(self):
        return [
            Register("r0", RegisterKind.GENERAL_PURPOSE, 64, 0, aliases=["rax"]),
            Register("r1", RegisterKind.GENERAL_PURPOSE, 64, 1),
            Register("f0", RegisterKind.FLOATING_POINT, 80, 0),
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

class TestBackendInfraComprehensive(unittest.TestCase):
    # --- Register Tests ---
    def test_register_properties(self):
        r = Register("rax", RegisterKind.GENERAL_PURPOSE, 64, 0, aliases=["eax", "ax"])
        self.assertEqual(r.name, "rax")
        self.assertEqual(r.kind, RegisterKind.GENERAL_PURPOSE)
        self.assertEqual(r.size_bits, 64)
        self.assertIn("eax", r.aliases)
        self.assertFalse(r.is_reserved)

    def test_register_repr(self):
        r = Register("rbx", RegisterKind.GENERAL_PURPOSE, 64, 1)
        self.assertEqual(repr(r), "Reg(rbx, 64b)")

    def test_arch_register_filtering(self):
        arch = MockArch()
        # Should only have 2 GP regs (r0, r1). sp is reserved, f0 is FP.
        self.assertEqual(len(arch.gp_regs), 2)
        gp_names = [r.name for r in arch.gp_regs]
        self.assertIn("r0", gp_names)
        self.assertIn("r1", gp_names)
        self.assertNotIn("f0", gp_names)
        self.assertNotIn("sp", gp_names)

    # --- Arch Interface Tests ---
    def test_arch_abstract_methods(self):
        arch = MockArch()
        self.assertEqual(arch.word_size, 64)
        self.assertEqual(arch.gen_prologue(None), ["push rbp"])
        self.assertEqual(arch.gen_epilogue(None), ["pop rbp", "ret"])

    def test_emit_assembly_base(self):
        arch = MockArch()
        asm = arch.emit_assembly(IRModule("m", "app"))
        self.assertIn("Assembly generated for mock_isa", asm)

    # --- OSTarget Tests ---
    def test_linux_x64_target_details(self):
        target = LinuxX64()
        self.assertEqual(target.name, "linux")
        self.assertEqual(target.preferred_format, BinaryFormat.ELF)
        self.assertEqual(target.default_calling_convention, CallingConvention.SYSTEM_V)
        self.assertEqual(target.get_syscall_id("write"), 1)
        self.assertEqual(target.get_syscall_id("exit"), 60)
        self.assertEqual(target.get_syscall_id("READ"), 0) # Case insensitivity
        self.assertEqual(target.get_entry_point_label(), "_start")

    def test_windows_x64_target_details(self):
        target = WindowsX64()
        self.assertEqual(target.name, "windows")
        self.assertEqual(target.preferred_format, BinaryFormat.PE)
        self.assertEqual(target.default_calling_convention, CallingConvention.WINDOWS_X64)
        self.assertEqual(target.get_syscall_id("any"), None) # Windows uses DLLs usually
        self.assertEqual(target.get_entry_point_label(), "mainCRTStartup")

    # --- OpcodeSet Tests ---
    def test_opcode_template_rich(self):
        opcodes = MockOpcodeSet()
        self.assertIsNotNone(opcodes.get_template("mov"))
        self.assertIsNotNone(opcodes.get_template("add"))
        self.assertIsNone(opcodes.get_template("sub"))

    def test_opcode_encoding_mock(self):
        opcodes = MockOpcodeSet()
        self.assertEqual(opcodes.encode("nop", []), b"\x90")
        self.assertEqual(opcodes.calculate_prefix("mov", []), b"\x48")

    # --- Enum & Type Safety ---
    def test_all_binary_formats(self):
        formats = [BinaryFormat.ELF, BinaryFormat.PE, BinaryFormat.MACHO, BinaryFormat.RAW_BINARY]
        for f in formats:
            self.assertTrue(hasattr(f, "name"))

    def test_all_calling_conventions(self):
        convs = [CallingConvention.SYSTEM_V, CallingConvention.WINDOWS_X64, CallingConvention.CDECL]
        for c in convs:
            self.assertTrue(hasattr(c, "name"))

    def test_register_kind_all(self):
        kinds = [RegisterKind.GENERAL_PURPOSE, RegisterKind.FLOATING_POINT, RegisterKind.VECTOR, RegisterKind.SPECIAL]
        for k in kinds:
            self.assertTrue(hasattr(k, "name"))

    # --- Edge Cases & Error Handling ---
    def test_unsupported_syscall(self):
        linux = LinuxX64()
        self.assertIsNone(linux.get_syscall_id("non_existent_syscall_999"))

    def test_register_aliasing_manual(self):
        arch = MockArch()
        r0 = arch.registers[0]
        self.assertEqual(r0.name, "r0")
        self.assertIn("rax", r0.aliases)

    def test_reserved_not_in_gp(self):
        arch = MockArch()
        for r in arch.gp_regs:
            self.assertFalse(r.is_reserved)

    def test_abstract_instantiation_integrity(self):
        with self.assertRaises(TypeError):
            Arch()
        with self.assertRaises(TypeError):
            OSTarget()
        with self.assertRaises(TypeError):
            OpcodeSet()

    def test_opcode_template_immutability(self):
        # Verify opcode template dataclass behavior
        t = OpcodeTemplate("test", "pat")
        self.assertEqual(t.mnemonic, "test")
        self.assertEqual(t.opcode_bytes, b"")

if __name__ == "__main__":
    unittest.main()
