# 001: The fork is a patch series in this repository; its branches are rebuilt from it

Status: accepted by the owner, 2026-12-04. Supersedes the "rolling fork" rules (knowledge note K-20261201-5fca63dc) once accepted.

This repository keeps my changes to an upstream project (Mogan STEM) that are not merged upstream yet. Today they
live as branches in the gitignored clone `src/`; this note moves them into files committed here, so that every
change, by me or by an agent, travels and is reviewed like any other file of this repository.

## What we decided

### Concepts

Six things, nothing else:

- **The series**: `changes/series`, a plain text file. Two header lines name the upstream and the upstream commit
  the patches apply to; then one patch per line, in the order they apply: its mark, then its path relative to
  `changes/`. `#` starts a comment. It is the only record of what the fork is.

  ```
  # upstream: https://github.com/MoganLab/mogan main
  # base: d8788ffad79571a69bab6afbc7431ab2a75101bf
  submit  skip-remote-cursors-on-repaint/skip-remote-cursors-on-repaint.patch
  submit  delay-toolbar-refresh/delay-toolbar-refresh.patch
  carry   user-keyboard-layer/user-keyboard-layer.patch
  ...
  ```

  A patch's name is its file name without `.patch`.
- **A patch**: `changes/<name>/<name>.patch`, one commit in `git format-patch` form, next to that change's notes.
  One change is one patch (the rule already followed: one commit per change). A change directory whose patch is not
  in the series is parked (`unapplied-qt-unicode-key-input`) or merged upstream (a record).
- **A mark**, the first word of each series line, one of two values:
  - `submit`: meant for upstream. It has `pr.md` and `bug.md`, `stack pr` makes its PR branch, and a roll expects it
    to be merged some day.
  - `carry`: kept in the fork indefinitely (upstream will not take it, or it is mine only). No PR branch, no PR text;
    a roll never expects it to merge.

  The mark changes over a patch's life (a carried patch offered upstream later, a rejected one carried): changing it
  is a one-word edit of the series line, reviewed as a one-line diff. It is not in the patch or its commit, so the
  patch file and the commit hashes do not change. There are no other states: whether a PR is open, closed or under
  review is GitHub's business and `pr.md`'s.
- **`main`**: branch `main` in `src/` = the base commit plus every patch of the series, in order, built by the tool.
  It is generated: anyone with this repository rebuilds it bit for bit, so it is reset on every rebuild and the owner
  force-pushes it to the fork (see "Publishing").
- **A build**: a named subset of the series, declared in `changes/builds`, producing the branch `build/<name>` =
  the base plus those patches, in series order. Generated and disposable like `main`. Used to compare, bisect, or
  ship less than everything.
- **A PR branch**: `pr/<name>` in `src/` = the base plus that one patch, made on demand when the owner opens or
  updates an upstream pull request, deleted after.

`upstream-main` and the append-only, merge-based `main` go away. The history of the fork is the git history of this
repository.

### Builds

`changes/builds` lists one build per line: its name, a colon, and the patches it includes. Order on the line does not
matter: patches always apply in series order, so the series stays the one place that orders them.

```
# name: included patches (applied in series order)
vanilla:
latex-only: latex-matrix-envs latex-nested-norms latex-left-double-bar amsmath-aligned-gathered
```

- **Include lists only.** A build's content then changes only when its line changes: adding a patch to the series
  changes `main` and nothing else, and a build made to reproduce something stays what it was. "Everything but X" is
  written out in full; that costs a longer line, and it means a new patch never enters a comparison build unasked.
  An exclude syntax as well would be a second mode for one convenience.
- **Builds are read-only views.** Edits happen on `main` (every patch is in `main`, so every patch can be edited
  there); `export` refuses on a `build/` branch and says so. The build picks the edit up at its next `apply`. This
  removes the question of exporting a patch against context that lacks other patches.
- **No dependency declarations.** A build that includes a patch but not one it needs fails to apply; `check`
  catches it and names the patch. Fix by adding the needed patch to the line, or by making the patch independent.
  Declarations would only let the tool add the missing patch for you.
- **The Fedora build patch is not a series patch** (it breaks Windows and macOS, so it cannot be in `main`). The Mogan
  adapter applies it to the working tree of any checkout it builds on Fedora, as today; "the Fedora patch plus one
  fix" is the build `<that fix>` built on Fedora.
