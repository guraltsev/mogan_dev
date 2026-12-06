"""patchstack: a fork kept as a stack of patch files, and the branches rebuilt from it.

Where it sits: the general core behind `mogan_dev stack`; standard library only, it imports nothing of `mogan_dev`.
The design is `_docs/design/001-patch-stack-fork.md`. Each operation takes the stack file (the builds file sits
beside it), the git checkout it acts on, and a folder for its temporary worktrees; it prints what it did and raises
StackError when it cannot continue.
"""
from .apply import apply
from .check import check
from .diff import range_diff
from .drift import drift
from .export import export
from .gitcmd import StackError
from .pr import make_pr_branch
from .roll import roll

__all__ = ["StackError", "apply", "check", "drift", "export", "make_pr_branch", "range_diff", "roll"]
