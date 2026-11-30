"""Keep the normative tables, executable checks and shipped identities aligned."""

import ast
import json
import re
import subprocess
import sys
import tempfile
import unittest

from packaging.utils import canonicalize_name

from scripts.package_contract import ROOT, read_contract

DOC = ROOT / "docs/architecture/requirements.md"
SOURCE = "https://github.com/SatoryKono/BioactivityDataAcquisition/blob/"
BASE = "ff6a0999cda7272bb33842f6692b67cb76f86c27"
FILES = dict(
    zip(
        ("1077", "1078", "1079", "1080", "1081", "1082"),
        ("__init__", "cli_dispatch", "file_merger", "platform", "repo_paths", "report_outputs"),
        strict=True,
    )
)
GATES = {"VT-00", "VT-01", "VT-02", "VT-08", "VT-09", "VT-14", "VT-18", "VT-19", "VT-20"}


def rows(prefix: str) -> list[list[str]]:
    return [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in DOC.read_text(encoding="utf-8").splitlines()
        if line.startswith("| " + prefix)
    ]


class Contract(unittest.TestCase):
    def test_identity_graph_and_release_schema(self) -> None:
        contract = read_contract()
        packages = contract.packages
        names = [p.distribution for p in packages]
        self.assertEqual(len(names), 3)
        self.assertEqual(
            {p.distribution: (p.namespace, p.directory, tuple(p.allowed)) for p in packages},
            {
                "toolkit": ("research_devkit", "engineering/toolkit", ()),
                "memory": ("repo_memory", "engineering/memory", ("toolkit",)),
                "agents": ("repo_ai_tools", "engineering/ai", ("toolkit",)),
            },
        )
        distributions = [
            canonicalize_name(s, validate=True)
            for p in packages
            for s in [p.distribution, *p.legacy_distributions]
        ]
        imports = [s for p in packages for s in [p.namespace, *p.legacy_imports]]
        for identities in (
            distributions + contract.bioetl_distributions,
            imports + contract.bioetl_imports,
            [p.directory.casefold() for p in packages],
        ):
            self.assertEqual(len(identities), len(set(identities)))
        self.assertTrue(all(s.isidentifier() for s in imports))
        for p in packages:
            self.assertIn(p.state, ("planned", "transferred"))
        schema = json.loads((ROOT / "release-manifest.schema.json").read_text(encoding="utf-8"))
        release = schema["properties"]["packages"]
        self.assertCountEqual(release["required"], names)
        self.assertCountEqual(release["properties"], names)
        self.assertIs(release["additionalProperties"], False)

    def test_transferred_packages_declare_installed_suite(self) -> None:
        for package in read_contract().packages:
            if package.state == "transferred":
                self.assertIsNotNone(package.installed_tests)
                suite = ROOT / package.directory / (package.installed_tests or "")
                self.assertTrue(list(suite.glob("test_*.py")))

    def test_applicability_and_acceptance(self) -> None:
        rules = rows("ENG-")
        ids = [row[0] for row in rules]
        self.assertCountEqual(ids, [f"ENG-{i:03}" for i in range(1, 8)])
        document = DOC.read_text(encoding="utf-8")
        references = dict(re.findall(r"^\[(\w+)\]: (.+)$", document, re.M))
        for rule, source, interface, owner, checks, stage in rules:
            with self.subTest(rule=rule):
                self.assertTrue(interface and stage)
                self.assertIn(owner, {"Both", "Engineering", "BioETL"})
                links = re.findall(r"\]\[(\w+)\]", source)
                self.assertTrue(links)
                for label in links:
                    self.assertTrue(references[label].startswith(SOURCE + BASE + "/"))
                for check in checks.split(", "):
                    if check in GATES:
                        continue
                    module, cls = check.split(".")
                    tree = ast.parse((ROOT / "tests" / f"{module}.py").read_text(encoding="utf-8"))
                    self.assertTrue(
                        any(
                            isinstance(c, ast.ClassDef)
                            and c.name == cls
                            and any(
                                isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_")
                                for fn in c.body
                            )
                            for c in tree.body
                        ),
                        check,
                    )
        files = rows("F-")
        expected = {"F-" + i: f"scripts/engineering/common/{name}.py" for i, name in FILES.items()}
        expected["F-1474"] = "src/memory/fs_confine.py"
        self.assertCountEqual([r[0] for r in files], expected)
        for fid, source, linked, acceptance, owner, gates in files:
            self.assertIn(SOURCE + BASE + "/" + expected[fid] + ")", source)
            self.assertTrue(set(linked.split(", ")) <= set(ids))
            self.assertTrue(acceptance and owner == "Both")
            self.assertTrue(set(gates.split(", ")) <= GATES)
        for link in ("README.md", "AGENTS.md"):
            content = (ROOT / link).read_text(encoding="utf-8")
            for target in ("requirements.md", "package-contract.toml"):
                self.assertIn("(docs/architecture/" + target + ")", content)

    def test_script_names_and_current_commands(self) -> None:
        for directory in ("scripts", "examples"):
            for path in (ROOT / directory).rglob("*"):
                if path.suffix == ".py":
                    self.assertRegex(path.stem, r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
                elif path.suffix in {".ps1", ".sh", ".bat", ".cmd"}:
                    self.assertRegex(path.stem, r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
        result = subprocess.run(
            [sys.executable, "-B", "-m", "scripts.check_packages", "--help"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        for flag in ("--revision", "--contracts", "--summary"):
            self.assertIn(flag, result.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "examples/minimal-consumer/check.py")],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("Consumer metadata: PASS", result.stdout)
