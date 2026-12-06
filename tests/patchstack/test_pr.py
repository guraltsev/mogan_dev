"""`stack pr NAME` makes the branch `pr/NAME` for an upstream pull request: the base plus that one patch.

The commit keeps the patch's subject whole, a bracketed prefix such as `[LaTeX]` included, and carries no
`Fork-Patch:` trailer (upstream does not need the fork's bookkeeping). A `carry` patch is refused (its mark must change
first), and so is a patch that does not apply without an earlier one. Design:
`_docs/design/001-patch-stack-fork.md` ("Commands", "Upstream PR").

Tier: process (real git on temporary repositories).
"""
import sys
import unittest

from toy_fork import SCRIPTS, ToyFork, git

sys.path.insert(0, str(SCRIPTS))
import patchstack  # noqa: E402


class PullRequestBranch(unittest.TestCase):
    def setUp(self):
        self.fork = ToyFork()
        self.addCleanup(self.fork.close)
        self.fork.add_patch("p1", "submit", {2: "two"}, subject="[LaTeX] p1 change")
        self.fork.add_patch("kept", "carry", {10: "ten"})
        self.fork.add_patch("needs-p1", "submit", {2: "two and more"})

    def make(self, name):
        return patchstack.make_pr_branch(self.fork.stack_file, self.fork.checkout, self.fork.scratch, name)

    def test_one_commit_on_the_base_without_the_trailer(self):
        """pr/NAME is the base plus one commit, the patch's change, whose message is the patch's subject whole and
        has no Fork-Patch trailer."""
        self.make("p1")
        self.assertEqual(git(self.fork.checkout, "rev-parse", "pr/p1~1"), self.fork.base)
        self.assertEqual(git(self.fork.checkout, "log", "-1", "--format=%B", "pr/p1"), "[LaTeX] p1 change")
        self.assertIn("+two", git(self.fork.checkout, "show", "pr/p1"))

    def test_refuses_a_carry_patch(self):
        """A carry patch gets no PR branch."""
        with self.assertRaisesRegex(patchstack.StackError, "carry"):
            self.make("kept")
        self.assertNotIn("refs/heads/pr/kept", self.fork.branch_heads())

    def test_refuses_a_patch_that_needs_an_earlier_one(self):
        """A patch that does not apply to the base alone gets no PR branch, and the message says why."""
        with self.assertRaisesRegex(patchstack.StackError, "needs an earlier patch"):
            self.make("needs-p1")
        self.assertNotIn("refs/heads/pr/needs-p1", self.fork.branch_heads())


if __name__ == "__main__":
    unittest.main()
