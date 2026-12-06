"""A toy fork for the patchstack tests: an upstream repository, a clone to apply into, and a notes repository
holding the stack, its patch files and its builds file.

The upstream has one file, `f.txt`, of twenty numbered lines. A patch is made by editing some lines on top of the base
plus the patches before it (or of a given commit), formatted with `git format-patch` and the design's options, so the
files are exactly what a correct export writes. Everything lives in a temporary folder removed after the test.
"""
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"

# Fixed identities and dates make every commit id reproducible (no real clock).
AUTHOR = {"GIT_AUTHOR_NAME": "Ann Author", "GIT_AUTHOR_EMAIL": "ann@example.org",
          "GIT_AUTHOR_DATE": "1700000000 +0000", "GIT_COMMITTER_NAME": "Cy Committer",
          "GIT_COMMITTER_EMAIL": "cy@example.org", "GIT_COMMITTER_DATE": "1700000000 +0000"}
# The options the design names for a patch file (_docs/design/001-patch-stack-fork.md, "Patch format").
DESIGN_FORMAT_PATCH = ["format-patch", "-1", "--stdout", "--zero-commit", "--no-signature", "--no-numbered",
                       "--full-index"]


def git(cwd, *args, input=None):
    """Runs git in `cwd` with the fixed identities; returns standard output (text, stripped). Fails the test on error."""
    env = dict(os.environ, **AUTHOR)
    return subprocess.run(["git", *args], cwd=str(cwd), env=env, input=input, capture_output=True, text=True,
                          check=True).stdout.strip()


class ToyFork:
    """Builds the toy world in a fresh temporary folder; call `close` (or register it with addCleanup)."""

    def __init__(self):
        self._folder = tempfile.TemporaryDirectory()
        self.root = Path(self._folder.name).resolve()
        self.upstream = self.root / "upstream"
        self.notes = self.root / "notes"
        self.changes = self.notes / "changes"
        self.stack_file = self.changes / "stack"
        self.scratch = self.root / "scratch"
        self.maker = self.root / "maker"
        # Upstream: f.txt with lines "line 1" .. "line 20".
        self.upstream.mkdir()
        git(self.upstream, "init", "-q", "-b", "main")
        self._write_lines(self.upstream, {})
        git(self.upstream, "add", "f.txt")
        git(self.upstream, "commit", "-q", "-m", "base")
        self.base = git(self.upstream, "rev-parse", "HEAD")
        # The clone the tool applies into, and a clone where patches are made.
        self.checkout = self.clone("checkout")
        git(self.root, "clone", "-q", str(self.upstream), str(self.maker))
        git(self.maker, "switch", "-q", "--detach", self.base)
        # The notes repository with an empty stack on the base.
        self.changes.mkdir(parents=True)
        git(self.notes, "init", "-q", "-b", "main")
        self.stack_file.write_text(f"# upstream: {self.upstream} main\n# base: {self.base}\n")

    def close(self):
        """Removes the temporary folder."""
        self._folder.cleanup()

    def clone(self, name):
        """A fresh clone of the upstream (another machine), with an identity for rebases."""
        path = self.root / name
        git(self.root, "clone", "-q", str(self.upstream), str(path))
        git(path, "config", "user.name", "Cy Committer")
        git(path, "config", "user.email", "cy@example.org")
        return path

    def upstream_commit(self, edits, message="upstream change"):
        """Commits `edits` ({line number: text}) on the upstream's main; returns the commit id."""
        self._write_lines(self.upstream, edits, start=self.upstream / "f.txt")
        git(self.upstream, "commit", "-q", "-am", message)
        return git(self.upstream, "rev-parse", "HEAD")

    def add_patch(self, name, mark, edits, on=None, subject=None):
        """Writes changes/<name>/<name>.patch editing `edits` ({line: text}) and appends its line to the stack.

        The patch is made on top of the previous `add_patch` (or of commit `on`), with the trailer `Fork-Patch: name`.
        Its commit subject is `subject`, by default "<name> change".
        """
        if on:
            git(self.maker, "switch", "-q", "--detach", on)
        self._write_lines(self.maker, edits, start=self.maker / "f.txt")
        git(self.maker, "commit", "-q", "-am", f"{subject or name + ' change'}\n\nFork-Patch: {name}")
        folder = self.changes / name
        folder.mkdir(exist_ok=True)
        (folder / f"{name}.patch").write_text(git(self.maker, *DESIGN_FORMAT_PATCH, "HEAD") + "\n")
        with self.stack_file.open("a") as stack_file:
            stack_file.write(f"{mark}  {name}/{name}.patch\n")

    def write_builds(self, text):
        """Writes the builds file beside the stack."""
        (self.changes / "builds").write_text(text)

    def commit_notes(self, message="notes"):
        """Commits every file of the notes repository; returns the commit id."""
        git(self.notes, "add", "-A")
        git(self.notes, "commit", "-q", "-m", message)
        return git(self.notes, "rev-parse", "HEAD")

    def snapshot(self):
        """{path relative to changes/: bytes} of every file under changes/."""
        return {str(p.relative_to(self.changes)): p.read_bytes() for p in sorted(self.changes.rglob("*")) if p.is_file()}

    def branch_heads(self, checkout=None):
        """{ref: commit} of every branch of a checkout (default: the main one)."""
        listing = git(checkout or self.checkout, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads")
        return dict(line.split() for line in listing.splitlines())

    def subjects(self, branch, checkout=None):
        """The subjects of `branch`'s commits since the toy base's root, oldest first, without the root."""
        return git(checkout or self.checkout, "log", "--reverse", "--format=%s", branch).splitlines()[1:]

    @staticmethod
    def _write_lines(repo, edits, start=None):
        """Writes f.txt of `repo`: the current lines (or the twenty numbered ones) with `edits` replacing some."""
        lines = start.read_text().splitlines() if start else [f"line {n}" for n in range(1, 21)]
        for number, text in edits.items():
            lines[number - 1] = text
        (repo / "f.txt").write_text("\n".join(lines) + "\n")
