"""Report package presence, builds and installed imports at the checked revision."""

import argparse
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

from packaging.utils import parse_wheel_filename

from scripts.package_contract import ROOT, PackageContract, presence_error, read_contract


def check_packages(
    root: Path,
    contract: PackageContract,
    revision: str,
    contracts_result: str,
    summary: Path | None = None,
) -> bool:
    stages = {p.distribution: ["NOT_RUN"] * 3 for p in contract.packages}
    problems = [error for p in contract.packages if (error := presence_error(root, p))]
    transferred = [p for p in contract.packages if p.state == "transferred"]
    if not problems and transferred and contracts_result == "PASS":
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            wheels: dict[str, Path] = {}
            name, step = "", 0
            try:
                for p in transferred:
                    name, step = p.distribution, 0
                    dest = work / name / "dist"
                    subprocess.run(
                        [
                            sys.executable,
                            "-I",
                            "-m",
                            "build",
                            "--outdir",
                            str(dest),
                            str(root / p.directory),
                        ],
                        cwd=work,
                        check=True,
                    )
                    (wheel,) = dest.glob("*.whl")
                    if (
                        parse_wheel_filename(wheel.name)[0] != name
                        or len(list(dest.glob("*.tar.gz"))) != 1
                    ):
                        raise ValueError(f"unexpected build artifacts for {name}")
                    wheels[name] = wheel
                    stages[name][step] = "PASS"
                # Resolve sibling requirements only to this checkout's wheels.
                # An unavailable planned sibling makes installation unsatisfiable.
                constraints = work / "workspace-constraints.txt"
                constraints.write_text(
                    "\n".join(
                        f"{p.distribution} @ {wheels[p.distribution].as_uri()}"
                        if p.distribution in wheels
                        else f"{p.distribution}<0"
                        for p in contract.packages
                    )
                    + "\n",
                    encoding="utf-8",
                )
                for p in transferred:
                    name, step = p.distribution, 1
                    env = work / name / "env"
                    venv.create(env, with_pip=True)
                    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
                    subprocess.run(
                        [
                            str(python),
                            "-I",
                            "-m",
                            "pip",
                            "install",
                            "-c",
                            str(constraints),
                            str(wheels[name]),
                        ],
                        cwd=work,
                        check=True,
                    )
                    stages[name][step] = "PASS"
                    step = 2
                    subprocess.run(
                        [
                            str(python),
                            "-I",
                            "-c",
                            "import importlib,sys; importlib.import_module(sys.argv[1])",
                            p.namespace,
                        ],
                        cwd=work,
                        check=True,
                    )
                    stages[name][step] = "PASS"
            except (OSError, ValueError, subprocess.CalledProcessError) as error:
                stages[name][step] = "FAIL"
                problems.append(str(error))

    lines = [
        f"Checked revision: `{revision}`",
        f"Contract and fixture tests: **{contracts_result}**",
        "",
        "| Distribution | State | Wheel/sdist | Clean install | Installed API import |",
        "| --- | --- | --- | --- | --- |",
    ]
    for p in contract.packages:
        lines.append("| " + " | ".join([p.distribution, p.state, *stages[p.distribution]]) + " |")
    report = "\n".join(lines + ["", *problems]) + "\n"
    print(report)
    if summary is not None:
        with summary.open("a", encoding="utf-8") as stream:
            stream.write(report)
    return not problems and contracts_result == "PASS"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--contracts", choices=("PASS", "FAIL", "NOT_RUN"), required=True)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args()
    sys.exit(
        0
        if check_packages(ROOT, read_contract(), args.revision, args.contracts, args.summary)
        else 1
    )
