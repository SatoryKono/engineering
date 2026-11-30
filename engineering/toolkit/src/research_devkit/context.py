"""Explicit filesystem policy for a consuming project."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ProjectContext:
    repo_root: Path
    read_roots: tuple[Path, ...] = ()
    write_roots: tuple[Path, ...] = ()
    output_root: Path | None = None

    def __post_init__(self) -> None:
        root = self.repo_root.expanduser()
        if not root.is_absolute():
            raise ValueError("repo_root must be absolute")
        root = root.resolve()
        object.__setattr__(self, "repo_root", root)
        for field, values in (("read_roots", self.read_roots), ("write_roots", self.write_roots)):
            object.__setattr__(
                self, field, tuple((root / v.expanduser()).resolve() for v in values)
            )
        output = (root / (self.output_root or root).expanduser()).resolve()
        if not any(output.is_relative_to(p) for p in (root, *self.write_roots)):
            raise ValueError("output_root must be within a configured write root")
        object.__setattr__(self, "output_root", output)

    def _resolve(self, path: str | Path, base: Path, additional: tuple[Path, ...]) -> Path:
        value = Path(path).expanduser()
        resolved = (base / value).resolve()
        allowed = (base, *additional) if value.is_absolute() else (base,)
        if not any(resolved.is_relative_to(p) for p in allowed):
            raise ValueError(f"refusing path outside configured roots: {resolved}")
        return resolved

    def input_path(self, path: str | Path) -> Path:
        return self._resolve(path, self.repo_root, self.read_roots)

    def output_path(self, path: str | Path) -> Path:
        return self._resolve(
            path, self.output_root or self.repo_root, (self.repo_root, *self.write_roots)
        )
