# mogan_dev: notes and scripts for patching and building Mogan STEM

This repository holds my work on [MoganLab/mogan](https://github.com/MoganLab/mogan): build and test scripts,
one record per change I made or proposed upstream, my Mogan user configuration, and design notes. The Mogan
sources themselves are a separate git clone in `src/`, which this repository ignores.

## Layout

| Path | What it is |
|---|---|
| `src/` | the Mogan clone (gitignored): the fork's `main` = upstream + my unmerged patches, `upstream-main`, `pr/*` |
| `worktrees/` | temporary worktrees of `src/` (gitignored), made by `mogan_dev worktree` |
| `mogan_dev` | the one tool: build, run, worktrees, fork sync and patch export on Linux and Windows (`mogan.cmd` on Windows); its code is in `scripts/mogan_dev/`, see `scripts/README.md` |
| `changes/<name>/` | one directory per change (branch `pr/<name>`): PR text, bug report, dev notes, patch files; see `changes/README.md` |
| `tests/` | local tests that drive a built Mogan (headless conversion, a perf document generator) |
| `user-config/` | my Mogan user configuration (init file, packages, LaTeX style) and its tests; see `user-config/README.md` |
| `notes/` | design notes |
| `examples/` | sample documents used in the notes |
| `_docs/` | setup notes (`windows-build-setup.md`) and the style rules |
| `_issues/` | open findings that are not a change yet |

## Setting up `src/`

The scripts expect the Mogan clone at `src/`, with the remotes `github` (my fork) and `upstream` (MoganLab) and
the branch `upstream-main` mirroring `upstream/main` (branch roles: `know search "rolling fork"`):

```
git clone -o github https://github.com/guraltsev/mogan src
git -C src remote add upstream https://github.com/MoganLab/mogan
git -C src fetch upstream
git -C src branch upstream-main upstream/main
```

An existing Mogan checkout can be moved to `src/` instead; its own `.git/info/exclude` no longer needs a line for
this repository.

Then build and run it:

- Linux: `./mogan_dev build` then `./mogan_dev run` (needs xmake; see `scripts/README.md`).
- Windows: `mogan.cmd build release` or `mogan.cmd build releasedbg` from PowerShell (prerequisites in
  `_docs/windows-build-setup.md`).
