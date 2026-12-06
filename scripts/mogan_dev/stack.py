"""The `stack` commands: the fork as the patch stack `changes/stack`, applied to the Mogan clone by `patchstack`.

Where it sits: the Mogan adapter of the general core `scripts/patchstack/`. It chooses the checkout (`src/`, or
`worktrees/<name>` with --worktree) and the branch (`main`, `build/<name>`, `work/<name>`), and keeps temporary worktrees
in `worktrees/`. The design is `_docs/design/001-patch-stack-fork.md`.
"""
import patchstack

from .common import ROOT, SRC, WORKTREES, ToolError, git, need_mogan_clone

STACK = ROOT / "changes" / "stack"


def stack_command(args):
    """Runs `stack <action>` from the parsed command line; raises ToolError when the core refuses or fails."""
    need_mogan_clone()
    checkout = _checkout(args.worktree, create=args.action == "apply")
    try:
        if args.action == "apply":
            patchstack.apply(STACK, checkout, _branch(args.build, args.worktree), WORKTREES, args.build,
                             args.discard)
        elif args.action == "export":
            patchstack.export(STACK, checkout, WORKTREES, args.name, args.mark)
        elif args.action == "roll":
            if not patchstack.roll(STACK, checkout, _branch(None, args.worktree), WORKTREES, args.ref):
                raise ToolError("rolled, but the check above fails: fix the build lines or patches it names")
        elif args.action == "check":
            if not patchstack.check(STACK, checkout, WORKTREES):
                raise ToolError("check failed (see above)")
        elif args.action == "pr":
            patchstack.make_pr_branch(STACK, checkout, WORKTREES, args.name)
        else:
            patchstack.range_diff(STACK, checkout, WORKTREES, args.old, args.new, args.build)
    except patchstack.StackError as error:
        raise ToolError(str(error)) from None


def check_src_matches_stack(allow_dirty):
    """Stops a build of `src/` that would not build what the patch stack describes, unless `allow_dirty`.

    Raises ToolError listing each difference (uncommitted changes, commits not exported, a stack changed since the
    last `stack apply`, another branch) and how to resolve it; with `allow_dirty` it prints them and returns.
    """
    try:
        differences = patchstack.drift(STACK, SRC)
    except patchstack.StackError as error:
        raise ToolError(str(error)) from None
    if not differences:
        return
    listing = "\n".join("- " + line for line in differences)
    if not allow_dirty:
        raise ToolError(f"src/ is not what the patch stack (changes/stack) describes:\n{listing}\n"
                        "Build it as it is with --allow-dirty, or make it the stack first with --reset.")
    print(f"Building src/ as it is (--allow-dirty); it differs from the patch stack:\n{listing}\n")


def reset_src_to_stack():
    """Makes `src/` what the patch stack describes, whatever it holds now: `main` = base + every patch, checked out.

    Uncommitted changes and untracked (not ignored) files go to the git stash, and commits of `main` not exported yet
    are dropped (`git reflog main` keeps them); both are named. Ignored files such as the build folder stay.
    """
    need_mogan_clone()
    changed = git("status", "--porcelain")
    if changed:
        git("stash", "push", "--include-untracked", "--message", "mogan_dev build --reset")
        print(f"Put uncommitted changes of src/ in the git stash (`git -C src stash show -p --include-untracked` "
              f"shows them, `git -C src stash pop` brings them back):\n{changed}\n")
    try:
        replaced = patchstack.drift(STACK, SRC)
        if replaced:
            print("Replacing src/ by the patch stack; what it held:\n" + "\n".join("- " + line for line in replaced)
                  + "\n(`git -C src reflog` keeps those commits)\n")
        patchstack.apply(STACK, SRC, "main", WORKTREES, discard=True)
    except patchstack.StackError as error:
        raise ToolError(str(error)) from None


def named_build_checkout(name):
    """The Mogan worktree of the named build `name` of changes/builds: worktrees/build-<name>, branch build/<name>.

    Each named build has its own checkout and so its own build folder: it never overwrites `src/` or another build.
    """
    return WORKTREES / f"build-{name}"


def apply_named_build(name):
    """Makes branch build/<name> from the stack, checked out in `named_build_checkout(name)`; returns that checkout.

    The worktree is created if missing. Raises
    ToolError when the build is unknown, a patch does not apply, or the branch holds commits not exported yet.
    """
    need_mogan_clone()
    checkout = _checkout(named_build_checkout(name).name, create=True)
    try:
        patchstack.apply(STACK, checkout, _branch(name, None), WORKTREES, name)
    except patchstack.StackError as error:
        raise ToolError(str(error)) from None
    return checkout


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
