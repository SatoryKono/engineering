"""Build source-bound plans, receipts and bundles."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .serialization import ProofError, canonical_digest, file_digest
from .verify import SourceIdentity


@dataclass(frozen=True, slots=True)
class ReceiptInput:
    """Producer execution fields normalized into one evidence receipt."""

    receipt_id: str
    producer: str
    evidence_kind: str
    command: str
    argv: list[str]
    cwd: str
    started_at: str
    duration_ms: int
    exit_code: int | None
    status: str
    output_path: Path | None
    skip_reason: str | None = None
    follow_up: str | None = None


def build_plan(
    *,
    discover_context: SourceIdentity,
    repo_root: Path,
    policy: dict[str, Any],
    run_id: str,
    task_id: str,
    claim: str,
    ci_run_id: str | None = None,
) -> dict[str, Any]:
    """Build a source-bound plan for the requested claim."""
    repository, source = discover_context(
        repo_root, policy=policy, claim=claim, ci_run_id=ci_run_id
    )
    claim_policy = policy["claims"][claim]
    required = list(claim_policy["required_evidence"])
    plan = {
        "schema_version": 1,
        "run_id": run_id,
        "task_id": task_id,
        "claim": claim,
        "repository": repository,
        "source": source,
        "acceptance": {
            "required_evidence": required,
            "require_full_trust": bool(claim_policy.get("require_full_trust")),
        },
        "required_receipts": [
            {
                "evidence_kind": kind,
                **policy["evidence_kinds"][kind],
            }
            for kind in required
        ],
    }
    plan["plan_digest"] = canonical_digest(plan)
    return plan


def build_receipt(
    *,
    discover_context: SourceIdentity,
    repo_root: Path,
    policy: dict[str, Any],
    task_id: str,
    claim: str,
    receipt_input: ReceiptInput,
    trust_tier: str,
    ci_run_id: str | None = None,
) -> dict[str, Any]:
    """Normalize one producer result into a source-bound receipt."""
    if receipt_input.status not in {"pass", "fail", "skip", "unavailable"}:
        raise ProofError(f"unsupported receipt status: {receipt_input.status}")
    repository, source = discover_context(
        repo_root, policy=policy, claim=claim, ci_run_id=ci_run_id
    )
    tiers = policy.get("trust_tiers", {})
    tier = tiers.get(trust_tier)
    if not isinstance(tier, dict):
        raise ProofError(f"unsupported trust tier: {trust_tier}")
    receipt = {
        "receipt_id": receipt_input.receipt_id,
        "producer": receipt_input.producer,
        "evidence_kind": receipt_input.evidence_kind,
        "command": receipt_input.command,
        "argv": receipt_input.argv,
        "cwd": receipt_input.cwd,
        "started_at": receipt_input.started_at,
        "duration_ms": receipt_input.duration_ms,
        "exit_code": receipt_input.exit_code,
        "status": receipt_input.status,
        "skip_reason": receipt_input.skip_reason,
        "follow_up": receipt_input.follow_up,
        "output_digest": file_digest(receipt_input.output_path),
        "source": source,
        "repository": repository,
        "task_id": task_id,
        "execution_attestation": tier["execution_attestation"],
    }
    receipt["receipt_digest"] = canonical_digest(receipt)
    return receipt


def datetime_now_utc() -> str:
    """Return an RFC 3339 timestamp without importing runtime-specific clocks."""
    from datetime import UTC, datetime

    return datetime.now(UTC).isoformat()


def assemble_bundle(
    *,
    discover_context: SourceIdentity,
    repo_root: Path,
    policy: dict[str, Any],
    run_id: str,
    task_id: str,
    claim: str,
    actor: str,
    runtime: str,
    trust_tier: str,
    receipts: list[dict[str, Any]],
    ci_run_id: str | None = None,
) -> dict[str, Any]:
    """Assemble receipts without treating their status as a gate decision."""
    repository, source = discover_context(
        repo_root, policy=policy, claim=claim, ci_run_id=ci_run_id
    )
    claim_policy = policy["claims"][claim]
    bundle = {
        "schema_version": 1,
        "run_id": run_id,
        "task_id": task_id,
        "repository": repository,
        "actor": actor,
        "runtime": runtime,
        "claim": claim,
        "trust_tier": trust_tier,
        "source": source,
        "acceptance": {
            "required_evidence": list(claim_policy["required_evidence"]),
            "require_full_trust": bool(claim_policy.get("require_full_trust")),
        },
        "receipts": receipts,
    }
    bundle["bundle_digest"] = canonical_digest(bundle)
    return bundle
