# Job 03: build and run named builds with `mogan_dev`

## Delivers

`./mogan_dev build [MODE] --build NAME` runs `stack apply --build NAME` into the Mogan worktree
`worktrees/build-<name>` (created if missing) and builds there, with the Fedora patch on Fedora as for `main`;
`./mogan_dev run --build NAME [...]` starts that worktree's program. Without `--build` nothing changes. As in
`_docs/design/001-patch-series-fork.md`, "Where Mogan stops".

## Read first

The design note (decided), `scripts/mogan_dev/build.py`, `worktrees.py`. Needs job 02 done.

## Scope

May change: `scripts/mogan_dev/` (`build`, `run`, the worktree helpers), `mogan_dev` (options and help),
`tests/mogan_dev/`, `scripts/README.md` (the `--build` lines). Nothing in `scripts/patchstack/`.

## Done when

- A test in `tests/mogan_dev/` covers: `--build NAME` resolves to `worktrees/build-<name>` for both `build` and `run`.
- On a toy builds file with `upstream:`, `./mogan_dev build --build upstream` builds in `worktrees/build-upstream`
  while `src/build/` is left unchanged (compare its modification times before and after; release tier, Linux).
- `python3 -m unittest discover -s tests/mogan_dev` passes.

## Report

Commits, test counts per tier, deviations with reasons.
