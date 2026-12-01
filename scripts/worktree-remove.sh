#!/usr/bin/env bash
# Delete the worktree (with its build output) of a branch or commit. The branch stays.
#   scripts/worktree-remove.sh <branch-or-commit> [--force]
# Refuses while a moganstem from that worktree runs, or with uncommitted changes unless --force.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"
[ $# -ge 1 ] || die "usage: $(basename "$0") <branch-or-commit> [--force]"
ref=$1 force=0
[ "${2:-}" = --force ] && force=1
need_mogan
wt=$(find_worktree "$ref")
[ -n "$wt" ] || die "no worktree for '$ref'"
for pid in $(pgrep -x moganstem || true); do
  case "$(readlink -f "/proc/$pid/exe" 2>/dev/null)" in "$wt"/*) die "a moganstem from $wt is running (pid $pid); close it first" ;; esac
done
if [ "$force" = 0 ] && [ -n "$(git -C "$wt" status --porcelain)" ]; then
  git -C "$wt" status --short >&2
  die "uncommitted changes in $wt (use --force to discard)"
fi
git -C "$MOGAN" worktree remove --force "$wt"
git -C "$MOGAN" worktree prune
echo "Removed $wt"
