"""`stack check`: the status listing of the series, and whether the whole series and every build still apply.

Where it sits: one of the six operations; `roll` ends with it.
"""
from pathlib import Path

from .checkout import commits_on, ensure_base, scratch_worktree
from .gitcmd import StackError
from .patch_commits import PatchFails
from .series import Stack


def check(series_path, checkout, scratch):
    """Prints the base and the `submit` and `carry` patches as two groups, then applies the whole series and every
    build in one temporary worktree in folder `scratch`, reporting each as applies or fails at a named patch.

    A `submit` patch without `pr.md` in its folder is noted. No branch moves. Returns True when everything applies.
    """
    stack = Stack(series_path)
    print(f"base: {stack.base} ({stack.upstream_url} {stack.upstream_branch})")
    for mark, title in (("submit", "for upstream"), ("carry", "carried")):
        group = [e for e in stack.entries if e.mark == mark]
        print(f"{mark} ({title}): {len(group)}")
        for entry in group:
            missing = mark == "submit" and not (stack.folder / Path(entry.path).parent / "pr.md").exists()
            print(f"  {entry.name}" + ("  (no pr.md)" if missing else ""))

    # Apply the whole series, then each build, in the same scratch worktree; one failure does not stop the rest.
    base = ensure_base(checkout, stack)
    ok = True
    with scratch_worktree(checkout, scratch, base) as worktree:
        for label, build in [("main", None)] + [(f"build {b}", b) for b in stack.builds]:
            try:
                commits_on(worktree, base, stack.patches(build))
                print(f"{label}: applies")
            except PatchFails as error:
                print(f"{label}: FAILS at patch {error.name}")
                ok = False
            except StackError as error:
                print(f"{label}: FAILS: {error}")
                ok = False
    return ok
