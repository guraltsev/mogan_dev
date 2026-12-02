#!/usr/bin/env bash
# Run a Mogan STEM built by scripts/build.sh, with its data taken from the checkout's TeXmacs/
# (so Scheme and style edits in the checkout take effect without rebuilding).
#
#   scripts/mogan.sh [--mode M] [--checkout DIR] [--isolated] [--] [mogan arguments...]
#
# Examples:
#   scripts/mogan.sh                                   the GUI
#   scripts/mogan.sh -headless -c in.tex out.tmu       convert a file
#   scripts/mogan.sh -headless -x '(load "/abs/path/script.scm")'
#
# --isolated runs with an empty user directory and style cache (TEXMACS_HOME_PATH and
# XDG_CACHE_HOME set to a fresh temp folder, removed afterwards), for comparing builds.
# Otherwise the user directory is ~/.TeXmacs and the cache ~/.cache/<name>/<version>.
# Default mode releasedbg, default checkout src/.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

mode=releasedbg checkout=$MOGAN isolated=0
while [ $# -gt 0 ]; do
  case "$1" in
    --mode) mode=$2; shift ;;
    --checkout) checkout=$(cd "$2" && pwd); shift ;;
    --isolated) isolated=1 ;;
    --) shift; break ;;
    *) break ;;
  esac
  shift
done
bin=$(mogan_bin "$checkout" "$mode")
[ -x "$bin" ] || die "not built: $bin (run scripts/build.sh $mode)"

export TEXMACS_PATH="$checkout/TeXmacs"
if [ "$isolated" = 1 ]; then
  tmp=$(mktemp -d)
  trap 'rm -rf "${tmp:?}"' EXIT
  export TEXMACS_HOME_PATH="$tmp/home" XDG_CACHE_HOME="$tmp/cache"
  mkdir -p "$TEXMACS_HOME_PATH" "$XDG_CACHE_HOME"
  "$bin" "$@"
else
  exec "$bin" "$@"
fi
