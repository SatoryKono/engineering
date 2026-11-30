import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from research_devkit import ProjectContext
from research_devkit.cli_dispatch import dispatch_cli, module_command, python_command
from research_devkit.file_merger import collect_files, merge_files
from research_devkit.platform import (
    PlatformKind,
    detect_platform,
    ensure_user_executable,
    script_command,
)
from research_devkit.report_outputs import write_report_outputs


def test_entry_point_merge_golden(context: ProjectContext, tmp_path: Path) -> None:
    command = Path(sys.executable).with_name("toolkit.exe" if os.name == "nt" else "toolkit")

    def cli(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([str(command), *args], cwd=tmp_path, capture_output=True, text=True)

    assert cli("--help").returncode == 0
    assert "--extension" in cli("merge", "--help").stdout
    unknown = cli("unknown")
    assert unknown.returncode == 2 and "Available: merge" in unknown.stderr
    root = context.repo_root
    (root / "skip").mkdir()
    for name in ("z.py", "a.py", "skip/no.py", "other.txt"):
        (root / name).write_text("content", encoding="utf-8")
    args = (
        "merge",
        "--root",
        str(root),
        "--input",
        ".",
        "--output",
        "result.md",
        "--extension",
        "py",
        "--exclude",
        "skip",
    )
    sep = "=" * 80
    expected = "".join(f"{sep}\nFile: {n}\nPath: {n}\n{sep}\ncontent\n\n" for n in ("a.py", "z.py"))
    for _ in range(2):
        assert cli(*args).returncode == 0
        assert (root / "result.md").read_bytes() == expected.replace("\n", os.linesep).encode()


def test_dispatch_argv_environment_and_exit(
    context: ProjectContext, capsys: pytest.CaptureFixture[str]
) -> None:
    child = context.repo_root / "child.py"
    child.write_text(
        "import os, sys\nassert sys.argv[1:] == ['prefix', 'with space']\n"
        "assert os.environ['PYTHONPATH'] == 'synthetic-path'\n"
        "assert os.environ['RF002_FIXTURE'] == 'fixture-value'\nsys.exit(7)\n",
        encoding="utf-8",
    )
    commands = {
        "child": python_command(child.name, "prefix"),
        "internal": module_command("research_devkit.cli", "--help"),
    }
    env = dict(os.environ, PYTHONPATH="synthetic-path", RF002_FIXTURE="fixture-value")

    def call(*args: str) -> int:
        return dispatch_cli(
            list(args),
            commands=commands,
            base_dir=context.repo_root,
            help_text="commands\n",
            env=env,
        )

    original = sys.argv
    assert call("internal") == 0 and sys.argv is original
    assert call("child", "with space") == 7
    with pytest.raises(ValueError) as err:
        call("child", "fixture-value;")
    captured = capsys.readouterr()
    assert "fixture-value" not in (str(err.value) + captured.out + captured.err)


def test_platform_profiles(tmp_path: Path) -> None:
    f = tmp_path / "wrapper"
    f.touch()
    windows = detect_platform(os_name="nt", sys_platform="win32", release="", environ={})
    linux = detect_platform(os_name="posix", sys_platform="linux", release="kernel", environ={})
    assert windows.kind is PlatformKind.WINDOWS and linux.kind is PlatformKind.LINUX
    assert script_command(f, host=windows) == [
        "powershell",
        "-NoLogo",
        "-NonInteractive",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(f),
    ]
    assert script_command(f, host=linux) == ["bash", str(f)]
    assert detect_platform().is_windows == (os.name == "nt")
    ensure_user_executable(f)
    if os.name != "nt":
        assert f.stat().st_mode & 0o100


def test_report_bytes_and_failed_second_preparation(context: ProjectContext) -> None:
    root = context.repo_root
    payload = {"mu": "μ"}
    for _ in range(2):
        a, b = write_report_outputs(
            payload, json_out=Path("j"), md_out=Path("m"), markdown="# μ\n", context=context
        )
        assert (
            a.read_bytes()
            == (json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
            .replace("\n", os.linesep)
            .encode()
        )
        assert b.read_bytes() == ("# μ" + os.linesep).encode()
    old = (a.read_bytes(), b.read_bytes())
    # A regular file cannot serve as the second destination's parent.
    with pytest.raises(OSError):
        write_report_outputs(
            {"changed": 1}, json_out=a, md_out=b / "nested", markdown="new", root=root
        )
    assert old == (a.read_bytes(), b.read_bytes())
    assert not list(root.glob("*.tmp"))


def test_relative_collect_then_merge(
    context: ProjectContext, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(context.repo_root)
    src = Path("src")
    src.mkdir()
    (src / "a.py").write_text("value = 1", encoding="utf-8")
    files = collect_files(src, {"py"}, set())
    out = (context.repo_root / "src" / "combined.md").resolve()
    assert merge_files(files, out, src, "utf-8") == (1, 9, {"py": 1})
    first = out.read_bytes()
    assert b"Path: a.py" in first
    monkeypatch.chdir(tmp_path)
    assert merge_files(files, out, src, "utf-8", context=context) == (1, 9, {"py": 1})
    assert out.read_bytes() == first
    with pytest.raises(ValueError):
        merge_files(files + [Path("elsewhere/oops")], out, src, "utf-8", context=context)
    assert out.read_bytes() == first


def test_exclusions_are_relative_to_scan_root(tmp_path: Path) -> None:
    directory = tmp_path / "build" / "project"
    nested = directory / "nested" / "build"
    nested.mkdir(parents=True)
    retained = directory / "keep.py"
    retained.touch()
    (nested / "skip.py").touch()
    assert collect_files(directory, {"py"}, {"build"}) == [retained]
