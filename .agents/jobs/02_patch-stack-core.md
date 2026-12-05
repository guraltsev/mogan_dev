# Job 02: the patch-stack core and `mogan_dev stack`

## Delivers

The package `scripts/patchstack/` (Python standard library, no import from `mogan_dev`) and the five commands
`./mogan_dev stack apply | export | roll | pr | diff`, exactly as `_docs/design/001-patch-series-fork.md` describes
them: series file with `# upstream:` and `# base:` headers, one `changes/<name>/<name>.patch` per change, the
`Fork-Patch: <name>` trailer, the stable `format-patch` options, reproducible `git am`, the refusal to discard
unexported work, `--worktree NAME`. The existing commands stay as they are.

## Read first

The design note (decided: do not reopen it), `.agents/jobs/README.md`, `_docs/style/dev/code.md` and `tests.md`,
`scripts/mogan_dev/`, knowledge note K-20261205-eb19fe31 (what git rebase and git am do, reproduced).

## Scope

May change: `scripts/patchstack/` (new), `mogan_dev` (the `stack` command and its help), `tests/patchstack/` (new),
`scripts/README.md` (a section for `stack`). May not change: `changes/`, `src/` branches, the other commands.
The Fedora-patch reversal before `apply`/`roll` is in the Mogan adapter (`scripts/mogan_dev/`), not in the core.

## Done when

- Process-tier tests in `tests/patchstack/`, on temporary git repositories, cover each behaviour listed under
  "Tests" in the design note; each was seen to fail without its behaviour.
- `python3 -m unittest discover -s tests/patchstack` and `-s tests/mogan_dev` pass.
- `agenttools style hygiene` reports no new finding.

## Report

Commits, test counts per tier, tests added, deviations from the design with reasons, open points.
