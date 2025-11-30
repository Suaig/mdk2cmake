"""
Path conversion utilities for MDK2CMake.

Handles conversion between Keil project paths and CMake paths.
"""

from pathlib import Path, PurePosixPath


def normalize_path(path: str) -> str:
    """
    Normalize a path string by converting backslashes to forward slashes.

    :param path: Input path string.
    :return: Normalized path with forward slashes.
    """
    return path.replace("\\", "/")


def convert_keil_path_to_cmake(
    keil_path: str,
    uvprojx_dir: Path,
    output_dir: Path,
    standalone: bool = False,
) -> str:
    """
    Convert a Keil relative path to a CMake-compatible path.

    :param keil_path: Relative path from .uvprojx file (e.g., "../Core/Src/main.c").
    :param uvprojx_dir: Directory containing the .uvprojx file.
    :param output_dir: Target output directory for CMake project.
    :param standalone: If True, paths are relative to output_dir root.
    :return: CMake-compatible relative path string.
    """
    # Normalize the path
    normalized = normalize_path(keil_path)

    # Resolve to absolute path
    abs_path = (uvprojx_dir / normalized).resolve()

    if standalone:
        # In standalone mode, compute relative path from output_dir
        try:
            rel_path = abs_path.relative_to(output_dir)
            return str(PurePosixPath(rel_path))
        except ValueError:
            # Path is outside output_dir, return as-is
            return str(PurePosixPath(abs_path))
    else:
        # In-place mode: compute relative path from output_dir
        try:
            rel_path = abs_path.relative_to(output_dir)
            return str(PurePosixPath(rel_path))
        except ValueError:
            # Path is outside, use relative path with ..
            try:
                rel_path = Path("..") / abs_path.relative_to(output_dir.parent)
                return str(PurePosixPath(rel_path))
            except ValueError:
                # Fall back to absolute path
                return str(PurePosixPath(abs_path))


def make_cmake_relative_path(path: str, from_subdir: str = "cmake/stm32cubemx") -> str:
    """
    Adjust a path to be relative from a CMake subdirectory.

    Used for paths in cmake/stm32cubemx/CMakeLists.txt that need to reference
    files relative to the project root.

    :param path: Path relative to project root.
    :param from_subdir: Subdirectory depth (e.g., "cmake/stm32cubemx").
    :return: Path with appropriate "../" prefix.
    """
    depth = len(Path(from_subdir).parts)
    prefix = "/".join([".."] * depth)
    return f"{prefix}/{path}"


def get_relative_path(source: Path, target: Path) -> str:
    """
    Get relative path from source directory to target file/directory.

    :param source: Source directory.
    :param target: Target file or directory.
    :return: Relative path as string with forward slashes.
    """
    try:
        rel = target.relative_to(source)
        return str(PurePosixPath(rel))
    except ValueError:
        # Find common ancestor and build relative path
        source_parts = source.resolve().parts
        target_parts = target.resolve().parts

        # Find common prefix length
        common_len = 0
        for s, t in zip(source_parts, target_parts):
            if s == t:
                common_len += 1
            else:
                break

        # Build relative path
        up_count = len(source_parts) - common_len
        down_parts = target_parts[common_len:]

        rel_parts = [".."] * up_count + list(down_parts)
        return "/".join(rel_parts)
