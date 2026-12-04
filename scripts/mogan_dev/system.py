"""What the operating system provides: Fedora detection and the Fedora packages a build needs.

Where it sits: used by the build step before it starts xmake.
"""
import shutil
import subprocess
from pathlib import Path

from .common import IS_WINDOWS, ToolError

# Fedora packages a build needs from the system; xmake fetches the other libraries itself.
# Qt comes from the system (changes/linux-system-qt/): xmake's own Qt 6.8.3 download fails on Fedora 45, where
# the system qmake 6.11 runs against the downloaded libraries.
#   qt6-qtbase-private-devel: the QWK window frame uses Qt private headers.
#   qt6-qtsvg-devel, qt6-qtnetworkauth-devel, qt6-qtdeclarative-devel: QtSvg, QtNetworkAuth, QtQml/QtQuick.
#   harfbuzz-devel: libmupdf.a needs it, and Qt no longer brings it in.
#   python3-devel: Python headers, for the C extensions of tools that xmake installs with pip.
FEDORA_BUILD_DEPS = [
    "xmake", "gcc", "gcc-c++", "make", "cmake", "ninja-build", "git", "curl", "unzip", "7zip",
    "python3-devel", "libpng-devel", "freetype-devel", "fontconfig-devel", "mesa-libGL-devel",
    "mesa-libEGL-devel", "libxkbcommon-devel",
    "qt6-qtbase-devel", "qt6-qtbase-private-devel", "qt6-qtsvg-devel", "qt6-qtnetworkauth-devel",
    "qt6-qtdeclarative-devel", "qt6-qttools-devel", "harfbuzz-devel",
]


def parse_os_release(text):
    """Returns the KEY=value pairs of an os-release file as a dict, with quotes removed from the values."""
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key] = value.strip().strip('"').strip("'")
    return values


def is_fedora(os_release_path=Path("/etc/os-release")):
    """True on Fedora and its derivatives: `ID` or `ID_LIKE` in /etc/os-release names fedora. False elsewhere."""
    if IS_WINDOWS or not os_release_path.is_file():
        return False
    values = parse_os_release(os_release_path.read_text())
    names = [values.get("ID", "")] + values.get("ID_LIKE", "").split()
    return "fedora" in names


def check_build_dependencies():
    """Raises ToolError with the `sudo dnf install ...` line when Fedora packages are missing.

    On other Linux systems only xmake is required, and the message points to src/devel/Develop_on_Linux.md.
    """
    if is_fedora() and shutil.which("rpm") and shutil.which("dnf"):
        # `rpm -q` exits non-zero for a package that is not installed.
        missing = [p for p in FEDORA_BUILD_DEPS
                   if subprocess.run(["rpm", "-q", p], capture_output=True).returncode]
        if missing:
            raise ToolError("missing build dependencies; install them with:\n  sudo dnf install " + " ".join(missing))
    elif not shutil.which("xmake"):
        raise ToolError("xmake not found; install it and the build dependencies listed in src/devel/Develop_on_Linux.md")
