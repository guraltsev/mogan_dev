"""The `stack` commands: the fork as the patch series `changes/series`, applied to the Mogan clone by `patchstack`.

Where it sits: the Mogan adapter of the general core `scripts/patchstack/`. It chooses the checkout (`src/`, or
`worktrees/<name>` with --worktree) and the branch (`main`, `build/<name>`, `work/<name>`), keeps temporary worktrees
in `worktrees/`, and takes the Fedora build patch out of the tree before `apply` and `roll`. The design is
`_docs/design/001-patch-series-fork.md`.
"""
import patchstack

from .common import ROOT, SRC, WORKTREES, ToolError, git, need_mogan_clone
from .patches import revert_fedora_patch

SERIES = ROOT / "changes" / "series"


def stack_command(args):
    """Runs `stack <action>` from the parsed command line; raises ToolError when the core refuses or fails."""
    need_mogan_clone()
    checkout = _checkout(args.worktree, create=args.action == "apply")
    try:
        if args.action == "apply":
            revert_fedora_patch(checkout)
            patchstack.apply(SERIES, checkout, _branch(args.build, args.worktree), WORKTREES, args.build,
                             args.discard)
        elif args.action == "export":
            revert_fedora_patch(checkout)
            patchstack.export(SERIES, checkout, WORKTREES, args.name, args.mark)
        elif args.action == "roll":
            revert_fedora_patch(checkout)
            if not patchstack.roll(SERIES, checkout, _branch(None, args.worktree), WORKTREES, args.ref):
                raise ToolError("rolled, but the check above fails: fix the build lines or patches it names")
        elif args.action == "check":
            if not patchstack.check(SERIES, checkout, WORKTREES):
                raise ToolError("check failed (see above)")
        elif args.action == "pr":
            patchstack.make_pr_branch(SERIES, checkout, WORKTREES, args.name)
        else:
            patchstack.range_diff(SERIES, checkout, WORKTREES, args.old, args.new, args.build)
    except patchstack.StackError as error:
        raise ToolError(str(error)) from None


def _checkout(worktree, create):
    """The Mogan checkout to act on: `src/`, or the Mogan worktree `worktrees/<worktree>` (made if `create`)."""
    if not worktree:
        return SRC
    path = WORKTREES / worktree
    if not path.exists():
        if not create:
            raise ToolError(f"no Mogan worktree {path}; make it with `stack apply --worktree {worktree}`")
        WORKTREES.mkdir(exist_ok=True)
        git("worktree", "add", "--quiet", "--detach", str(path))
    return path


def _branch(build, worktree):
    """The branch a command makes: `build/<build>`, `work/<worktree>`, or `main`."""
    if build:
        return f"build/{build}"
    return f"work/{worktree}" if worktree else "main"
