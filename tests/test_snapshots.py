from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import git

from blastradius.errors import BlastRadiusError
from blastradius.validate import replay as replay_module
from blastradius.validate.replay import _archive, _extract_archive
from blastradius.vcs.git import read_file


@pytest.mark.parametrize("autocrlf", ["true", "false", "input"])
def test_snapshot_preserves_all_git_blob_bytes_despite_export_and_eol_attributes(
    repo_factory: Callable[[dict[str, str]], Path], tmp_path: Path, autocrlf: str
) -> None:
    repo = repo_factory(
        {
            ".gitattributes": (
                "*.py text eol=crlf\n"
                "raw.txt -text\n"
                "hidden.txt export-ignore\n"
                "version.txt export-subst\n"
            ),
            "logic.py": "def answer():\n    return 2\n",
            "hidden.txt": "required by tests, even when omitted from release exports\n",
            "version.txt": "$Format:%H$\n",
        }
    )
    (repo / "raw.txt").write_bytes(b"verbatim\r\nline endings\r\n")
    (repo / "binary.dat").write_bytes(bytes(range(256)))
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "add raw data")
    git(repo, "config", "core.autocrlf", autocrlf)
    # Dirty checkout bytes and untracked files must not enter the snapshot.
    (repo / "logic.py").write_bytes(b"raise RuntimeError('dirty checkout')\r\n")
    (repo / "untracked.txt").write_text("owner work")
    status = git(repo, "status", "--porcelain=v1")
    output = tmp_path / "snapshot"
    _extract_archive(_archive(repo, "HEAD"), output)

    names = git(repo, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
    assert sorted(p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()) == (
        sorted(names)
    )
    for name in names:
        expected = subprocess.check_output(["git", "-C", str(repo), "show", f"HEAD:{name}"])
        assert (output / name).read_bytes() == expected
    assert read_file(repo, "HEAD", "raw.txt") == "verbatim\r\nline endings\r\n"
    assert (output / "version.txt").read_bytes() == b"$Format:%H$\n"
    assert git(repo, "status", "--porcelain=v1") == status


@pytest.mark.parametrize("mode", ["120000", "160000"])
def test_snapshot_rejects_symlinks_and_submodules_before_execution(
    repo_factory: Callable[[dict[str, str]], Path], mode: str
) -> None:
    repo = repo_factory({"logic.py": "pass\n"})
    oid = git(repo, "rev-parse", "HEAD:logic.py" if mode == "120000" else "HEAD")
    git(repo, "update-index", "--add", "--cacheinfo", f"{mode},{oid},unsupported")
    git(repo, "commit", "-q", "-m", "add unsupported entry")
    with pytest.raises(BlastRadiusError, match="unsupported non-regular entry"):
        _archive(repo, "HEAD")


@pytest.mark.parametrize("limit", ["MAX_ARCHIVE_ENTRIES", "MAX_ARCHIVE_BYTES"])
def test_snapshot_enforces_limits_before_reading_blobs(
    repo_factory: Callable[[dict[str, str]], Path], monkeypatch: pytest.MonkeyPatch, limit: str
) -> None:
    repo = repo_factory({"logic.py": "pass\n"})
    monkeypatch.setattr(replay_module, limit, 0)
    with pytest.raises(BlastRadiusError, match="revision archive exceeds"):
        _archive(repo, "HEAD")