- When a roll drops a merged patch, `export` removes its name from every build line too, and lists where.
- Marks and builds are independent: a build lists patches by name whatever their mark, and changing a mark changes no
  build.

### Commands

Six, under `./mogan_dev stack`. They act on `src/`; with `--worktree NAME` on a Mogan worktree `worktrees/NAME`.

| Command | Does |
|---|---|
| `stack apply [--build NAME]` | Fetch the base if missing; reset `main` (or `build/NAME`) to it; `git am -3` its patches in series order. Refuses if the branch holds commits not exported yet, or the tree is dirty. |
| `stack export` | Write the series, every patch, and the build lines of dropped patches, from the commits `base..main`. The only writer of patch files. Refuses on a `build/` branch. |
| `stack roll [REF]` | Fetch upstream; `git rebase` `main` onto REF (default: the upstream branch tip); if clean, export, then `check`. Reports the patches git dropped because upstream already has them, `submit` and `carry` apart (a dropped `carry` patch is unexpected and is flagged for a look). |
| `stack check` | The status listing and health check in one: the base, the `submit` patches and the `carry` patches as two groups (a `submit` patch without `pr.md` is noted), then `main` and every build applied in a temporary worktree, without moving any branch, each reported as applies / fails at patch X. Exit status non-zero if one fails. |
| `stack pr NAME` | Make `pr/NAME` = base + that patch alone, without the tool's trailer. Refuses a `carry` patch (change its mark first), and fails with a clear message if the patch needs an earlier one. |
| `stack diff [OLD] [NEW] [--build NAME]` | `git range-diff` between `main` (or the build) as the series defines it at two revisions of this repository (default `origin/main` and the working tree). The review view. |

Everything else is plain git: resolving a conflict (`git rebase --continue`, `--skip`), editing a commit
(`git rebase -i`, `git commit --amend`).

The commit-to-file mapping is a trailer in each commit message, `Fork-Patch: <name>`. It survives rebase, amend and
cherry-pick, so export knows which file a commit belongs to even after it is reordered or reworded. A commit without
the trailer is a new patch: export asks for `--name` and `--mark` and adds its line to the series at its position in
`main`.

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
commit hashes on every machine (reproduced on a toy repository). An unchanged `main` then needs no force-push, and
two machines can compare hashes.

Invariant, tested: `apply` then `export` leaves every file byte-identical.

### Flows

**Daily (owner).** Pull this repository; `./mogan_dev stack apply`; `./mogan_dev build`; `./mogan_dev run`. In one
paragraph: the series says what the fork is, `apply` makes `main`, `build` builds it; `--build NAME` on `build` and
`run` does the same for a named build.

**Upstream moved.** `./mogan_dev stack roll`. Clean: it exports and checks every build; build and run the tests
(below); commit the series, patches and builds file as their own change ("roll to <short hash>"), with no other
edits in it. Conflict: git stops in the rebase in `src/`; resolve, `git rebase --continue` (or `--skip` for a patch
upstream merged in another form), then `./mogan_dev stack export` and `stack check`. The resolution is saved as the
new text of that patch, and `stack diff` shows exactly it. A build that `check` reports failing is fixed by its line
(add the patch it needs, or drop the one that no longer fits) or by the patch, in the same roll change.

**Edit a patch (agent or owner).** Worktree of this repository (`.worktrees/<task>`), then
`./mogan_dev stack apply --worktree <task>` (Mogan worktree `worktrees/<task>`, branch `work/<task>` built like
`main`). Edit with `git rebase -i` and amend, or add a commit for a new patch; build and test that worktree;
`stack export --worktree <task>`; `stack check`; commit the changed files here. Later patches that touch the same
files get new `index`/line-number lines: expected, and shown as context-only in `stack diff`.

**Add or change a build.** Edit its line in `changes/builds`; `stack check`; commit. An agent does this in its own
PR like any other file.

**Agent to owner.** The agent's branch `pr/<task>` of this repository holds only repository files (patches, series,
builds, `pr.md`, `bug.md`, notes) and goes through `llm-pr open`, with `stack check` passing. The owner reviews
`./mogan_dev stack diff main pr/<task>` (the range-diff) next to the plain diff, merges, runs `stack apply`. Nothing
of `src/` crosses accounts.

