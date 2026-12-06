# Status: carry, not submitted

Builds Mogan with Qt 6.11.3 that xmake downloads through aqt, on every platform, and never with a system Qt.

- Why: upstream requires `qt6widgets 6.8.3`, and xmake accepts any newer system Qt in its place. On Fedora 45 it then
  runs the system `qmake` 6.11 against the downloaded 6.8.3 libraries and the `qt6base` package fails. A program built
  against the system Qt also loads the system's Qt plugins: under KDE that is the Breeze style, whose
  `ToolsAreaManager` calls `QMainWindow::menuBar()` and deletes Mogan's title bar, so "New page" crashes.
- What it changes: `xmake/requires.lua` (`qt6widgets 6.11.3` with `system=false`), 6.11.3 in the `qt6base` and
  `qt6lib` package recipes, `QtBodymovin` dropped from the link lines (Qt 6.11 has QtLottie instead; no source uses
  it), and `harfbuzz` linked on Linux for `libmupdf.a`.
- Windows: `mogan_dev build` passes `--qt=%LOCALAPPDATA%\Qt\6.11.3\msvc2022_64`.
- Verified on Fedora 45: the build finishes; new page and quit exit cleanly under KDE settings; headless conversion
  tests 40/40. Not verified: Windows, macOS.
- Not for upstream as written: the version choice and `system=false` are this fork's; the Breeze crash itself needs a
  fix in Mogan's title bar code.
