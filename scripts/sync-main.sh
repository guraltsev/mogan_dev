#!/usr/bin/env bash
# Bring the rolling fork in src/ up to date with upstream. History only grows; nothing is rewritten.
#   1. fetch upstream
#   2. fast-forward upstream-main to upstream/main (pure mirror, never has local commits)
#   3. merge upstream-main into main
# Stops on conflicts so you can resolve them by hand (take upstream's version where upstream squash-merged
# one of your PRs differently), then git commit. Does not push; push main and upstream-main yourself.
#   scripts/sync-main.sh
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"
need_mogan
cd "$MOGAN"
[ -z "$(git status --porcelain --untracked-files=no)" ] || die "working tree is not clean"
[ "$(git branch --show-current)" = main ] || die "switch to main first"

git fetch upstream
# -f is safe: upstream-main only ever mirrors upstream/main.
git branch -f upstream-main upstream/main
n=$(git rev-list --count main..upstream-main)
[ "$n" -gt 0 ] || { echo "main already contains upstream/main."; exit 0; }

echo "Merging $n upstream commit(s) into main..."
if ! git merge upstream-main -m "Merge upstream-main into main"; then
  echo
  echo "Conflicts. Resolve, git add, git commit. Then run prune-merged.sh."
  exit 1
fi
echo
echo "Done. Next: prune-merged.sh, update-fork-readme.py --commit, build/test, then push main and upstream-main to the fork."
