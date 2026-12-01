import os
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from src.scripts.check_packages import check_packages
from src.scripts.package_contract import presence_error, read_contract


class PackagePresence(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        source = read_contract()
        self.contract = replace(
            source,
            packages=[replace(p, state="planned", installed_tests=None) for p in source.packages],
        )
        self.planned = self.contract.packages[0]
        self.required = replace(self.planned, state="transferred")
        self.directory = self.root / self.planned.directory

    def test_planned_absent_and_report(self) -> None:
        summary = self.root / "summary"
        self.assertTrue(check_packages(self.root, self.contract, "fixture", "PASS", summary))
        for p in self.contract.packages:
            self.assertIn(
                f"| {p.distribution} | planned | NOT_RUN | NOT_RUN | NOT_RUN |",
                summary.read_text(encoding="utf-8"),
            )

    def test_partial_and_unexpected_package(self) -> None:
        self.directory.mkdir(parents=True)
        self.assertIn("ENG-007", presence_error(self.root, self.planned) or "")
        self.assertIn("ENG-007", presence_error(self.root, self.required) or "")
        self.install_source_fixture()
        self.assertIn("ENG-007", presence_error(self.root, self.planned) or "")

    def install_source_fixture(self) -> None:
        src = self.directory / "src" / self.planned.namespace
        src.mkdir(parents=True)
        (src / "__init__.py").write_text("def ping() -> int: return 1\n", encoding="utf-8")
        (self.directory / "pyproject.toml").write_text(
            f'[project]\nname = "{self.planned.distribution}"\nversion = "1.0"\n', encoding="utf-8"
        )

    def test_required_missing_fails_gate(self) -> None:
        contract = replace(self.contract, packages=[self.required])
        self.assertFalse(check_packages(self.root, contract, "fixture", "PASS"))

    def test_transferred_package_and_identity(self) -> None:
        self.install_source_fixture()
        self.assertIsNone(presence_error(self.root, self.required))
        (self.directory / "pyproject.toml").write_text(
            '[project]\nname = "wrong"\n', encoding="utf-8"
        )
        self.assertIn("project.name", presence_error(self.root, self.required) or "")

    def test_transferred_fixture_build_install_import_without_index(self) -> None:
        distribution = replace(self.required, namespace="toolkit_fixture")
        source = self.directory / "src" / distribution.namespace
        source.mkdir(parents=True)
        (source / "__init__.py").write_text("value = 1\n", encoding="utf-8")
        shutil.copyfile(
            Path(__file__).with_name("fixtures") / "synthetic_backend.py",
            self.directory / "synthetic_backend.py",
        )
        (self.directory / "pyproject.toml").write_text(
            '[build-system]\nrequires = []\nbuild-backend = "synthetic_backend"\nbackend-path = ["."]\n'
            '[project]\nname = "toolkit"\nversion = "1.0"\n',
            encoding="utf-8",
        )
        summary = self.root / "summary"
        with patch.dict(os.environ, {"PIP_NO_INDEX": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}):
            self.assertTrue(
                check_packages(
                    self.root,
                    replace(self.contract, packages=[distribution]),
                    "synthetic",
                    "PASS",
                    summary,
                )
            )
        self.assertIn(
            "| toolkit | transferred | PASS | PASS | PASS |", summary.read_text(encoding="utf-8")
        )