**Change a mark.** Edit the first word of the patch's line in `changes/series`; for `carry` to `submit`, add
`pr.md` and `bug.md` in the same change. Nothing else moves: no patch file, no hash, no build.

**Upstream PR (owner, `submit` patches).** `./mogan_dev stack pr <name>`; `git -C src push github pr/<name>`;
`gh pr create --repo MoganLab/mogan --head guraltsev:pr/<name> --body-file changes/<name>/pr.md`. An agent prepares
`pr.md`, `bug.md` and checks that `stack pr` succeeds; it cannot push. Revising after review: edit the patch as above,
`stack pr <name>` again, the owner force-pushes that PR branch. Rejected upstream: change the mark to `carry`.

**Merged upstream.** The next `roll` drops it by itself when upstream's change has the same content (git skips a
patch whose content is already upstream, also when merged inside a larger commit; reproduced). Merged in another form:
a conflict in that patch; `git rebase --skip`. Export removes the line from the series, its name from the builds, and
the patch file, keeps the change directory as the record, and lists what it dropped; the agent or owner adds the name
to the "Merged upstream" line of `changes/README.md`. No GitHub query is needed. This is expected only of `submit`
patches; a `carry` patch dropped this way means upstream did the same thing on its own, and the roll report says so
apart so it is checked rather than taken for granted.

**Publishing (owner).** `main` on the fork is generated, so publishing is a force-push, made safe two ways:

