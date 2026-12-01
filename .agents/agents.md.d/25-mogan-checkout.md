---
order: 25
description: How to work with the Mogan clone in src/ - build, test, worktrees, branches (Windows).
---

## The Mogan clone in `src/` (Windows)

This repository holds notes and scripts; the Mogan sources are a separate git clone in `src/` (gitignored, see
`README.md`). Git commands about Mogan branches run in `src/` (`git -C src ...`). Before building, testing, touching
LaTeX import/export, or using git in `src/`, search the knowledge notes (`know_search`) for the task: build and test
environment, LaTeX import/export, Scheme and editor internals, `gf fmt`, Windows pitfalls, fork workflow.

### Build and test (do this, not the xmake defaults)
- Build with the scripts in `scripts/`: `build-release.cmd` -> `src\build\dist-release`;
  `build-releasedbg.cmd` -> `src\build\dist-releasedbg` (console build). Run from PowerShell, not Git Bash;
  not while a `MoganSTEM.exe` from that dist is running.
- Do NOT use `xmake b stem` / `xmake r <test>`: `xmake r` expects `build\packages\stem\data\bin` (absent),
  and `xmake b stem` only fills `build\windows\x64\release`, whose exe has no Qt DLLs and fails silently.
- The exe takes its data directory from its own folder (`TEXMACS_PATH` is ignored). Run integration tests
  (`src/TeXmacs/tests/NNNN.scm`) against a dist.
- Git Bash cannot capture the exe's console output: have the test write results with `string-save`.

### Worktrees of the Mogan clone
- They live in `worktrees/` (gitignored) and nowhere else; `.worktrees/` is for worktrees of this repository.
  Never create, build in, or modify anything outside this repository (no sibling `..\mogan-*` directories).
- Create, build and remove them only with `scripts\worktree-add.cmd <ref>`, `scripts\worktree-build.cmd <ref>
  [release|releasedbg]` (-> `<worktree>\build\dist-<mode>`) and `scripts\worktree-remove.cmd <ref> [-Force]`
  (the branch stays). Remove a worktree once its task is done; `src/` is the only permanent checkout.

### Branches of the Mogan clone (rolling fork)
- `upstream-main` mirrors MoganLab; `main` = it + my unmerged patches and is append-only (never reset/force-push).
- New work: `git -C src switch -c pr/<name> upstream-main` (not from `main`); `gf fmt --changed-since=upstream-main`.
- After upstream changes: `scripts\sync-main.cmd`; after a PR is merged: `scripts\prune-merged.cmd`, then
  `scripts\update-fork-readme.cmd -Commit`.
- Each change gets a directory `changes/<name>/` (`pr.md`, `bug.md`, `patches/` from `scripts/make-patches.sh`).
