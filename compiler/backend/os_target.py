from __future__ import annotations
from typing import List, Dict, Optional, Any
from abc import ABC, abstractmethod
from enum import Enum, auto

class BinaryFormat(Enum):
    PE = auto()          # Windows
    ELF = auto()         # Linux/Unix
    MACHO = auto()       # macOS
    RAW_BINARY = auto()  # Bare-metal / Bootloader
    CW_EXT = auto()      # .cw platform independent format (future)

class CallingConvention(Enum):
    WINDOWS_X64 = auto()
    SYSTEM_V = auto()     # Linux x64
    CDECL = auto()
    FASTCALL = auto()

class OSTarget(ABC):
    """
    Abstract Base Class for OS Targets (Windows, Linux, Bare-metal).
    Handles binary formats, calling conventions, and syscalls.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """OS Name (e.g., 'windows', 'linux', 'cyberworld')."""
        pass

    @property
    @abstractmethod
    def preferred_format(self) -> BinaryFormat:
        """The default binary format for this OS."""
        pass

    @property
    @abstractmethod
    def default_calling_convention(self) -> CallingConvention:
        """The standard calling convention for this OS."""
        pass

    @abstractmethod
    def get_syscall_id(self, name: str) -> Optional[int]:
        """Map a syscall name to its numeric ID."""
        pass

    @abstractmethod
    def get_entry_point_label(self) -> str:
        """The standard entry point label (e.g., '_start' or 'mainCRTStartup')."""
        pass

    def emit_os_header(self) -> str:
        """Generate OS-specific leading assembly/metadata."""
        return f"; OS Target: {self.name}\n"
