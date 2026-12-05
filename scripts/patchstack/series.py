"""The series file and the builds file: what the fork is, read from disk or from a revision of the repository.

Where it sits: read by every operation; written only by `export`. The formats are in
`_docs/design/001-patch-series-fork.md` ("Concepts", "Builds").

The series:

    # upstream: <url> <branch>
    # base: <commit>
    <mark>  <name>/<name>.patch        mark: submit or carry; the path is relative to the series' folder

The builds file (`builds`, beside the series): one `<build name>: <patch name> ...` per line.
"""
import re
from dataclasses import dataclass
from pathlib import Path

from .gitcmd import StackError, git_bytes, git_ok

MARKS = ("submit", "carry")
_UPSTREAM = re.compile(r"^#\s*upstream:\s*(\S+)\s+(\S+)\s*$")
_BASE = re.compile(r"^#\s*base:\s*(\S+)\s*$")


@dataclass
class Entry:
    """One line of the series: a patch file and its mark."""
    mark: str
    path: str  # relative to the series' folder, with forward slashes

    @property
    def name(self):
        """The patch's name: its file name without `.patch`."""
        return Path(self.path).name.removesuffix(".patch")


class Stack:
    """The series and builds file of one revision of the repository (or of the files on disk), and its patches.

    `revision` None reads the files on disk; otherwise they are read with `git show REVISION:...` from the
    repository that holds the series.
    """

    def __init__(self, series_path, revision=None):
        self.folder = Path(series_path).parent
        self.revision = revision
        self.lines = self._read(Path(series_path).name).decode("utf-8").splitlines(keepends=True)
        self.upstream_url, self.upstream_branch, self.base, self.entries = _parse_series(self.lines, series_path)
        builds = self._read("builds", missing_ok=True)
        self.builds_lines = builds.decode("utf-8").splitlines(keepends=True) if builds else []
        self.builds = _parse_builds(self.builds_lines)

    def entry(self, name):
        """The series entry of patch `name`, or None."""
        return next((e for e in self.entries if e.name == name), None)

    def patch(self, entry):
        """The bytes of the patch file of `entry`."""
        return self._read(entry.path)

    def patches(self, build=None):
        """The (name, bytes) of the patches of the whole series, or of build `build`, in series order.

        Raises StackError for an unknown build, or a build that names a patch not in the series.
        """
        if build is None:
            return [(e.name, self.patch(e)) for e in self.entries]
        if build not in self.builds:
            raise StackError(f"no build '{build}' in {self.folder / 'builds'}")
        unknown = [n for n in self.builds[build] if not self.entry(n)]
        if unknown:
            raise StackError(f"build '{build}' names patches that are not in the series: {', '.join(unknown)}")
        return [(e.name, self.patch(e)) for e in self.entries if e.name in self.builds[build]]

    def _read(self, relative, missing_ok=False):
        """The bytes of a file of the series' folder, at this stack's revision; None if missing and missing_ok."""
        if self.revision is None:
            path = self.folder / relative
            if not path.exists():
                if missing_ok:
                    return None
                raise StackError(f"no file {path}")
            return path.read_bytes()
        spec = f"{self.revision}:./{relative}"
        if not git_ok(self.folder, "cat-file", "-e", spec):
            if missing_ok:
                return None
            raise StackError(f"{relative} does not exist at {self.revision} in {self.folder}")
        return git_bytes(self.folder, "show", spec)[1]


def series_text(stack, entries, base):
    """The text of the series file listing `entries` (in that order) on `base`, keeping the file's other lines.

    Comment lines directly above a patch line belong to it: they move with it and go when it goes. Lines before the
    first patch line (the header) and after the last stay where they are; the `# base:` line takes `base`. A patch
    already in the series keeps its line as written.
    """
    # Cut the file into the header, one block per patch line (with the comments above it), and the tail.
    first = next((i for i, line in enumerate(stack.lines) if _is_patch_line(line)), len(stack.lines))
    header, blocks, pending = stack.lines[:first], {}, []
    for line in stack.lines[first:]:
        pending.append(line)
        if _is_patch_line(line):
            blocks[Entry(*line.split("#", 1)[0].split()).name] = pending
            pending = []
    tail = pending
    # Reassemble in the new order; a patch not in the series yet gets a line of its own.
    header = [f"# base: {base}\n" if _BASE.match(line) else line for line in header]
    body = []
    for entry in entries:
        body += blocks.get(entry.name) or [f"{entry.mark}  {entry.path}\n"]
    return "".join(header + body + tail)


def builds_text(stack, removed):
    """The text of the builds file with the patch names in `removed` taken off every line; other lines unchanged."""
    out = []
    for line in stack.builds_lines:
        parsed = _parse_build_line(line)
        if parsed and set(parsed[1]) & set(removed):
            name, patches = parsed
            kept = [p for p in patches if p not in removed]
            line = f"{name}: {' '.join(kept)}\n" if kept else f"{name}:\n"
        out.append(line)
    return "".join(out)


def _is_patch_line(line):
    """True for a line of the series that lists a patch (not blank, not a comment)."""
    return bool(line.split("#", 1)[0].strip())


def _parse_series(lines, source):
    """Returns (upstream url, upstream branch, base, entries) of the series' lines; raises StackError if malformed."""
    url = branch = base = None
    entries = []
    for number, line in enumerate(lines, 1):
        if (match := _UPSTREAM.match(line)):
            url, branch = match.groups()
        elif (match := _BASE.match(line)):
            base = match.group(1)
        elif _is_patch_line(line):
            words = line.split("#", 1)[0].split()
            if len(words) != 2 or words[0] not in MARKS:
                raise StackError(f"{source}:{number}: expected '<submit|carry> <path>.patch', got: {line.strip()}")
            entries.append(Entry(*words))
    if not (url and base):
        raise StackError(f"{source}: the header lines '# upstream: <url> <branch>' and '# base: <commit>' are needed")
    return url, branch, base, entries


def _parse_builds(lines):
    """Returns {build name: [patch names]} of the builds file's lines."""
    builds = {}
    for line in lines:
        parsed = _parse_build_line(line)
        if parsed:
            builds[parsed[0]] = parsed[1]
    return builds


def _parse_build_line(line):
    """(build name, [patch names]) of one line of the builds file; None for a blank or comment line."""
    text = line.split("#", 1)[0].strip()
    if not text:
        return None
    name, colon, patches = text.partition(":")
    if not colon:
        raise StackError(f"builds file: expected '<name>: <patch> ...', got: {line.strip()}")
    return name.strip(), patches.split()
