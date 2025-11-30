"""
Parser for Keil scatter files (.sct).

Parses ARM scatter-loading description files into structured data.
"""

import re
from pathlib import Path

from src.models import ExecutionRegion, LoadRegion, SctScript
from src.utils.logger import logger


class SctParser:
    """Parser for Keil .sct scatter files."""

    # Regex patterns for parsing
    _COMMENT_PATTERN = re.compile(r";.*$", re.MULTILINE)
    _LOAD_REGION_PATTERN = re.compile(
        r"(\w+)\s+(0x[0-9A-Fa-f]+)\s+(0x[0-9A-Fa-f]+)\s*\{",
        re.MULTILINE,
    )
    _EXEC_REGION_PATTERN = re.compile(
        r"(\w+)\s+(0x[0-9A-Fa-f]+)\s+(0x[0-9A-Fa-f]+)\s*\{",
        re.MULTILINE,
    )

    def __init__(self, sct_path: Path) -> None:
        """
        Initialize the parser.

        :param sct_path: Path to the .sct file.
        :raises FileNotFoundError: If the file does not exist.
        """
        self.sct_path = Path(sct_path)
        if not self.sct_path.exists():
            raise FileNotFoundError(f"Scatter file not found: {sct_path}")

        self._content: str = ""

    def parse(self) -> SctScript:
        """
        Parse the .sct file and return an SctScript object.

        :return: Parsed SctScript with all load and execution regions.
        """
        logger.info("Parsing scatter file: %s", self.sct_path)

        # Read file content
        self._content = self.sct_path.read_text(encoding="utf-8")

        # Remove comments
        content = self._remove_comments(self._content)

        # Parse load regions
        load_regions = self._parse_load_regions(content)

        logger.info("Found %d load region(s)", len(load_regions))

        return SctScript(load_regions=load_regions)

    def _remove_comments(self, content: str) -> str:
        """
        Remove comments from SCT content.

        :param content: Raw SCT content.
        :return: Content with comments removed.
        """
        return self._COMMENT_PATTERN.sub("", content)

    def _parse_load_regions(self, content: str) -> list[LoadRegion]:
        """
        Parse all load regions from the content.

        Only parses top-level regions (not nested inside braces).

        :param content: SCT content without comments.
        :return: List of LoadRegion objects.
        """
        load_regions = []

        # Find all potential region headers
        matches = list(self._LOAD_REGION_PATTERN.finditer(content))

        for match in matches:
            # Check if this match is at the top level (not nested)
            # by counting unmatched braces before this position
            prefix = content[: match.start()]
            brace_depth = prefix.count("{") - prefix.count("}")

            if brace_depth > 0:
                # This is a nested region (execution region), skip it
                continue

            name = match.group(1)
            base_address = int(match.group(2), 16)
            size = int(match.group(3), 16)

            # Find the content of this load region (between { and matching })
            start_pos = match.end()

            # Find matching closing brace
            region_content = content[start_pos:]
            brace_count = 1
            actual_end = 0
            for j, char in enumerate(region_content):
                if char == "{":
                    brace_count += 1
                elif char == "}":
                    brace_count -= 1
                    if brace_count == 0:
                        actual_end = j
                        break

            region_content = region_content[:actual_end]

            # Parse execution regions within this load region
            exec_regions = self._parse_execution_regions(region_content)

            load_region = LoadRegion(
                name=name,
                base_address=base_address,
                size=size,
                execution_regions=exec_regions,
            )
            load_regions.append(load_region)

            logger.debug(
                "Load region: %s @ 0x%08X, size 0x%X",
                name,
                base_address,
                size,
            )

        return load_regions

    def _parse_execution_regions(self, content: str) -> list[ExecutionRegion]:
        """
        Parse execution regions from load region content.

        :param content: Content inside a load region.
        :return: List of ExecutionRegion objects.
        """
        exec_regions = []

        # Find all execution region headers
        matches = list(self._EXEC_REGION_PATTERN.finditer(content))

        for i, match in enumerate(matches):
            name = match.group(1)
            base_address = int(match.group(2), 16)
            size = int(match.group(3), 16)

            # Find the content of this execution region
            start_pos = match.end()

            # Find the closing brace
            region_content = content[start_pos:]
            brace_count = 1
            actual_end = 0
            for j, char in enumerate(region_content):
                if char == "{":
                    brace_count += 1
                elif char == "}":
                    brace_count -= 1
                    if brace_count == 0:
                        actual_end = j
                        break

            region_content = region_content[:actual_end]

            # Parse section specifications
            sections = self._parse_sections(region_content)

            exec_region = ExecutionRegion(
                name=name,
                base_address=base_address,
                size=size,
                sections=sections,
            )
            exec_regions.append(exec_region)

            logger.debug(
                "  Execution region: %s @ 0x%08X, size 0x%X, %d sections",
                name,
                base_address,
                size,
                len(sections),
            )

        return exec_regions

    def _parse_sections(self, content: str) -> list[str]:
        """
        Parse section specifications from execution region content.

        :param content: Content inside an execution region.
        :return: List of section specification strings.
        """
        sections = []

        # Split by newlines and process each line
        for line in content.split("\n"):
            line = line.strip()
            if line and not line.startswith(";"):
                sections.append(line)

        return sections

    def get_raw_content(self) -> str:
        """
        Get the raw content of the SCT file.

        :return: Raw file content as string.
        """
        if not self._content:
            self._content = self.sct_path.read_text(encoding="utf-8")
        return self._content


