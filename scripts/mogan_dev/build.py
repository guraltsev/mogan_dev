"""Build and run Mogan STEM from a checkout (the clone in `src/` or a worktree), on Linux and on Windows.

Where it sits: the commands `build`, `configure` and `run`; worktree builds call `build` too.
"""
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .common import IS_WINDOWS, SRC, TEMP, ToolError, run_visible
from .system import check_build_dependencies

LINUX_MODES = ("release", "releasedbg", "debug")
WINDOWS_MODES = ("release", "releasedbg")
# The mode used when none is given: Windows builds the windowless release, Linux keeps debug info.
DEFAULT_MODE = "release" if IS_WINDOWS else "releasedbg"
# Qt installed by aqt (docs: _docs/windows-build-setup.md); on Linux xmake installs Qt itself.
WINDOWS_QT = Path(os.environ.get("LOCALAPPDATA", "")) / "Qt" / "6.11.3" / "msvc2022_64"


def build(mode, checkout=SRC, clean=False):
    """Builds `checkout` in `mode` with xmake; raises ToolError when a step fails.

    Linux: the binary lands in <checkout>/build/linux/<arch>/<mode>/moganstem. Windows: the installed program lands
    in <checkout>\\build\\dist-<mode>. `clean` first deletes everything xmake made in `checkout` (remove_build_output).
    On Linux the build fails when the program does not load the Qt xmake configured (qt_linkage_problem).
    xmake's log and temporary files go to <repo>/.temp/xmake/ (log: build.log); packages stay in ~/.xmake.
    """
    if not (checkout / "xmake.lua").is_file():
        raise ToolError(f"not a Mogan checkout: {checkout}")
    env = _xmake_environment()
    if clean:
        remove_build_output(checkout)
    if IS_WINDOWS:
        _build_windows(mode, checkout, env)
    else:
        _build_linux(mode, checkout, clean, env)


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


def _build_linux(mode, checkout, clean, env):
    """Linux: check the system packages, then `xmake f` and `xmake build stem`."""
    if mode not in LINUX_MODES:
        raise ToolError(f"unknown mode '{mode}' (one of {', '.join(LINUX_MODES)})")
    check_build_dependencies()
    run_visible(["xmake", "f", "-P", ".", "-y", *(["-c"] if clean else []), "-p", "linux", "-m", mode], checkout, env)
    run_visible(["xmake", "build", "-P", ".", "-y", "stem"], checkout, env)
    # A program that loads another Qt than the configured one would run against the wrong Qt; it is not a build.
    problem = qt_linkage_problem(_binary(checkout, mode), checkout)
    if problem:
        raise ToolError(f"{problem}\nBuild from nothing: ./mogan_dev build {mode} --clean")
    suffix = "" if mode == "releasedbg" else f" --mode {mode}"
    suffix += "" if checkout == SRC else f" --checkout {checkout}"
    print(f"\nDone ({mode}). Run: ./mogan_dev run{suffix}\nBinary: {_binary(checkout, mode)}")


def remove_build_output(checkout):
    """Deletes everything xmake made in `checkout`, so the next build starts from nothing.

    That is its configuration (<checkout>/.xmake) and every build folder it names (`builddir` in each
    .xmake/<plat>/<arch>/xmake.conf, `build` when none is set), with the objects, generated files, caches and the
    project's own packages (build/.packages) in it. xmake's shared packages in ~/.xmake/packages stay. Raises
    ToolError for a build folder outside `checkout`, before deleting anything.
    """
    config = checkout / ".xmake"
    # The build folders: those the configurations name, and the default one.
    folders = {(checkout / "build").resolve()}
    for conf in config.glob("*/*/xmake.conf"):
        builddir = re.search(r'^\s*builddir\s*=\s*"([^"]*)"', conf.read_text(), re.MULTILINE)
        if builddir:
            folders.add((checkout / builddir.group(1)).resolve())
    outside = [f for f in folders if not f.is_relative_to(checkout.resolve()) or f == checkout.resolve()]
    if outside:
        raise ToolError(f"not deleting build folder {outside[0]}: it is not inside {checkout}")
    # Delete them, and the configuration last.
    for folder in sorted(folders) + [config]:
        if folder.exists():
            print(f"Deleting {folder}")
            shutil.rmtree(folder)


def qt_linkage_problem(binary, checkout):
    """Says why the Linux `binary` does not load the Qt that xmake configured for `checkout`; None when it does.

    The configured Qt is the `qt` entry of <checkout>/.xmake/linux/<arch>/xmake.conf, and its library folder is what
    that Qt's qmake reports (QT_INSTALL_LIBS); the loaded one is where `ldd` finds libQt6Core. Returns None, after a
    notice, when one of them cannot be found (no `qt` entry, no qmake, no ldd).
    """
    conf = checkout / ".xmake" / "linux" / platform.machine() / "xmake.conf"
    qt = configured_qt(conf.read_text()) if conf.is_file() else None
    qmake = Path(qt) / "bin" / "qmake" if qt else None
    if not qmake or not qmake.is_file() or not shutil.which("ldd"):
        print(f"Notice: cannot check which Qt {binary} loads (configured Qt: {qt or 'none found in ' + str(conf)}).")
        return None
    # Where the configured Qt keeps its libraries, and where the program finds QtCore.
    expected = subprocess.run([str(qmake), "-query", "QT_INSTALL_LIBS"], capture_output=True, text=True).stdout.strip()
    loaded = loaded_qt_core(subprocess.run(["ldd", str(binary)], capture_output=True, text=True).stdout)
    if loaded and expected and Path(loaded).resolve().parent == Path(expected).resolve():
        return None
    return (f"{binary} loads {loaded or 'no libQt6Core'}, but xmake configured the Qt in {qt} "
            f"(libraries in {expected or '?'}).")


def configured_qt(conf_text):
    """The Qt folder in the text of an xmake.conf (the line `qt = "<folder>",`); None when there is none."""
    match = re.search(r'^\s*qt\s*=\s*"([^"]*)"', conf_text, re.MULTILINE)
    return match.group(1) if match else None


def loaded_qt_core(ldd_output):
    """The file libQt6Core resolves to in `ldd` output; None when it is missing or not found."""
    match = re.search(r"^\s*libQt6Core\.so\S*\s*=>\s*(/\S+)", ldd_output, re.MULTILINE)
    return match.group(1) if match else None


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
        raise ToolError(f"Qt not found at {WINDOWS_QT}\nInstall: aqt install-qt windows desktop 6.11.3 "
                        f"win64_msvc2022_64 -m qtnetworkauth qtlottie -O \"{WINDOWS_QT.parents[1]}\"")
    return WINDOWS_QT
