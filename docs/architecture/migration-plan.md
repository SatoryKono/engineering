# BioETL engineering migration: plan and acceptance

Status checked on 2026-12-09 against [engineering `26eff27f`](https://github.com/SatoryKono/engineering/commit/26eff27fe159f5fdbeba387f50fef007c032992b) and [BioETL `34a2b975`](https://github.com/SatoryKono/BioactivityDataAcquisition/commit/34a2b975159c40b7bdc62389a653152a1b359756).

Use [the migration epic and its ordered issues](https://github.com/SatoryKono/engineering/issues/4) as the public tracker and [the package contract](package-contract.toml) for build roots, presence and allowed dependencies. The rev02 file plan supplies historical case IDs. The RF-002 provenance ledger records the rev07 snapshot used for that stage. The epic uses rev09; the later rev13 status plan records the RF-003 provider and consumer pilots and retains the same remaining order. None of these revision labels establishes that an individual acceptance gate passed. The approved working replacement for RF-003 does not establish historical rev07 completeness.

| Stage | Acceptance or remaining work |
| --- | --- |
| RF-001, RF-002/002A | Accepted: architecture and release-verification scaffolding, toolkit build and pilot, and source relocation. [Architecture PR #2](https://github.com/SatoryKono/engineering/pull/2), [toolkit PR #3](https://github.com/SatoryKono/engineering/pull/3), [layout PR #16](https://github.com/SatoryKono/engineering/pull/16), [BioETL pilot #13599](https://github.com/SatoryKono/BioactivityDataAcquisition/pull/13599). Historical source IDs and destinations: [RF-002 provenance](rf002-provenance.json). |
| RF-003 | Implementation merged in [provider #17](https://github.com/SatoryKono/engineering/pull/17), [consumer #13622](https://github.com/SatoryKono/BioactivityDataAcquisition/pull/13622) and [consumer #13630](https://github.com/SatoryKono/BioactivityDataAcquisition/pull/13630). Reported VT-03/04/15 results apply to those accepted revisions. [Issue #7](https://github.com/SatoryKono/engineering/issues/7) remains open pending completeness and destination reconciliation for VT-00. See the table below. |
| RF-004 → RF-005 | After RF-003, transfer `memory` with its resources; then move the BioETL graph behind its local adapter. Verify separate projects and no writes in read-only mode, then check the graph and compatibility from installed packages. [#8](https://github.com/SatoryKono/engineering/issues/8), [#9](https://github.com/SatoryKono/engineering/issues/9). |
| RF-006 | After RF-003, this track can proceed in parallel with RF-004/005. Transfer `agents` and check the optional converter; BioETL policy, state and isolated Fetch stay with the consumer. [#10](https://github.com/SatoryKono/engineering/issues/10). |
| RF-007 | After RF-004/005/006, have `Packages` produce one `release-candidate` from one main SHA containing toolkit, memory and agents wheels plus the manifest. Verify workflow-run provenance, wheel metadata and digests before changing the BioETL group, lock and facades. Test clean dev and production separately. The current verifier and toolkit pilot are not this release. [#11](https://github.com/SatoryKono/engineering/issues/11), [#12](https://github.com/SatoryKono/engineering/issues/12). |
| RF-008 → RF-009 → RF-010 | Regenerate mirrors, rehearse a coordinated rollback, and retain the facades until two accepted releases and verified absence of legacy callers. [#13](https://github.com/SatoryKono/engineering/issues/13), [#14](https://github.com/SatoryKono/engineering/issues/14), [#15](https://github.com/SatoryKono/engineering/issues/15). |

## RF-003: known file-level VT-00 evidence

See the [approved working replacement register](rf003-vt00-replacement.md) for a
complete reconciliation of the available rev02 RF-003 rows and merged changes.
[Owner decision](https://github.com/SatoryKono/engineering/issues/7#issuecomment-7556891768): accepted as the working replacement only. VT-00 and operation dispositions remain open.

This matrix is scoped to the ten known RF-003 rows with source blobs in rev02. All ten match the [rev07 Git source baseline](https://github.com/SatoryKono/BioactivityDataAcquisition/commit/de8a3be6c9ffaa5e9455c79378b7013323e6a46b); this comparison does **not** establish that rev07 lists exactly these rows or approves these destinations. The current column was also compared with the [accepted #13630 merge](https://github.com/SatoryKono/BioactivityDataAcquisition/commit/14536032429092b64f74ec63747a1641fabc840e); all ten current blobs equal that accepted merge. The two changes from the baseline are therefore already present in the reviewed implementation, not new drift after its merge.

| F-ID (rev02) | BioETL source path | Baseline Git blob | Accepted and current Git blob |
| --- | --- | --- | --- |
| F-1786 | `src/memory/proof.py` | `6e4f0408f5ca353dc257a8505bde3213e2bca80f` | `6633dcd7685d90dcf608fd2e1df7331054bc07c1` |
| F-1787 | `src/memory/proof_ci.py` | `7951f485e9f936ac31c43bbb7068e1b9c7218e3c` | `7951f485e9f936ac31c43bbb7068e1b9c7218e3c` |
| F-1788 | `src/memory/proof_cli.py` | `b0e19ec17a3dac37dc6b44f49ddb9ce4efd1cb4b` | `b0e19ec17a3dac37dc6b44f49ddb9ce4efd1cb4b` |
| F-1904 | `tests/security/test_memory_path_confinement.py` | `eec54c22aa820020035e99cd47751888a4a2cc03` | `eec54c22aa820020035e99cd47751888a4a2cc03` |
| F-1928 | `tests/unit/memory/test_gate_evidence_ingestion.py` | `2cfef46aa3d5abffad88606fdca3d151c9331766` | `2cfef46aa3d5abffad88606fdca3d151c9331766` |
| F-2214 | `tests/unit/memory/test_proof_gate.py` | `078a65f3738a86d93fd379ded2414528922c4370` | `078a65f3738a86d93fd379ded2414528922c4370` |
| F-2253 | `tests/unit/scripts/ci/test_proof_closeout_runner.py` | `a6ef1027cf02b2f59dd8232e5f9d70ec4520f82a` | `a6ef1027cf02b2f59dd8232e5f9d70ec4520f82a` |
| F-2264 | `tests/unit/scripts/engineering/qa/test_proof_or_stop.py` | `754dc2f252d95506aeb1fdaa8d63a18b7dd5fc8b` | `2eb86f12781b477b522e75f3293ff7055b996654` |
| F-2279 | `tests/unit/scripts/repo/test_closeout_git_safety.py` | `167f3ab2383da721045163f4ef68233f63173045` | `167f3ab2383da721045163f4ef68233f63173045` |
| F-2280 | `tests/unit/scripts/repo/test_closeout_runtime.py` | `47d64eb79293737380c7fc25187314525df9729e` | `47d64eb79293737380c7fc25187314525df9729e` |

The shared bundle, digest, and verification code resides under
[`src/toolkit/src/research_devkit/evidence`](../../src/toolkit/src/research_devkit/evidence).
BioETL retains its entry point, command policy and installed-toolchain binding.
This is the observed ownership split, not a per-row declaration of original
rev07 destinations. See the [accepted provider matrix](https://github.com/SatoryKono/engineering/actions/runs/46646522587)
and [consumer installed-wheel matrix](https://github.com/SatoryKono/BioactivityDataAcquisition/actions/runs/46726984427).
The consumer pilot pins the provider revision and uses the external verifier
only when enabled; the production dependency cutover and lock update belong
to RF-007. No checks are waived.

To complete VT-00, use the approved working replacement to reconcile the
source IDs, paths, owners and destinations, and record a decision for each
difference in #7. The original rev07 is not required to use this working
replacement, but historical completeness remains unknown. Successful wheel
tests do not settle individual operation differences.
