#!/usr/bin/env bash
# Create a worktree of the Mogan clone for a branch or commit at worktrees/<ref>.
#   scripts/worktree-add.sh <branch-or-commit>
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"
[ $# -eq 1 ] || die "usage: $(basename "$0") <branch-or-commit>"
ref=$1
need_mogan
existing=$(find_worktree "$ref")
[ -z "$existing" ] || { echo "Worktree already exists: $existing"; exit 0; }
path=$(wt_path "$ref")
[ ! -e "$path" ] || die "path already exists: $path"
git -C "$MOGAN" rev-parse --verify --quiet "$ref^{commit}" >/dev/null || die "unknown branch or commit: $ref"
mkdir -p "$WT_ROOT"
if git -C "$MOGAN" show-ref --verify --quiet "refs/heads/$ref"; then
  git -C "$MOGAN" worktree add "$path" "$ref"
else
  git -C "$MOGAN" worktree add --detach "$path" "$ref"   # a commit id
fi
echo "Created $path"
