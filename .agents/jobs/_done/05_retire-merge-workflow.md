# Job 05: retire the merge-based fork workflow

## Delivers

The commands `sync-main`, `prune-merged`, `make-patches` and `fork-readme` are removed with their code
(`scripts/mogan_dev/fork.py`, `make_patches` in `patches.py`, `scripts/update-fork-readme.py`) and their tests (L3).
The documentation describes only the series workflow: `scripts/README.md`, `changes/README.md` (status, how a
change is recorded, the `submit`/`carry` marks, `changes/builds`), `README.md` ("Setting up `src/`": no `upstream-main`; `stack apply`). The branch rules in
`.agents/agents.md.d/25-mogan-checkout.md` say: the series is the truth, `main` and `build/<name>` are generated from it
(work committed on `main` is exported before the next apply; `build/` branches are never committed on), `pr/<name>` is made by
`stack pr` and deleted after; then `agenttools agents-md build`. Knowledge note K-20261201-5fca63dc is rewritten (same
id) to the new rules, and the design note's status becomes "accepted".

## Read first

The design note (decided), `.agents/jobs/README.md`, `_docs/style/dev/documentation.md`. Needs job 04 done.

## Scope

May change exactly the files named above, and `mogan_dev` (its help and dispatch). Nothing in `src/`.

## Done when

- `./mogan_dev --help` lists `stack` and no removed command; `grep -rn "sync-main\|prune-merged\|make-patches\|fork-readme\|upstream-main" --include=*.md --include=*.py .`
  finds only historical records (closed issues, finished jobs, `changes/*/dev-notes/`).
- `python3 -m unittest discover -s tests/mogan_dev` and `-s tests/patchstack` pass; `agenttools style links` is clean.

## Report

Commits, test counts, tests removed with what protects their behaviour now (T71), deviations with reasons. Then
the owner's manual steps from the design note's migration step 7, as a checklist for the owner.
