"""`stack export` writes the stack and the patch files from the commits of the checked-out branch.

It is the only writer of patch files and writes the same bytes on every machine, so applying and exporting again
changes no file (a bracketed prefix of a commit subject, such as `[LaTeX]`, included), and a patch file changes only
when its commit does. A commit without a `Fork-Patch:` trailer is a new patch, named and marked on the command line.
The mark lives only in the stack: changing it moves no patch file and no commit id. Builds are read-only views, so
export refuses on a `build/` branch. Design:
`_docs/design/001-patch-stack-fork.md` ("Commands", "Patch format", "Change a mark").

Tier: process (real git on temporary repositories).
"""
import sys
import unittest

from toy_fork import SCRIPTS, ToyFork, git

sys.path.insert(0, str(SCRIPTS))
import patchstack  # noqa: E402


class Export(unittest.TestCase):
    def setUp(self):
        self.fork = ToyFork()
        self.addCleanup(self.fork.close)
        self.fork.add_patch("p1", "submit", {2: "two"}, subject="[LaTeX] p1 change")
        self.fork.add_patch("p2", "carry", {10: "ten"})
        self.fork.write_builds("both: p1 p2\n")

    def apply(self, **options):
        return patchstack.apply(self.fork.stack_file, self.fork.checkout, options.pop("branch", "main"),
                                self.fork.scratch, **options)

    def export(self, **options):
        return patchstack.export(self.fork.stack_file, self.fork.checkout, self.fork.scratch, **options)

    def test_apply_then_export_leaves_every_file_byte_identical(self):
        """Exporting a freshly applied branch rewrites no byte of the stack, the patches or the builds file, and the
        commits keep their subjects whole, a bracketed prefix included."""
        before = self.fork.snapshot()
        self.apply()
        self.assertEqual(self.fork.subjects("main"), ["[LaTeX] p1 change", "p2 change"])
        self.export()
        self.assertEqual(self.fork.snapshot(), before)

    def test_an_amended_commit_rewrites_only_its_patch(self):
        """After amending one commit, export rewrites that patch; a later patch of the same file changes only in
        its `index` line (the blob ids it applies to), and no other file changes."""
        self.apply()
        # Amend p1 under p2, as `git rebase -i` with `edit` would.
        git(self.fork.checkout, "switch", "-q", "--detach", "main~1")
        (self.fork.checkout / "f.txt").write_text((self.fork.checkout / "f.txt").read_text().replace("two", "TWO"))
        git(self.fork.checkout, "commit", "-q", "-a", "--amend", "--no-edit")
        git(self.fork.checkout, "cherry-pick", "main")
        git(self.fork.checkout, "switch", "-q", "-C", "main")
        before = self.fork.snapshot()
        self.export()
        after = self.fork.snapshot()
        self.assertEqual([path for path in before if before[path] != after[path]], ["p1/p1.patch", "p2/p2.patch"])
        self.assertIn(b"+TWO", after["p1/p1.patch"])
        changed = set(after["p2/p2.patch"].splitlines()) ^ set(before["p2/p2.patch"].splitlines())
        self.assertTrue(all(line.startswith(b"index ") for line in changed))

    def test_a_commit_without_trailer_becomes_a_named_patch(self):
        """A commit without trailer is written as <name>/<name>.patch with the trailer, and its stack line is added."""
        self.apply()
        (self.fork.checkout / "f.txt").write_text((self.fork.checkout / "f.txt").read_text().replace("line 5", "five"))
        git(self.fork.checkout, "commit", "-q", "-am", "five")
        with self.assertRaisesRegex(patchstack.StackError, "--name"):
            self.export()
        self.export(name="p5", mark="carry")
        self.assertIn(b"Fork-Patch: p5", (self.fork.changes / "p5" / "p5.patch").read_bytes())
        self.assertTrue(self.fork.stack_file.read_text().endswith("carry  p5/p5.patch\n"))
        self.assertIn("Fork-Patch: p5", git(self.fork.checkout, "log", "-1", "--format=%B", "main"))

    def test_refuses_on_a_build_branch(self):
        """On a build branch export refuses and writes nothing: edits are made on main."""
        self.apply(branch="build/both", build="both")
        before = self.fork.snapshot()
        with self.assertRaisesRegex(patchstack.StackError, "build"):
            self.export()
        self.assertEqual(self.fork.snapshot(), before)

    def test_changing_a_mark_moves_no_patch_file_and_no_commit(self):
        """After a mark is changed in the stack, apply gives the same commit ids and export the same patch files."""
        tip = self.apply()
        self.fork.stack_file.write_text(self.fork.stack_file.read_text().replace("carry  p2", "submit  p2"))
        before = self.fork.snapshot()
        self.assertEqual(self.apply(), tip)
        self.export()
        self.assertEqual(self.fork.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
