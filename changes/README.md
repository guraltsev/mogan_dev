# Changes to MoganLab/mogan (one directory per self-contained change)

The fork of Mogan is the files of this folder. `stack` lists its patches in the order they apply on a recorded
upstream commit; `builds` names subsets of them; each directory holds one change. The branches of `src/` are made from
these files by `../mogan_dev stack` (decisions: `../_docs/design/001-patch-stack-fork.md`), never the other way
round.

Each directory below holds everything about one change: `<name>.patch` (the change as one commit in `git format-patch`
form; written by `../mogan_dev stack export`, never by hand), `pr.md` (PR text), `bug.md` (bug report), `status.md`,
`dev-notes/` (notes written while developing it) and extras. The directory name is the patch name.

## The stack and its marks

`stack` starts with two header lines, the upstream repository and the base commit, then one patch per line: its mark,
then its path relative to this folder.

- `submit`: meant for upstream. It has `pr.md` and `bug.md`; `../mogan_dev stack pr <name>` makes its PR branch
  `pr/<name>` in `src/`.
- `carry`: kept in the fork indefinitely. No PR branch; `stack pr` refuses it.

The mark is the first word of the line. Changing it is a one-word edit of that line and moves no patch file and no
commit hash; for `carry` to `submit`, add `pr.md` and `bug.md` in the same change.

## Builds

`builds` names subsets of the stack, one per line: the name, a colon, and the patches it includes (by name, in any
order; they always apply in stack order). `../mogan_dev build --build <name>` makes the branch `build/<name>` in the
Mogan worktree `worktrees/build-<name>` and builds it there; `stack check` checks that every build applies. Today
there is one build, `vanilla`: upstream with only `xmake-qt-6-11`, the patch that makes it build with xmake's own Qt.

## How a change is recorded

- **A new change or an edit.** In a worktree of this repository, `../mogan_dev stack apply --worktree <task>` makes
  the Mogan worktree `worktrees/<task>` (branch `work/<task>` = base + every patch). Commit the new change there, or
  edit a patch's commit (`git rebase -i`, `git commit --amend`); build and test that worktree; then
  `../mogan_dev stack export --worktree <task>` (a new commit also needs `--name <name> --mark submit|carry`) and
  `stack check`. Commit the changed files here, with `pr.md` and `bug.md` for a `submit` patch.
- **Editing `src/` directly.** Edit, then `../mogan_dev build --allow-dirty` and test; `build` without it refuses
  while `src/` differs from the stack. Commit, `stack export` (a new commit needs `--name` and `--mark`), and commit
  the changed files here.
- **Work committed on `main` of `src/`** is exported (`stack export`) before the next `stack apply`, which refuses to
  drop it otherwise. `build/<name>` branches are never committed on.
- **Upstream moved.** `../mogan_dev stack roll`; commit the stack, patches and builds file as one change with no other
  edits.
- **Upstream PR** (a `submit` patch): `../mogan_dev stack pr <name>` makes `pr/<name>`; the owner pushes it and opens
  the PR with `pr.md`. The branch is deleted once the PR is merged or closed.
- **Merged upstream.** The next `roll` drops the patch, removes its line and its patch file, and keeps the directory
  as the record; add its name to the "Merged upstream" list below.

## Status

Status as of 2026-12-04. The base is MoganLab/mogan `d8788ffad` (the `# base:` line of `stack`); the stack holds
nine patches, all marked `carry`. The PR column is the number the PR text was written under, not the GitHub number.

