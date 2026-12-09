# RF-003: approved working replacement register for VT-00

**Accepted as the working replacement only** on 2026-12-09 ([decision](https://github.com/SatoryKono/engineering/issues/7#issuecomment-7556891768)).
This is not the missing rev07 register, approval of operation dispositions,
or a claim that VT-00 passed. It is limited to RF-003
([issue #7](https://github.com/SatoryKono/engineering/issues/7)); it does not change the release or migration gates.

[Machine-readable register](rf003-vt00-replacement.json) includes all 25 RF-003
file rows and all 27 RF-003 operation rows found in rev02, five corresponding
destinations cited in rev11, and 22 distinct changed paths from the three
accepted PRs. It stores the planned path, normalized path, observed owner/path,
Git blob, and disposition separately. Incidental Grafana and OSV-test changes
are marked as collateral, not proof of RF-003 acceptance.

- All ten historical source blobs match the Git tree identified as the rev07
  baseline; all ten current blobs match BioETL's accepted #13630 merge.
- Fifteen planned operation paths exist, including paths that were unchanged
  or only partly adapted. Twelve planned paths are absent after normalizing
  the accepted toolkit relocation from `engineering/toolkit` to `src/toolkit`.
  These are path counts, not completion counts.
- Out of the five rev11 cross-references, four planned destinations are found
  in the accepted toolkit PR. OP-2368 differs in path **and** scope: the
  standalone router is absent, the legacy CLI is unchanged, and the verifier
  dispatcher, installed-package check and CI are implemented in separate
  BioETL paths. This does not establish equivalence for all CI/pilot/ingest
  behavior.

## Evidence boundaries

- Provider and consumer implementation: [engineering #17](https://github.com/SatoryKono/engineering/pull/17),
  [BioETL #13622](https://github.com/SatoryKono/BioactivityDataAcquisition/pull/13622) and
  [BioETL #13630](https://github.com/SatoryKono/BioactivityDataAcquisition/pull/13630).
- [Accepted VT-03/04/15 evidence](https://github.com/SatoryKono/engineering/issues/7#issuecomment-7323272653)
  remains valid for its tested revisions and scope. It is not proof of every
  individual planned addition or relocation. The external verifier remains
  opt-in. Legacy fallback, full cutover and facade removal must not be
  marked done under this register.
- The separately planned command tests, consumer schema, generic CLI, and
  standalone router, pilot and CI paths are not silently accepted as
  equivalent. The JSON records each affected operation explicitly.

## Remaining acceptance work

1. Use this register as the approved working scope; do not relabel it as rev07.
2. Resolve each differing, partially implemented or unchanged operation:
   accept the observed placement only with adequate behavior evidence; keep
   missing requirements open or explicitly assign them to a later issue.
   For OP-2368, decide whether to keep separate BioETL routing or require
   a dedicated router and its CI/pilot/ingest acceptance cases.
3. Record the decision and links in #7 before closing VT-00. Approval of the working register does not close the gate.
