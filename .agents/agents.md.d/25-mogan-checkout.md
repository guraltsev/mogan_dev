---
order: 25
description: How to work with the Mogan clone in src/ - build, run, test, worktrees, branches (Linux and Windows).
---

## The Mogan clone in `src/`

This repository holds notes and scripts; the Mogan sources are a separate git clone in `src/` (gitignored, see
`README.md`). Git commands about Mogan branches run in `src/` (`git -C src ...`). Before building, testing, touching
LaTeX import/export, or using git in `src/`, search the knowledge notes (`know_search`) for the task: build and test
environment, LaTeX import/export, Scheme and editor internals, `gf fmt`, pitfalls, fork workflow. Notes marked
Windows describe the Windows machine; on Linux check whether they apply.

### Build, run and test: use `scripts/` (overview in `scripts/README.md`)
- Linux: `scripts/build.sh [release|releasedbg|debug]` (default releasedbg), then `scripts/mogan.sh [mogan args]`,
  which runs the binary with `TEXMACS_PATH=src/TeXmacs` (Scheme/style edits need no rebuild). `--isolated` gives an
  empty user directory and style cache. `xmake run <test>` works on Linux.
- Windows: `scripts\build-release.cmd` / `build-releasedbg.cmd` from PowerShell (never Git Bash) install into
  `src\build\dist-<mode>`. Do NOT use `xmake b stem` / `xmake r <test>` there: the exe in `build\windows\...` has no
  Qt DLLs and fails silently, and the Windows exe ignores `TEXMACS_PATH` (it reads data from its own folder). Git
  Bash cannot capture its console output: have a test write results with `string-save`.
- Local tests: `tests/headless-conversion/run-tests.sh`, `user-config/tests/run-tests.sh` (Windows: `.ps1`).

### Worktrees of the Mogan clone
- They live in `worktrees/` (gitignored) and nowhere else; `.worktrees/` is for worktrees of this repository.
  Never create, build in, or modify anything outside this repository (no sibling `../mogan-*` directories).
- Create, build and remove them only with `scripts/worktree-add`, `worktree-build`, `worktree-remove` (`.sh` on
  Linux, `.cmd` on Windows); the branch stays. Remove a worktree once its task is done; `src/` is the only permanent
  checkout.

### Branches of the Mogan clone (rolling fork)
- `upstream-main` mirrors MoganLab; `main` = it + my unmerged patches and is append-only (never reset/force-push).
- New work: `git -C src switch -c pr/<name> upstream-main` (not from `main`); `gf fmt --changed-since=upstream-main`.
- After upstream changes: `scripts/sync-main`; after a PR is merged: `scripts/prune-merged`, then
  `scripts/update-fork-readme` with `--commit` (`.sh`/`.py` on Linux, `.cmd` with `-Commit` on Windows).
- Each change gets a directory `changes/<name>/` (`pr.md`, `bug.md`, `patches/` from `scripts/make-patches.sh`).
