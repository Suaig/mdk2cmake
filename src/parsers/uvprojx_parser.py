"""
Parser for Keil uvprojx project files.

Extracts project configuration including source files, include paths,
preprocessor definitions, and memory configuration.
"""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from src.models import (
    FileType,
    KeilProject,
    KeilTarget,
    SourceFile,
    SourceGroup,
)
from src.utils.logger import logger


class UvprojxParser:
    """Parser for Keil .uvprojx XML project files."""

    def __init__(self, uvprojx_path: Path) -> None:
        """
        Initialize the parser.

        :param uvprojx_path: Path to the .uvprojx file.
        :raises FileNotFoundError: If the file does not exist.
        """
        self.uvprojx_path = Path(uvprojx_path)
        if not self.uvprojx_path.exists():
            raise FileNotFoundError(f"Project file not found: {uvprojx_path}")

        self.uvprojx_dir = self.uvprojx_path.parent
        self._tree: ET.ElementTree | None = None
        self._root: ET.Element | None = None

    def parse(self) -> KeilProject:
        """
        Parse the .uvprojx file and return a KeilProject object.

        :return: Parsed KeilProject with all targets and configurations.
        :raises ET.ParseError: If XML parsing fails.
        """
        logger.info("Parsing project file: %s", self.uvprojx_path)

        self._tree = ET.parse(self.uvprojx_path)
        self._root = self._tree.getroot()

        # Get project name from file
        project_name = self.uvprojx_path.stem

        # Parse all targets
        targets = self._parse_targets()

        logger.info("Found %d target(s) in project", len(targets))

        return KeilProject(
            name=project_name,
            path=self.uvprojx_path,
            targets=targets,
        )

    def _parse_targets(self) -> list[KeilTarget]:
        """
        Parse all targets from the project.

        :return: List of KeilTarget objects.
        """
        targets = []
        targets_elem = self._root.find("Targets")

        if targets_elem is None:
            logger.warning("No Targets element found in project")
            return targets

        for target_elem in targets_elem.findall("Target"):
            target = self._parse_single_target(target_elem)
            if target:
                targets.append(target)

        return targets

    def _parse_single_target(self, target_elem: ET.Element) -> KeilTarget | None:
        """
        Parse a single target element.

        :param target_elem: XML element for the target.
        :return: KeilTarget object or None if parsing fails.
        """
        # Get target name
        name_elem = target_elem.find("TargetName")
        if name_elem is None or not name_elem.text:
            logger.warning("Target without name found, skipping")
            return None

        target_name = name_elem.text
        logger.debug("Parsing target: %s", target_name)

        # Get target options
        target_option = target_elem.find("TargetOption")
        if target_option is None:
            logger.warning("No TargetOption for target %s", target_name)
            return None

        # Parse device and CPU info
        device, cpu, fpu = self._parse_device_info(target_option)

        # Parse memory configuration
        flash_start, flash_size, ram_start, ram_size = self._parse_memory_config(
            target_option
        )

        # Parse defines
        defines = self._parse_defines(target_option)

        # Parse include paths
        include_paths = self._parse_include_paths(target_option)

        # Parse source groups
        source_groups = self._parse_source_groups(target_elem)

        # Find SCT file
        sct_file = self._find_sct_file(target_option)

        # Get output name
        output_name = self._get_output_name(target_option, target_name)

        return KeilTarget(
            name=target_name,
            device=device,
            cpu=cpu,
            fpu=fpu,
            flash_start=flash_start,
            flash_size=flash_size,
            ram_start=ram_start,
            ram_size=ram_size,
            defines=defines,
            include_paths=include_paths,
            source_groups=source_groups,
            sct_file=sct_file,
            output_name=output_name,
        )

    def _parse_device_info(
        self, target_option: ET.Element
    ) -> tuple[str, str, str | None]:
        """
        Parse device, CPU, and FPU information.

        :param target_option: TargetOption XML element.
        :return: Tuple of (device, cpu, fpu).
        """
        common_option = target_option.find("TargetCommonOption")
        device = "Unknown"
        cpu = "Cortex-M3"  # Default
        fpu = None

        if common_option is not None:
            # Get device name
            device_elem = common_option.find("Device")
            if device_elem is not None and device_elem.text:
                device = device_elem.text

            # Parse CPU string for processor type and FPU
            cpu_elem = common_option.find("Cpu")
            if cpu_elem is not None and cpu_elem.text:
                cpu_str = cpu_elem.text

                # Extract CPU type
                cpu_match = re.search(r'CPUTYPE\("([^"]+)"\)', cpu_str)
                if cpu_match:
                    cpu = cpu_match.group(1)

                # Check for FPU
                fpu_match = re.search(r'FPU(\d)', cpu_str)
                if fpu_match and fpu_match.group(1) != "0":
                    # Determine FPU type based on CPU
                    if "M4" in cpu or "M7" in cpu:
                        fpu = "fpv4-sp-d16"
                    elif "M33" in cpu:
                        fpu = "fpv5-sp-d16"

        logger.debug("Device: %s, CPU: %s, FPU: %s", device, cpu, fpu)
        return device, cpu, fpu

    def _parse_memory_config(
        self, target_option: ET.Element
    ) -> tuple[int, int, int, int]:
        """
        Parse memory configuration (FLASH and RAM).

        :param target_option: TargetOption XML element.
        :return: Tuple of (flash_start, flash_size, ram_start, ram_size).
        """
        # Default values for STM32F103C8
        flash_start = 0x08000000
        flash_size = 0x10000  # 64KB
        ram_start = 0x20000000
        ram_size = 0x5000  # 20KB

        common_option = target_option.find("TargetCommonOption")
        if common_option is None:
            return flash_start, flash_size, ram_start, ram_size

        # Try to parse from Cpu string first
        cpu_elem = common_option.find("Cpu")
        if cpu_elem is not None and cpu_elem.text:
            cpu_str = cpu_elem.text

            # Parse IROM (Flash)
            irom_match = re.search(
                r"IROM\(0x([0-9A-Fa-f]+)-0x([0-9A-Fa-f]+)\)", cpu_str
            )
            if irom_match:
                flash_start = int(irom_match.group(1), 16)
                flash_end = int(irom_match.group(2), 16)
                flash_size = flash_end - flash_start + 1

            # Parse IRAM (RAM)
            iram_match = re.search(
                r"IRAM\(0x([0-9A-Fa-f]+)-0x([0-9A-Fa-f]+)\)", cpu_str
            )
            if iram_match:
                ram_start = int(iram_match.group(1), 16)
                ram_end = int(iram_match.group(2), 16)
                ram_size = ram_end - ram_start + 1

        # Also check OnChipMemories for more accurate info
        arm_ads = target_option.find("TargetArmAds")
        if arm_ads is not None:
            arm_misc = arm_ads.find("ArmAdsMisc")
            if arm_misc is not None:
                on_chip = arm_misc.find("OnChipMemories")
                if on_chip is not None:
                    # Check OCR_RVCT4 for ROM
                    ocr4 = on_chip.find("OCR_RVCT4")
                    if ocr4 is not None:
                        start_elem = ocr4.find("StartAddress")
                        size_elem = ocr4.find("Size")
                        if start_elem is not None and start_elem.text:
                            flash_start = int(start_elem.text, 16)
                        if size_elem is not None and size_elem.text:
                            flash_size = int(size_elem.text, 16)

                    # Check OCR_RVCT9 for RAM
                    ocr9 = on_chip.find("OCR_RVCT9")
                    if ocr9 is not None:
                        start_elem = ocr9.find("StartAddress")
                        size_elem = ocr9.find("Size")
                        if start_elem is not None and start_elem.text:
                            ram_start = int(start_elem.text, 16)
                        if size_elem is not None and size_elem.text:
                            ram_size = int(size_elem.text, 16)

        logger.debug(
            "Memory config: FLASH=0x%08X (%dKB), RAM=0x%08X (%dKB)",
            flash_start,
            flash_size // 1024,
            ram_start,
            ram_size // 1024,
        )
        return flash_start, flash_size, ram_start, ram_size

    def _parse_defines(self, target_option: ET.Element) -> list[str]:
        """
        Parse preprocessor definitions.

        :param target_option: TargetOption XML element.
        :return: List of define strings.
        """
        defines = []

        arm_ads = target_option.find("TargetArmAds")
        if arm_ads is None:
            return defines

        cads = arm_ads.find("Cads")
        if cads is None:
            return defines

        various = cads.find("VariousControls")
        if various is None:
            return defines

        define_elem = various.find("Define")
        if define_elem is not None and define_elem.text:
            # Defines are separated by commas or spaces
            raw_defines = define_elem.text.replace(",", " ").split()
            defines = [d.strip() for d in raw_defines if d.strip()]

        logger.debug("Found %d defines: %s", len(defines), defines)
        return defines

    def _parse_include_paths(self, target_option: ET.Element) -> list[str]:
        """
        Parse include paths.

        :param target_option: TargetOption XML element.
        :return: List of include path strings (relative to .uvprojx).
        """
        paths = []

        arm_ads = target_option.find("TargetArmAds")
        if arm_ads is None:
            return paths

        cads = arm_ads.find("Cads")
        if cads is None:
            return paths

        various = cads.find("VariousControls")
        if various is None:
            return paths

        inc_elem = various.find("IncludePath")
        if inc_elem is not None and inc_elem.text:
            # Paths are separated by semicolons
            raw_paths = inc_elem.text.split(";")
            paths = [p.strip() for p in raw_paths if p.strip()]

        logger.debug("Found %d include paths", len(paths))
        return paths

    def _parse_source_groups(self, target_elem: ET.Element) -> list[SourceGroup]:
        """
        Parse source file groups.

        :param target_elem: Target XML element.
        :return: List of SourceGroup objects.
        """
        groups = []
        groups_elem = target_elem.find("Groups")

        if groups_elem is None:
            return groups

        for group_elem in groups_elem.findall("Group"):
            group = self._parse_single_group(group_elem)
            if group:
                groups.append(group)

        logger.debug("Found %d source groups", len(groups))
        return groups

    def _parse_single_group(self, group_elem: ET.Element) -> SourceGroup | None:
        """
        Parse a single source group.

        :param group_elem: Group XML element.
        :return: SourceGroup object or None.
        """
        name_elem = group_elem.find("GroupName")
        if name_elem is None or not name_elem.text:
            return None

        group_name = name_elem.text
        files = []

        files_elem = group_elem.find("Files")
        if files_elem is not None:
            for file_elem in files_elem.findall("File"):
                source_file = self._parse_single_file(file_elem)
                if source_file:
                    files.append(source_file)

        return SourceGroup(name=group_name, files=files)

    def _parse_single_file(self, file_elem: ET.Element) -> SourceFile | None:
        """
        Parse a single file entry.

        :param file_elem: File XML element.
        :return: SourceFile object or None.
        """
        name_elem = file_elem.find("FileName")
        path_elem = file_elem.find("FilePath")
        type_elem = file_elem.find("FileType")

        if name_elem is None or path_elem is None:
            return None

        name = name_elem.text or ""
        path = path_elem.text or ""

        # Parse file type (default to C)
        file_type = FileType.C
        if type_elem is not None and type_elem.text:
            try:
                file_type = FileType(int(type_elem.text))
            except ValueError:
                logger.warning("Unknown file type: %s for %s", type_elem.text, name)

        return SourceFile(name=name, path=path, file_type=file_type)

    def _find_sct_file(self, target_option: ET.Element) -> str | None:
        """
        Find the scatter file path for this target.

        :param target_option: TargetOption XML element.
        :return: Path to .sct file or None.
        """
        arm_ads = target_option.find("TargetArmAds")
        if arm_ads is None:
            return None

        ldads = arm_ads.find("LDads")
        if ldads is None:
            return None

        scatter_elem = ldads.find("ScatterFile")
        if scatter_elem is not None and scatter_elem.text:
            sct_path = scatter_elem.text.strip()
            if sct_path:
                logger.debug("Found scatter file: %s", sct_path)
                return sct_path

        return None

    def _get_output_name(self, target_option: ET.Element, default: str) -> str:
        """
        Get the output file name for this target.

        :param target_option: TargetOption XML element.
        :param default: Default name if not specified.
        :return: Output name string.
        """
        common_option = target_option.find("TargetCommonOption")
        if common_option is not None:
            name_elem = common_option.find("OutputName")
            if name_elem is not None and name_elem.text:
                return name_elem.text

        return default

    def find_sct_files(self) -> list[Path]:
        """
        Find all .sct files in the project directory.

        :return: List of paths to .sct files.
        """
        sct_files = list(self.uvprojx_dir.rglob("*.sct"))
        logger.debug("Found %d .sct files in project directory", len(sct_files))
        return sct_files
