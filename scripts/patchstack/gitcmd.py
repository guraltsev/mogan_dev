"""Running git for the patch-stack core, and the error every operation raises.

Where it sits: the lowest layer of `patchstack`; every other module imports from here, and this one imports none.
"""
import subprocess


class StackError(Exception):
    """An operation cannot continue; the message says what is wrong and what to do."""


def git(checkout, *args, input=None, env=None, check=True):
    """Runs `git *args` in `checkout` and returns its standard output as text, without the trailing newline.

    `input` (text) is fed to git's standard input; `env` replaces the environment. With check=True a failing git
    raises StackError carrying git's own message.
    """
    result = subprocess.run(["git", *args], cwd=str(checkout), input=input, env=env, capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if check and result.returncode:
        raise StackError(f"git {' '.join(args)} failed in {checkout}:\n{(result.stderr or result.stdout).strip()}")
    return result.stdout.rstrip("\n")


def git_bytes(checkout, *args, input=None, env=None):
    """Runs `git *args` in `checkout` with bytes in and out, for patch text whose encoding is not known.

    Returns (exit code, standard output, standard error as text).
    """
    result = subprocess.run(["git", *args], cwd=str(checkout), input=input, env=env, capture_output=True)
    return result.returncode, result.stdout, result.stderr.decode("utf-8", "replace")


def git_ok(checkout, *args):
    """True when `git *args` exits with 0 (for yes/no questions such as `merge-base --is-ancestor`)."""
    return subprocess.run(["git", *args], cwd=str(checkout), capture_output=True).returncode == 0


def resolve(checkout, ref):
    """The commit id `ref` names in `checkout`, or None when it names no commit."""
    return git(checkout, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False) or None
