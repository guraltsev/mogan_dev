"""Paths of this repository, the error type, and the git and process helpers every command uses.

Where it sits: the lowest layer; every other module of `mogan_dev` imports from here, and this one imports none.
"""
import subprocess
import sys
from pathlib import Path

# The repository holding these notes and scripts (two levels above scripts/mogan_dev/).
ROOT = Path(__file__).resolve().parents[2]
# The Mogan clone (gitignored): the only permanent checkout.
SRC = ROOT / "src"
# Temporary worktrees of the Mogan clone (gitignored).
WORKTREES = ROOT / "worktrees"
# Logs and scratch files of builds (gitignored through .git/info/exclude).
TEMP = ROOT / ".temp"

IS_WINDOWS = sys.platform == "win32"


class ToolError(Exception):
    """A command cannot continue; the message says what is wrong and what to do. `main` prints it and exits 1."""


def need_mogan_clone():
    """Raises ToolError unless `src/` is a git clone."""
    probe = subprocess.run(["git", "-C", str(SRC), "rev-parse", "--git-dir"], capture_output=True)
    if probe.returncode:
        raise ToolError(f"no Mogan clone in {SRC} (see README.md, 'Setting up src/')")


def git(*args, cwd=SRC, check=True):
    """Runs `git *args` in `cwd` and returns its standard output without the trailing newline.

    With check=True (the default) a failing git raises ToolError carrying git's own message.
    """
    result = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)
    if check and result.returncode:
        raise ToolError(f"git {' '.join(args)} failed in {cwd}:\n{result.stderr.strip()}")
    return result.stdout.rstrip("\n")


def git_ok(*args, cwd=SRC):
    """True when `git *args` exits with 0 (used for yes/no questions such as merge-base --is-ancestor)."""
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True).returncode == 0


def run_visible(command, cwd, env=None, stdin_text=None):
    """Runs a command with its output on the terminal and raises ToolError when it fails.

    `stdin_text` is fed to the command (xmake asks questions that `-y` does not always silence on Windows).
    """
    result = subprocess.run(command, cwd=str(cwd), env=env, input=stdin_text, text=True if stdin_text else None)
    if result.returncode:
        raise ToolError(f"`{' '.join(command)}` failed with exit code {result.returncode} (see the output above)")
