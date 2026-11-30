Follow the review rules in AGENTS.md and the package graph in README.md.
Check Python imports, distribution metadata and shell entry points for forbidden
dependencies on BioETL, memory or AI. Identify affected consumers of changed CLI
flags, exit codes and schemas. Ask for test evidence tied to the reviewed commit.
Flag secrets and machine-specific settings by location without repeating values.
Provide review feedback. The owner decides whether to merge.
