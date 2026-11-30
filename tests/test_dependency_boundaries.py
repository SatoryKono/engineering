"""Enforce the rev03 package graph, including non-Python launch surfaces."""

import ast
import re
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = {
    "toolkit": ("bioetl", "bioetl_engineering", "memory", "repo_memory", "repo_ai_tools"),
    "memory": ("bioetl", "bioetl_engineering", "repo_ai_tools"),
    "ai": ("bioetl", "bioetl_engineering"),
}
LAUNCH_FILES = {".sh", ".ps1", ".cmd", ".bat", ".yaml", ".yml", ".json", ".cfg", ".ini", ".toml"}


def python_references(source: str) -> list[str]:
    references: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            references.extend(name.name.split(".")[0] for name in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            references.append(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and node.args:
            func = ast.unparse(node.func)
            arg = node.args[0]
            if func in {"importlib.import_module", "__import__"} and isinstance(arg, ast.Constant):
                if isinstance(arg.value, str):
                    references.append(arg.value.split(".")[0])
    return references


def launch_text(path: Path, source: str) -> str:
    if path.name == "pyproject.toml":
        data = tomllib.loads(source)
        project = data.get("project", {})
        fields = ("dependencies", "optional-dependencies", "scripts", "gui-scripts", "entry-points")
        return repr([project.get(key) for key in fields] + [
            data.get("build-system"), data.get("dependency-groups"), data.get("tool", {}).get("uv")
        ])
    return "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("#"))


def violations(root: Path) -> list[str]:
    errors = []
    for package, blocked in FORBIDDEN.items():
        directory = root / "engineering" / package
        pattern = re.compile(
            r"(?<![a-z0-9_-])(?:" + "|".join(blocked).replace("_", "[-_]") + r")(?![a-z0-9_-])",
            re.IGNORECASE,
        )
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix == ".py":
                found = sorted(set(python_references(path.read_text(encoding="utf-8"))) & set(blocked))
            elif path.suffix in LAUNCH_FILES or path.name == "Makefile":
                found = sorted(set(pattern.findall(launch_text(path, path.read_text(encoding="utf-8")))))
            else:
                continue
            if found:
                errors.append(f"{path.relative_to(root)}: {', '.join(found)}")
    return errors


class DependencyBoundaries(unittest.TestCase):
    def test_checkout(self) -> None:
        self.assertEqual(violations(ROOT), [])

    def test_allowed_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for package in FORBIDDEN:
                folder = Path(tmp) / "engineering" / package
                folder.mkdir(parents=True)
                source = "from pathlib import Path" if package == "toolkit" else "import research_devkit"
                (folder / "example.py").write_text(source, encoding="utf-8")
            self.assertEqual(violations(Path(tmp)), [])

    def test_forbidden_edges(self) -> None:
        cases = [
            ("toolkit", "a.py", "import bioetl.example"),
            ("toolkit", "a.py", "from repo_memory import read"),
            ("toolkit", "a.py", "import repo_ai_tools"),
            ("memory", "a.py", "importlib.import_module('repo_ai_tools.doctor')"),
            ("memory", "run.ps1", "python -m bioetl.run"),
            ("ai", "run.sh", "python -m bioetl_engineering.cli"),
            ("memory", "job.yml", "run: python -m repo_ai_tools.doctor"),
            ("toolkit", "pyproject.toml", '[project]\ndependencies = ["repo-memory>=1"]'),
            ("memory", "pyproject.toml", '[project.scripts]\ncheck = "repo_ai_tools.cli:main"'),
        ]
        for package, filename, source in cases:
            with self.subTest(package=package, source=source), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / "engineering" / package
                folder.mkdir(parents=True)
                (folder / filename).write_text(source, encoding="utf-8")
                self.assertEqual(len(violations(Path(tmp))), 1)
