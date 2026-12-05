"""`stack diff`: the review view, `git range-diff` between the branch two revisions of the series define.

Where it sits: one of the six operations.
"""
from .checkout import commits_on, ensure_base, scratch_worktree
from .gitcmd import git
from .series import Stack


def range_diff(series_path, checkout, scratch, old, new=None, build=None):
    """Prints and returns `git range-diff` between the series (or build `build`) at revision `old` of the repository
    holding the series and at revision `new` (None: the files on disk).

    Both are applied in a temporary worktree in folder `scratch`; no branch moves. An unchanged patch shows as one
    `=` line, a changed one as `!` with the change to the patch.
    """
    ranges = []
    stacks = [Stack(series_path, old), Stack(series_path, new)]
    base = ensure_base(checkout, stacks[0])
    with scratch_worktree(checkout, scratch, base) as worktree:
        for stack in stacks:
            stack_base = ensure_base(checkout, stack)
            ranges.append(f"{stack_base}..{commits_on(worktree, stack_base, stack.patches(build))}")
        text = git(checkout, "range-diff", "--no-color", *ranges)
    print(text)
    return text
