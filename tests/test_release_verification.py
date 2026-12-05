from __future__ import annotations

import json
import runpy
import subprocess
import sys
import tarfile
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import pytest
from conftest import git

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/verify_release.py"


@pytest.mark.parametrize("autocrlf", ["true", "false", "input"])
def test_release_archive_preserves_committed_text_bytes(
    repo_factory: Callable[[dict[str, str]], Path], autocrlf: str
) -> None:
    attributes = SCRIPT.parents[1] / ".gitattributes"
    repo = repo_factory(
        {
            ".gitattributes": attributes.read_text(),
            "README.md": "# Release\n\nUnicode: caf\u00e9\n",
            "logic.py": "def calculate():\n    return 1\n",
        }
    )
    git(repo, "config", "core.autocrlf", autocrlf)
    archive = subprocess.check_output(["git", "-C", str(repo), "archive", "--format=tar", "HEAD"])
    with tarfile.open(fileobj=BytesIO(archive)) as bundle:
        for name in (".gitattributes", "README.md", "logic.py"):
            expected = subprocess.check_output(["git", "-C", str(repo), "show", f"HEAD:{name}"])
            stream = bundle.extractfile(name)
            assert stream is not None
            assert stream.read() == expected


def test_failed_release_step_retains_command_log_and_exit(tmp_path: Path) -> None:
    verification_class = runpy.run_path(str(SCRIPT))["Verification"]
    output = tmp_path / "evidence"
    output.mkdir()
    verification = verification_class(tmp_path, output, 1790000000)
    command = [sys.executable, "-c", "print('retained failure'); raise SystemExit(7)"]
    with pytest.raises(RuntimeError, match="exited 7"):
        verification.run("failure", command, tmp_path)
    report = json.loads((output / "summary.json").read_text())
    assert report["status"] == "incomplete"
    assert report["steps"][0]["command"] == command
    assert report["steps"][0]["returncode"] == 7
    assert report["steps"][0]["status"] == "failed"
    assert "retained failure" in (output / "failure.log").read_text()


@pytest.mark.parametrize("existing", [True, False])
def test_release_refuses_existing_evidence_and_git_source(tmp_path: Path, existing: bool) -> None:
    source = tmp_path / "source"
    (source / "scripts").mkdir(parents=True)
    (source / ".git").write_text("gitdir: irrelevant\n")
    script = source / "scripts/verify_release.py"
    script.write_bytes(SCRIPT.read_bytes())
    output = tmp_path / "evidence"
    if existing:
        output.mkdir()
        (output / "sentinel").write_text("preserve")
    result = subprocess.run(
        [sys.executable, str(script), "--output", str(output), "--source-date-epoch", "1790000000"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    if existing:
        assert "new directory" in result.stderr
        assert list(output.iterdir()) == [output / "sentinel"]
        assert (output / "sentinel").read_text() == "preserve"
    else:
        assert "outside every Git" in result.stderr
        assert not output.exists()
