# Review guidelines

- Check the package graph in README.md. Shared modules must not import BioETL.
  The toolkit must not depend on memory or AI. Memory must not depend on AI.
  Inspect Python imports, dependency metadata, entry points and shell invocations.
- Check CLI flags, exit codes, generated schemas and backwards compatibility.
  Identify affected consumers when a contract changes.
- Request reproducible test commands and results for the reviewed commit.
  Distinguish executed checks from deferred builds. Test installation and calls
  from outside the checkout when a package becomes available.
- Report sensitive data, local paths, credentials or machine configuration by
  file and line. Keep sensitive values out of comments, logs and artifacts.
- Review pull requests. Leave merges and release publication to the owner.
