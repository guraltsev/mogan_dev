"""The git checkout the operations act on: its base commit, its branches, and temporary worktrees beside it.

Where it sits: below the operations, above `gitcmd`. Two refs per branch carry what the files cannot:
`refs/patchstack/applied/<branch>` is the branch tip that `apply` or `export` last made (a branch that moved since
holds unexported work), and `refs/patchstack/roll-base/<branch>` is the commit a roll in progress moves onto (the
series still names the base before the roll until `export` writes it).
"""
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .gitcmd import StackError, git, git_ok, resolve
from .patch_commits import apply_patches


def applied_ref(branch):
    """The ref holding the tip of `branch` that `apply` or `export` last made."""
    return f"refs/patchstack/applied/{branch}"


def roll_base_ref(branch):
    """The ref holding the commit a roll of `branch` moves onto, until `export` writes it into the series."""
    return f"refs/patchstack/roll-base/{branch}"


def ensure_base(checkout, stack):
    """Fetches the stack's base commit from its upstream when `checkout` does not have it; returns the commit id."""
    if not resolve(checkout, stack.base):
        git(checkout, "fetch", "--quiet", "--no-tags", stack.upstream_url, stack.upstream_branch, check=False)
    if not resolve(checkout, stack.base):
        # A base no longer on the upstream branch can still be fetched by its id from most servers.
        git(checkout, "fetch", "--quiet", "--no-tags", stack.upstream_url, stack.base, check=False)
    base = resolve(checkout, stack.base)
    if not base:
        raise StackError(f"the base {stack.base} is not in {stack.upstream_url}; roll onto the current upstream")
    return base


def fetch_upstream(checkout, stack):
    """Fetches the stack's upstream branch into `checkout` and returns the commit id of its tip."""
    git(checkout, "fetch", "--quiet", "--no-tags", stack.upstream_url, stack.upstream_branch)
    return git(checkout, "rev-parse", "FETCH_HEAD")


def require_clean(checkout):
    """Raises StackError when tracked files of `checkout` have uncommitted changes."""
    dirty = git(checkout, "status", "--porcelain", "--untracked-files=no")
    if dirty:
        raise StackError(f"uncommitted changes in {checkout}; commit or stash them first:\n{dirty}")


def current_branch(checkout):
    """The branch checked out in `checkout`; raises StackError on a detached HEAD (a rebase in progress, say)."""
    ref = git(checkout, "symbolic-ref", "--quiet", "HEAD", check=False)
    if not ref.startswith("refs/heads/"):
        raise StackError(f"{checkout} is not on a branch (a rebase in progress? finish it with `git rebase "
                         "--continue` or `--abort` first)")
    return ref.removeprefix("refs/heads/")


def move_branch(checkout, branch, tip):
    """Checks out `branch` in `checkout` at commit `tip`, and records `tip` as made by the tool.

    Files the old and the new tip have alike are not touched, so a rebuild that changes no tree touches no file.
    """
    git(checkout, "switch", "--quiet", "--force-create", branch, tip)
    git(checkout, "update-ref", applied_ref(branch), tip)
    git(checkout, "update-ref", "-d", roll_base_ref(branch), check=False)


def unexported_commits(checkout, branch, base):
    """The commits of `branch` that its patch files do not hold, as `git log --oneline` lines; [] when none.

    A branch at the tip the tool last made holds none. Otherwise its commits since that tip (or since the base, for a
    branch the tool never made) are listed.
    """
    tip = resolve(checkout, f"refs/heads/{branch}")
    recorded = resolve(checkout, applied_ref(branch))
    if not tip or tip == recorded:
        return []
    if recorded and git_ok(checkout, "merge-base", "--is-ancestor", recorded, tip):
        since = recorded
    elif git_ok(checkout, "merge-base", "--is-ancestor", base, tip):
        since = base
    else:
        return [f"{tip[:12]} (the branch is not built on the base {base[:12]})"]
    return git(checkout, "log", "--oneline", f"{since}..{tip}").splitlines()


@contextmanager
def scratch_worktree(checkout, parent, base):
    """A temporary detached worktree of `checkout`'s repository in folder `parent`, at `base`; removed afterwards.

    Work in it moves no branch. It is removed also when the work fails.
    """
    Path(parent).mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="stack-scratch-", dir=parent))
    try:
        git(checkout, "worktree", "add", "--quiet", "--detach", str(path), base)
        yield path
    finally:
        git(checkout, "worktree", "remove", "--force", "--force", str(path), check=False)
        shutil.rmtree(path, ignore_errors=True)
        git(checkout, "worktree", "prune", check=False)


def commits_on(worktree, base, patches):
    """Resets the scratch `worktree` to `base` and commits `patches` onto it; returns the tip (see apply_patches)."""
    git(worktree, "reset", "--quiet", "--hard", base)
    return apply_patches(worktree, patches)