1. Before pushing a `main` with other hashes, tag the published one: `git -C src tag fork-<date> github/main` and push
   the tag. Anyone who built from the fork can find what they had; the tag costs nothing (and the same `main` is in
   any case rebuildable from this repository's history).
2. Push with a lease on what was last seen: `git -C src push --force-with-lease=main:github/main github main` (after
   `git fetch github`). If anything else moved the fork's `main`, the push fails instead of erasing it.

Builds are local: a build is only for the owner's machine, and distributing a binary brings the GPL's obligations (source offer), so no build branch or binary is pushed or shared without the owner deciding that.

**Verified after every `apply` or `roll` that changes the base**: `stack check` (every build applies); the build of
`main` (`./mogan_dev build`); `tests/headless-conversion/run-tests.sh`; the Mogan tests the touched patches carry.
Named builds are built only when they are used. A roll is delivered only with these run on Linux; Windows is checked
by the owner.

### Where Mogan stops and the general core begins

The core is a Python package `scripts/patchstack/` (standard library only, no import from `mogan_dev`) with the six
operations; builds are part of it. It takes the series file (the builds file sits beside it), the checkout, and the
branch. The upstream URL and base come from the series header, so the two files define a fork; nothing else is
configured.

The Mogan adapter is `mogan_dev`: it passes `changes/series`, `src/` or `worktrees/<name>`, and adds the build-side
pieces: xmake, `run`, Windows, and the Fedora build patch. `build --build NAME` applies the build into the Mogan
worktree `worktrees/build-<name>` and builds there; `run --build NAME` starts that program. Each checkout already has
its own build folder, so builds never overwrite each other or `main` in `src/`. The Fedora patch is stored in the
same format at `changes/linux-system-qt/linux-system-qt.patch`, and `stack apply`/`roll` reverse it first so the tree
is clean.

The core stays a module of this repository while Mogan is its only user. Adopting it for a new project is: copy
`scripts/patchstack/`, write a series file with its two header lines, run `export` from an existing branch or `apply`.
A second real user is the trigger to move it into its own repository with its own entry point.

### Migration (each step reversible until the last)

1. The owner merges or closes `pr/port-patches` (the nine patches re-cut on `d8788ffad`). Nothing else changes.
2. Job 01: the tool finds `src/` and `worktrees/` from a worktree of this repository (it does not today: run from
   `.worktrees/<x>` it looks for `.worktrees/<x>/src`). Needed by every agent flow above.
3. Job 02: the core, builds and the six commands, beside the existing commands. Tested on toy repositories.
4. Job 03: `build --build` and `run --build` in the Mogan adapter.
5. Job 04: tag the current `main` `archive/main-merged`; build the new `main` from the nine `pr/*` branches in the
   order of `main-port`, export, and prove `git diff main-port main` is empty. Commit the series, the nine patches and
   a builds file with `vanilla:`, each patch marked as decided in that job; remove the old `patches/` folders.
   Undo: revert the commit and reset `main` to the
   tag; the `pr/*` branches are untouched.
6. Job 05: remove `sync-main`, `prune-merged`, `make-patches`, `fork-readme` and their tests; rewrite the
   documentation and the branch rules (AGENTS fragment, knowledge note).
7. The owner, by hand: tag the old branches `archive/<name>`, tag the fork's current `main` and push the new one as
   under "Publishing", then delete the local `pr/*`, `main-port` and `upstream-main`.

### Failure modes and recovery

- **A patch no longer applies on `roll`**: git stops in the rebase; resolve or `--skip`; `export`. To give up:
  `git rebase --abort`; the files here are unchanged.
- **A build no longer applies** (`check` after a roll or an edit): it names the build and the patch; change the build
  line or the patch. `main` is unaffected.
- **`apply` would overwrite unexported work**: it refuses and names the commits; `export` them or pass `--discard`.
  The old branch is still in the reflog (`git -C src reflog main`).
- **Somebody committed on a `build/` branch**: `apply --build` refuses as above; move the commit to `main`
  (cherry-pick in a `work/` worktree) and export.
- **The fork's `main` moved since the last fetch**: the lease makes the push fail; fetch, look, decide.
- **A merge conflict in a `.patch` or the builds file of this repository** (two PRs changed them): never merge patch
  text by hand. Take `main`'s files, `stack apply`, redo the edit (cherry-pick the commit from the old `main`),
  `export`. The builds file is plain text and merges by hand.
- **Two rolls at once**: every patch file conflicts. One roll in flight at a time; a roll PR carries no edits.
- **A hand-edited patch**: `apply` then `export` normalises it; if it does not apply, `git am` says where.
- **The base commit is gone upstream** (force-push upstream): `apply` cannot fetch it; `roll` onto the new upstream.
- **Windows line endings**: `.gitattributes` marks `*.patch -text` so checkouts never rewrite patch bytes.

### Tests

Process tier (real git on temporary repositories), in `tests/patchstack/`, one file per command, each with
one case per behaviour: apply builds one commit per line at the recorded base, with the same hashes on a second run;
`apply --build` applies only the listed patches, in series order whatever the line's order; apply then export leaves
the files byte-identical; export refuses on a build branch; a roll drops a patch upstream already has and removes it
from the series and the build lines; a roll that conflicts leaves the files untouched; `check` reports a build that
lacks a patch another one needs, lists `submit` and `carry` patches apart, and moves no branch; changing a mark
leaves every patch file and commit hash unchanged; a roll reports a dropped `carry` patch apart from dropped
`submit` ones; `pr` gives one commit without the trailer, refuses a `carry` patch, and refuses a patch
that needs an earlier one; `apply` refuses to discard unexported commits; `diff` shows only the changed patch.
In `tests/mogan_dev/`: `build --build` uses its own checkout. Release tier, once in job 04: the converted series
reproduces `main-port`'s tree. The tests of the removed commands go with them (L3).

## Why now

**Problem.** The agent account cannot push `src/` anywhere: it has no GitHub credentials, and `llm-pr` delivers only
branches of llm-control clones, which `src/` is not. So agent work on Mogan reached the owner only as exported patch
files, which were copies, not the truth: the branches were, and they drifted. `main` merges upstream and keeps the
conflict resolutions in merge commits, so the `pr/*` branches stop applying to upstream and had to be re-cut by hand
(`main-port`, PR `pr/port-patches`). That re-cut also shows the review cost of the current export: a change with no
content edit rewrites, in every patch, the commit hash, the `index` lines, the `base-commit:` trailer, the git version
signature and the generated README.

**Requirements.** Few commands and concepts; a core that works for any upstream, with Mogan as an adapter; agents
deliver only files of this repository, as readable diffs; some patches will never be accepted upstream and are
carried indefinitely, so rolling forward is a recurring, permanent cost and must stay cheap: readable per-patch diffs
of each roll (`git range-diff`) and conflicts resolved once, in one place, matter most; each patch is marked as meant
for upstream or carried, and the mark can change; the owner can turn any `submit` patch into an upstream PR; merged
patches are dropped; named subsets of the patches can be built side by side and are checked on every roll; the fork's
`main` is the base plus all patches; standard tools before own code.

**Options weighed.**

- (a) Patch series as truth, branches rebuilt from it (the owner's proposal): chosen, with the changes below.
- (b) Long-lived branches merged into an append-only `main` (today): cannot cross to the owner from the agent
  account; a revised patch becomes a fixup in `main` while the PR branch is amended; resolutions stay in merges.
- (c) One linear stack branch as truth, rebased, reviewed with `git range-diff`: the right working form, and it is
  what `main` now is; but as the truth it lives in `src/` and cannot be delivered. (a) is (c) with its export
  committed.
- Make `src/` an llm-control clone so agents send Mogan branches through `llm-pr`: keeps everything in git, but each
  change then spans two repositories, the Windows machine still gets the code only through GitHub, and it keeps (b)'s
  problems.
- StGit (`sudo dnf install stgit`): the closest standard tool (named patches on a branch, `stg rebase`, export with a
  series file, detection of merged patches). Not chosen: a second tool to install and learn on Linux and Windows, its
  own metadata in `src/`, and patches named by StGit rather than files a reviewer or upstream reads with `git am`
  (not verified: StGit is not installed here). Plain `git rebase` already drops merged
  patches and `git format-patch`/`git am` already convert; our code is the glue between them, not a replacement.
- quilt (`sudo dnf install quilt`): patches on a plain tree, no three-way merge (conflicts become `.rej` files), poor on
  Windows. Its one-patch-per-line series file is the model for ours, with a mark column quilt would not read.
- `gbp pq` (Debian), TopGit, git-branchless, Gerrit: tied to Debian packaging, unmaintained dependency graphs, no
  export, or a server. Not a fit.
- Builds as quilt-style guards on series lines, or as separate series files: guards put build logic into the
  ordering file; separate series repeat the order and drift. One builds file of include lists keeps order in one place.

**What changed from the first sketch** (`.agents/jobs/01_patch-stack.md` on the draft branch `pr/patch-stack-job`):

- The base is recorded in the series. The sketch rebuilt from the latest upstream on every run, which mixes "make the
  fork" with "move to new upstream": two machines would build different trees, and a broken upstream commit would
  break the daily build. Now `apply` is reproducible and `roll` is the only step that moves.
- Editing happens on the whole of `main`, not on "the patch plus the patches it depends on": the series records no
  dependencies, and what ships is `main`.
- One `export` of all of `main` instead of `patch save NAME`: export is idempotent, so untouched patches do not
  change, and nothing can be forgotten.
- Added: the stable patch format, reproducible hashes, the name trailer, `stack diff`, named builds and `stack check`.

**Cut, and why:** the `upstream-main` mirror (the series records the base; `upstream/main` is enough); per-patch
dependency lists (order in the series is enough; `check` catches a build missing a needed patch; `stack pr` reports a
patch that cannot stand alone); exclude lists in builds (one mode is enough); editing on build branches (every patch is
in `main`); the GitHub query of `prune-merged` (git detects merged content; the agent has no `gh` login); the
generated fork section of `src/README.md` (it is a commit inside `main` that every apply would have to regenerate;
the series is the list); `patches/README.md` per change (the series header says how to apply); quilt compatibility of
the series file (the mark column is worth more than reading the file with quilt); PR states in the mark (open,
rejected, under review live on GitHub and in `pr.md`).

## What we are not deciding

- Whether this repository or its series is public.
- A dependency notation between patches; upstream PRs that need two patches (stacked PRs).
- How Windows runs `roll`; it needs only `apply`.

## What would make us revisit this

- A second project adopts the core: move it to its own repository.
- Patches routinely need each other, so build lines keep failing `check` for missing patches, or a change needs
  several commits: dependency records or StGit.
- Most builds turn out to be "all but X": add an exclude form.
- `git range-diff` turns out unreadable for real rolls: reconsider StGit's or a per-patch view.
- A mark needs a third value (for example a patch kept only until a known upstream release): then states, not marks.
