"""`stack check` is the status listing and the health check of the stack.

It lists the base, then the `submit` and the `carry` patches as two groups (a `submit` patch without `pr.md` is
noted), then applies the whole stack and every build in a temporary worktree and reports each as applying or
failing at a named patch; the result is false when one fails. It moves no branch and leaves no worktree behind.
Design: `_docs/design/001-patch-stack-fork.md` ("Commands", "Builds").

Tier: process (real git on temporary repositories).
"""
import contextlib
import io
import sys
import unittest

from toy_fork import SCRIPTS, ToyFork, git

sys.path.insert(0, str(SCRIPTS))
import patchstack  # noqa: E402


class Check(unittest.TestCase):
    def setUp(self):
        self.fork = ToyFork()
        self.addCleanup(self.fork.close)
        self.fork.add_patch("p1", "submit", {2: "two"})
        self.fork.add_patch("needs-p1", "carry", {2: "two and more"})
        self.fork.add_patch("p3", "submit", {18: "eighteen"})
        (self.fork.changes / "p1" / "pr.md").write_text("PR text\n")

    def check(self):
        """Runs check; returns (its result, the printed listing)."""
        listing = io.StringIO()
        with contextlib.redirect_stdout(listing):
            ok = patchstack.check(self.fork.stack_file, self.fork.checkout, self.fork.scratch)
        return ok, listing.getvalue()

    def test_reports_a_build_that_lacks_a_needed_patch(self):
        """A build with a patch but not the earlier one it needs fails at that patch; main and other builds apply."""
        self.fork.write_builds("whole: p1 needs-p1 p3\nbroken: needs-p1 p3\n")
        ok, listing = self.check()
        self.assertFalse(ok)
        self.assertIn("build broken: FAILS at patch needs-p1", listing)
        self.assertIn("build whole: applies", listing)
        self.assertIn("main: applies", listing)

    def test_lists_submit_and_carry_patches_apart(self):
        """The listing has a submit group and a carry group; a submit patch without pr.md is noted."""
        ok, listing = self.check()
        self.assertTrue(ok)
        submit = listing.split("submit (")[1].split("carry (")[0]
        carry = listing.split("carry (")[1].split("main:")[0]
        self.assertEqual(submit.split()[3:], ["p1", "p3", "(no", "pr.md)"])
        self.assertEqual(carry.split()[2:], ["needs-p1"])

    def test_moves_no_branch_and_leaves_no_worktree(self):
        """After check every branch is where it was and the repository has no extra worktree."""
        patchstack.apply(self.fork.stack_file, self.fork.checkout, "main", self.fork.scratch)
        self.fork.write_builds("broken: needs-p1\n")
        before = self.fork.branch_heads()
        self.check()
        self.assertEqual(self.fork.branch_heads(), before)
        self.assertEqual(len(git(self.fork.checkout, "worktree", "list").splitlines()), 1)
        self.assertEqual(list(self.fork.scratch.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
