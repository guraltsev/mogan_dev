# 001: The fork is a patch series in this repository; the Mogan branch is rebuilt from it

Status: proposed, 2026-12-04. Supersedes the "rolling fork" rules (knowledge note K-20261201-5fca63dc) once accepted.

This repository keeps my changes to an upstream project (Mogan STEM) that are not merged upstream yet. Today they
live as branches in the gitignored clone `src/`; this note moves them into files committed here, so that every
change, by me or by an agent, travels and is reviewed like any other file of this repository.

## What we decided

### Concepts

Four things, nothing else:

- **The series**: `changes/series`, a plain text file. Two header lines name the upstream and the upstream commit
  the patches apply to; then one patch per line, in the order they apply. It is the only record of what the fork is.

  ```
  # upstream: https://github.com/MoganLab/mogan main
  # base: d8788ffad79571a69bab6afbc7431ab2a75101bf
  skip-remote-cursors-on-repaint/skip-remote-cursors-on-repaint.patch
  delay-toolbar-refresh/delay-toolbar-refresh.patch
  ...
  ```

  Lines are paths relative to `changes/`, one patch file each, `#` starts a comment: the layout of a quilt series
  file, so the series stays readable without our tool.
- **A patch**: `changes/<name>/<name>.patch`, one commit in `git format-patch` form, next to that change's `pr.md`,
  `bug.md` and notes. One change is one patch (the rule already followed: one commit per change). A change directory
  whose patch is not in the series is parked (`unapplied-qt-unicode-key-input`) or merged upstream (a record).
- **The stack**: branch `stack` in `src/` = the base commit plus one commit per patch, built by the tool. It is
  disposable: anyone with this repository can rebuild it bit for bit, so it may be reset at any time.
- **A PR branch**: `pr/<name>` in `src/` = the base plus that one patch, made on demand when the owner opens or
  updates an upstream pull request, deleted after.

`upstream-main` and the append-only `main` go away. The history of the fork is the git history of this repository.

### Commands

Five, under `./mogan_dev stack` (all run in `src/` unless `--worktree NAME` names a Mogan worktree in `worktrees/`):

| Command | Does |
|---|---|
| `stack apply` | Fetch the base if missing; reset `stack` to it; `git am -3` every patch in order. Refuses if the branch holds work not exported yet, or the tree is dirty. |
| `stack export` | Write the series and every patch from the commits `base..stack`. The only writer of patch files. |
| `stack roll [REF]` | Fetch upstream; `git rebase` the stack onto REF (default: the upstream branch tip); if clean, export. Reports the patches git dropped because upstream already has them. |
| `stack pr NAME` | Make `pr/NAME` = base + that patch alone, without the tool's trailer. Fails with a clear message if the patch needs an earlier one. |
| `stack diff [OLD] [NEW]` | `git range-diff` between the series at two revisions of this repository (default `origin/main` and the working tree). The review view. |

Everything else is plain git: resolving a conflict (`git rebase --continue`, `--skip`), editing a commit
(`git rebase -i`, `git commit --amend`), pushing.

The commit-to-file mapping is a trailer in each commit message, `Fork-Patch: <name>`. It survives rebase, amend and
cherry-pick, so export knows which file a commit belongs to even after it is reordered or reworded. A commit without
the trailer is a new patch: export asks for `--name` and appends it to the series at its position in the stack.

### Patch format: small, stable diffs for review

Export runs `git format-patch -1 --zero-commit --no-signature --no-numbered --full-index` per commit, with the user's
`format.*` and `diff.*` settings overridden so every machine writes the same bytes. What stays in a file changes only
when its patch or its context changes:

- removed: the commit hash (`From 0000...`), the git version signature, `[PATCH n/m]`, the per-patch `base-commit:`
  trailer (the base is in the series once), the generated `patches/README.md` with its date;
- kept: author, author date and message (unchanged by rebase), the diffstat, and the `index` lines with full blob ids,
  which `git am -3` needs for its three-way fallback. These and the hunk line numbers are the only lines a clean roll
  changes.

`apply` commits with `--committer-date-is-author-date` and the author as committer, so the same series gives the same
commit hashes on every machine (reproduced on a toy repository). An unchanged stack then needs no force-push, and two
machines can compare hashes.

Invariant, tested: `apply` then `export` leaves every file byte-identical.

### Flows

**Daily (owner).** Pull this repository; `./mogan_dev stack apply`; `./mogan_dev build`; `./mogan_dev run`. In one
paragraph: the series says what the fork is, `apply` makes it, `build` builds it.

**Upstream moved.** `./mogan_dev stack roll`. Clean: it exports; build and run the tests (below); commit the series
and patches as their own change ("roll to <short hash>"), with no other edits in it. Conflict: git stops in the rebase
in `src/`; resolve, `git rebase --continue` (or `--skip` for a patch upstream merged in another form), then
`./mogan_dev stack export`. The resolution is saved as the new text of that patch, and `stack diff` shows exactly it.

