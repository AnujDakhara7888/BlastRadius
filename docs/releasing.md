# Release verification and remaining gates

The December 25, 2026 release is a target. The current source is a research prototype, and the
`v0.1.0` Git tag does not include all current commands. Do not retag or overwrite that checkpoint.
The final-version source checkpoint is `0.2.0`, pending acceptance and publication. Keep
`pyproject.toml` and `src/blastradius/__init__.py` consistent. Candidate `0.2.0rc1` was delivered
in PR #16; its results do not replace exact-checkpoint verification of the final version. This
procedure builds locally and never publishes, tags, pushes, merges, or changes GitHub settings.

The [PyPI name `blastradius`](https://pypi.org/project/BlastRadius/) belongs to an unrelated
Terraform visualization project. This tool has no verified PyPI publication. Use this repository's
source or a verified wheel by explicit path. A GitHub release can carry the reviewed source,
wheel, checksums and reproduction evidence after acceptance. A package-index release requires a
separate distribution-name and publishing-ownership decision; do not upload to the occupied name.

## Reproduce an exact checkpoint

Use trusted source, Git, network access to PyPI, and a supported CPython interpreter with `venv`.
Choose a new temporary directory outside **every** Git checkout. From a clean repository, resolve
the actual commit and its actual timestamp; do not invent a timestamp or use a dirty snapshot:

```bash
RELEASE_SHA=$(git rev-parse HEAD)
RELEASE_EPOCH=$(git show -s --format=%ct "$RELEASE_SHA")
RELEASE_WORK=$(mktemp -d "${TMPDIR:-/tmp}/blastradius-release.XXXXXX")
git archive --format=tar "$RELEASE_SHA" > "$RELEASE_WORK/source.tar"
mkdir "$RELEASE_WORK/source"
tar -xf "$RELEASE_WORK/source.tar" -C "$RELEASE_WORK/source"
python3.11 "$RELEASE_WORK/source/scripts/verify_release.py" \
  --source-date-epoch "$RELEASE_EPOCH" --output "$RELEASE_WORK/evidence-py311"
```

Repeat the last command with `python3.12`, `python3.13`, and `python3.14`, each with a new output
directory. Keep the source archive, SHA, epoch, interpreter/platform identities and all evidence
directories, including failed attempts. Exit 0 and `summary.json.status=passed` are both required.
Repository text uses explicit LF endings in `.gitattributes` so `core.autocrlf` cannot change
archived source bytes across release platforms. The sdist retains that file and its archive
regression checks. Compare raw source hashes; normalized equality alone is not exact reproduction.
A failed or interrupted directory must never be reused; retain it and use a new directory after
diagnosis. An interrupted command may retain an `incomplete` step even when the top-level summary
records failure. Abrupt process termination can leave the entire summary `incomplete`.

The verifier refuses Git working trees and existing or in-source output paths. It creates fresh
environments, installs the hashed build lock, builds wheel and sdist twice with the real commit
timestamp as `SOURCE_DATE_EPOCH`, and requires byte-identical hashes. It checks that source,
tests, examples, documentation, locks and the verifier survive the sdist boundary, then requires
the sdist's rebuilt wheel to match. Separate environments install the original and rebuilt
wheels without resolving extra dependencies. Each environment runs `pip check`, records its
freeze and installed import path, runs the full Ruff format/check, strict mypy and pytest gates,
requires distribution metadata and runtime versions to match the source project version, checks
the installed console script's `--version` and CLI help, and executes the coverage/analysis/replay
demo. Commands, working directories,
UTC timestamps, return codes, source/artifact hashes, and raw logs remain under the output path.
It stops on the first failing step. The demo creates only disposable fixture commits with real
dates; it does not create project history or benchmark claims.

Dependency installation requires prebuilt wheels (`--only-binary=:all:`) so unpinned dependency
build backends cannot run. An unavailable wheel is a reproduction failure on that platform.
The interpreter, OS, initial `ensurepip` bootstrap, package-index availability, and external Git
executable are recorded or supplied inputs, not hermetically pinned tools. Pip is pinned by the
build lock before subsequent installs. Matching hashes establish the observed artifact builds
in that environment; they do not establish every-platform reproducibility, correctness, or
benchmark safety. The verifier executes trusted package/test/demo code locally, without a
security sandbox. Do not run it on an untrusted source archive.

## Maintain the locks

`requirements-dev.lock` includes the complete development and runtime dependency closure.
`requirements-build.in` names the installer, frontend and backend; its lock includes their
dependency closure. The backend version must also match `[build-system].requires`.
Regenerate deliberately using uv's universal resolver, inspect all version/hash changes, and
repeat the full supported-version verification. Preserve direct dependency pins unless a
dependency upgrade is intended. For example, with the existing lock copied to a temporary
constraints file:

```bash
cp requirements-dev.lock /tmp/blastradius-previous-dev.lock
uv pip compile pyproject.toml --extra dev --universal --generate-hashes \
  -c /tmp/blastradius-previous-dev.lock -o requirements-dev.lock
uv pip compile requirements-build.in --universal --generate-hashes \
  -c requirements-dev.lock -o requirements-build.lock
```

The package metadata retains compatibility ranges for downstream users; only the release
verification installs the exact tested closure. Lock hashes permit multiple platform wheels
of the pinned version. Resolver output alone is not evidence that any platform installed them.

## Acceptance ledger

Keep the evidence ledger in `.local/progress.md`; generated logs, wheels, archives, environments
and pilot checkouts do not belong in commits. As of this implementation, the remaining gates are:

- The implementation stack through candidate PR #16 has been delivered with observed green head
  checks. Review and deliver subsequent candidates with their own local and hosted checks. A child
  branch's green CI does not establish final-version acceptance.
- Run this exact-checkpoint standalone procedure across CPython 3.11-3.14 and the release OS
  matrix. A local macOS result is not Linux or Windows evidence. CI is configured to run this
  procedure on Ubuntu 24.04, macOS 15 Intel, and Windows Server 2025 across all four versions and
  retain logs/artifacts for 14 days, including failures. Matrix failures do not cancel sibling jobs;
  artifact names include the OS and Python version. Runner images remain supplied build inputs,
  and workflow configuration is not evidence that any job passed.
  The macOS job uses GitHub's standard `macos-15-intel` runner after arm64 jobs could not acquire
  runners due to capacity constraints. A passing Intel job does not establish arm64 support;
  retain separately observed local arm64 results with their exact source identities.
  For pull requests, its source archive records the tested merge commit; compare its tree with
  the intended candidate tree. Archive retained evidence before GitHub's retention expires.
- Validate the read-only artifact workflow on GitHub with a trusted base that includes the command.
  `.github/workflows/github-artifacts.yml` installs the exact event base in a separate checkout,
  reads target Git objects without executing target code, verifies event/report identities and
  hashes, and uploads reports with read-only permissions. Stacked feature bases already contain
  the command; deliver those dependencies before targeting a base that lacks it. Retain the actual
  hosted attempt and compare downloaded report hashes and base/head trees with the event pins.
  `examples/github-artifacts.yml` is the portable template; configuration alone is not acceptance.
- Review bounded pinned pilot evidence, including failures and exclusions. Two accepted external
  attempts (one fallback-only and one with timeout exclusions) and tiny synthetic fixtures do not
  support a general speedup, safety, whole-project score, or representative-benchmark claim.
- Review CLI/docs against the candidate version, choose the final release version, rerun all
  checks on that candidate, and inspect the exact distribution contents/hashes for unintended files
  and credentials. Record required CI and approval state before any publish or merge action.

The next release is not complete merely because local reproduction passes. Preserve the ledger's
unknown or blocked entries until their own evidence exists.
