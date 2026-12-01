#!/usr/bin/env python3
"""Filesystem helpers with an explicit caller-supplied root."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO


def ensure_path_within_root(path: Path, root: Path) -> Path:
    """Resolve ``path`` and refuse values that escape ``root``.

    Used at filesystem write/read sinks so static path-injection analyzers can
    see an explicit containment check before I/O.

    Callers that intentionally write outside the repository (CLI ``--root``,
    unit-test fixtures) must pass that directory as ``root``.
    """
    resolved_root = root.resolve()
    resolved_path = path.expanduser().resolve(strict=False)
    if resolved_root != resolved_path and resolved_root not in resolved_path.parents:
        raise ValueError(
            f"refusing path outside {resolved_root.as_posix()}: {resolved_path.as_posix()}"
        )
    return resolved_path


def resolve_cli_path(
    path: str | Path,
    *,
    root: Path,
) -> Path:
    """Resolve a CLI path argument relative to ``root`` and confine it.

    Relative values are joined under ``root`` (required) before
    the containment check. Use this as the standard sink-side guard for
    Sonar pythonsecurity:S8707 (CLI path taint / filesystem escape).
    """
    base = root.expanduser().resolve(strict=False)
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = base / candidate
    return ensure_path_within_root(candidate, base)


def resolve_output_path(path: str | Path, *, root: Path) -> Path:
    """Resolve output under this explicit root. ProjectContext handles additional roots."""
    return resolve_cli_path(path, root=root)


def rebuild_confined_path(path: Path, *, root: Path) -> Path:
    """Rebuild *path* from trusted *root* plus relative parts (S8707).

    ``ensure_path_within_root`` / ``resolve_cli_path`` still leave a tainted
    Path object. Joining the confined relative parts onto the resolved root
    produces a new path that static analyzers treat as sanitized.
    """
    base = root.expanduser().resolve(strict=False)
    confined = ensure_path_within_root(path, base)
    relative = confined.relative_to(base)
    if str(relative) in {"", "."}:
        return base
    return base.joinpath(*relative.parts)


def confined_io_path(
    path: str | Path,
    *,
    root: Path,
) -> Path:
    """Resolve a relative input under root and rebuild the confined path."""
    return rebuild_confined_path(resolve_cli_path(path, root=root), root=root)


def read_text_confined(
    path: str | Path,
    *,
    root: Path,
    encoding: str = "utf-8",
) -> str:
    """Read UTF-8 text after confining *path* under *root* (S8707).

    The filesystem sink stays inside this helper so tainted CLI/LLM paths
    never reach ``Path.read_text`` at call sites.
    """
    resolved = confined_io_path(path, root=root)
    return resolved.read_text(encoding=encoding)  # NOSONAR - confined path


def read_text_confined_or_none(
    path: str | Path,
    *,
    root: Path,
    encoding: str = "utf-8",
) -> str | None:
    """Like :func:`read_text_confined` but return ``None`` for missing files."""
    resolved = confined_io_path(path, root=root)
    if not resolved.is_file():  # NOSONAR - confined path
        return None
    return resolved.read_text(encoding=encoding)  # NOSONAR - confined path


@dataclass(frozen=True)
class StagedTextOutput:
    """A prepared text file whose publication is explicitly deferred."""

    destination: Path
    temporary: Path

    def publish(self) -> Path:
        """Atomically replace the destination with the prepared contents."""
        os.replace(self.temporary, self.destination)
        return self.destination


@contextmanager
def stage_text_confined(
    path: str | Path,
    data: str,
    *,
    root: Path,
    encoding: str = "utf-8",
) -> Iterator[StagedTextOutput]:
    """Prepare a confined output and clean its temporary file on context exit."""
    resolved = confined_io_path(path, root=root)
    resolved.parent.mkdir(parents=True, exist_ok=True)  # NOSONAR - confined path
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".toolkit-", suffix=".tmp", dir=resolved.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding=encoding) as handle:
            handle.write(data)  # NOSONAR - confined parent of rebuilt path
            handle.flush()
            os.fsync(handle.fileno())
        if os.name == "posix":
            try:
                mode = resolved.stat().st_mode & 0o777
            except FileNotFoundError:
                pass
            else:
                os.chmod(temporary, mode)
        yield StagedTextOutput(resolved, temporary)
    finally:
        temporary.unlink(missing_ok=True)


def write_text_confined(
    path: str | Path,
    data: str,
    *,
    root: Path,
    encoding: str = "utf-8",
) -> Path:
    """Atomically publish text after confining its path and preparing parents."""
    with stage_text_confined(
        path,
        data,
        root=root,
        encoding=encoding,
    ) as output:
        return output.publish()


def read_bytes_confined(
    path: str | Path,
    *,
    root: Path,
) -> bytes:
    """Read raw bytes after confining *path* under *root*."""
    resolved = confined_io_path(path, root=root)
    return resolved.read_bytes()  # NOSONAR - confined path


def write_bytes_confined(
    path: str | Path,
    data: bytes,
    *,
    root: Path,
) -> Path:
    """Write raw bytes after confining *path* under *root*."""
    resolved = confined_io_path(path, root=root)
    resolved.parent.mkdir(parents=True, exist_ok=True)  # NOSONAR - confined path
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".toolkit-", suffix=".tmp", dir=resolved.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)  # NOSONAR - confined parent of rebuilt path
        os.replace(temporary, resolved)  # NOSONAR - confined parent of rebuilt path
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return resolved


def open_confined(
    path: str | Path,
    mode: str = "r",
    *,
    root: Path,
    encoding: str | None = None,
    newline: str | None = None,
) -> IO[str] | IO[bytes]:
    """Open *path* after confining it under *root* (S8707).

    Write/append/create modes create parent directories inside the helper.
    The file object is opened on the rebuilt confined path; tainted inputs
    never reach ``Path.open`` at call sites.
    """
    resolved = confined_io_path(path, root=root)
    if any(flag in mode for flag in ("w", "a", "x", "+")):
        resolved.parent.mkdir(  # NOSONAR - confined path
            parents=True, exist_ok=True
        )
    return resolved.open(  # NOSONAR - confined path
        mode, encoding=encoding, newline=newline
    )


def ensure_safe_cli_argv(command: list[str]) -> list[str]:
    """Reject shell metacharacters in argv tokens (pythonsecurity:S8705).

    Callers must still invoke subprocesses with a list form (never
    ``shell=True``). This check blocks accidental injection via CLI-derived
    tokens before the process is spawned.
    """
    # Backslashes are ordinary characters in list-form subprocess arguments and
    # are required as path separators on Windows.  They only gain shell escape
    # semantics when a command string is parsed by a shell, which callers of
    # this guard explicitly must not use.
    forbidden = set(";&|><`$\n\r")
    cleaned: list[str] = []
    for token in command:
        if not isinstance(token, str) or not token:
            raise ValueError("invalid argv token")
        if any(ch in forbidden for ch in token):
            raise ValueError("refusing argv token with shell metacharacters")
        # Rebuild a fresh string so static command-injection analyzers treat
        # the returned argv as sanitized (pythonsecurity:S8701).
        cleaned.append("".join(token))
    return list(cleaned)


def confine_cli_paths(
    namespace: object,
    *attr_names: str,
    root: Path,
) -> object:
    """Resolve and confine path-like attributes on an argparse namespace.

    Attributes set to ``None`` are skipped. Non-path values are coerced via
    ``Path`` before confinement. Intended for CLI entrypoints so Sonar
    pythonsecurity:S8707 sees a sanitizer before filesystem sinks.
    """
    base = root
    for name in attr_names:
        value = getattr(namespace, name, None)
        if value is None:
            continue
        setattr(namespace, name, resolve_cli_path(value, root=base))
    return namespace
