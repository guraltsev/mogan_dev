"""`stack export`: write the series, the patch files and the builds file from the commits of the checked-out branch.

Where it sits: one of the six operations, and the only writer of patch files; `roll` calls it after a clean rebase.
"""
import re
from pathlib import Path

from .apply import apply
from .checkout import current_branch, ensure_base, require_clean, roll_base_ref
from .gitcmd import StackError, git, git_ok, resolve
from .patch_commits import format_patch, trailer_name, with_trailer
from .series import MARKS, Entry, Stack, builds_text, series_text


def export(series_path, checkout, scratch, name=None, mark=None):
    """Writes the series and its files from the commits base..HEAD of the branch checked out in `checkout`.

    Each commit is one patch, named by its `Fork-Patch:` trailer; its file is rewritten only when its bytes change.
    One commit without the trailer is a new patch: it needs `name` and `mark`, and its line goes into the series at its
    position in the branch. A patch of the series with no commit left (dropped by a roll) loses its line, its file
    and its place in every build; its folder stays. The base is the one a roll in progress moved onto, else the
    series'. Refuses with uncommitted changes, and on a `build/` branch: builds are read-only views. Afterwards the branch is rebuilt from the
    written files (same tree, reproducible commit ids).

    Returns {mark: [names]} of the dropped patches.
    """
    branch = current_branch(checkout)
    if branch.startswith("build/"):
        raise StackError(f"{branch} is a build, a read-only view of the series: make the change on main "
                         "(or a work branch) and export there; the build picks it up at its next apply")
    require_clean(checkout)
    stack = Stack(series_path)
    base = resolve(checkout, roll_base_ref(branch)) or ensure_base(checkout, stack)
    if not git_ok(checkout, "merge-base", "--is-ancestor", base, "HEAD"):
        raise StackError(f"{branch} is not built on the base {base[:12]}")
    if git(checkout, "rev-list", "--merges", f"{base}..HEAD"):
        raise StackError(f"{branch} has merge commits since the base; a series is linear: rebase them away")

    # Name each commit: by its trailer, or by `name` for the one commit without a trailer.
    commits = git(checkout, "rev-list", "--reverse", f"{base}..HEAD").split()
    named = [(commit, trailer_name(checkout, commit)) for commit in commits]
    unnamed = [commit for commit, found in named if not found]
    if len(unnamed) > 1:
        raise StackError(f"{len(unnamed)} commits have no Fork-Patch trailer; export a new patch at a time")
    if unnamed and not name:
        raise StackError(f"commit {unnamed[0][:12]} is a new patch: give it --name and --mark")
    named = [(c, found or name) for c, found in named]
    names = [n for _, n in named]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        raise StackError(f"several commits carry the patch name {', '.join(duplicates)}; squash or rename them")

    # Build the series' entries in branch order; a patch not in the series is new and takes `mark`.
    entries = []
    for commit, patch_name in named:
        entry = stack.entry(patch_name)
        if not entry:
            if mark not in MARKS:
                raise StackError(f"{patch_name} is a new patch: give it --mark submit or --mark carry")
            if not re.fullmatch(r"[A-Za-z0-9._-]+", patch_name):
                raise StackError(f"patch name '{patch_name}': use letters, digits, '.', '_' and '-' only")
            entry = Entry(mark, f"{patch_name}/{patch_name}.patch")
        entries.append(entry)

    # Write each patch file whose bytes changed (a new patch gets its trailer in the file).
    for (commit, patch_name), entry in zip(named, entries):
        source = commit if commit not in unnamed else with_trailer(checkout, commit, patch_name)
        path = stack.folder / entry.path
        text = format_patch(checkout, source)
        if not path.exists() or path.read_bytes() != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text)
            print(f"wrote {path}")

    # Drop the patches with no commit left: their line, their file, their place in the builds.
    dropped = [e for e in stack.entries if e.name not in names]
    for entry in dropped:
        (stack.folder / entry.path).unlink(missing_ok=True)
        print(f"dropped {entry.mark} patch {entry.name}: removed {entry.path} and its series line")
        in_builds = [b for b, patches in stack.builds.items() if entry.name in patches]
        if in_builds:
            print(f"  and removed it from the builds: {', '.join(in_builds)}")
    _write_if_changed(Path(series_path), series_text(stack, entries, base))
    if dropped and stack.builds_lines:
        _write_if_changed(stack.folder / "builds", builds_text(stack, {e.name for e in dropped}))

    # Rebuild the branch from the files: the same tree, with reproducible commit ids and every trailer in place.
    head = git(checkout, "rev-parse", "HEAD")
    tip = apply(series_path, checkout, branch, scratch, discard=True)
    if git(checkout, "diff", "--name-only", head, tip):
        raise StackError(f"the exported patches do not rebuild {branch} exactly (it was {head[:12]}, see the reflog)")
    return {m: [e.name for e in dropped if e.mark == m] for m in MARKS}


def _write_if_changed(path, text):
    """Writes `text` to `path` unless the file already holds exactly it."""
    data = text.encode("utf-8")
    if path.read_bytes() != data:
        path.write_bytes(data)
        print(f"wrote {path}")
