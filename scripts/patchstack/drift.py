"""`drift`: whether a checkout holds exactly what the stack gives, and if not, how it differs.

Where it sits: one of the operations, used before a build to stop one that would build something other than the
stack. It moves no branch, checks out no file and writes only a cache file in the checkout's git folder.
"""
import hashlib
import os
import tempfile

from .checkout import applied_ref, ensure_base, unexported_commits
from .gitcmd import StackError, git, git_bytes, resolve
from .stack import Stack


def drift(stack_path, checkout, branch="main"):
    """The ways `checkout` differs from what the stack gives on `branch`, as lines for the user; [] when it matches.

    It matches when its tracked and untracked (not ignored) files have no change and the tree of HEAD is the tree the
    base plus every patch of the stack gives. Each line names one difference and what to do about it: uncommitted
    changes, commits not exported yet, a stack that changed since the last `apply`, or another branch checked out.
    Raises StackError when the base cannot be fetched or a patch does not apply to it.
    """
    differences = []

    # Uncommitted work: changed tracked files and new files git does not ignore.
    changed = git(checkout, "status", "--porcelain")
    if changed:
        differences.append("uncommitted changes (commit and `stack export` them, or discard them):\n"
                           + _indent(changed))

    # Committed content: the tree of HEAD against the tree the stack gives.
    stack = Stack(stack_path)
    if git(checkout, "rev-parse", "HEAD^{tree}") != _expected_tree(stack, checkout):
        differences.append(_why_head_differs(stack, checkout, branch))
    return differences


def _why_head_differs(stack, checkout, branch):
    """The line saying why HEAD of `checkout` is not the stack's tree: another branch, unexported commits, or a stale
    `apply`."""
    current = git(checkout, "branch", "--show-current") or "a detached HEAD"
    if current != branch:
        return f"{current} is checked out, not {branch}: switch to {branch} and run `stack apply`"
    head = resolve(checkout, "HEAD")
    if head == resolve(checkout, applied_ref(branch)):
        return f"{branch} is behind the stack: its files changed since the last `stack apply`; run `stack apply`"
    lost = unexported_commits(checkout, branch, ensure_base(checkout, stack))
    if lost:
        return "commits not exported to the stack (`stack export` them):\n" + _indent("\n".join(lost))
    return f"{branch} is not what the stack gives (it was not made by `stack apply`); run `stack apply --discard`"


def _expected_tree(stack, checkout):
    """The id of the tree the base plus every patch of the stack gives, computed in a temporary index of `checkout`.

    The patches are applied to the index alone, so no file of the checkout is touched. The answer is cached in the
    checkout's git folder under a key made from the base and the patch bytes, so it is computed again only when the
    stack changes.
    """
    patches = stack.patches()
    key = hashlib.sha256(stack.base.encode() + b"".join(name.encode() + b"\0" + data for name, data in patches))
    key = key.hexdigest()
    cache = git(checkout, "rev-parse", "--path-format=absolute", "--git-path", "patchstack-expected-tree")
    if os.path.exists(cache):
        with open(cache, encoding="utf-8") as file:
            cached_key, _, cached_tree = file.read().strip().partition(" ")
        if cached_key == key:
            return cached_tree

    # Apply every patch to a throwaway index that starts at the base, then read off its tree.
    base = ensure_base(checkout, stack)
    with tempfile.TemporaryDirectory() as folder:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(folder, "index"))
        git(checkout, "read-tree", base, env=env)
        for name, data in patches:
            code, out, err = git_bytes(checkout, "apply", "--cached", "-", input=data, env=env)
            if code:
                raise StackError(f"patch {name} does not apply to the base; run `stack check`:\n{err.strip()}")
        tree = git(checkout, "write-tree", env=env)

    with open(cache, "w", encoding="utf-8") as file:
        file.write(f"{key} {tree}\n")
    return tree


def _indent(text):
    """`text` with each line indented by four spaces."""
    return "\n".join("    " + line for line in text.splitlines())
