"""Temporary worktrees of the Mogan clone, kept in `worktrees/`: create, build, remove.

Where it sits: the `worktree` commands. Nothing outside `worktrees/` is ever created or deleted.
"""
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

from .build import build
from .common import IS_WINDOWS, SRC, WORKTREES, ToolError, git, git_ok, need_mogan_clone


def worktree_path(ref):
    """The folder of the worktree for a branch or commit: characters illegal in file names become '-'."""
    return WORKTREES / re.sub(r'[/\\:*?"<>| ]', "-", ref)


def parse_worktree_list(porcelain):
    """Parses `git worktree list --porcelain` into dicts with the keys path, head and branch (branch may be absent)."""
    entries = []
    for block in porcelain.strip().split("\n\n"):
        entry = {}
        for line in block.splitlines():
            key, _, value = line.partition(" ")
            if key in ("worktree", "HEAD", "branch"):
                entry["path" if key == "worktree" else key.lower()] = value
        if "path" in entry:
            entries.append(entry)
    return entries


def find_worktree(ref):
    """The worktree where branch `ref` is checked out, or whose HEAD is the commit `ref`; None if there is none.

    Only worktrees under `worktrees/` count, never the main checkout or a worktree someone made elsewhere.
    """
    commit = git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    for entry in parse_worktree_list(git("worktree", "list", "--porcelain")):
        is_target = entry.get("branch") == f"refs/heads/{ref}" or (commit and entry.get("head") == commit)
        if is_target and WORKTREES.resolve() in Path(entry["path"]).resolve().parents:
            return Path(entry["path"])
    return None


def add_worktree(ref):
    """Creates the worktree for branch or commit `ref` at worktrees/<ref>; reports an existing one instead."""
    need_mogan_clone()
    existing = find_worktree(ref)
    if existing:
        print(f"Worktree already exists: {existing}")
        return
    path = worktree_path(ref)
    if path.exists():
        raise ToolError(f"path already exists: {path}")
    if not git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False):
        raise ToolError(f"unknown branch or commit: {ref}")
    WORKTREES.mkdir(exist_ok=True)
    # A branch is checked out; a commit id gives a detached worktree.
    if git_ok("show-ref", "--verify", "--quiet", f"refs/heads/{ref}"):
        git("worktree", "add", str(path), ref)
    else:
        git("worktree", "add", "--detach", str(path), ref)
    print(f"Created {path}")


def build_worktree(ref, mode, clean=False, fedora_patch=True):
    """Builds the worktree of `ref`; on Windows it first shares the main checkout's package folder."""
    need_mogan_clone()
    worktree = find_worktree(ref)
    if not worktree:
        raise ToolError(f"no worktree for '{ref}'; run: mogan_dev worktree add {ref}")
    if IS_WINDOWS:
        _link_shared_packages(worktree)
    build(mode, worktree, clean, fedora_patch)


def remove_worktree(ref, force=False):
    """Deletes the worktree of `ref` with its build output; the branch stays.

    Refuses while a Mogan from that worktree runs, and while it has uncommitted changes unless `force`.
    """
    need_mogan_clone()
    worktree = find_worktree(ref)
    if not worktree:
        raise ToolError(f"no worktree for '{ref}'")
    if _running_from(worktree):
        raise ToolError(f"a Mogan from {worktree} is running; close it first")
    dirty = git("status", "--porcelain", cwd=worktree)
    if dirty and not force:
        raise ToolError(f"uncommitted changes in {worktree} (use --force to discard):\n{dirty}")
    # Unlink the shared package folder first, so deleting the worktree can never reach the main checkout's packages.
    packages = worktree / "build" / ".packages"
    if _is_junction(packages):
        os.rmdir(packages)
    git("worktree", "remove", "--force", str(worktree))
    git("worktree", "prune")
    print(f"Removed {worktree}")


def _is_junction(path):
    """True for a Windows junction (a reparse point); always False on other systems."""
    if not IS_WINDOWS or not path.exists():
        return False
    return bool(os.lstat(path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _link_shared_packages(worktree):
    """Makes build\\.packages of the worktree a junction to the main checkout's.

    Package builds nest so deep that they overflow MAX_PATH under a worktree, and the main checkout has them
    built already. `remove_worktree` deletes the link only.
    """
    shared = SRC / "build" / ".packages"
    own = worktree / "build" / ".packages"
    if not shared.exists() or _is_junction(own):
        return
    # Partial or failed installs inside the worktree would block the junction.
    shutil.rmtree(own, ignore_errors=True)
    own.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(own), str(shared)], check=True, capture_output=True)


def _running_from(worktree):
    """True when a Mogan program started from `worktree` is running."""
    if IS_WINDOWS:
        listing = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "Get-Process MoganSTEM -ErrorAction SilentlyContinue | ForEach-Object { $_.Path }"],
                                 capture_output=True, text=True).stdout
        return any(line.strip().lower().startswith(str(worktree).lower()) for line in listing.splitlines())
    for exe in Path("/proc").glob("[0-9]*/exe"):
        try:
            target = os.readlink(exe)
        except OSError:  # the process ended, or belongs to someone else
            continue
        if target.startswith(str(worktree) + os.sep) and Path(target).name == "moganstem":
            return True
    return False
