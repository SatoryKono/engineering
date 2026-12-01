"""Check direct internal edges in Python, distribution metadata and launchers."""

import ast
import re
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from src.scripts.package_contract import PackageContract, read_contract

LAUNCH = {".sh", ".ps1", ".cmd", ".bat", ".yaml", ".yml", ".json", ".cfg", ".ini", ".toml"}
COMMAND_START = (
    r"""(?:^|[;&|]|["']?\b(?:run|command)["']?\s*[:=])\s*(?:&\s*)?["']?(?:(?:exec|uv\s+run)\s+)?"""
)
MODULE_COMMAND = re.compile(
    COMMAND_START + r"(?:python(?:\d+(?:\.\d+)?)?|py)(?:\.exe)?"
    r"(?:\s+-[\w.]+)*?\s+-m\s+['\"]?([A-Za-z_]\w*(?:\.\w+)*)",
    re.I | re.M,
)


def python_edges(source: str) -> Iterator[tuple[str, str]]:
    tree = ast.parse(source)
    loaders = {"__import__", "importlib.import_module"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name == "importlib" and item.asname:
                    loaders.add(f"{item.asname}.import_module")
                yield "import", item.name
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            if node.module == "importlib":
                loaders.update(
                    item.asname or item.name for item in node.names if item.name == "import_module"
                )
            yield "from-import", node.module
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and ast.unparse(node.func) in loaders:
            argument = (
                node.args[0]
                if node.args
                else next((kw.value for kw in node.keywords if kw.arg == "name"), None)
            )
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                yield "dynamic-import", argument.value


def metadata_edges(data: dict[str, Any]) -> Iterator[tuple[str, str, str]]:
    project = data.get("project", {})
    requirement_lists = {
        "project.dependencies": project.get("dependencies", []),
        "build-system.requires": data.get("build-system", {}).get("requires", []),
        **{
            f"project.optional-dependencies.{extra}": values
            for extra, values in project.get("optional-dependencies", {}).items()
        },
        **{
            f"dependency-groups.{group}": values
            for group, values in data.get("dependency-groups", {}).items()
        },
    }
    for field, requirements in requirement_lists.items():
        for value in requirements:
            if (
                isinstance(value, dict)
                and field.startswith("dependency-groups.")
                and "include-group" in value
            ):
                continue  # The referenced group's requirements are checked in their own row.
            yield "dist", field, Requirement(value).name
    uv = data.get("tool", {}).get("uv", {})
    for name in uv.get("sources", {}):
        yield "dist", "tool.uv.sources", name
    for group in (
        "dev-dependencies",
        "constraint-dependencies",
        "override-dependencies",
        "build-constraint-dependencies",
    ):
        for requirement in uv.get(group, []):
            yield "dist", f"tool.uv.{group}", Requirement(requirement).name
    groups = {
        "project.scripts": project.get("scripts", {}),
        "project.gui-scripts": project.get("gui-scripts", {}),
    }
    groups.update(
        {
            f"project.entry-points.{key}": value
            for key, value in project.get("entry-points", {}).items()
        }
    )
    for field, points in groups.items():
        for target in points.values():
            yield "module", field, target.partition(":")[0].strip()
    backend = data.get("build-system", {}).get("build-backend")
    if backend:
        yield "module", "build-system.build-backend", backend.partition(":")[0]


def violations(root: Path, contract: PackageContract | None = None) -> list[str]:
    contract = contract or read_contract()
    errors = []
    for package in contract.packages:
        blocked = [
            p
            for p in contract.packages
            if p.distribution != package.distribution and p.distribution not in package.allowed
        ]
        distributions = set(contract.bioetl_distributions)
        modules = set(contract.bioetl_imports)
        for target in blocked:
            distributions.update([target.distribution, *target.legacy_distributions])
            modules.update([target.namespace, *target.legacy_imports])
        command_names = "|".join(
            map(re.escape, sorted(distributions | modules, key=len, reverse=True))
        )
        direct_command = re.compile(
            COMMAND_START + "(" + command_names + r")(?:\.exe)?(?=['\"\s;&|]|$)", re.I | re.M
        )
        for path in sorted((root / package.directory).rglob("*")):
            if not path.is_file() or (
                path.suffix not in LAUNCH | {".py"} and path.name != "Makefile"
            ):
                continue
            source = path.read_text(encoding="utf-8")
            edges: list[tuple[str, str, str]] = []
            if path.suffix == ".py":
                edges.extend(("module", form, value) for form, value in python_edges(source))
            elif path.name == "pyproject.toml":
                edges.extend(metadata_edges(tomllib.loads(source)))
            else:
                source = "\n".join(
                    line for line in source.splitlines() if not line.lstrip().startswith("#")
                )
                edges.extend(("module", "shell -m", m[1]) for m in MODULE_COMMAND.finditer(source))
                edges.extend(
                    ("command", "shell command", m[1]) for m in direct_command.finditer(source)
                )
            for kind, form, value in edges:
                if (
                    kind == "command"
                    or (kind == "module" and value.split(".")[0] in modules)
                    or (kind == "dist" and canonicalize_name(value) in distributions)
                ):
                    errors.append(
                        f"ENG-001 {package.distribution} {path.relative_to(root).as_posix()} {form}: {value}"
                    )
    return errors
