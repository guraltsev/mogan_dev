# Status: local patch, not for upstream

Builds Mogan on Fedora 45 against the system Qt (6.11.2) instead of the Qt 6.8.3 that xmake downloads. `scripts/build.sh`
applies it to the checkout's working tree before building (`--no-fedora-patch` skips that).

- Why: with a system Qt installed, xmake runs the system `qmake` (6.11) against the downloaded 6.8.3 libraries and the
  `qt6base` package fails to install; xmake then sits idle instead of exiting.
- What it changes: `xmake/requires.lua` (no `qt6widgets` package), the QWK targets (`qt.shared`/`qt.static` rules, private
  headers under `include/qt6`), `QtBodymovin` dropped from the link lines (no Fedora package; no source uses it), and
  `harfbuzz` linked for `libmupdf.a`.
- Extra system packages: `qt6-qtbase-private-devel`, `qt6-qtsvg-devel`, `qt6-qtnetworkauth-devel`,
  `qt6-qtdeclarative-devel`, `qt6-qttools-devel`, `harfbuzz-devel` (listed in `scripts/_lib.sh`).
- Verified: the build finishes and the binary starts (`-headless -x` prints its output). The GUI and the test suites were not run.
- Breaks Windows and macOS (no Qt download), so it is not an upstream change as written, and not in the series.
  The patch, `linux-system-qt.patch`, was made on `da5358f37` and applies to the series' base `d8788ffad` with all
  its patches; port it when it stops applying (the build says so).