def parse_sct_string(content: str) -> SctScript:
    """
    Parse SCT content from a string.

    Useful for testing or when content is already in memory.

    :param content: SCT file content as string.
    :return: Parsed SctScript object.
    """
    # Create a temporary parser-like processing
    comment_pattern = re.compile(r";.*$", re.MULTILINE)
    content = comment_pattern.sub("", content)

    load_region_pattern = re.compile(
        r"(\w+)\s+(0x[0-9A-Fa-f]+)\s+(0x[0-9A-Fa-f]+)\s*\{",
        re.MULTILINE,
    )

    exec_region_pattern = re.compile(
        r"(\w+)\s+(0x[0-9A-Fa-f]+)\s+(0x[0-9A-Fa-f]+)\s*\{",
        re.MULTILINE,
    )

    load_regions = []
    matches = list(load_region_pattern.finditer(content))

    for i, match in enumerate(matches):
        name = match.group(1)
        base_address = int(match.group(2), 16)
        size = int(match.group(3), 16)

        start_pos = match.end()

        if i + 1 < len(matches):
            end_pos = matches[i + 1].start()
        else:
            end_pos = len(content)

        region_content = content[start_pos:end_pos]

        brace_count = 1
        actual_end = 0
        for j, char in enumerate(region_content):
            if char == "{":
                brace_count += 1
            elif char == "}":
                brace_count -= 1
                if brace_count == 0:
                    actual_end = j
                    break

        region_content = region_content[:actual_end]

        # Parse execution regions
        exec_regions = []
        exec_matches = list(exec_region_pattern.finditer(region_content))

        for ei, ematch in enumerate(exec_matches):
            ename = ematch.group(1)
            ebase = int(ematch.group(2), 16)
            esize = int(ematch.group(3), 16)

            estart = ematch.end()
            econtent = region_content[estart:]

            ebrace = 1
            eend = 0
            for j, char in enumerate(econtent):
                if char == "{":
                    ebrace += 1
                elif char == "}":
                    ebrace -= 1
                    if ebrace == 0:
                        eend = j
                        break

            econtent = econtent[:eend]
            sections = [
                line.strip()
                for line in econtent.split("\n")
                if line.strip() and not line.strip().startswith(";")
            ]

            exec_regions.append(
                ExecutionRegion(
                    name=ename,
                    base_address=ebase,
                    size=esize,
                    sections=sections,
                )
            )

        load_regions.append(
            LoadRegion(
                name=name,
                base_address=base_address,
                size=size,
                execution_regions=exec_regions,
            )
        )

    return SctScript(load_regions=load_regions)
