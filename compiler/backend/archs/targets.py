from __future__ import annotations
from typing import List, Dict, Optional, Any
from ..os_target import OSTarget, BinaryFormat, CallingConvention

class LinuxX64(OSTarget):
    """
    Linux x86_64 Target.
    Uses System V AMD64 ABI calling convention.
    """

    @property
    def name(self) -> str:
        return "linux"

    @property
    def preferred_format(self) -> BinaryFormat:
        return BinaryFormat.ELF

    @property
    def default_calling_convention(self) -> CallingConvention:
        return CallingConvention.SYSTEM_V

    def get_syscall_id(self, name: str) -> Optional[int]:
        # Basic Linux x64 syscall IDs
        syscalls = {
            "read": 0,
            "write": 1,
            "open": 2,
            "close": 3,
            "exit": 60,
        }
        return syscalls.get(name.lower())

    def get_entry_point_label(self) -> str:
        return "_start"

class WindowsX64(OSTarget):
    """
    Windows x86_64 Target.
    Uses Microsoft x64 calling convention with shadow space.
    """

    @property
    def name(self) -> str:
        return "windows"

    @property
    def preferred_format(self) -> BinaryFormat:
        return BinaryFormat.PE

    @property
    def default_calling_convention(self) -> CallingConvention:
        return CallingConvention.WINDOWS_X64

    def get_syscall_id(self, name: str) -> Optional[int]:
        # Windows doesn't use stable syscall IDs like Linux
        # Use WinAPI instead (symbolic names usually)
        return None

    def get_entry_point_label(self) -> str:
        # Standard for many PE linkers
        return "mainCRTStartup"
