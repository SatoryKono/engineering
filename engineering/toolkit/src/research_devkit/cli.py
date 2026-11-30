"""Command line for project-neutral file merging."""

import argparse
import sys
from pathlib import Path

from .cli_dispatch import print_help, print_unknown_command
from .context import ProjectContext
from .file_merger import collect_files, merge_files, sort_files


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in {"--help", "-h"}:
        print_help("Usage: toolkit merge [options]\n")
        return 0
    if args[0] != "merge":
        return print_unknown_command(args[0], {}, extra_available=("merge",))
    return merge(args[1:])


def merge(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="toolkit merge")
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--extension", required=True, action="append")
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--encoding", default="utf-8")
    parser.add_argument(
        "--sort", choices=("alphabetical", "by_extension", "none"), default="alphabetical"
    )
    args = parser.parse_args(argv)
    context = ProjectContext(args.root)
    directory = context.input_path(args.input)
    if not directory.is_dir():
        parser.error("input must be a directory")
    files = collect_files(directory, set(args.extension), set(args.exclude))
    merge_files(
        sort_files(files, args.sort), args.output, directory, args.encoding, context=context
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
