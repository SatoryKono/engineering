import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from jsonschema import ValidationError

from src.scripts.package_contract import ROOT
from src.scripts.verify_release import verify


class ReleaseManifest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.commit = "1" * 40
        self.packages: dict[str, dict[str, str]] = {}
        for name in ("toolkit", "memory", "agents"):
            self.packages[name] = {"wheel": f"{name}-1.0-py3-none-any.whl", "version": "1.0"}
            self.write_wheel(name, name, "1.0")

    def write_wheel(self, key: str, name: str, version: str) -> None:
        entry = self.packages[key]
        path = self.directory / entry["wheel"]
        with zipfile.ZipFile(path, "w") as wheel:
            wheel.writestr(f"{key}-1.0.dist-info/METADATA", f"Name: {name}\nVersion: {version}\n")
        entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()

    def write_manifest(self, commit: str | None = None) -> None:
        document = {
            "format_version": 1,
            "source_commit": self.commit if commit is None else commit,
            "schema_compatibility": ["1"],
            "packages": self.packages,
        }
        (self.directory / "manifest.json").write_text(json.dumps(document), encoding="utf-8")

    def test_release_cli(self) -> None:
        self.write_manifest()
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "src/scripts/verify_release.py"),
                str(self.directory),
                self.commit,
            ],
            cwd=self.directory,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn(self.commit, result.stdout)

    def test_commit_shape_and_identity(self) -> None:
        self.write_manifest("g" * 40)
        with self.assertRaises(ValidationError):
            verify(self.directory, self.commit)
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "commit"):
            verify(self.directory, "2" * 40)

    def test_digest_shape_and_value(self) -> None:
        for value, failure in [("wrong", ValidationError), ("0" * 64, ValueError)]:
            with self.subTest(value=value):
                self.packages["memory"]["sha256"] = value
                self.write_manifest()
                with self.assertRaises(failure):
                    verify(self.directory, self.commit)

    def test_wheel_filename_identity(self) -> None:
        for filename in ("other-1.0-py3-none-any.whl", "memory-2.0-py3-none-any.whl"):
            with self.subTest(filename=filename):
                entry = self.packages["memory"]
                (self.directory / entry["wheel"]).rename(self.directory / filename)
                entry["wheel"] = filename
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, "filename"):
                    verify(self.directory, self.commit)

    def test_rehashed_metadata_name_and_version(self) -> None:
        for name, version in (("agents", "1.0"), ("memory", "2.0")):
            with self.subTest(name=name, version=version):
                self.write_wheel("memory", name, version)
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, "metadata differs for memory"):
                    verify(self.directory, self.commit)

    def test_missing_and_extra_distribution(self) -> None:
        self.packages["extra"] = self.packages["memory"]
        self.write_manifest()
        with self.assertRaises(ValidationError):
            verify(self.directory, self.commit)
        del self.packages["extra"], self.packages["memory"]
        self.write_manifest()
        with self.assertRaises(ValidationError):
            verify(self.directory, self.commit)

    def test_missing_and_extra_wheel(self) -> None:
        self.write_manifest()
        extra = self.directory / "extra-1.0-py3-none-any.whl"
        extra.touch()
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify(self.directory, self.commit)
        extra.unlink()
        (self.directory / self.packages["memory"]["wheel"]).unlink()
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify(self.directory, self.commit)
