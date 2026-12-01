#!/usr/bin/env bash
# Build a worktree made by worktree-add.sh.
#   scripts/worktree-build.sh <branch-or-commit> [release|releasedbg|debug] [--clean]
# Run it afterwards with: scripts/mogan.sh --checkout worktrees/<name> [--mode M] ...
# xmake packages are shared per user (~/.xmake/packages), so only Mogan itself is compiled.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"
[ $# -ge 1 ] || die "usage: $(basename "$0") <branch-or-commit> [release|releasedbg|debug] [--clean]"
ref=$1; shift
need_mogan
wt=$(find_worktree "$ref")
[ -n "$wt" ] || die "no worktree for '$ref'; run worktree-add.sh first"
exec "$(dirname "${BASH_SOURCE[0]}")/build.sh" --checkout "$wt" "$@"
