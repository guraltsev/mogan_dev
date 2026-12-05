"""Patches to commits and back: `git am` with reproducible hashes, `git format-patch` with stable bytes, the trailer.

Where it sits: below the operations; it knows git's patch tools, not the series. The rules are in
`_docs/design/001-patch-series-fork.md` ("Patch format: small, stable diffs for review").
"""
import os
import tempfile
from pathlib import Path

from .gitcmd import StackError, git, git_bytes

# The trailer naming the patch file a commit belongs to; it survives rebase, amend and cherry-pick.
TRAILER = "Fork-Patch"

# The options of `git format-patch`. Besides the design's five, every option whose default a user's format.* or
# diff.* setting could change is given explicitly, so every machine writes the same bytes.
FORMAT_PATCH_OPTIONS = [
    "-1", "--stdout", "--zero-commit", "--no-signature", "--no-numbered", "--full-index",
    "--no-base", "--no-cover-letter", "--no-thread", "--no-attach", "--subject-prefix=PATCH",
    "--encode-email-headers", "--no-color", "--src-prefix=a/", "--dst-prefix=b/", "--no-relative",
    "-U3", "--inter-hunk-context=0", "--diff-algorithm=myers", "--find-renames",
]


class PatchFails(StackError):
    """A patch does not apply; `name` is the patch, the message carries git's explanation."""

    def __init__(self, name, detail):
        super().__init__(f"patch {name} does not apply:\n{detail.strip()}")
        self.name = name


def apply_patches(worktree, patches):
    """Commits each (name, bytes) patch onto HEAD of `worktree` with `git am -3`, in order; returns the new HEAD.

    The committer is the patch's author and the commit date its author date, so the same patches on the same base
    give the same commit ids on every machine. The subject is kept whole: `--keep-non-patch` strips only `[PATCH]`,
    not a prefix such as `[LaTeX]`. Settings that would add to a commit (message ids, signatures, hooks) are switched
    off. On a patch that does not apply, the `git am` is aborted (HEAD stays at the patch before) and
    PatchFails names the patch.
    """
    for name, patch in patches:
        author_name, author_email = _patch_author(worktree, patch)
        env = dict(os.environ, GIT_COMMITTER_NAME=author_name, GIT_COMMITTER_EMAIL=author_email)
        code, out, err = git_bytes(worktree, "am", "-3", "--keep-non-patch", "--committer-date-is-author-date",
                                   "--no-message-id", "--no-keep-cr", "--no-gpg-sign", "--no-verify", "--quiet",
                                   input=patch, env=env)
        if code:
            git(worktree, "am", "--abort", check=False)
            raise PatchFails(name, err or out.decode("utf-8", "replace"))
    return git(worktree, "rev-parse", "HEAD")


def format_patch(checkout, commit):
    """The patch file of `commit` (one commit against its parent), as bytes, written the same way on every machine.

    The user's global and system git settings are left out; the options above override the repository's own.
    """
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    code, out, err = git_bytes(checkout, "format-patch", *FORMAT_PATCH_OPTIONS, commit, env=env)
    if code:
        raise StackError(f"git format-patch {commit} failed in {checkout}:\n{err.strip()}")
    return out


def trailer_name(checkout, commit):
    """The patch name in the commit's `Fork-Patch:` trailer, or None when it has none."""
    names = git(checkout, "log", "-1", f"--format=%(trailers:key={TRAILER},valueonly)", commit).split()
    if len(names) > 1:
        raise StackError(f"commit {commit[:12]} has {len(names)} {TRAILER} trailers ({', '.join(names)}); keep one")
    return names[0] if names else None


def with_trailer(checkout, commit, name):
    """A copy of `commit` (same tree, parent, author) whose message ends with the trailer `Fork-Patch: name`.

    The copy is a loose commit on no branch, made to be formatted as a patch.
    """
    message = git(checkout, "log", "-1", "--format=%B", commit) + "\n"
    message = git(checkout, "interpret-trailers", "--trailer", f"{TRAILER}: {name}", input=message) + "\n"
    author_name, author_email, author_date = git(checkout, "log", "-1", "--format=%an%x00%ae%x00%ad",
                                                 "--date=raw", commit).split("\0")
    env = dict(os.environ, GIT_AUTHOR_NAME=author_name, GIT_AUTHOR_EMAIL=author_email, GIT_AUTHOR_DATE=author_date,
               GIT_COMMITTER_NAME=author_name, GIT_COMMITTER_EMAIL=author_email, GIT_COMMITTER_DATE=author_date)
    return git(checkout, "commit-tree", f"{commit}^{{tree}}", "-p", f"{commit}^", "-F", "-", input=message, env=env)


def without_trailer(patch, name):
    """The patch with its `Fork-Patch: name` line removed from the message (the part before the first `---`)."""
    head, separator, rest = patch.partition(b"\n---\n")
    trailer = f"{TRAILER}: {name}".encode()
    kept = [line for line in head.split(b"\n") if line.strip() != trailer]
    return b"\n".join(kept) + separator + rest


def _patch_author(worktree, patch):
    """(name, email) of the author of a patch, decoded by `git mailinfo` as `git am` decodes it."""
    with tempfile.TemporaryDirectory() as folder:
        message, body = Path(folder) / "msg", Path(folder) / "patch"
        code, out, err = git_bytes(worktree, "mailinfo", str(message), str(body), input=patch)
    if code:
        raise StackError(f"git mailinfo cannot read a patch:\n{err.strip()}")
    fields = dict(line.split(": ", 1) for line in out.decode("utf-8", "replace").splitlines() if ": " in line)
    return fields.get("Author", ""), fields.get("Email", "")
