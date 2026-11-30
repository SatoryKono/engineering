#!/usr/bin/env python3
"""File merger script for combining multiple files into a single output file.

This script recursively traverses a directory, filters files by extensions,
and combines their contents into a single output file with metadata headers.
"""

import sys
from pathlib import Path

from .context import ProjectContext
from .paths import ensure_path_within_root


def should_exclude_dir(dir_path: Path, exclude_dirs: set[str]) -> bool:
    """Check if directory should be excluded from traversal.

    Args:
        dir_path: Directory path to check.
        exclude_dirs: Set of directory names to exclude.

    Returns:
        True if directory should be excluded, False otherwise.
    """
    return dir_path.name in exclude_dirs


def collect_files(input_dir: Path, extensions: set[str], exclude_dirs: set[str]) -> list[Path]:
    """Recursively collect files matching specified extensions.

    Args:
        input_dir: Root directory to scan.
        extensions: Set of file extensions to include (without dots).
        exclude_dirs: Set of directory names to exclude.

    Returns:
        List of Path objects for matching files.
    """
    files: list[Path] = []

    for item in input_dir.rglob("*"):
        # Skip excluded directories
        if any(should_exclude_dir(parent, exclude_dirs) for parent in item.parents):
            continue

        # Check if file matches extensions
        if item.is_file() and item.suffix.lstrip(".") in extensions:
            files.append(item)

    return files


def sort_files(files: list[Path], sort_method: str) -> list[Path]:
    """Sort files according to specified method.

    Args:
        files: List of file paths.
        sort_method: Sorting method - 'alphabetical', 'by_extension', or 'none'.

    Returns:
        Sorted list of file paths.
    """
    if sort_method == "alphabetical":
        return sorted(files, key=lambda p: str(p))
    elif sort_method == "by_extension":
        return sorted(files, key=lambda p: (p.suffix, str(p)))
    else:  # none
        return files


def _tree_child_prefix(prefix: str, is_last: bool) -> str:
    return prefix + ("    " if is_last else "│   ")


def _format_tree_node(prefix: str, name: str, *, is_dir: bool = False, is_last: bool = True) -> str:
    suffix = "/" if is_dir else ""
    if prefix == "":
        return f"{name}{suffix}"
    connector = "└── " if is_last else "├── "
    return f"{prefix}{connector}{name}{suffix}"


def _iter_tree_items(directory: Path, exclude_dirs: set[str]) -> list[Path] | None:
    try:
        items = sorted(directory.iterdir(), key=lambda path: (not path.is_dir(), path.name))
    except (PermissionError, OSError):
        return None
    return [item for item in items if not (item.is_dir() and item.name in exclude_dirs)]


def merge_files(
    files: list[Path],
    output_file: Path,
    input_dir: Path,
    encoding: str,
    *,
    context: ProjectContext | None = None,
) -> tuple[int, int, dict[str, int]]:
    """Merge files into a single output file.

    Args:
        files: List of file paths to merge.
        output_file: Output file path.
        input_dir: Input directory (for relative path calculation).
        encoding: File encoding.

    Returns:
        Tuple of (files_processed, total_bytes, extension_counts).
    """
    files_processed = 0
    total_bytes = 0
    extension_counts: dict[str, int] = {}

    if context is None:
        context = ProjectContext(input_dir.resolve())
        input_root = context.repo_root
    else:
        input_root = context.input_path(input_dir)
    output_file = context.output_path(output_file)
    # Keep the collected spelling for headers and resolve a separate path for I/O.
    inputs: list[tuple[Path, Path]] = []
    for path in files:
        if path.is_relative_to(input_dir):
            relative = path.relative_to(input_dir)
        elif path.is_absolute():
            relative = path.relative_to(input_root)
        elif input_dir.is_absolute():
            relative = path
        else:
            raise ValueError(f"input path is outside {input_dir}: {path}")
        file_path = ensure_path_within_root(input_root / relative, input_root)
        if file_path == output_file or (
            output_file.exists() and file_path.exists() and file_path.samefile(output_file)
        ):
            raise ValueError("merge destination is also an input")
        inputs.append((relative, file_path))
    with output_file.open("w", encoding=encoding) as outf:
        for rel_path, file_path in inputs:
            try:
                # Read file content
                content = file_path.read_text(encoding=encoding)
                file_size = len(content.encode(encoding))

                # Write header and content
                separator = "=" * 80
                outf.write(f"{separator}\n")
                outf.write(f"File: {rel_path.name}\n")
                outf.write(f"Path: {rel_path}\n")
                outf.write(f"{separator}\n")
                outf.write(content)
                if not content.endswith("\n"):
                    outf.write("\n")
                outf.write("\n")

                # Update statistics
                files_processed += 1
                total_bytes += file_size
                ext = rel_path.suffix.lstrip(".")
                extension_counts[ext] = extension_counts.get(ext, 0) + 1

            except UnicodeDecodeError as e:
                print(
                    f"Warning: Skipping {file_path} due to encoding error: {e}",
                    file=sys.stderr,
                )
            except Exception as e:
                print(
                    f"Warning: Skipping {file_path} due to error: {e}",
                    file=sys.stderr,
                )

    return files_processed, total_bytes, extension_counts


def format_bytes(num_bytes: int) -> str:
    """Format bytes into human-readable string.

    Args:
        num_bytes: Number of bytes.

    Returns:
        Formatted string (e.g., '1.5 KB', '2.3 MB').
    """
    size = float(num_bytes)
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


def print_statistics(
    files_processed: int, total_bytes: int, extension_counts: dict[str, int]
) -> None:
    """Print processing statistics.

    Args:
        files_processed: Number of files processed.
        total_bytes: Total size in bytes.
        extension_counts: Dictionary mapping extensions to file counts.
    """
    print("\n" + "=" * 80)
    print("STATISTICS")
    print("=" * 80)
    print(f"Files processed: {files_processed}")
    print(f"Total size: {format_bytes(total_bytes)}")
    print("\nBreakdown by extension:")
    for ext, count in sorted(extension_counts.items()):
        print(f"  .{ext}: {count} file(s)")
    print("=" * 80)


def generate_tree_structure(
    directory: Path,
    exclude_dirs: set[str],
    prefix: str = "",
    is_last: bool = True,
) -> list[str]:
    """Generate tree structure lines for a directory.

    Args:
        directory: Directory to generate tree for.
        exclude_dirs: Set of directory names to exclude.
        prefix: Current line prefix for indentation.
        is_last: Whether this is the last item in parent directory.

    Returns:
        List of formatted tree lines.
    """
    lines: list[str] = []

    dir_name = directory.name if directory.name else str(directory)
    lines.append(_format_tree_node(prefix, dir_name, is_dir=True, is_last=is_last))

    items = _iter_tree_items(directory, exclude_dirs)
    if items is None:
        return lines

    # Process items
    for idx, item in enumerate(items):
        is_last_item = idx == len(items) - 1
        child_prefix = _tree_child_prefix(prefix, is_last)

        if item.is_symlink() or item.is_junction():
            lines.append(_format_tree_node(child_prefix, f"{item.name}@", is_last=is_last_item))
            continue
        if item.is_dir():
            lines.extend(generate_tree_structure(item, exclude_dirs, child_prefix, is_last_item))
            continue
        lines.append(_format_tree_node(child_prefix, item.name, is_last=is_last_item))

    return lines