**Edit a patch (agent or owner).** Worktree of this repository (`.worktrees/<task>`), then
`./mogan_dev stack apply --worktree <task>` (Mogan worktree `worktrees/<task>`, branch `stack-<task>`). Edit with
`git rebase -i` and amend, or add a commit for a new patch; build and test that worktree; `stack export --worktree <task>`;
commit the changed files here. Later patches that touch the same files get new `index`/line-number lines: expected,
and shown as context-only in `stack diff`.

**Agent to owner.** The agent's branch `pr/<task>` of this repository holds only repository files (patches, series,
`pr.md`, `bug.md`, notes) and goes through `llm-pr open`. The owner reviews `./mogan_dev stack diff main pr/<task>`
(the range-diff) next to the plain diff, merges, runs `stack apply`. Nothing of `src/` crosses accounts.

**Upstream PR (owner).** `./mogan_dev stack pr <name>`; `git -C src push github pr/<name>`;
`gh pr create --repo MoganLab/mogan --head guraltsev:pr/<name> --body-file changes/<name>/pr.md`. An agent prepares
`pr.md`, `bug.md` and checks that `stack pr` succeeds; it cannot push. Revising after review: edit the patch as above,
`stack pr <name>` again, the owner force-pushes that PR branch.

**Merged upstream.** The next `roll` drops it by itself when upstream's change has the same content (git skips a
patch whose content is already upstream, also when merged inside a larger commit; reproduced). Merged in another form:
a conflict in that patch; `git rebase --skip`. Export removes the line from the series and the patch file, keeps the
change directory as the record, and lists the dropped names; the agent or owner adds them to the "Merged upstream"
line of `changes/README.md`. No GitHub query is needed.

**Publishing the fork.** The owner pushes `stack` to the fork (`git -C src push --force-with-lease github stack`).

**Verified after every `apply` or `roll` that changes the base**: each patch applies (by construction); the build
(`./mogan_dev build`); `tests/headless-conversion/run-tests.sh`; the Mogan tests the touched patches carry. A roll is
delivered only with these run on Linux; Windows is checked by the owner.

### Where Mogan stops and the general core begins

The core is a Python package `scripts/patchstack/` (standard library only, no import from `mogan_dev`) with the five
operations. It takes three inputs: the series file, the checkout, and the branch name. The upstream URL and base come
from the series header, so the series file alone defines a fork; nothing else is configured.

The Mogan adapter is `mogan_dev`: it passes `changes/series`, `src/` or `worktrees/<name>`, and adds the build-side
pieces: xmake, `run`, Windows, and the Fedora build patch. The Fedora patch is not in the series (it breaks Windows
and macOS): it stays a build-time working-tree patch, stored in the same format at
`changes/linux-system-qt/linux-system-qt.patch`, and `stack apply`/`roll` reverse it first so the tree is clean.

The core stays a module of this repository while Mogan is its only user. Adopting it for a new project is: copy
`scripts/patchstack/`, write a series file with its two header lines, run `export` from an existing branch or `apply`.
A second real user is the trigger to move it into its own repository with its own entry point.

### Migration (each step reversible until the last)

1. The owner merges or closes `pr/port-patches` (the nine patches re-cut on `d8788ffad`). Nothing else changes.
2. Job 01: the tool finds `src/` and `worktrees/` from a worktree of this repository (it does not today: run from
   `.worktrees/<x>` it looks for `.worktrees/<x>/src`). Needed by every agent flow above.
3. Job 02: the core and the five commands, beside the existing commands. Tested on toy repositories.
4. Job 03: build `stack` from the nine `pr/*` branches in the order of `main-port`, export, and prove
   `git diff main-port stack` is empty. Commit the series and the nine patches; remove the old `patches/` folders.
   Undo: revert the commit; the branches are untouched.
5. Job 04: remove `sync-main`, `prune-merged`, `make-patches`, `fork-readme` and their tests; rewrite the
   documentation and the branch rules (AGENTS fragment, knowledge note).
6. The owner, by hand: tag the old branches `archive/<name>` (and `main` as `archive/main-merged`), push `stack` to the
   fork, decide what the fork's `main` shows, then delete the local `pr/*`, `main-port` and `upstream-main`.

### Failure modes and recovery

- **A patch no longer applies on `roll`**: git stops in the rebase; resolve or `--skip`; `export`. To give up:
  `git rebase --abort`; the files here are unchanged.
- **`apply` would overwrite unexported work**: it refuses and names the commits; `export` them or pass `--discard`.
  The old stack is still in the reflog (`git -C src reflog stack`).
- **A merge conflict in a `.patch` file of this repository** (two PRs changed the series): never merge patch text by
  hand. Take `main`'s files, `stack apply`, redo the edit (cherry-pick the commit from the old stack), `export`.
- **Two rolls at once**: every patch file conflicts. One roll in flight at a time; a roll PR carries no edits.
- **A hand-edited patch**: `apply` then `export` normalises it; if it does not apply, `git am` says where.
- **The base commit is gone upstream** (force-push upstream): `apply` cannot fetch it; `roll` onto the new upstream.
- **Windows line endings**: `.gitattributes` marks `*.patch -text` so checkouts never rewrite patch bytes.

