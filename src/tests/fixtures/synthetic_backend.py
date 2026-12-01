"""Self-contained build backend for the offline package-presence fixture."""

import base64
import hashlib
import tarfile
import zipfile
from pathlib import Path


def build_sdist(sdist_directory: str, config_settings: object = None) -> str:
    filename = "toolkit-1.0.tar.gz"
    with tarfile.open(Path(sdist_directory) / filename, "w:gz") as archive:
        for source in ("pyproject.toml", "synthetic_backend.py", "src/toolkit_fixture/__init__.py"):
            archive.add(source, f"toolkit-1.0/{source}")
    return filename


def build_wheel(
    wheel_directory: str, config_settings: object = None, metadata_directory: str | None = None
) -> str:
    filename = "toolkit-1.0-py3-none-any.whl"
    info = "toolkit-1.0.dist-info"
    members = {
        "toolkit_fixture/__init__.py": Path("src/toolkit_fixture/__init__.py").read_bytes(),
        f"{info}/METADATA": b"Metadata-Version: 2.1\nName: toolkit\nVersion: 1.0\n",
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nGenerator: fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    records = []
    with zipfile.ZipFile(Path(wheel_directory) / filename, "w") as archive:
        for name, content in members.items():
            digest = base64.urlsafe_b64encode(hashlib.sha256(content).digest()).rstrip(b"=")
            records.append(f"{name},sha256={digest.decode('ascii')},{len(content)}")
            archive.writestr(name, content)
        records.append(f"{info}/RECORD,,")
        archive.writestr(f"{info}/RECORD", "\n".join(records) + "\n")
    return filename
