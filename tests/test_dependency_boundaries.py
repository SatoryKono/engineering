"""Regression tests for the directed engineering package graph."""

import tempfile
import unittest
from pathlib import Path

from scripts.dependency_boundaries import violations
from scripts.package_contract import ROOT


class DependencyBoundaries(unittest.TestCase):
    def test_checkout(self) -> None:
        self.assertEqual(violations(ROOT), [])

    def test_forbidden_edges(self) -> None:
        cases = [
            ("toolkit", "a.py", "import bioetl.example", "import"),
            ("toolkit", "a.py", "from repo_memory import read", "from-import"),
            ("toolkit", "a.py", "import repo_ai_tools", "import"),
            ("memory", "a.py", "importlib.import_module('repo_ai_tools.doctor')", "dynamic-import"),
            (
                "memory",
                "a.py",
                "from importlib import import_module as load\nload(name='repo_ai_tools')",
                "dynamic-import",
            ),
            ("memory", "a.py", "__import__('repo_ai_tools.cli')", "dynamic-import"),
            ("memory", "run.ps1", "py -3.13 -m bioetl.run", "shell -m"),
            ("ai", "run.sh", "python -m bioetl_engineering.cli", "shell -m"),
            ("memory", "job.yml", "run: python -m repo_ai_tools.doctor", "shell -m"),
            ("toolkit", "job.json", '{"run": "python -m repo_memory.job"}', "shell -m"),
            ("ai", "Makefile", "check:\n\tmemory --help", "shell command"),
            (
                "toolkit",
                "pyproject.toml",
                '[project]\ndependencies = ["repo-memory>=1"]',
                "project.dependencies",
            ),
            (
                "toolkit",
                "pyproject.toml",
                '[project]\ndependencies = ["Agents>=1"]',
                "project.dependencies",
            ),
            (
                "memory",
                "pyproject.toml",
                '[project.optional-dependencies]\ntest = ["agents>=1"]',
                "project.optional-dependencies.test",
            ),
            (
                "ai",
                "pyproject.toml",
                '[project]\ndependencies = ["memory"]',
                "project.dependencies",
            ),
            (
                "memory",
                "pyproject.toml",
                '[project.scripts]\ncheck = "repo_ai_tools.cli:main"',
                "project.scripts",
            ),
            (
                "toolkit",
                "pyproject.toml",
                '[project.gui-scripts]\nview = "repo_memory.ui:start"',
                "project.gui-scripts",
            ),
            (
                "toolkit",
                "pyproject.toml",
                '[project.entry-points.plugins]\nx = "repo_memory.plugin:hook"',
                "project.entry-points.plugins",
            ),
            (
                "toolkit",
                "pyproject.toml",
                '[dependency-groups]\ndev = ["bioetl_engineering"]',
                "dependency-groups.dev",
            ),
            (
                "ai",
                "pyproject.toml",
                '[build-system]\nrequires = ["Repo.Memory"]',
                "build-system.requires",
            ),
            (
                "memory",
                "pyproject.toml",
                "[tool.uv.sources]\nagents = { workspace = true }",
                "tool.uv.sources",
            ),
        ]
        for folder, filename, source, form in cases:
            with self.subTest(folder=folder, source=source), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / "engineering" / folder / filename
                path.parent.mkdir(parents=True)
                path.write_text(source, encoding="utf-8")
                distro = "agents" if folder == "ai" else folder
                issues = violations(root)
                self.assertEqual(len(issues), 1)
                self.assertIn(
                    f"ENG-001 {distro} engineering/{folder}/{filename} {form}:", issues[0]
                )

    def test_allowed_edges(self) -> None:
        cases = [
            ("toolkit", "a.py", "import repo_memory_helpers\nimport agents"),
            (
                "toolkit",
                "pyproject.toml",
                '[project]\ndependencies = ["agents-helper>=1", "memoryful"]',
            ),
            (
                "toolkit",
                "run.sh",
                "python -m repo_memory_extra\nagents-helper --help\necho 'python -m repo_memory'",
            ),
            (
                "memory",
                "pyproject.toml",
                '[project.optional-dependencies]\nproof = ["toolkit[evidence]>=1"]',
            ),
            ("ai", "pyproject.toml", '[project]\ndependencies = ["toolkit"]'),
            ("ai", "a.py", "from research_devkit import paths"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder, filename, source in cases:
                path = root / "engineering" / folder / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source, encoding="utf-8")
            self.assertEqual(violations(root), [])
