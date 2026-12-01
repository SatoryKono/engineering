"""Check the candidate's manifest and wheel identities without installing them."""

import hashlib
import json
import sys
import zipfile
from email.parser import BytesParser
from pathlib import Path

from jsonschema import Draft202012Validator
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

SCHEMA = Path(__file__).resolve().parents[2] / "release-manifest.schema.json"


def verify(directory: Path, commit: str) -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(manifest)
    if manifest["source_commit"] != commit:
        raise ValueError("Candidate commit differs from the selected commit")
    listed = {entry["wheel"] for entry in manifest["packages"].values()}
    if listed != {path.name for path in directory.glob("*.whl")}:
        raise ValueError("Wheel inventory differs from manifest")
    for name, entry in manifest["packages"].items():
        path = directory / entry["wheel"]
        dist, version, _, _ = parse_wheel_filename(path.name)
        if dist != name or version != Version(entry["version"]):
            raise ValueError(f"Wheel filename differs from manifest for {name}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
                raise ValueError(f"Digest differs for {name}")
        with zipfile.ZipFile(path) as archive:
            metadata_files = [p for p in archive.namelist() if p.endswith(".dist-info/METADATA")]
            if len(metadata_files) != 1:
                raise ValueError(f"Expected one METADATA entry in {path.name}")
            metadata = BytesParser().parsebytes(archive.read(metadata_files[0]))
        if canonicalize_name(metadata["Name"]) != name or Version(metadata["Version"]) != version:
            raise ValueError(f"Wheel metadata differs for {name}")
    print(f"Verified release set for {commit}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), sys.argv[2])
