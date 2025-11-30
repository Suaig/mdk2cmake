"""
CMake project generator.

Generates CMake project files from parsed Keil project data.
"""

import shutil
from pathlib import Path
from typing import Literal

from jinja2 import Environment, PackageLoader, select_autoescape

from src.models import KeilProject, KeilTarget, FileType
from src.utils.logger import logger
from src.utils.path_utils import normalize_path, get_relative_path


class CMakeGenerator:
    """Generator for CMake project files from Keil project data."""

    # CPU to compiler flags mapping
    CPU_FLAGS_MAP = {
        "Cortex-M0": "-mcpu=cortex-m0",
        "Cortex-M0+": "-mcpu=cortex-m0plus",
        "Cortex-M3": "-mcpu=cortex-m3",
        "Cortex-M4": "-mcpu=cortex-m4",
        "Cortex-M7": "-mcpu=cortex-m7",
        "Cortex-M23": "-mcpu=cortex-m23",
        "Cortex-M33": "-mcpu=cortex-m33",
        "Cortex-M55": "-mcpu=cortex-m55",
    }

    # FPU to compiler flags mapping
    FPU_FLAGS_MAP = {
        "fpv4-sp-d16": " -mfpu=fpv4-sp-d16 -mfloat-abi=hard",
        "fpv5-sp-d16": " -mfpu=fpv5-sp-d16 -mfloat-abi=hard",
        "fpv5-d16": " -mfpu=fpv5-d16 -mfloat-abi=hard",
    }

    # Patterns to identify driver files (vs application files)
    DRIVER_PATTERNS = [
        "Drivers/",
        "drivers/",
        "HAL_Driver",
        "hal_driver",
        "CMSIS/",
        "cmsis/",
        "Middlewares/",
        "middlewares/",
        "system_stm32",
    ]

    def __init__(
        self,
        project: KeilProject,
        target: KeilTarget,
        output_dir: Path,
        toolchain: Literal["gcc", "clang", "both"] = "both",
        standalone: bool = False,
        startup_file: Path | None = None,
        ld_content: str | None = None,
    ) -> None:
        """
        Initialize the generator.

        :param project: Parsed Keil project.
        :param target: Selected build target.
        :param output_dir: Output directory for CMake project.
        :param toolchain: Toolchain to generate ("gcc", "clang", or "both").
        :param standalone: If True, copy all sources to output directory.
        :param startup_file: Path to GNU-format startup file.
        :param ld_content: GNU linker script content.
        """
        self.project = project
        self.target = target
        self.output_dir = Path(output_dir)
        self.toolchain = toolchain
        self.standalone = standalone
        self.startup_file = startup_file
        self.ld_content = ld_content

        # Keil project directory (where .uvprojx is located)
        self.uvprojx_dir = project.path.parent

        # Setup Jinja2 environment
        self._env = Environment(
            loader=PackageLoader("src.generators", "templates"),
            autoescape=select_autoescape(),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def generate(self) -> None:
        """Generate all CMake project files."""
        logger.info("Generating CMake project in: %s", self.output_dir)

        # Create output directory structure
        self._create_directories()

        # Copy sources if standalone mode
        if self.standalone:
            self._copy_sources()

        # Copy startup file
        if self.startup_file:
            self._copy_startup_file()

        # Generate linker script
        self._generate_linker_script()

        # Generate CMake files
        self._generate_main_cmake()
        self._generate_stm32cubemx_cmake()
        self._generate_toolchain_files()
        self._generate_presets()

        logger.info("CMake project generation complete")

    def _create_directories(self) -> None:
        """Create the output directory structure."""
        # Main directories
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "cmake" / "stm32cubemx").mkdir(parents=True, exist_ok=True)

        # If standalone, create source directories
        if self.standalone:
            # We'll create directories as we copy files
            pass

    def _copy_sources(self) -> None:
        """Copy all source files to the output directory (standalone mode)."""
        logger.info("Copying source files to output directory")

        copied_files = 0
        copied_dirs = set()

        for group in self.target.source_groups:
            for src_file in group.files:
                if not src_file.is_source:
                    continue

                # Source path
                src_path = (self.uvprojx_dir / src_file.path).resolve()

                if not src_path.exists():
                    logger.warning("Source file not found: %s", src_path)
                    continue

                # Destination path - preserve relative structure
                rel_path = normalize_path(src_file.path)
                # Remove leading ../
                while rel_path.startswith("../"):
                    rel_path = rel_path[3:]

                dst_path = self.output_dir / rel_path

                # Skip if source and destination are the same
                if src_path.resolve() == dst_path.resolve():
                    continue

                # Create parent directory
                dst_path.parent.mkdir(parents=True, exist_ok=True)

                # Copy file (overwrite if exists)
                shutil.copy2(src_path, dst_path)
                copied_files += 1
                logger.debug("Copied: %s -> %s", src_path, dst_path)

        logger.info("Copied %d source files", copied_files)

        # Copy include directories
        for inc_path in self.target.include_paths:
            src_dir = (self.uvprojx_dir / inc_path).resolve()

            if not src_dir.exists():
                continue

            # Destination directory
            rel_path = normalize_path(inc_path)
            while rel_path.startswith("../"):
                rel_path = rel_path[3:]

            dst_dir = self.output_dir / rel_path

            if dst_dir not in copied_dirs:
                dst_dir.mkdir(parents=True, exist_ok=True)
                copied_dirs.add(dst_dir)

                # Copy header files
                for header in src_dir.glob("*.h"):
                    dst_header = dst_dir / header.name
                    if not dst_header.exists():
                        shutil.copy2(header, dst_header)

    def _copy_startup_file(self) -> None:
        """Copy the startup file to the output directory."""
        if not self.startup_file or not self.startup_file.exists():
            logger.warning("Startup file not provided or not found")
            return

        dst_path = self.output_dir / self.startup_file.name
        shutil.copy2(self.startup_file, dst_path)
        logger.info("Copied startup file: %s", dst_path)

    def _generate_linker_script(self) -> None:
        """Generate the GNU linker script."""
        if not self.ld_content:
            logger.warning("No linker script content provided")
            return

        # Determine linker script name
        ld_name = f"{self.target.device}_FLASH.ld"
        ld_path = self.output_dir / ld_name

        ld_path.write_text(self.ld_content, encoding="utf-8")
        logger.info("Generated linker script: %s", ld_path)

    def _generate_main_cmake(self) -> None:
        """Generate the main CMakeLists.txt."""
        template = self._env.get_template("CMakeLists.txt.j2")

        content = template.render(
            project_name=self.project.name,
            c_standard=11,
        )

        cmake_path = self.output_dir / "CMakeLists.txt"
        cmake_path.write_text(content, encoding="utf-8")
        logger.info("Generated: %s", cmake_path)

    def _generate_stm32cubemx_cmake(self) -> None:
        """Generate the cmake/stm32cubemx/CMakeLists.txt."""
        template = self._env.get_template("stm32cubemx_CMakeLists.txt.j2")

        # Categorize sources
        app_sources, driver_sources = self._categorize_sources()

        # Convert paths
        include_dirs = self._convert_include_paths()

        content = template.render(
            defines=self.target.defines,
            include_dirs=include_dirs,
            app_sources=app_sources,
            driver_sources=driver_sources,
        )

        cmake_path = self.output_dir / "cmake" / "stm32cubemx" / "CMakeLists.txt"
        cmake_path.write_text(content, encoding="utf-8")
        logger.info("Generated: %s", cmake_path)

    def _generate_toolchain_files(self) -> None:
        """Generate toolchain .cmake files."""
        cpu_flags = self._get_cpu_flags()
        fpu_flags = self._get_fpu_flags()
        linker_script = f"{self.target.device}_FLASH.ld"

        if self.toolchain in ("gcc", "both"):
            template = self._env.get_template("gcc-arm-none-eabi.cmake.j2")
            content = template.render(
                cpu_flags=cpu_flags,
                fpu_flags=fpu_flags,
                linker_script=linker_script,
            )

            cmake_path = self.output_dir / "cmake" / "gcc-arm-none-eabi.cmake"
            cmake_path.write_text(content, encoding="utf-8")
            logger.info("Generated: %s", cmake_path)

        if self.toolchain in ("clang", "both"):
            template = self._env.get_template("starm-clang.cmake.j2")
            content = template.render(
                cpu_flags=cpu_flags,
                fpu_flags=fpu_flags,
                linker_script=linker_script,
            )

            cmake_path = self.output_dir / "cmake" / "starm-clang.cmake"
            cmake_path.write_text(content, encoding="utf-8")
            logger.info("Generated: %s", cmake_path)

    def _generate_presets(self) -> None:
        """Generate CMakePresets.json."""
        template = self._env.get_template("CMakePresets.json.j2")

        # Default toolchain based on selection
        if self.toolchain == "clang":
            default_toolchain = "starm-clang"
        else:
            default_toolchain = "gcc-arm-none-eabi"

        content = template.render(
            default_toolchain=default_toolchain,
        )

        presets_path = self.output_dir / "CMakePresets.json"
        presets_path.write_text(content, encoding="utf-8")
        logger.info("Generated: %s", presets_path)

    def _categorize_sources(self) -> tuple[list[str], list[str]]:
        """
        Categorize source files into application and driver sources.

        :return: Tuple of (app_sources, driver_sources) path lists.
        """
        app_sources = []
        driver_sources = []

        for group in self.target.source_groups:
            for src_file in group.files:
                if not src_file.is_source:
                    continue

                # Skip Keil startup files (we use user-provided one)
                if src_file.file_type == FileType.ASM:
                    # Only include if it's the user's startup file
                    if self.startup_file:
                        app_sources.append(self.startup_file.name)
                    continue

                # Convert path
                converted_path = self._convert_source_path(src_file.path)

                # Categorize based on path patterns
                is_driver = any(
                    pattern in src_file.path for pattern in self.DRIVER_PATTERNS
                )

                if is_driver:
                    driver_sources.append(converted_path)
                else:
                    app_sources.append(converted_path)

        return app_sources, driver_sources

    def _convert_source_path(self, keil_path: str) -> str:
        """
        Convert a Keil relative path to CMake-compatible path.

        :param keil_path: Path from uvprojx file.
        :return: Converted path string.
        """
        normalized = normalize_path(keil_path)

        if self.standalone:
            # Remove leading ../
            while normalized.startswith("../"):
                normalized = normalized[3:]
            return normalized
        else:
            # Keep the path as-is but normalized
            return normalized

    def _convert_include_paths(self) -> list[str]:
        """
        Convert include paths to CMake-compatible paths.

        :return: List of converted include path strings.
        """
        converted = []

        for inc_path in self.target.include_paths:
            normalized = normalize_path(inc_path)

            if self.standalone:
                # Remove leading ../
                while normalized.startswith("../"):
                    normalized = normalized[3:]

            converted.append(normalized)

        return converted

    def _get_cpu_flags(self) -> str:
        """
        Get CPU compiler flags for the target.

        :return: CPU flags string.
        """
        cpu = self.target.cpu

        # Try exact match first
        if cpu in self.CPU_FLAGS_MAP:
            return self.CPU_FLAGS_MAP[cpu]

        # Try partial match
        for key, flags in self.CPU_FLAGS_MAP.items():
            if key in cpu:
                return flags

        # Default to Cortex-M3
        logger.warning("Unknown CPU %s, defaulting to Cortex-M3", cpu)
        return "-mcpu=cortex-m3"

    def _get_fpu_flags(self) -> str:
        """
        Get FPU compiler flags for the target.

        :return: FPU flags string (empty if no FPU).
        """
        if not self.target.fpu:
            return ""

        if self.target.fpu in self.FPU_FLAGS_MAP:
            return self.FPU_FLAGS_MAP[self.target.fpu]

        # Try to construct flags
        return f" -mfpu={self.target.fpu} -mfloat-abi=hard"