**Merged upstream** (squash-merged; the `pr/*` branches were deleted, the directories stay as record):
`headless-convert` (#4745), `line-breaker-shared-hyphen-state` (#4744), `latex-proof-title` (#4753),
`latex-theorem-option` (#4755). **Closed unmerged:** #4741 (`skip-remote-cursors-on-repaint`; the patch is still in
the stack), #4742 (an earlier `headless-convert`). The rest are not submitted.
Retired: `archive/latex-user-table-envs`, the old integration branch (all its patches are in `main` or were dropped).

| Change (directory) | PR no. | In the stack | Files |
|---|---|---|---|
| `skip-remote-cursors-on-repaint/` | 1 | `carry` | `edit_collab.cpp` |
| `delay-toolbar-refresh/` | 2 | `carry` | `edit_interface.cpp/.hpp` |
| `style-cache-invalidation/` | 3 | `carry` | `new_style.cpp` |
| `headless-convert/` | 4 | no (merged upstream) | `init_texmacs.cpp` |
| `user-keyboard-layer/` | 5 | `carry` | `kbd-define.scm`, test, `shortcut-edit.scm` |
| `amsmath-aligned-gathered/` | 6 | `carry` | `env-math.stem`, `fromtex_post.cpp`, 2 LaTeX DRD files |
| `aligned-enter-nesting/` | 8 | `carry` | `math-edit.scm` |
| `latex-nested-norms/` | 9 | `carry` | LaTeX nested-norm import/export |
| `latex-left-double-bar/` | 10 | `carry` | `fromtex.cpp` |
| `latex-matrix-envs/` | 11 | `carry` | `fromtex_post.cpp`, `convert-latex-tmtex.scm`, `convert-latex-drd.scm`, test `7002.scm` |
| `xmake-qt-6-11/` | | `carry` | xmake: Qt 6.11.3 from aqt, never the system Qt |
| `issue-delete-style-cache/` | issue | no (no patch) | | |


## Bug reports (one per PR, post these first and link the PR)

| Bug report (`bug.md` in) | PR no. | Reproduced on clean `upstream/main`? |
|---|---|---|
| `skip-remote-cursors-on-repaint/` | 1 | measured on a build without the fix (private 870 KB paper; no public repro document) |
| `delay-toolbar-refresh/` | 2 | same document; measured from the log and by sampling |
| `style-cache-invalidation/` | 3 | from cache files and code; minimal repro with a trivial macro not tried |
| `headless-convert/` | 4 | **yes**: `.tm -> .tex` and `.tm -> .tmu` write no file |
| `user-keyboard-layer/` | 5 | **yes**: `alpha` binding replaced by `<#3B1>` after the keyboard modules load |
| `amsmath-aligned-gathered/` | 6 | **yes**: all four import symptoms |
| `aligned-enter-nesting/` | 8 | **yes**, headless, `table-edit` loaded before `math-edit` |
| `latex-nested-norms/` | 9 | see the file |
| `latex-left-double-bar/` | 10 | see the file |
| `latex-matrix-envs/` | 11 | **no**: found by reading the code; not reproduced on a clean upstream build |

"Clean upstream" means a separate build of `c68a494fc` with an empty user directory and
cache (worktree `../mogan-upstream-baseline`). Every report ends with the sentence that the
diagnosis was done interactively with an AI assistant (Claude Sonnet 5.5); keep it only if
it is true for you.

## Two commit messages overstate things (not yet fixed)

- `headless-convert` (`e7701fe3f`): says the format lookup with `url-format` was a second
  problem of `-c`. That happened only in an intermediate version of my own; upstream never
  did that lookup. The real problem upstream is that no file is written.
- `aligned-enter-nesting` (`e09cb601c`): says an `aligned` can also come "imported from
  LaTeX" with a table; on upstream, plain `aligned` imports as `tabular*`.

The PR texts are correct. `headless-convert` is merged upstream, so its message stays. To fix
`aligned-enter-nesting`'s, reword its commit and export it ("How a change is recorded" above).

## Before opening them: things to check or decide

1. **Formatting.** `devel/Format_ZH.md` and CI require **clang-format 19.1.x**. The
   commits were formatted with `gf fmt` using clang-format **22.1.8** (the only one
   installed). Version 22 agrees with upstream's formatting on every file I checked,
   except one line (`operator tree ()`), which was excluded. Code *I wrote* has not
   been checked with 19. Install it (`scoop install llvm@19.1.0`, see the guide),
   run `gf fmt --changed-since=upstream/main` on each PR branch made by `stack pr`, and
   amend the patch if anything changes. CI fails on unformatted C++.
2. **Titles.** The project prefixes titles and commit subjects with a task number,
   `[NNNN] summary` (e.g. `[6026] ...`). I do not have numbers; the PR texts use
   `[NNNN]`. `CONTRIBUTING.md` describes the numbering `x_y` and lists project 203
   (LaTeX import/export), 207 (performance), 201/221 (editor), 202/222 (UI),
   204 (typesetting), 200 (infrastructure) as the topic ranges. The commit subjects
   in the patches do not carry a prefix yet; add it by rewording the commit and exporting it.
3. **Developer document.** `CONTRIBUTING.md` says each PR needs a document under
   `devel/` (`x_y.md`). `CLAUDE.md` in the repository says that is no longer
   required. The two disagree; check what recent merged PRs do.
4. **AI disclosure.** Every commit ends with
   `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`, and every PR text opens
   with a plain-language "What happened" and closes with "How this fix was made": human-aided
   debugging, code written using Claude Sonnet 5.5, reviewed and tested by you. That
   sentence says *you* reviewed and tested the work, so only submit once that is true
   (see item 5). The issue text is not a fix and has no such section.
5. **Confirm by hand before posting** (I could only test these headlessly):
   PR 2 (toolbar follows `$$` and Ctrl+Tab), PR 6 (a `gathered` block looks right on screen).
   Each PR text says what was and was not checked; keep it true.
6. **Base.** `stack pr <name>` makes the PR branch on the stack's base; `stack roll` moves the base.

## What is deliberately not in the PRs

- Your keybindings (`$`, `$$`, `Alt+Up/Down`) are configuration, not Mogan source.
- The local conversion tests (`../tests/headless-conversion`) use a bash script and
  are not in the project's test layout. PR 4 offers to port them.
- The macOS and Linux behaviour of everything is untested; all work was done on
  Windows 11 with a Qt 6.8.3 debug-info build.

## Keeping this folder in step with the stack

Every `submit` patch has a PR text (`<name>/pr.md`) and a bug report (`<name>/bug.md`); add both when a patch is
marked `submit`. The commit hashes quoted in this file and in the change directories are from the branches of the
merge-based fork that preceded the stack; the patch files hold the commits as they are now.

## What else is in the change directories

- `dev-notes/`: the notes written while each change was developed, kept as written (from the former
  `patches/` folder; file names such as `05-debounce-toolbar-refresh.md` are the old step folders).
  `delay-toolbar-refresh` also covers old step 12, `headless-convert` old step 11, `amsmath-aligned-gathered` old
  steps 1, 6 and 7. The READMEs of the two superseded patch sets (old step -> PR table) are in the git history of this repository.
- `user-keyboard-layer/USAGE.md` and `examples/`: how to use `user-kbd-map`.
- `delay-toolbar-refresh/probe-focus-icons.scm`: headless probe for the focus-bar icons.
- `unapplied-qt-unicode-key-input/`: a patch that was written but deliberately not made a PR (no
  reproducible case needs it); its patch file is kept, not in the stack. Apply with `git am` if a case turns up.
- The old step 8 (`gf fmt` notes) is now the knowledge note on clang-format 19 (`know search "gf fmt"`).
