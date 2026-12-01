#!/usr/bin/env bash
# Build Mogan STEM on Linux with xmake.
#
#   scripts/build.sh [release|releasedbg|debug] [--clean] [--checkout DIR]
#
# Default mode releasedbg (release with debug info). The binary is
# <checkout>/build/linux/<arch>/<mode>/moganstem; run it with scripts/mogan.sh, which
# points it at the checkout's TeXmacs/ data (no install step is needed on Linux).
# Default checkout: src/. --clean forces a full reconfigure (xmake f -c).
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

mode=releasedbg checkout=$MOGAN clean=()
while [ $# -gt 0 ]; do
  case "$1" in
    release|releasedbg|debug) mode=$1 ;;
    --clean) clean=(-c) ;;
    --checkout) checkout=$(cd "$2" && pwd); shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
  shift
done
need_build_deps
[ -f "$checkout/xmake.lua" ] || die "not a Mogan checkout: $checkout"

cd "$checkout"
xmake f -P . -y "${clean[@]}" -p linux -m "$mode"
xmake build -P . -y stem
echo
echo "Done ($mode). Run: scripts/mogan.sh$([ "$mode" = releasedbg ] || echo " --mode $mode")$([ "$checkout" = "$MOGAN" ] || echo " --checkout $checkout")"
echo "Binary: $(mogan_bin "$checkout" "$mode")"
