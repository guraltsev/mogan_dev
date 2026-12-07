# Scripts

`mogan_dev` in the repository root is the one tool for building and running Mogan (MoganSTEM) on Linux and on
Windows, for temporary git worktrees, and for the fork as a patch stack (`stack`). It needs only Python 3.9 or
newer. On Windows `mogan.cmd` forwards to it. Its code is in `scripts/mogan_dev/`, with the general core of `stack` in
`scripts/patchstack/`.

Everything here assumes the layout of this repository (see `../README.md`):

```
mogan_dev/                    this repository (notes and scripts)
  mogan_dev                    the tool (mogan.cmd on Windows)
  scripts/                    <- you are here
  changes/stack, builds      the fork: its patches in order, and named subsets of them
  changes/<name>/             one change: its patch <name>.patch (written by `mogan_dev stack export`) and notes
  src/                        the Mogan clone (gitignored; the only permanent checkout)
    build/                    its build output
  worktrees/                  temporary Mogan worktrees (gitignored; made by `mogan_dev worktree`)
  .temp/xmake/                xmake's log (build.log) and temporary files
```

## Commands

| I want to...                                       | Run                                                         |
|----------------------------------------------------|-------------------------------------------------------------|
| Build `src/` (default `releasedbg`; Windows `release`) | `./mogan_dev build [release\|releasedbg\|debug] [--clean]` |
| Build `src/` with edits not exported yet           | `./mogan_dev build --allow-dirty`                            |
| Reset `src/` to the stack, then build it from nothing | `./mogan_dev build --reset`                               |
| Run it (GUI, `-headless -c`, `-headless -x`)       | `./mogan_dev run [--isolated] [mogan args]`                  |
| Build another branch/commit beside main            | `./mogan_dev worktree add <ref>`, then `worktree build <ref> [mode]` |
| Run that build                                     | `./mogan_dev run --checkout worktrees/<name> ...`            |
| Build a named build of `changes/builds`            | `./mogan_dev build [mode] --build NAME` (in `worktrees/build-NAME`) |
| Run that build                                     | `./mogan_dev run --build NAME ...`                           |
| Throw a worktree away when done                    | `./mogan_dev worktree remove <ref> [--force]`                |
| Make `main` of `src/` from the stack              | `./mogan_dev stack apply`                                    |
| Move the fork onto new upstream commits            | `./mogan_dev stack roll`                                     |
| Save edits made on `main` as patch files           | `./mogan_dev stack export`                                   |
| The other `stack` commands                         | see [The patch stack](#the-patch-stack-stack)              |
| Only configure xmake on Windows, no build          | `mogan_dev configure`                                        |
| Run the tests of the tool itself                   | `python3 -m unittest discover -s tests/mogan_dev`           |
| Run the local conversion tests                     | `tests/headless-conversion/run-tests.sh`                    |
| Run the user-config tests                          | `user-config/tests/run-tests.sh [--install]`                |

`./mogan_dev COMMAND --help` lists the options of a command. On Windows write `mogan.cmd` (or `python mogan_dev`)
for `./mogan_dev`. `scripts/mogan.sh` is shorthand for `mogan_dev run`, so tests can use it as one executable.

## Linux

- Qt is never the system's: the `carry` patch `xmake-qt-6-11` makes xmake download Qt 6.11.3 into its package folder
  (`changes/xmake-qt-6-11/status.md`). A checkout without it (upstream alone) picks up a system Qt and fails on
  Fedora; the `vanilla` build therefore includes it.
- Prerequisites: xmake, a C++ toolchain and a few system libraries. On Fedora `build` checks them
  (`FEDORA_BUILD_DEPS` in `scripts/mogan_dev/system.py`) and prints the `sudo dnf install ...` line for what is
  missing; elsewhere see `src/devel/Develop_on_Linux.md`.
  The first build downloads and builds the other packages into `~/.xmake/packages` (long, once per user); later
  builds and every worktree reuse them.
- `build --clean` (and `--reset`) first deletes everything xmake made in the checkout: its configuration
  (`.xmake/`) and its build folder (`builddir` of that configuration, default `build/`), with the objects, caches and
  the project's own packages (`build/.packages`). `~/.xmake/packages` stays.
- `build` fails when the program does not load the Qt that xmake configured (a stale link against the system Qt);
  `--clean` is the remedy it names.
- xmake's log is `.temp/xmake/build.log` (one per build) and its temporary files go to `.temp/xmake/tmp`;
  the package cache stays in `~/.xmake`.
- Unlike Windows there is no install step: `build` leaves the binary at
  `<checkout>/build/linux/<arch>/<mode>/moganstem`, and `run` starts it with
  `TEXMACS_PATH=<checkout>/TeXmacs`, so Scheme and style edits take effect on the next start without
  rebuilding. `xmake run stem` and `xmake run <test>` work too (they set the same variable).
- Console output can be captured normally (`./mogan_dev run -headless -x ... > log 2>&1`).
- User directory `$TEXMACS_HOME_PATH` (default `~/.TeXmacs`), style cache
  `$XDG_CACHE_HOME/<name>/<version>` (default `~/.cache/...`). `run --isolated` gives both an
  empty temporary folder.

## Windows

- **Run from PowerShell or cmd, not Git Bash.** The tool finds `src\` itself, so the current folder does not
  matter. In Git Bash xmake picks the mingw platform and cannot find the Windows SDK; the tool stops there.
- **Do not use `xmake b stem` / `xmake r <test>` directly.** `xmake b stem` only fills
  `build\windows\x64\release`, whose exe has no Qt DLLs and fails silently. `build` builds and
  *installs* into a self-contained `dist` folder instead: `src\build\dist-<mode>\bin\MoganSTEM.exe`.
- **Close any running `MoganSTEM.exe` from the target dist** before rebuilding it.
- `scripts\build-release.cmd` (windowless release) and `scripts\build-releasedbg.cmd` (release with a console for
  logs) run `mogan_dev build` and keep the window open at the end.
- Each mode keeps its own object directory, so switching between `release` and `releasedbg` reconfigures but does not
  throw away the other mode's compiled objects.
- Prerequisites: Visual Studio 2022 C++ toolchain, xmake, git, Python, and Qt 6.11.3 (MSVC 2022 x64) at
  `%LOCALAPPDATA%\Qt\6.11.3\msvc2022_64`. If Qt is missing, the build prints the install command:
  ```
  aqt install-qt windows desktop 6.11.3 win64_msvc2022_64 -m qtnetworkauth qtlottie -O "%LOCALAPPDATA%\Qt"
  ```
  Further setup notes and gotchas: `_docs\windows-build-setup.md`.
- `mogan_dev configure` runs only the xmake configure step (`releasedbg`, Windows x64, Qt 6.11.3, `--loro=yes`) with a
  clean reconfigure. For normal work use `build`, which configures for you.
- The exe ignores `TEXMACS_PATH`: by design it reads its data from its own folder, so test against a dist
  built by `build`.

## Worktrees

Worktrees let you build a PR branch, an old commit, or a clean `upstream/main` baseline **beside**
main without touching your main checkout. They are temporary: create, build, test, remove.

**All worktrees live in `worktrees/<ref>`** and nowhere else; the tool refuses to
operate on worktrees outside that folder (including the main checkout). `<ref>` is a branch name or
a commit id; characters illegal in folder names (`/ : * ? " < > |` and spaces) become `-`.

- `worktree add <ref>` creates the worktree. A branch is checked out normally; a commit id gives a detached HEAD.
  If the worktree already exists it reports its path. It fails on an unknown ref.
- `worktree build <ref> [mode]` builds the worktree (on Windows into `<worktree>\build\dist-<mode>`). On Windows it
  **links `build\.packages` to main's** with a directory junction, to avoid MAX_PATH overflows from deeply nested
  package builds and to save a long first build, so main must have been built at least once.
- `worktree remove <ref> [--force]` deletes the worktree and its build output; **the branch stays**. It refuses if a
  Mogan from that worktree is running, or if there are uncommitted changes (`--force` discards them). The
  shared-packages junction is unlinked first, so main's packages are never deleted.

```
./mogan_dev worktree add pr/latex-matrix-envs
./mogan_dev worktree build pr/latex-matrix-envs releasedbg
./mogan_dev run --checkout worktrees/pr-latex-matrix-envs     # Windows: worktrees\pr-latex-matrix-envs\build\dist-releasedbg\bin\MoganSTEM.exe
./mogan_dev worktree remove pr/latex-matrix-envs
```

## The patch stack (`stack`)

`stack` keeps the fork as files of this repository: `changes/stack` lists the patches in the order they apply on a
recorded upstream base, each marked `submit` (meant for upstream) or `carry` (kept in the fork), and `changes/builds`
names subsets of them. The branches of `src/` are made from these files, never the other way round. The decisions
are in `_docs/design/001-patch-stack-fork.md`; the code is the general core `scripts/patchstack/` and the Mogan
adapter `scripts/mogan_dev/stack.py`.

| Command | Does |
|---|---|
| `stack apply [--build NAME] [--worktree NAME] [--discard]` | Makes `main` (or `build/NAME`, or `work/NAME` in `worktrees/NAME`) = base + patches. Refuses a dirty tree and unexported commits (`--discard` drops them; `git reflog` keeps them). |
| `stack export [--worktree NAME] [--name NAME --mark MARK]` | Writes the stack, the patch files and the builds file from the checked-out branch. A commit without a `Fork-Patch:` trailer needs `--name` and `--mark`. Refuses on `build/` branches. |
| `stack roll [REF] [--worktree NAME]` | Rebases onto REF (default: the upstream tip), exports, checks; reports patches upstream already has, `submit` and `carry` apart. |
| `stack check` | Lists the base and the `submit` and `carry` patches; applies `main` and every build in a temporary worktree; fails if one does not apply. |
| `stack pr NAME` | Makes `pr/NAME` = base + that `submit` patch alone, without the trailer. |
| `stack diff [OLD] [NEW] [--build NAME]` | `git range-diff` of `main` (or the build) between two revisions of this repository (default `origin/main` and the files on disk). |

- The commands act on `src/`; `--worktree NAME` acts on the Mogan worktree `worktrees/NAME` (made by `apply`).
  Temporary worktrees go to `worktrees/` and are removed afterwards.
- On a conflict `roll` stops inside `git rebase` in the checkout: resolve, `git rebase --continue` (or `--skip`),
  then `stack export` and `stack check`.
- `build` of `src/` first checks that it is what the stack describes: no uncommitted changes, and the tree of `HEAD` is
  the tree the base plus every patch gives (computed in a temporary git index, cached until the stack changes). If
  not, it stops and names each difference (uncommitted files, commits not exported, a stack changed since the last
  `stack apply`, another branch); `--allow-dirty` builds `src/` as it is. `--reset` first makes `src/` the stack:
  uncommitted changes and untracked files go to the git stash, then `stack apply --discard` (unexported commits stay
  in `git reflog`); ignored files such as `build/` stay. Other checkouts are built as they are.
- `build --build NAME` runs `stack apply --build NAME` in the Mogan worktree `worktrees/build-NAME` (made if missing)
  and builds there, so a named build never touches `src/` or its build folder; `run --build NAME` starts it.
- Tests: `python3 -m unittest discover -s tests/patchstack` (toy git repositories).

## Troubleshooting

- **Windows: build fails with stale or odd configuration:** the build already forces a clean
  reconfigure; if it persists, remove `build\windows\x64\<mode>` for that mode and rebuild.
- **Windows: xmake complains about the mingw platform / missing Windows SDK:** you are in Git Bash. Switch to
  PowerShell or cmd.
- **"Qt not found" (Windows):** install Qt 6.11.3 as shown above.
- **`worktree build` says no worktree:** run `worktree add` first with the same `<ref>`.
- **`worktree remove` refuses:** close the running program, commit/stash changes, or pass `--force`.
- **Linux: the build seems to hang:** read `.temp/xmake/build.log`. A failed xmake package can leave xmake idle
  instead of exiting; the package's own log is under `~/.xmake/cache/packages/` (`installdir.failed/logs/install.txt`).
