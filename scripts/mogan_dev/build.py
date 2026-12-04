"""Build and run Mogan STEM from a checkout (the clone in `src/` or a worktree), on Linux and on Windows.

Where it sits: the commands `build`, `configure` and `run`; worktree builds call `build` too.
"""
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from .common import IS_WINDOWS, SRC, TEMP, ToolError, run_visible
from .patches import apply_fedora_patch
from .system import check_build_dependencies

LINUX_MODES = ("release", "releasedbg", "debug")
WINDOWS_MODES = ("release", "releasedbg")
# The mode used when none is given: Windows builds the windowless release, Linux keeps debug info.
DEFAULT_MODE = "release" if IS_WINDOWS else "releasedbg"
# Qt installed by aqt (docs: _docs/windows-build-setup.md); Linux uses the system Qt.
WINDOWS_QT = Path(os.environ.get("LOCALAPPDATA", "")) / "Qt" / "6.8.3" / "msvc2022_64"


def build(mode, checkout=SRC, clean=False, fedora_patch=True):
    """Builds `checkout` in `mode` with xmake; raises ToolError when a step fails.

    Linux: the binary lands in <checkout>/build/linux/<arch>/<mode>/moganstem. Windows: the installed program lands
    in <checkout>\\build\\dist-<mode>. `clean` forces a full reconfigure on Linux (Windows always reconfigures).
    xmake's log and temporary files go to <repo>/.temp/xmake/ (log: build.log); packages stay in ~/.xmake.
    """
    if not (checkout / "xmake.lua").is_file():
        raise ToolError(f"not a Mogan checkout: {checkout}")
    env = _xmake_environment()
    if IS_WINDOWS:
        _build_windows(mode, checkout, env)
    else:
        _build_linux(mode, checkout, clean, fedora_patch, env)


def configure_windows():
    """Configures `src/` for Windows (releasedbg) without building; `xmake build --yes stem` follows by hand."""
    _require_windows_shell()
    env = _xmake_environment()
    run_visible(["xmake", "f", "-c", "--yes", "-p", "windows", "-a", "x64", "-m", "releasedbg", "--loro=yes",
                 f"--qt={_windows_qt()}"], SRC, env)


def run_mogan(args, mode="releasedbg", checkout=SRC, isolated=False):
    """Starts the built Mogan with `args`; returns its exit code.

    On Linux the data comes from <checkout>/TeXmacs (TEXMACS_PATH), so Scheme and style edits need no rebuild.
    `isolated` gives it an empty user directory and style cache (removed afterwards) for comparing builds.
    """
    binary = _binary(checkout, mode)
    if not binary.is_file():
        raise ToolError(f"not built: {binary} (run: mogan_dev build {mode})")
    env = dict(os.environ)
    if not IS_WINDOWS:
        env["TEXMACS_PATH"] = str(checkout / "TeXmacs")
    if not isolated:
        return subprocess.run([str(binary), *args], env=env).returncode
    # Fresh user and cache directories, so nothing of the earlier runs influences this one.
    with tempfile.TemporaryDirectory() as scratch:
        env["TEXMACS_HOME_PATH"] = str(Path(scratch) / "home")
        env["XDG_CACHE_HOME"] = str(Path(scratch) / "cache")
        os.makedirs(env["TEXMACS_HOME_PATH"])
        os.makedirs(env["XDG_CACHE_HOME"])
        return subprocess.run([str(binary), *args], env=env).returncode


def _binary(checkout, mode):
    """The program a build of `mode` leaves in `checkout`."""
    if IS_WINDOWS:
        return checkout / "build" / f"dist-{mode}" / "bin" / "MoganSTEM.exe"
    return checkout / "build" / "linux" / platform.machine() / mode / "moganstem"


def _xmake_environment():
    """The environment for xmake: its log and temporary files in <repo>/.temp/xmake/ instead of ~/.xmake."""
    scratch = TEMP / "xmake"
    (scratch / "tmp").mkdir(parents=True, exist_ok=True)
    log = scratch / "build.log"
    log.write_text("")  # one log per build
    env = dict(os.environ)
    env["XMAKE_TMPDIR"] = str(scratch / "tmp")
    env["XMAKE_LOGFILE"] = str(log)
    return env


def _build_linux(mode, checkout, clean, fedora_patch, env):
    """Linux: check the system packages, apply the Fedora patch, then `xmake f` and `xmake build stem`."""
    if mode not in LINUX_MODES:
        raise ToolError(f"unknown mode '{mode}' (one of {', '.join(LINUX_MODES)})")
    check_build_dependencies()
    if fedora_patch:
        apply_fedora_patch(checkout)
    run_visible(["xmake", "f", "-P", ".", "-y", *(["-c"] if clean else []), "-p", "linux", "-m", mode], checkout, env)
    run_visible(["xmake", "build", "-P", ".", "-y", "stem"], checkout, env)
    suffix = "" if mode == "releasedbg" else f" --mode {mode}"
    suffix += "" if checkout == SRC else f" --checkout {checkout}"
    print(f"\nDone ({mode}). Run: ./mogan_dev run{suffix}\nBinary: {_binary(checkout, mode)}")


def _build_windows(mode, checkout, env):
    """Windows: configure with the aqt Qt, build, and install into build\\dist-<mode>.

    Each mode has its own object directory (build\\windows\\x64\\<mode>), so switching modes reconfigures but does
    not discard the other mode's compiled objects.
    """
    if mode not in WINDOWS_MODES:
        raise ToolError(f"unknown mode '{mode}' (one of {', '.join(WINDOWS_MODES)})")
    _require_windows_shell()
    qt = _windows_qt()
    # xmake asks to install packages and overwrite files; answer yes to every question.
    yes = "y\n" * 50
    run_visible(["xmake", "f", "-P", ".", "-c", "-y", "--yes", "-p", "windows", "-a", "x64", "-m", mode,
                 "--loro=yes", f"--qt={qt}"], checkout, env, yes)
    run_visible(["xmake", "build", "-P", ".", "-y", "--yes", "stem"], checkout, env, yes)
    run_visible(["xmake", "install", "-P", ".", "-y", "--yes", "-o", f"build\\dist-{mode}", "stem"], checkout, env, yes)
    print(f"\nDone ({mode}). Run: {_binary(checkout, mode)}")


def _require_windows_shell():
    """Stops in Git Bash, where xmake picks the mingw platform and cannot find the Windows SDK."""
    if os.environ.get("MSYSTEM"):
        raise ToolError("run this from cmd or PowerShell, not Git Bash (xmake would pick mingw there)")
    if not shutil.which("xmake"):
        raise ToolError("xmake not found; see _docs/windows-build-setup.md")


def _windows_qt():
    """The Qt directory for Windows builds; raises ToolError with the install command when it is missing."""
    if not (WINDOWS_QT / "bin" / "qmake.exe").is_file():
        raise ToolError(f"Qt not found at {WINDOWS_QT}\nInstall: aqt install-qt windows desktop 6.8.3 "
                        f"win64_msvc2022_64 -m qtnetworkauth qtlottie -O \"{WINDOWS_QT.parents[1]}\"")
    return WINDOWS_QT
