# Job 01: `mogan_dev` works from a worktree of this repository

## Delivers

Run from `.worktrees/<name>`, `./mogan_dev` reads this repository's files (`changes/`, `scripts/`) from that
worktree, and finds the Mogan clone `src/` and the Mogan worktrees `worktrees/` in the main checkout (the parent of
`git rev-parse --git-common-dir`). Today it looks for `.worktrees/<name>/src` and stops with "no Mogan clone".

## Read first

`_docs/design/001-patch-series-fork.md` (decided; the agent flows need this), `scripts/mogan_dev/common.py`,
knowledge note K-20261205-f0638bae.

## Scope

May change: `scripts/mogan_dev/common.py` and the modules that use `ROOT`, `SRC`, `WORKTREES`;
`tests/mogan_dev/`. Nothing else.

## Done when

- From a worktree of this repository, `./mogan_dev worktree add <ref>` creates `<main checkout>/worktrees/<ref>`,
  and `./mogan_dev build --help` runs; from the main checkout nothing changes.
- A test covers: the clone and the Mogan worktrees are found in the main checkout when run from a repository
  worktree.
- `python3 -m unittest discover -s tests/mogan_dev` passes.

## Report

Commits, test counts per tier, deviations with reasons.
