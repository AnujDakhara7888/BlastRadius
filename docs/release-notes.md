# 0.2.0rc1 candidate

Prepared December 5, 2026. This is an unpublished prerelease candidate for the December 25 target,
not a published release or a declaration that final acceptance is complete. The existing `v0.1.0`
Git tag remains unchanged.

Install this repository's source or a verified wheel by explicit path. The
[PyPI name `blastradius`](https://pypi.org/project/BlastRadius/) is an unrelated Terraform project;
this tool has no verified PyPI publication. Git tags and GitHub release assets are separate from
package-index publication.

## Changes since v0.1.0

- Expanded static relationships and explicit uncertainty, distinct conservative/balanced/aggressive
  selection policies, and immutable SQLite static-index caching.
- Bounded differential replay against exact base/head snapshots with explicit outcome classes.
- Changed-region mutation generation and execution, independent clean-head suite baselines,
  generation/score denominators, paired retention, and the public `mutate` command.
- Bounded synthetic campaigns with pinned revisions, raw results, exclusions and retained failures.
- Standalone escaped HTML and read-only GitHub PR artifacts. The tool is installed from the
  trusted base; target Git objects are analyzed without executing target code.
- Hashed dependency locks, repeated wheel/sdist builds, installed-wheel and rebuilt-sdist checks,
  source-byte preservation and UTF-8 reports. CI covers CPython 3.11–3.14 on Ubuntu 24.04,
  macOS 15 Intel and Windows Server 2025.

## Evidence and acceptance

The implementation stack through PR #15 is merged. Earlier checkpoints have successful hosted
install matrix and PR artifact evidence, retained with failed attempts in the local operational
ledger. Those results belong to their exact source trees. Run the
[standalone verification procedure](releasing.md) and audit the hosted artifacts again for this
candidate and for any final version. Installed distribution metadata, runtime `__version__`, and
the console script's `--version` must all agree with the source project version.

Historical external pilots comprise four attempted and two accepted bounded campaigns. One
accepted campaign used full-suite fallback; the other excluded one timed-out mutant pair. Tiny
synthetic campaigns and these pilots support no representative speedup, safety, equivalence or
whole-project mutation-score claim. Raw failure evidence and exclusions remain part of acceptance.

Final acceptance still requires candidate source/distribution/hash review, the complete supported
install matrix, hosted artifact validation, CLI/documentation review, and a separately verified
final version. Record repository rule/review/CI state before delivery. No tag or package publication
is created by the verification procedure.
