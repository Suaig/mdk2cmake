"""
Data models for MDK2CMake.

Defines dataclasses for representing Keil project structure and SCT scripts.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class FileType(Enum):
    """File type enumeration matching Keil's FileType values."""

    C = 1
    ASM = 2
    OBJ = 3
    LIB = 4
    HEADER = 5
    CUSTOM = 6
    CPP = 8


@dataclass
class SourceFile:
    """Represents a single source file in a Keil project."""

    name: str
    path: str  # Relative path from .uvprojx location
    file_type: FileType

    @property
    def is_source(self) -> bool:
        """Check if this is a compilable source file."""
        return self.file_type in (FileType.C, FileType.CPP, FileType.ASM)


@dataclass
class SourceGroup:
    """Represents a group of source files in a Keil project."""

    name: str
    files: list[SourceFile] = field(default_factory=list)

    @property
    def source_files(self) -> list[SourceFile]:
        """Get only compilable source files."""
        return [f for f in self.files if f.is_source]


@dataclass
class KeilTarget:
    """Represents a build target in a Keil project."""

    name: str
    device: str  # e.g., "STM32F103C8"
    cpu: str  # e.g., "Cortex-M3"
    fpu: str | None  # e.g., "fpv4-sp-d16" or None for no FPU
    flash_start: int  # e.g., 0x08000000
    flash_size: int  # e.g., 0x10000 (64KB)
    ram_start: int  # e.g., 0x20000000
    ram_size: int  # e.g., 0x5000 (20KB)
    defines: list[str] = field(default_factory=list)
    include_paths: list[str] = field(default_factory=list)
    source_groups: list[SourceGroup] = field(default_factory=list)
    sct_file: str | None = None  # Path to .sct file
    output_name: str = ""  # Output file name

    @property
    def all_sources(self) -> list[SourceFile]:
        """Get all source files across all groups."""
        sources = []
        for group in self.source_groups:
            sources.extend(group.source_files)
        return sources

    @property
    def c_sources(self) -> list[str]:
        """Get paths of all C source files."""
        return [f.path for f in self.all_sources if f.file_type == FileType.C]

    @property
    def asm_sources(self) -> list[str]:
        """Get paths of all assembly source files."""
        return [f.path for f in self.all_sources if f.file_type == FileType.ASM]

    @property
    def cpp_sources(self) -> list[str]:
        """Get paths of all C++ source files."""
        return [f.path for f in self.all_sources if f.file_type == FileType.CPP]


@dataclass
class KeilProject:
    """Represents a complete Keil project."""

    name: str
    path: Path  # Path to .uvprojx file
    targets: list[KeilTarget] = field(default_factory=list)

    @property
    def default_target(self) -> KeilTarget | None:
        """Get the first (default) target."""
        return self.targets[0] if self.targets else None


# SCT (Scatter file) models


@dataclass
class ExecutionRegion:
    """Represents an execution region in a scatter file."""

    name: str  # e.g., "ER_IROM1", "RW_IRAM1"
    base_address: int
    size: int
    sections: list[str] = field(default_factory=list)  # Section specifications


@dataclass
class LoadRegion:
    """Represents a load region in a scatter file."""

    name: str  # e.g., "LR_IROM1"
    base_address: int
    size: int
    execution_regions: list[ExecutionRegion] = field(default_factory=list)


@dataclass
class SctScript:
    """Represents a parsed scatter file."""

    load_regions: list[LoadRegion] = field(default_factory=list)

    @property
    def is_simple(self) -> bool:
        """
        Check if this is a simple memory layout.

        Simple layout: single load region with one code region and one data region.
        """
        if len(self.load_regions) != 1:
            return False

        load_region = self.load_regions[0]
        if len(load_region.execution_regions) != 2:
            return False

        return True

    @property
    def flash_region(self) -> ExecutionRegion | None:
        """Get the FLASH execution region (typically named *ROM* or *FLASH*)."""
        for lr in self.load_regions:
            for er in lr.execution_regions:
                if "ROM" in er.name.upper() or "FLASH" in er.name.upper():
                    return er
        return None

    @property
    def ram_region(self) -> ExecutionRegion | None:
        """Get the RAM execution region (typically named *RAM*)."""
        for lr in self.load_regions:
            for er in lr.execution_regions:
                if "RAM" in er.name.upper():
                    return er
        return None
