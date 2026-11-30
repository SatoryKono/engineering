# Changelog

## Unreleased

- RF-002 introduces the `toolkit` distribution and `toolkit merge` command. The installed suite covers explicit context, path policy, dispatch and staged reports on Windows and Linux.

- The pre-RF-002 contract adopts the rev05 distribution names `toolkit`, `memory` and `agents`.
  Release manifests must use all three new keys. Python namespaces remain `research_devkit`,
  `repo_memory` and `repo_ai_tools`. RF-001 supplied no published wheels.
  CI checks the applicability map, direct dependency graph, package presence and synthetic release identity.
- RF-001 adds the workspace, package boundary tests, minimal consumer and manual release verification.
- The three distributions form one release set. Record individual versions and
  schema compatibility in the same manifest. Document changes to command-line
  arguments, exit codes, output schemas and supported consumer versions before release.
- Package builds and transfers start in subsequent steps. RF-002 is pending.
