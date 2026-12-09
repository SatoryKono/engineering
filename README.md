# Engineering

Public engineering tools for research repositories. RF-001 defines the workspace
and its review and release contracts. The source baseline is
[SatoryKono/BioactivityDataAcquisition at `6edaad8`](https://github.com/SatoryKono/BioactivityDataAcquisition/tree/6edaad824c31611b465cce7228dc7a4840ffbd1d).
The destination called `engineering-infra` in file plan rev03 is this repository.

| Distribution | Python namespace | Responsibilities and allowed dependencies |
| --- | --- | --- |
| toolkit | research_devkit | Project context, paths, CLI primitives and evidence verification. The base uses the standard library. |
| memory | repo_memory | Repository memory and proof ingestion. May use the toolkit and its evidence extra. |
| agents | repo_ai_tools | Reusable review and diagnostic tools. May use the toolkit. Project policy belongs to the consumer. |

The [package contract](docs/architecture/package-contract.toml) defines build directories, allowed edges and presence.
The [architecture requirements](docs/architecture/requirements.md) map BioETL rules and all seven RF-002 files to owners and acceptance gates.
All three packages must work independently of BioETL. See [AGENTS.md](AGENTS.md)
for dependency and review rules. CodeRabbit and Copilot have repository-specific
instructions in [.coderabbit.yaml](.coderabbit.yaml) and
[.github/copilot-instructions.md](.github/copilot-instructions.md).
Reviewers advise. The repository owner decides whether to merge.

## Migration plan and status

Start with the [migration index](docs/architecture/migration-plan.md) and the
[tracking issue](https://github.com/SatoryKono/engineering/issues/4) for the active
sequence, acceptance gates and provenance. Older plan references document
historical decisions; they are not the current status.

## Validate a checkout

Use Python 3.12 or 3.13 on Linux or Windows. From the repository root run
`python -m pip install --group check` with pip 25.1 or newer, then run

```console
python -m unittest discover -s src/tests -v
ruff check .
mypy src/scripts src/tests src/examples
python src/examples/minimal-consumer/check.py
```

The minimal-consumer example checks its own metadata from any working directory. Packages CI separately builds, installs and exercises each transferred package. A partially present directory fails the presence gate.

## Toolkit transfer

RF-002 builds the standard-library `toolkit` package and runs its installed pytest suite on each Packages runner. See the [toolkit guide](src/toolkit/README.md) and the [source provenance ledger](docs/architecture/rf002-provenance.json). The other two distributions remain planned.

### Original preparation criteria

1. Record the new source and destination commit IDs. Compare the toolkit-common
   rows of rev05 against the source blobs and reclassify changed files. Record
   path, owner, license, notices, operation ID and target for each selected file.
2. Verify ownership, blob, license and attribution for each selected source. Place common code and ProjectContext under `src/toolkit/src/research_devkit`.
   Preserve CLI arguments, exit codes and emitted schemas. Keep BioETL-specific
   defaults in its adapter. Test path resolution from an unrelated directory.
3. Build and install the toolkit wheel in a clean environment. Verify VT-01,
   VT-02 and VT-20, including consumer operation with its existing lock.
   Submit the compatibility evidence for owner review before further transfers.

## Release verification

The manual Release workflow accepts a Packages workflow run ID on main for the
same commit. A future build must supply the artifact `release-candidate`
containing `manifest.json` and its wheels. The manifest identifies all three
distributions, their versions, source commit, SHA-256 digests and supported
schema versions. Verification reads the wheel metadata and recalculates each
digest. Selection of a publication channel requires a separate owner decision.