### Tests

Process tier (real git on temporary repositories), in `tests/patchstack/`, one file per command, each with
one case per behaviour: apply builds one commit per line at the recorded base, with the same hashes on a second run;
apply then export leaves the files byte-identical; a roll drops a patch upstream already has and removes it from the
series; a roll that conflicts leaves the series untouched; `pr` gives one commit without the trailer, and refuses a
patch that needs an earlier one; `apply` refuses to discard unexported commits; `diff` shows only the changed patch.
Release tier, once in job 03: the converted series reproduces `main-port`'s tree. The tests of the removed commands go
with them (L3).

## Why now

**Problem.** The agent account cannot push `src/` anywhere: it has no GitHub credentials, and `llm-pr` delivers only
branches of llm-control clones, which `src/` is not. So agent work on Mogan reached the owner only as exported patch
files, which were copies, not the truth: the branches were, and they drifted. `main` merges upstream and keeps the
conflict resolutions in merge commits, so the `pr/*` branches stop applying to upstream and had to be re-cut by hand
(`main-port`, PR `pr/port-patches`). That re-cut also shows the review cost of the current export: a change with no
content edit rewrites, in every patch, the commit hash, the `index` lines, the `base-commit:` trailer, the git version
signature and the generated README.

**Requirements.** Few commands and concepts; a core that works for any upstream, with Mogan as an adapter; agents
deliver only files of this repository, as readable diffs; the owner can turn any patch into an upstream PR; merged
patches are dropped; standard tools before own code.

**Options weighed.**

- (a) Patch series as truth, stack rebuilt from it (the owner's proposal): chosen, with the changes below.
- (b) Long-lived branches merged into an append-only `main` (today): cannot cross to the owner from the agent
  account; a revised patch becomes a fixup in `main` while the PR branch is amended; resolutions stay in merges.
- (c) One linear stack branch as truth, rebased, reviewed with `git range-diff`: the right working form, and it is
  what `stack` is; but as the truth it lives in `src/` and cannot be delivered. (a) is (c) with its export committed.
- Make `src/` an llm-control clone so agents send Mogan branches through `llm-pr`: keeps everything in git, but each
  change then spans two repositories, the Windows machine still gets the code only through GitHub, and it keeps (b)'s
  problems.
- StGit (`sudo dnf install stgit`): the closest standard tool (named patches on a branch, `stg rebase`, export with a
  series file, detection of merged patches). Not chosen: a second tool to install and learn on Linux and Windows, its
  own metadata in `src/`, and patches named by StGit rather than files a reviewer or upstream reads with `git am`
  (not verified: StGit is not installed here). Plain `git rebase` already drops merged
  patches and `git format-patch`/`git am` already convert; our code is the glue between them, not a replacement.
- quilt (`sudo dnf install quilt`): patches on a plain tree, no three-way merge (conflicts become `.rej` files), poor on
  Windows. Its series layout is kept, the tool is not.
- `gbp pq` (Debian), TopGit, git-branchless, Gerrit: tied to Debian packaging, unmaintained dependency graphs, no
  export, or a server. Not a fit.

**What changed from the first sketch** (`.agents/jobs/01_patch-stack.md` on the draft branch `pr/patch-stack-job`):

- The base is recorded in the series. The sketch rebuilt from the latest upstream on every run, which mixes "make the
  fork" with "move to new upstream": two machines would build different trees, and a broken upstream commit would
  break the daily build. Now `apply` is reproducible and `roll` is the only step that moves.
- Editing happens on the whole stack, not on "the patch plus the patches it depends on": the series records no
  dependencies, and what ships is the stack.
- One `export` of the whole stack instead of `patch save NAME`: export is idempotent, so untouched patches do not
  change, and nothing can be forgotten.
- The rebuilt branch is `stack`, not `main`: a branch that is reset should not carry the name everyone treats as
  permanent.
- Added: the stable patch format, reproducible hashes, the name trailer, and `stack diff`.

**Cut, and why:** the `upstream-main` mirror (the series records the base; `upstream/main` is enough); per-patch
dependency lists (order in the series is enough; `stack pr` reports a patch that cannot stand alone); the GitHub query
of `prune-merged` (git detects merged content; the agent has no `gh` login); the generated fork section of
`src/README.md` (it is a commit inside the stack that every apply would have to regenerate; the series is the list);
`patches/README.md` per change (the series header says how to apply).

## What we are not deciding

- What the fork's GitHub `main` becomes (frozen with a pointer to `stack`, or `stack` force-pushed under that name).
- Whether this repository or its series is public.
- A dependency notation between patches; upstream PRs that need two patches (stacked PRs).
- How Windows runs `roll`; it needs only `apply`.

## What would make us revisit this

- A second project adopts the core: move it to its own repository.
- Patches routinely need each other, or a change needs several commits: dependency records or StGit.
- `git range-diff` turns out unreadable for real rolls: reconsider StGit's or a per-patch view.
- Upstream accepts most patches quickly, leaving one or two: the stack and its tool may be more than the work needs.
