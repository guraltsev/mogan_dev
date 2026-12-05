"""`stack pr NAME`: the branch of one `submit` patch alone on the base, for an upstream pull request.

Where it sits: one of the six operations.
"""
from .checkout import commits_on, ensure_base, scratch_worktree
from .gitcmd import StackError, git
from .patch_commits import PatchFails, without_trailer
from .series import Stack


def make_pr_branch(series_path, checkout, scratch, name):
    """Sets branch `pr/NAME` of `checkout` to the base plus patch NAME alone, without the Fork-Patch trailer.

    Refuses a `carry` patch, and a patch that does not apply without an earlier one of the series. The work happens
    in a temporary worktree in folder `scratch`; no other branch moves. Returns the branch's tip.
    """
    stack = Stack(series_path)
    entry = stack.entry(name)
    if not entry:
        raise StackError(f"no patch {name} in the series")
    if entry.mark == "carry":
        raise StackError(f"{name} is marked carry: it is not meant for upstream. Change its mark to submit first "
                         "(and add pr.md and bug.md)")
    base = ensure_base(checkout, stack)
    with scratch_worktree(checkout, scratch, base) as worktree:
        try:
            tip = commits_on(worktree, base, [(name, without_trailer(stack.patch(entry), name))])
        except PatchFails as error:
            raise StackError(f"{name} does not apply to the base alone: it needs an earlier patch of the series "
                             f"(make it independent first).\n{error}") from None
    git(checkout, "branch", "--force", f"pr/{name}", tip)
    print(f"pr/{name}: {tip[:12]} on {base[:12]}")
    return tip
