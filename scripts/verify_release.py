"""Verify a trusted standalone source archive; retain every attempted step outside it."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tarfile
import tomllib
from datetime import UTC, datetime
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timestamp() -> str:
    return datetime.now(UTC).isoformat()


class Verification:
    def __init__(self, source: Path, output: Path, epoch: int) -> None:
        self.source = source
        self.output = output
        self.env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PYTHON", "PYTEST", "PIP_"))
        }
        self.env.update(
            {
                "PIP_CONFIG_FILE": os.devnull,
                "PIP_DISABLE_PIP_VERSION_CHECK": "1",
                "PIP_NO_INPUT": "1",
                "PYTHONNOUSERSITE": "1",
                "SOURCE_DATE_EPOCH": str(epoch),
            }
        )
        self.report: dict[str, object] = {
            "status": "incomplete",
            "started_at": timestamp(),
            "source": str(source),
            "output": str(output),
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "source_date_epoch": epoch,
        }
        self.steps: list[dict[str, object]] = []
        self.report["steps"] = self.steps
        self.save()

    def save(self) -> None:
        (self.output / "summary.json").write_text(
            json.dumps(self.report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    def run(self, name: str, command: list[str], cwd: Path, timeout: int = 600) -> None:
        step: dict[str, object] = {
            "name": name,
            "command": command,
            "cwd": str(cwd),
            "started_at": timestamp(),
            "log": f"{name}.log",
            "status": "incomplete",
        }
        self.steps.append(step)
        self.save()
        print(f"{timestamp()} {name}", flush=True)
        with (self.output / f"{name}.log").open("w", encoding="utf-8") as log:
            result = subprocess.run(
                command,
                cwd=cwd,
                env=self.env,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
        step.update(
            returncode=result.returncode,
            finished_at=timestamp(),
            status="passed" if result.returncode == 0 else "failed",
        )
        self.save()
        if result.returncode:
            raise RuntimeError(f"{name} exited {result.returncode}; see {name}.log")

    def environment(self, name: str) -> Path:
        root = self.output / name
        self.run(f"{name}-create", [sys.executable, "-m", "venv", str(root)], self.output)
        return root / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    def install_lock(self, name: str, python: Path, lock: Path) -> None:
        self.run(
            name,
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "--require-hashes",
                "-r",
                str(lock),
            ],
            self.output,
        )

    def build(self, name: str, python: Path, source: Path, *, wheel_only: bool = False) -> Path:
        destination = self.output / name
        command = [str(python), "-m", "build", "--no-isolation", "--wheel"]
        if not wheel_only:
            command.append("--sdist")
        self.run(name, [*command, "--outdir", str(destination)], source)
        return destination

    def installed_checks(self, name: str, source: Path, wheel: Path) -> None:
        expected_version = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]["version"]
        python = self.environment(name)
        # Pin the installer before installing all hashed development/runtime dependencies.
        self.install_lock(f"{name}-build-lock", python, source / "requirements-build.lock")
        self.install_lock(f"{name}-dev-lock", python, source / "requirements-dev.lock")
        self.run(
            f"{name}-install",
            [str(python), "-m", "pip", "install", "--no-deps", str(wheel)],
            self.output,
        )
        self.run(f"{name}-pip-check", [str(python), "-m", "pip", "check"], self.output)
        self.run(f"{name}-freeze", [str(python), "-m", "pip", "freeze", "--all"], self.output)
        self.run(
            f"{name}-import",
            [
                str(python),
                "-c",
                "import blastradius, importlib.metadata, pathlib, sys; "
                "p = pathlib.Path(blastradius.__file__).resolve(); "
                "assert p.is_relative_to(pathlib.Path(sys.prefix).resolve()), p; "
                "assert importlib.metadata.version('blastradius') == "
                "blastradius.__version__ == sys.argv[1]; "
                "print(p); print(blastradius.__version__)",
                expected_version,
            ],
            self.output,
        )
        console = python.parent / ("blastradius.exe" if os.name == "nt" else "blastradius")
        self.run(
            f"{name}-version",
            [
                str(python),
                "-c",
                "import subprocess, sys; "
                "actual = subprocess.check_output([sys.argv[1], '--version'], text=True).strip(); "
                "assert actual == 'blastradius ' + sys.argv[2], actual; print(actual)",
                str(console),
                expected_version,
            ],
            self.output,
        )
        for check, arguments in (
            ("ruff-format", ["ruff", "format", "--check", "."]),
            ("ruff-check", ["ruff", "check", "."]),
            ("mypy", ["mypy", "--strict", "src"]),
            ("pytest", ["pytest"]),
        ):
            self.run(f"{name}-{check}", [str(python), "-m", *arguments], source)
        self.run(f"{name}-cli", [str(python), "-m", "blastradius.cli", "--help"], self.output)
        self.run(
            f"{name}-demo",
            [
                str(python),
                str(source / "examples/run_demo.py"),
                "--output",
                str(self.output / f"{name}-demo"),
            ],
            self.output,
        )

    def verify(self) -> None:
        sources = {
            path.relative_to(self.source).as_posix(): digest(path)
            for path in sorted(self.source.rglob("*"))
            if path.is_file()
            and not set(path.relative_to(self.source).parts).intersection(
                {
                    "__pycache__",
                    ".mypy_cache",
                    ".pytest_cache",
                    ".ruff_cache",
                    ".venv",
                    "build",
                    "dist",
                }
            )
        }
        self.report["source_sha256"] = sources
        self.save()
        python = self.environment("build-env")
        self.install_lock("build-lock", python, self.source / "requirements-build.lock")
        first = self.build("dist-first", python, self.source)
        second = self.build("dist-second", python, self.source)
        artifacts = {path.name: digest(path) for path in first.iterdir()}
        if len(artifacts) != 2 or artifacts != {
            path.name: digest(path) for path in second.iterdir()
        }:
            raise RuntimeError("Repeated wheel/sdist builds differ or have unexpected artifacts")
        self.report["artifact_sha256"] = artifacts
        self.save()
        (archive,) = first.glob("*.tar.gz")
        extracted = self.output / "sdist-source"
        with tarfile.open(archive) as bundle:
            bundle.extractall(extracted, filter="data")
        (sdist,) = extracted.iterdir()
        # Verify release inputs survive the sdist boundary, including tests and the verifier.
        for name, expected in sources.items():
            if (
                name.startswith(("src/", "tests/", "examples/", "scripts/", "docs/"))
                or name
                in {
                    ".gitattributes",
                    "README.md",
                    "pyproject.toml",
                    "requirements-dev.lock",
                    "requirements-build.lock",
                    "requirements-build.in",
                }
            ) and digest(sdist / name) != expected:
                raise RuntimeError(f"sdist source mismatch: {name}")
        rebuilt = self.build("dist-from-sdist", python, sdist, wheel_only=True)
        (wheel,) = first.glob("*.whl")
        (rebuilt_wheel,) = rebuilt.glob("*.whl")
        if wheel.name != rebuilt_wheel.name or digest(wheel) != digest(rebuilt_wheel):
            raise RuntimeError("Wheel rebuilt from sdist differs from original wheel")
        self.installed_checks("wheel-env", self.source, wheel)
        self.installed_checks("sdist-env", sdist, rebuilt_wheel)
        for name, expected in sources.items():
            if digest(self.source / name) != expected:
                raise RuntimeError(f"Source changed during verification: {name}")
        self.report.update(status="passed", finished_at=timestamp())
        self.save()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="New directory outside the source"
    )
    parser.add_argument(
        "--source-date-epoch", type=int, required=True, help="Real commit timestamp"
    )
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    if platform.python_implementation() != "CPython" or not (3, 11) <= sys.version_info[:2] <= (
        3,
        14,
    ):
        parser.error("Use a supported CPython 3.11-3.14 interpreter")
    if args.source_date_epoch < 315532800:
        parser.error("SOURCE_DATE_EPOCH must be a real commit timestamp after 1980-01-01")
    if output.exists() or output.is_relative_to(source):
        parser.error("Output must be a new directory outside the source tree")
    if any((parent / ".git").exists() for parent in (source, *source.parents)):
        parser.error("Extract a trusted git archive outside every Git working tree first")
    output.mkdir(parents=True, exist_ok=False)
    verification = Verification(source, output, args.source_date_epoch)
    try:
        verification.verify()
    except (Exception, KeyboardInterrupt) as exc:
        verification.report.update(status="failed", error=str(exc), finished_at=timestamp())
        verification.save()
        print(f"Release verification failed: {exc}; evidence: {output}", file=sys.stderr)
        return 1
    print(f"Release verification passed; evidence: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
