"""Read package identities and check the source layout declared in the contract."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs/architecture/package-contract.toml"


@dataclass(frozen=True)
class Package:
    distribution: str
    namespace: str
    directory: str
    state: Literal["planned", "transferred"]
    allowed: list[str]
    legacy_distributions: list[str]
    legacy_imports: list[str]
    installed_tests: str | None = None


@dataclass(frozen=True)
class PackageContract:
    packages: list[Package]
    bioetl_distributions: list[str]
    bioetl_imports: list[str]


def read_contract(path: Path = CONTRACT) -> PackageContract:
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    return PackageContract(
        [Package(**row) for row in data["packages"]],
        data["bioetl_distributions"],
        data["bioetl_imports"],
    )


def presence_error(root: Path, package: Package) -> str | None:
    directory = root / package.directory
    if package.state == "planned":
        if not directory.exists() and not directory.is_symlink():
            return None
        return f"ENG-007 {package.distribution}: unexpected planned directory {package.directory}"
    if package.state != "transferred":
        return f"ENG-007 {package.distribution}: unknown state {package.state}"
    metadata = directory / "pyproject.toml"
    module = directory / "src" / package.namespace / "__init__.py"
    if not metadata.is_file() or not module.is_file():
        return f"ENG-007 {package.distribution}: require {metadata.name} and src/{package.namespace}/__init__.py in {package.directory}"
    with metadata.open("rb") as stream:
        name = tomllib.load(stream).get("project", {}).get("name")
    if not isinstance(name, str) or canonicalize_name(name) != package.distribution:
        return f"ENG-007 {package.directory}: expected project.name {package.distribution}"
    return None
