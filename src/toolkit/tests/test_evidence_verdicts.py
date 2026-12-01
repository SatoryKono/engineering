"""Synthetic verdict vectors for the RF-003 extraction."""

from pathlib import Path

import pytest

from research_devkit.evidence.serialization import canonical_digest, command_set_hash
from research_devkit.evidence.verify import EvidenceVerifier


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("valid", ()),
        ("stale", ("stale_receipt:head_sha",)),
        ("missing", ("missing_receipt:unit",)),
        ("failed", ("failed_receipt:unit",)),
        ("scope", ("cross_scope:task_id",)),
    ],
)
def test_verdict(case, expected):
    policy = {
        "claims": {"local": {"required_evidence": ["unit"]}},
        "evidence_kinds": {
            "unit": {"authorized_producers": ["runner"], "command_families": ["run"]}
        },
        "trust_tiers": {"local": {"maximum_outcome": "ADMIT"}},
    }
    source = {
        "head_sha": "current",
        "policy_hash": canonical_digest(policy),
        "command_set_hash": command_set_hash(policy, "local"),
    }
    receipt = {
        "receipt_id": "r1",
        "producer": "runner",
        "command": "run",
        "source": dict(source),
        "task_id": "task",
        "evidence_kind": "unit",
        "status": "pass",
        "exit_code": 0,
    }
    if case == "failed":
        receipt["status"] = "fail"
    if case == "scope":
        receipt["task_id"] = "other"
    if case == "stale":
        receipt["source"]["head_sha"] = "old"
    receipt["receipt_digest"] = canonical_digest(receipt)
    bundle = {
        "task_id": "task",
        "source": source,
        "claim": "local",
        "trust_tier": "local",
        "receipts": [] if case == "missing" else [receipt],
        "acceptance": {"required_evidence": ["unit"], "require_full_trust": False},
    }
    bundle["bundle_digest"] = canonical_digest(bundle)

    def unused(*args, **kwargs):
        raise AssertionError("unexpected source lookup")

    verifier = EvidenceVerifier(unused, lambda command, argv: command == "run")
    result = verifier.verify_bundle(
        bundle=bundle, repo_root=Path("."), schema={}, policy=policy, check_current_source=False
    )
    assert result.errors == expected
    assert result.outcome == ("STOP" if expected else "ADMIT")
