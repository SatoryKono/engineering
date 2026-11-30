from pathlib import Path

import pytest
from research_devkit.confinement import canonicalize_memory_path
from research_devkit.paths import ensure_path_within_root


def test_distinct_confinement_contracts(tmp_path: Path) -> None:
    path = tmp_path / "sub/../item"
    assert ensure_path_within_root(path, tmp_path) == tmp_path / "item"
    for root in (tmp_path, None):
        with pytest.raises(ValueError, match="traversal"):
            canonicalize_memory_path(path, root=root)
    missing = tmp_path / "absent"
    assert canonicalize_memory_path(missing, root=None) == missing
    with pytest.raises(FileNotFoundError):
        canonicalize_memory_path(missing, must_exist=True)
    with pytest.raises(ValueError, match="outside"):
        canonicalize_memory_path(tmp_path.parent, root=tmp_path)
    missing.touch()
    assert canonicalize_memory_path(missing, root=tmp_path, must_exist=True) == missing
