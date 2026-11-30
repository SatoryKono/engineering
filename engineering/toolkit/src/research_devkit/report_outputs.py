"""Shared JSON/Markdown publication for repository inventory reports."""

from __future__ import annotations

import json
from contextlib import ExitStack
from pathlib import Path

from .context import ProjectContext
from .paths import stage_text_confined


def write_report_outputs(
    report: object,
    *,
    json_out: Path,
    md_out: Path,
    markdown: str,
    context: ProjectContext | None = None,
    root: Path | None = None,
) -> tuple[Path, Path]:
    """Prepare both report files before publishing either destination."""
    if (root is None) == (context is None):
        raise ValueError("supply either root or context")
    if context is None:
        assert root is not None
        context = ProjectContext(root)
    json_path = context.output_path(json_out)
    markdown_path = context.output_path(md_out)
    if json_path == markdown_path:
        raise ValueError("JSON and Markdown require distinct destinations")
    with ExitStack() as stack:
        outputs = [
            stack.enter_context(
                stage_text_confined(
                    path,
                    text,
                    root=next(
                        p
                        for p in (context.repo_root, *context.write_roots)
                        if path.is_relative_to(p)
                    ),
                )
            )
            for path, text in (
                (json_path, json.dumps(report, indent=2, ensure_ascii=False) + "\n"),
                (markdown_path, markdown),
            )
        ]
        for output in outputs:
            output.publish()
    return json_path, markdown_path
