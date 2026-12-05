# Job 03: convert the nine unmerged changes into `changes/series`

## Delivers

`changes/series` with base `d8788ffad` (or the base of `pr/port-patches` as merged) and the nine unmerged changes,
each as `changes/<name>/<name>.patch` with its `Fork-Patch` trailer, written by `./mogan_dev stack export`; the
Fedora build patch as `changes/linux-system-qt/linux-system-qt.patch` (not in the series) with `build` reading it
there; `.gitattributes` with `*.patch -text`. The old `changes/*/patches/` folders are removed in the same commit.

## Read first

The design note (decided), `changes/README.md`. Needs: jobs 01 and 02 done, `pr/port-patches` merged or closed by
the owner.

## Scope

May change: `changes/` (series, patch files, removal of `patches/` folders), `.gitattributes`,
`scripts/mogan_dev/patches.py` (the Fedora patch path only). In `src/`: may create the branch `stack` and a Mogan
worktree; may not change or delete any other branch.

## Done when

- Order: the order of the merges in `main-port` (`git -C src log --first-parent --reverse upstream-main..main-port`).
- `./mogan_dev stack apply` on a clean clone state, then `git -C src diff main-port stack` prints nothing.
- `./mogan_dev stack export` right after `apply` leaves `git status` clean (round trip).
- `./mogan_dev stack pr <name>` succeeds for each of the nine, or the report names the ones that need an earlier
  patch.
- `./mogan_dev build` succeeds on the stack (Linux), and `tests/headless-conversion/run-tests.sh` gives the same
  result as on `main-port` (release tier; report the counts).

## Report

Commits, gate output, the patches that cannot stand alone, deviations with reasons.
