"""Verify evidence using caller-supplied source identity and command policy."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from jsonschema import Draft202012Validator, FormatChecker

from .serialization import canonical_digest, command_set_hash

OUTCOME_EXIT_CODES = {"ADMIT": 0, "STOP": 2, "DEGRADED": 3}


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """Stable verifier result returned to CLI, CI, and tests."""

    outcome: str
    claim_qualified: bool
    errors: tuple[str, ...]
    degradations: tuple[str, ...]

    @property
    def exit_code(self) -> int:
        """Return the stable process exit code for this outcome."""
        return OUTCOME_EXIT_CODES[self.outcome]

    def to_dict(self) -> dict[str, Any]:
        """Render a stable machine-readable result."""
        return {
            "schema_version": 1,
            "outcome": self.outcome,
            "claim_qualified": self.claim_qualified,
            "errors": list(self.errors),
            "degradations": list(self.degradations),
            "exit_code": self.exit_code,
        }


class SourceIdentity(Protocol):
    def __call__(
        self, repo_root: Path, *, policy: dict[str, Any], claim: str, ci_run_id: str | None
    ) -> tuple[dict[str, Any], dict[str, Any]]: ...


@dataclass(frozen=True, slots=True)
class EvidenceVerifier:
    discover_context: SourceIdentity
    authorize_command: Callable[[str, object], bool]

    def _validate_schema(self, bundle: dict[str, Any], schema: dict[str, Any]) -> list[str]:
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        return [
            f"schema:{'/'.join(str(item) for item in error.absolute_path)}:{error.message}"
            for error in sorted(validator.iter_errors(bundle), key=lambda item: list(item.path))
        ]

    def _receipt_scope_errors(self, receipt: dict[str, Any], bundle: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        if receipt.get("task_id") != bundle.get("task_id"):
            errors.append("cross_scope:task_id")
        self._receipt_repository_scope_errors(receipt, bundle, errors)
        source = receipt.get("source", {})
        bundle_source = bundle.get("source", {})
        for field in (
            "head_sha",
            "material_hash",
            "task_diff_hash",
            "policy_hash",
            "command_set_hash",
        ):
            if source.get(field) != bundle_source.get(field):
                errors.append(f"stale_receipt:{field}")
        return errors

    def _verify_receipt(
        self, receipt: dict[str, Any], bundle: dict[str, Any], policy: dict[str, Any]
    ) -> tuple[list[str], list[str]]:
        errors: list[str] = []
        degradations: list[str] = []
        digest = receipt.get("receipt_digest")
        content = {key: value for key, value in receipt.items() if key != "receipt_digest"}
        if digest != canonical_digest(content):
            errors.append(f"tampered_receipt:{receipt.get('receipt_id', '<unknown>')}")
        errors.extend(self._receipt_scope_errors(receipt, bundle))

        kind = str(receipt.get("evidence_kind", ""))
        producer = str(receipt.get("producer", ""))
        command_result = self._receipt_command_errors(
            receipt, policy, errors, degradations, kind, producer
        )
        if command_result is not None:
            return command_result

        return self._receipt_status_result(receipt, errors, degradations, kind)

    def verify_bundle(
        self,
        *,
        bundle: dict[str, Any],
        repo_root: Path,
        policy: dict[str, Any],
        schema: dict[str, Any],
        check_current_source: bool = True,
    ) -> VerificationResult:
        """Verify integrity, freshness, completeness, authorization, and outcome."""
        errors = self._validate_schema(bundle, schema)
        if errors:
            return VerificationResult("STOP", False, tuple(sorted(set(errors))), ())

        try:
            return self._verify_validated(bundle, repo_root, policy, check_current_source)
        except (KeyError, TypeError, AttributeError):
            return VerificationResult("STOP", False, ("invalid_bundle_shape",), ())

    def _verify_validated(
        self,
        bundle: dict[str, Any],
        repo_root: Path,
        policy: dict[str, Any],
        check_current_source: bool,
    ) -> VerificationResult:
        errors: list[str] = []
        degradations: list[str] = []
        content = {key: value for key, value in bundle.items() if key != "bundle_digest"}
        if bundle["bundle_digest"] != canonical_digest(content):
            errors.append("tampered_bundle")

        claim = str(bundle["claim"])
        if claim not in policy.get("claims", {}):
            return VerificationResult("STOP", False, ("unsupported_claim:" + claim,), ())
        source = bundle["source"]
        errors.extend(self._bundle_policy_errors(bundle, policy, claim))
        if check_current_source:
            errors.extend(self._current_source_errors(bundle, repo_root, policy, claim))

        receipts = bundle["receipts"]
        receipt_errors, receipt_degradations = self._verify_receipts(receipts, bundle, policy)
        errors.extend(receipt_errors)
        degradations.extend(receipt_degradations)
        trust_errors, trust_degradations = self._trust_tier_findings(bundle, policy, receipts)
        errors.extend(trust_errors)
        degradations.extend(trust_degradations)

        if claim == "ready_to_merge" and (source["dirty"] or source["untracked_paths"]):
            errors.append("dirty_source_for_full_claim")
        return self._verification_result(errors, degradations)

    def _bundle_policy_errors(
        self,
        bundle: dict[str, Any],
        policy: dict[str, Any],
        claim: str,
    ) -> list[str]:
        """Return acceptance and policy-binding drift findings."""
        errors: list[str] = []
        expected_claim_policy = policy["claims"][claim]
        if bundle["acceptance"]["required_evidence"] != list(
            expected_claim_policy["required_evidence"]
        ):
            errors.append("acceptance_policy_drift:required_evidence")
        if bundle["acceptance"]["require_full_trust"] != bool(
            expected_claim_policy.get("require_full_trust")
        ):
            errors.append("acceptance_policy_drift:require_full_trust")
        expected_command_hash = command_set_hash(policy, claim)
        source = bundle["source"]
        if source["policy_hash"] != canonical_digest(policy):
            errors.append("policy_drift")
        if source["command_set_hash"] != expected_command_hash:
            errors.append("command_set_drift")
        return errors

    def _current_source_errors(
        self,
        bundle: dict[str, Any],
        repo_root: Path,
        policy: dict[str, Any],
        claim: str,
    ) -> list[str]:
        """Compare a bundle's source binding with the current checkout."""
        current_repo, current_source = self.discover_context(
            repo_root,
            policy=policy,
            claim=claim,
            ci_run_id=bundle["repository"].get("ci_run_id"),
        )
        errors = []
        if current_repo["repo_id"] != bundle["repository"]["repo_id"]:
            errors.append("cross_scope:repo_id")
        source = bundle["source"]
        for field in (
            "head_sha",
            "material_hash",
            "task_diff_hash",
            "policy_hash",
            "command_set_hash",
        ):
            if current_source[field] != source[field]:
                errors.append(f"stale_bundle:{field}")
        return errors

    def _verify_receipts(
        self,
        receipts: list[dict[str, Any]],
        bundle: dict[str, Any],
        policy: dict[str, Any],
    ) -> tuple[list[str], list[str]]:
        """Verify receipt identity, content, and required evidence coverage."""
        errors: list[str] = []
        degradations: list[str] = []
        receipt_ids = [str(receipt["receipt_id"]) for receipt in receipts]
        if len(receipt_ids) != len(set(receipt_ids)):
            errors.append("duplicate_receipt_id")
        observed: dict[str, int] = {}
        for receipt in receipts:
            receipt_errors, receipt_degradations = self._verify_receipt(receipt, bundle, policy)
            errors.extend(receipt_errors)
            degradations.extend(receipt_degradations)
            kind = str(receipt.get("evidence_kind", ""))
            observed[kind] = observed.get(kind, 0) + 1

        required = list(bundle["acceptance"]["required_evidence"])
        for kind in required:
            if observed.get(kind, 0) == 0:
                errors.append(f"missing_receipt:{kind}")
        return errors, degradations

    def _trust_tier_findings(
        self,
        bundle: dict[str, Any],
        policy: dict[str, Any],
        receipts: list[dict[str, Any]],
    ) -> tuple[list[str], list[str]]:
        """Validate attestation parity and maximum outcome for the trust tier."""
        errors: list[str] = []
        degradations: list[str] = []
        trust_tier = str(bundle["trust_tier"])
        tier_policy = policy.get("trust_tiers", {}).get(trust_tier)
        if not isinstance(tier_policy, dict):
            errors.append(f"unsupported_trust_tier:{trust_tier}")
            return errors, degradations
        expected_attestation = tier_policy.get("execution_attestation")
        for receipt in receipts:
            if receipt.get("execution_attestation") != expected_attestation:
                errors.append(f"attestation_mismatch:{receipt.get('receipt_id', '<unknown>')}")
        maximum = tier_policy.get("maximum_outcome")
        if maximum == "STOP":
            errors.append(f"untrusted_execution:{trust_tier}")
        elif maximum == "DEGRADED":
            degradations.append(f"trust_tier:{trust_tier}")
        return errors, degradations

    def _verification_result(
        self,
        errors: list[str],
        degradations: list[str],
    ) -> VerificationResult:
        """Normalize verifier findings into the stable gate result."""
        if errors:
            return VerificationResult(
                "STOP", False, tuple(sorted(set(errors))), tuple(sorted(set(degradations)))
            )
        if degradations:
            return VerificationResult(
                "DEGRADED",
                False,
                (),
                tuple(sorted(set(degradations))),
            )
        return VerificationResult("ADMIT", True, (), ())

    def _receipt_command_errors(
        self,
        receipt: dict[str, Any],
        policy: dict[str, Any],
        errors: list[str],
        degradations: list[str],
        kind: str,
        producer: str,
    ) -> tuple[list[str], list[str]] | None:
        kind_policy = policy.get("evidence_kinds", {}).get(kind)
        if not isinstance(kind_policy, dict):
            errors.append(f"unknown_evidence_kind:{kind}")
            return errors, degradations
        if producer not in kind_policy.get("authorized_producers", []):
            errors.append(f"unauthorized_producer:{kind}:{producer}")
        command = str(receipt.get("command", ""))
        families = [str(item) for item in kind_policy.get("command_families", [])]
        command_authorized = any(command.startswith(family) for family in families)
        command_authorized = command_authorized and self.authorize_command(
            command, receipt.get("argv")
        )
        if not command_authorized:
            errors.append(f"command_not_authorized:{kind}")
        return None

    def _receipt_status_result(
        self, receipt: dict[str, Any], errors: list[str], degradations: list[str], kind: str
    ) -> tuple[list[str], list[str]]:
        status = receipt.get("status")
        if status == "fail":
            errors.append(f"failed_receipt:{kind}")
        elif status in {"skip", "unavailable"}:
            if not str(receipt.get("skip_reason") or "").strip():
                errors.append(f"missing_skip_reason:{kind}")
            if not str(receipt.get("follow_up") or "").strip():
                errors.append(f"missing_follow_up:{kind}")
            degradations.append(f"{status}_receipt:{kind}")
        elif status == "pass" and receipt.get("exit_code") != 0:
            errors.append(f"failed_reported_as_pass:{kind}")
        return errors, degradations

    def _receipt_repository_scope_errors(
        self, receipt: dict[str, Any], bundle: dict[str, Any], errors: list[str]
    ) -> None:
        receipt_repo = receipt.get("repository", {})
        bundle_repo = bundle.get("repository", {})
        if bundle.get("trust_tier") == "ci":
            ci_run = bundle_repo.get("ci_run_id")
            if not ci_run or receipt_repo.get("ci_run_id") != ci_run:
                errors.append("cross_scope:ci_run_id")
        for field in ("repo_id", "branch"):
            if receipt_repo.get(field) != bundle_repo.get(field):
                errors.append(f"cross_scope:{field}")
        if receipt_repo.get("worktree_id") != bundle_repo.get("worktree_id"):
            shared_ci_run = receipt_repo.get("ci_run_id")
            if not shared_ci_run or shared_ci_run != bundle_repo.get("ci_run_id"):
                errors.append("cross_scope:worktree_id")
