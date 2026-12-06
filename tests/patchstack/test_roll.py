"""`stack roll` moves the fork onto newer upstream with `git rebase`, then exports and checks.

git drops a patch whose content upstream already has; the export then removes its stack line, its patch file and
its name from every build, keeps its folder, and the roll reports it: `submit` patches as merged (expected), `carry`
patches apart as unexpected. A conflict stops the roll inside the rebase and leaves the files as they were. Design:
`_docs/design/001-patch-stack-fork.md` ("Commands", "Upstream moved", "Merged upstream").

Tier: process (real git on temporary repositories).
"""
import contextlib
import io
import sys
import unittest

from toy_fork import SCRIPTS, ToyFork, git

sys.path.insert(0, str(SCRIPTS))
import patchstack  # noqa: E402


class Roll(unittest.TestCase):
    def setUp(self):
        self.fork = ToyFork()
        self.addCleanup(self.fork.close)
        self.fork.add_patch("p1", "submit", {2: "two"})
        self.fork.add_patch("p2", "carry", {10: "ten"})
        self.fork.add_patch("p3", "submit", {18: "eighteen"})
        self.fork.write_builds("first: p1 p3\n")
        (self.fork.changes / "p1" / "pr.md").write_text("PR text\n")

    def roll(self):
        """Rolls main onto the upstream tip; returns the printed report."""
        report = io.StringIO()
        with contextlib.redirect_stdout(report):
            patchstack.roll(self.fork.stack_file, self.fork.checkout, "main", self.fork.scratch)
        return report.getvalue()

    def test_drops_a_patch_upstream_has_from_stack_file_and_builds(self):
        """A patch upstream merged leaves the stack, its file and the builds; its folder and the rest stay."""
        new_base = self.fork.upstream_commit({2: "two", 5: "five"}, "upstream takes p1 with more")
        self.roll()
        stack_text = self.fork.stack_file.read_text()
        self.assertIn(f"# base: {new_base}\n", stack_text)
        self.assertNotIn("p1", stack_text)
        self.assertFalse((self.fork.changes / "p1" / "p1.patch").exists())
        self.assertTrue((self.fork.changes / "p1" / "pr.md").exists())
        self.assertEqual((self.fork.changes / "builds").read_text(), "first: p3\n")
        self.assertEqual(self.fork.subjects("main")[-2:], ["p2 change", "p3 change"])

    def test_reports_a_dropped_carry_patch_apart_from_submit_ones(self):
        """The report lists a dropped submit patch as merged and a dropped carry patch apart, to be looked at."""
        self.fork.upstream_commit({2: "two", 10: "ten"}, "upstream does p1 and p2")
        report = self.roll()
        merged = [line for line in report.splitlines() if line.startswith("merged upstream")]
        flagged = [line for line in report.splitlines() if line.startswith("CHECK")]
        self.assertEqual([line.split(": ")[-1] for line in merged], ["p1"])
        self.assertEqual([line.split(": ")[-1] for line in flagged], ["p2"])

    def test_a_conflict_leaves_the_files_untouched(self):
        """When a patch conflicts with upstream the roll stops in the rebase and no file of the stack changes."""
        self.fork.upstream_commit({10: "TEN upstream"}, "upstream changes line 10 otherwise")
        before = self.fork.snapshot()
        with self.assertRaisesRegex(patchstack.StackError, "rebase --continue"):
            self.roll()
        self.assertEqual(self.fork.snapshot(), before)
        self.assertTrue(git(self.fork.checkout, "rev-parse", "--verify", "--quiet", "REBASE_HEAD"))


if __name__ == "__main__":
    unittest.main()
