import tomllib
from pathlib import Path

import pytest

from blastradius import __version__
from blastradius.cli import build_parser


def test_cli_and_runtime_versions_match_project_metadata(
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = Path(__file__).resolve().parents[1] / "pyproject.toml"
    expected = tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]
    assert __version__ == expected
    with pytest.raises(SystemExit) as result:
        build_parser().parse_args(["--version"])
    assert result.value.code == 0
    assert capsys.readouterr().out == f"blastradius {expected}\n"


def test_help_exposes_only_implemented_top_level_commands() -> None:
    help_text = build_parser().format_help()
    assert "analyze" in help_text
    assert "coverage" in help_text
    assert "trace" in help_text
    assert "replay" in help_text
    assert "mutate" in help_text


def test_analyze_help_exposes_cache_control() -> None:
    parser = build_parser()
    analyze_parser = next(
        action.choices["analyze"]
        for action in parser._actions
        if hasattr(action, "choices") and action.choices
    )
    help_text = analyze_parser.format_help()
    assert "--cache-file" in help_text
    assert "--no-cache" in help_text
