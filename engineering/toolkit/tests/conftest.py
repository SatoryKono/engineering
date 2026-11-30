from pathlib import Path

import pytest
from research_devkit import ProjectContext


@pytest.fixture
def context(tmp_path: Path) -> ProjectContext:
    root = tmp_path / "project"
    root.mkdir()
    external = tmp_path / "external"
    external.mkdir()
    return ProjectContext(root, read_roots=(tmp_path / "inputs",), write_roots=(external,))
