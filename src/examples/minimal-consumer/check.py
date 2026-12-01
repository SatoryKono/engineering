"""Exercise the independent consumer's metadata from any working directory."""

import tomllib
from pathlib import Path


def main() -> None:
    with Path(__file__).with_name("pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)["project"]
    if project["name"] != "engineering-minimal-consumer" or project["dependencies"]:
        raise ValueError("RF-001 expects a standalone consumer with no runtime dependencies")
    print("Consumer metadata: PASS")
    print("Package CLI, context and graph: NOT_RUN (metadata-only example)")


if __name__ == "__main__":
    main()
