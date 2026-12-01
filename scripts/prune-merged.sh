#!/usr/bin/env bash
# Find your PR branches in src/ that upstream has merged (squash merges are invisible to git, so ask
# GitHub) and delete them. Dry run unless --apply. Fork copies are removed only with --remote.
# Safe for main: the merged content is already in main, so deleting the pr/* branch changes nothing there.
#   scripts/prune-merged.sh [--apply] [--remote] [--author NAME]
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"
apply=0 remote=0 author=guraltsev
while [ $# -gt 0 ]; do
  case "$1" in
    --apply) apply=1 ;;
    --remote) remote=1 ;;
    --author) author=$2; shift ;;
    *) die "unknown argument: $1" ;;
  esac
  shift
done
need_mogan
cd "$MOGAN"
while IFS=$'\t' read -r number branch; do
  [ -n "$branch" ] || continue
  local_b=$(git branch --list "$branch")
  fork_b=$(git branch -r --list "github/$branch")
  [ -n "$local_b$fork_b" ] || continue
  echo "#$number $branch  [${local_b:+local }${fork_b:+fork}]"
  [ "$apply" = 1 ] || continue
  [ -z "$local_b" ] || git branch -D "$branch"
  [ "$remote" = 0 ] || [ -z "$fork_b" ] || git push github --delete "$branch"
done < <(gh pr list --repo MoganLab/mogan --author "$author" --state merged --limit 100 \
           --json number,headRefName --jq '.[] | "\(.number)\t\(.headRefName)"')
[ "$apply" = 1 ] || printf '\nDry run. Add --apply (and --remote to delete fork copies).\n'

echo
echo "Open patches in main (pr/* branches not merged upstream):"
git branch --list 'pr/*' --format '  %(refname:short)'
