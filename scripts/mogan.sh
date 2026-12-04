#!/usr/bin/env bash
# Runs the built Mogan: shorthand for `mogan.py run`, so tests can use it as one executable.
exec "$(dirname "${BASH_SOURCE[0]}")/../mogan.py" run "$@"
