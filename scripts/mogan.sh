#!/usr/bin/env bash
# Runs the built Mogan: shorthand for `mogan_dev run`, so tests can use it as one executable.
exec "$(dirname "${BASH_SOURCE[0]}")/../mogan_dev" run "$@"
