import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from jsonschema import ValidationError

from scripts.verify_release import verify


class ReleaseManifest(unittest.TestCase):
    def test_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            packages = {}
            for name in ("research-dev-toolkit", "repo-memory", "repo-ai-tools"):
                stem = name.replace("-", "_") + "-1.0"
                path = directory / f"{stem}-py3-none-any.whl"
                with zipfile.ZipFile(path, "w") as wheel:
                    wheel.writestr(f"{stem}.dist-info/METADATA", f"Name: {name}\nVersion: 1.0\n")
                packages[name] = {
                    "wheel": path.name, "version": "1.0",
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            commit = "1" * 40
            manifest = {"format_version": 1, "source_commit": commit,
                        "schema_compatibility": ["1"], "packages": packages}
            file = directory / "manifest.json"
            file.write_text(json.dumps(manifest), encoding="utf-8")
            verify(directory, commit)
            with self.assertRaisesRegex(ValueError, "commit"):
                verify(directory, "2" * 40)
            entry = packages["repo-memory"]
            entry["version"] = "2.0"
            file.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "filename"):
                verify(directory, commit)
            entry["version"] = "1.0"
            entry["sha256"] = "0" * 64
            file.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Digest"):
                verify(directory, commit)
            del packages["repo-memory"]
            file.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(ValidationError):
                verify(directory, commit)
