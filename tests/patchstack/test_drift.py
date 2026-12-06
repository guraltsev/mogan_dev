"""`drift` says whether a checkout holds exactly what the stack gives, and names each way it differs.

A branch just made by `apply` matches. Uncommitted changes, commits not exported, a stack whose files changed since the
last `apply`, and another branch checked out are each reported with what to do. The check applies the patches to a
temporary index, so it touches no file of the checkout. Design: `_docs/design/001-patch-stack-fork.md` ("Commands").

Tier: process (real git on temporary repositories).
"""
import contextlib
import io
import sys
import unittest

from toy_fork import SCRIPTS, ToyFork, git

sys.path.insert(0, str(SCRIPTS))
import patchstack  # noqa: E402


class Drift(unittest.TestCase):
    def setUp(self):
        self.fork = ToyFork()
        self.addCleanup(self.fork.close)
        self.fork.add_patch("p1", "carry", {2: "two"})
        self.fork.add_patch("p2", "carry", {5: "five"})
        with contextlib.redirect_stdout(io.StringIO()):
            patchstack.apply(self.fork.stack_file, self.fork.checkout, "main", self.fork.scratch)

    def drift(self):
        return patchstack.drift(self.fork.stack_file, self.fork.checkout)

    def test_a_freshly_applied_branch_matches(self):
        self.assertEqual(self.drift(), [])

    def test_names_uncommitted_files_and_leaves_them_untouched(self):
        (self.fork.checkout / "f.txt").write_text("edited\n")
        differences = self.drift()
        self.assertEqual(len(differences), 1)
        self.assertIn("uncommitted changes", differences[0])
        self.assertIn("f.txt", differences[0])
        self.assertEqual((self.fork.checkout / "f.txt").read_text(), "edited\n")

    def test_names_commits_not_exported(self):
        (self.fork.checkout / "f.txt").write_text("committed edit\n")
        git(self.fork.checkout, "commit", "-q", "-am", "local work")
        differences = self.drift()
        self.assertEqual(len(differences), 1)
        self.assertIn("not exported", differences[0])
        self.assertIn("local work", differences[0])

    def test_says_the_branch_is_behind_when_the_stack_changed_after_apply(self):
        """A patch added to the stack after the last apply is noticed, also after an earlier check matched."""
        self.assertEqual(self.drift(), [])
        self.fork.add_patch("p3", "carry", {9: "nine"})
        differences = self.drift()
        self.assertEqual(len(differences), 1)
        self.assertIn("behind the stack", differences[0])
        self.assertIn("stack apply", differences[0])

    def test_names_another_checked_out_branch(self):
        git(self.fork.checkout, "switch", "-q", "--detach", self.fork.base)
        differences = self.drift()
        self.assertEqual(len(differences), 1)
        self.assertIn("not main", differences[0])


if __name__ == "__main__":
    unittest.main()
