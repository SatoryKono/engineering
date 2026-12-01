import os
import sys
from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

import pytest
import research_devkit
from research_devkit import ProjectContext
from research_devkit.paths import ensure_path_within_root, resolve_cli_path, resolve_output_path


def test_installed_artifact() -> None:
    dist = distribution("toolkit")
    assert dist.metadata["Name"] == "toolkit"
    assert dist.metadata.get_all("Provides-Extra") == ["evidence"]
    requirements = [Requirement(item) for item in dist.requires or []]
    assert {(canonicalize_name(r.name), str(r.specifier)) for r in requirements} == {
        ("jsonschema", ">=4.18"),
        ("pyyaml", ">=6"),
    }
    for requirement in requirements:
        assert requirement.marker is not None
        assert requirement.marker.evaluate({"extra": "evidence"})
        assert not requirement.marker.evaluate({"extra": ""})
    assert research_devkit.__all__ == ["ProjectContext"]
    assert Path(research_devkit.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    files = dist.files or []
    assert any(str(p).endswith("research_devkit/py.typed") for p in files)
    (license_file,) = [p for p in files if str(p).endswith(".dist-info/licenses/LICENSE")]
    assert "Copyright (c) 2026 BioETL Contributors" in license_file.read_text()
    assert {e.name for e in dist.entry_points} == {"toolkit"}


def test_read_and_output_policy(context: ProjectContext, tmp_path: Path) -> None:
    root = context.repo_root
    assert ensure_path_within_root(root / "a/../b", root) == root / "b"
    assert resolve_cli_path("a", root=root) == root / "a"
    assert resolve_output_path("b", root=root) == root / "b"
    assert context.output_path(tmp_path / "external/file") == tmp_path / "external/file"
    assert context.input_path(tmp_path / "inputs/file") == tmp_path / "inputs/file"
    for fn, value in [
        (context.input_path, tmp_path / "external/file"),
        (context.output_path, tmp_path / "inputs/file"),
        (context.output_path, "../external/file"),
    ]:
        with pytest.raises(ValueError):
            fn(value)
    with pytest.raises(ValueError):
        ProjectContext(Path("relative"))
    with pytest.raises(ValueError):
        ProjectContext(root, output_root=tmp_path / "forbidden")
    redirected = ProjectContext(
        root, write_roots=context.write_roots, output_root=tmp_path / "external"
    )
    assert redirected.output_path("b") == tmp_path / "external/b"
    assert redirected.input_path("b") == root / "b"


def test_link_escape(context: ProjectContext, tmp_path: Path) -> None:
    outside = tmp_path / "unlisted"
    outside.mkdir()
    link = context.repo_root / "alias"
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(outside), str(link))
        assert link.is_junction()
    else:
        link.symlink_to(outside, target_is_directory=True)
    for resolve in (context.input_path, context.output_path):
        with pytest.raises(ValueError):
            resolve("alias/file")
