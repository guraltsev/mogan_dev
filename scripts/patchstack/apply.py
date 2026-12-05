"""`stack apply`: make a branch (main, a build, a work branch) from the series: the base plus its patches.

Where it sits: one of the six operations; `roll` and `export` call it too.
"""
from .checkout import commits_on, ensure_base, move_branch, require_clean, scratch_worktree, unexported_commits
from .gitcmd import StackError
from .series import Stack


def apply(series_path, checkout, branch, scratch, build=None, discard=False):
    """Sets `branch` of `checkout` to the base plus the patches of the series (or of build `build`), and checks it out.

    The patches are committed in a temporary worktree in folder `scratch`, so a patch that does not apply leaves the
    branch as it was (StackError names the patch). The same files give the same commit ids on every machine.
    Refuses when the tracked files have uncommitted changes, and when the branch holds commits that are not exported
    yet, naming them, unless `discard` (they stay in `git reflog BRANCH`). Returns the branch's new tip.
    """
    stack = Stack(series_path)
    patches = stack.patches(build)
    require_clean(checkout)
    base = ensure_base(checkout, stack)

    # Refuse to drop work: commits made on the branch since the tool last built or exported it.
    lost = [] if discard else unexported_commits(checkout, branch, base)
    if lost:
        raise StackError(f"{branch} holds commits that are not exported:\n  " + "\n  ".join(lost) +
                         "\nexport them first, or apply with --discard")

    with scratch_worktree(checkout, scratch, base) as worktree:
        tip = commits_on(worktree, base, patches)
    move_branch(checkout, branch, tip)
    print(f"{branch}: {len(patches)} patch(es) on {base[:12]}, tip {tip[:12]}")
    return tip
