"""Canonical evidence serialization and artifact digests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from research_devkit.confinement import canonicalize_memory_path


class ProofError(ValueError):
    """Raised when evidence cannot be assembled or validated safely."""


def canonical_digest(payload: Any) -> str:
    """Hash one JSON-compatible payload using the canonical encoding."""
    encoded = json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def file_digest(path: Path | None) -> str:
    """Hash an output artifact, using the empty digest when no file exists."""
    if path is None:
        return hashlib.sha256(b"").hexdigest()
    path = canonicalize_memory_path(path, must_exist=False)
    if not path.exists() or not path.is_file():
        return hashlib.sha256(b"").hexdigest()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def command_set_hash(policy: dict[str, Any], claim: str) -> str:
    """Hash only the command/evidence policy applicable to one claim."""
    claims = policy.get("claims", {})
    claim_policy = claims.get(claim)
    if not isinstance(claim_policy, dict):
        raise ProofError(f"unsupported claim: {claim}")
    evidence_kinds = policy.get("evidence_kinds", {})
    required = claim_policy.get("required_evidence", [])
    command_set = {
        "claim": claim,
        "required_evidence": required,
        "evidence_kinds": {kind: evidence_kinds.get(kind) for kind in sorted(required)},
    }
    return canonical_digest(command_set)
