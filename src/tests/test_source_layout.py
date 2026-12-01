"""Enforce the source root for tracked executable code."""
import os
import subprocess
import unittest
from pathlib import PurePosixPath

from src.scripts.package_contract import ROOT


def outside_source(path: str, mode: str) -> bool:
    item = PurePosixPath(path)
    return item.parts[0] != "src" and (
        mode == "100755" or item.suffix.lower() in {
            ".py", ".pyi", ".sh", ".ps1", ".bat", ".cmd", ".js", ".ts", ".rs",
            ".go", ".c", ".cpp", ".java", ".rb", ".ipynb",
        }
    )


class SourceLayout(unittest.TestCase):
    def test_tracked_code(self) -> None:
        result = subprocess.check_output(
            ["git", "-c", f"safe.directory={ROOT.as_posix()}", "ls-files", "--stage", "-z"],
            cwd=ROOT,
        )
        misplaced = []
        for entry in result.split(b"\0"):
            if entry:
                metadata, raw_path = entry.split(b"\t", 1)
                path = os.fsdecode(raw_path)
                if outside_source(path, metadata.split()[0].decode()):
                    misplaced.append(path)
        self.assertEqual(misplaced, [])

    def test_code_at_root_is_rejected(self) -> None:
        self.assertTrue(outside_source("scripts/check.py", "100644"))
        self.assertTrue(outside_source("bin/check", "100755"))
        self.assertFalse(outside_source("src/toolkit/check.py", "100644"))
