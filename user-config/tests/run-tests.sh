#!/usr/bin/env bash
# Runs every test-*.scm in this folder headless against the INSTALLED user config
# ($TEXMACS_HOME_PATH, default ~/.TeXmacs), using a Mogan built by mogan_dev build. Linux
# counterpart of run-tests.ps1.
#
#   ./run-tests.sh                     all tests, releasedbg build of src/
#   ./run-tests.sh --install           copy ../moganlab/{progs,packages} to the user dir first
#   ./run-tests.sh --name oper,lga     only test-oper.scm and test-lga.scm
#   ./run-tests.sh --exe <command>     another Mogan (a binary or a wrapper like scripts/mogan.sh, which is `mogan_dev run`)
#
# Exit status: 0 if every check passed, 1 otherwise.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXE="$HERE/../../scripts/mogan.sh" NAMES="" INSTALL=0 TIMEOUT=90
while [ $# -gt 0 ]; do
  case "$1" in
    --install) INSTALL=1 ;;
    --name) NAMES=",$2,"; shift ;;
    --exe) EXE=$2; shift ;;
    --timeout) TIMEOUT=$2; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done
[ -x "$EXE" ] || { echo "Mogan executable not found: $EXE" >&2; exit 2; }

if [ "$INSTALL" = 1 ]; then
  home="${TEXMACS_HOME_PATH:-$HOME/.TeXmacs}"
  for sub in progs packages; do
    mkdir -p "$home/$sub"
    cp -f "$HERE/../moganlab/$sub/"* "$home/$sub/"
  done
  echo "Installed user config to $home"
fi

export UC_TESTS="$HERE"
out=$(mktemp)
trap 'rm -f "${out:?}"' EXIT
failed=0
for f in "$HERE"/test-*.scm; do
  name=$(basename "$f" .scm)
  if [ -n "$NAMES" ] && [[ "$NAMES" != *",${name#test-},"* ]]; then continue; fi
  timeout "$TIMEOUT" "$EXE" -headless -x "(load \"$f\")" >"$out" 2>&1
  rc=$?
  if [ "$rc" = 124 ]; then echo "FAIL  $name: timed out"; failed=$((failed + 1)); continue; fi
  report=$(grep -o 'checks \*\*\* : [0-9]* correct, [0-9]* failed' "$out" | tail -1)
  if [ -z "$report" ]; then
    echo "FAIL  $name: no check report (script error?)"
    tail -8 "$out" | sed 's/^/      /'
    failed=$((failed + 1))
    continue
  fi
  ok=$(echo "$report" | sed 's/.*: \([0-9]*\) correct.*/\1/')
  bad=$(echo "$report" | sed 's/.*correct, \([0-9]*\) failed/\1/')
  if [ "$bad" = 0 ] && [ "$ok" -gt 0 ]; then
    echo "ok    $name: $ok checks"
  else
    echo "FAIL  $name: $ok correct, $bad failed"
    grep -A2 'failed \*\*\*' "$out" | sed 's/^/      /'
    failed=$((failed + 1))
  fi
done
if [ "$failed" = 0 ]; then echo "All test files passed."; else echo "$failed test file(s) failed."; fi
[ "$failed" = 0 ]
