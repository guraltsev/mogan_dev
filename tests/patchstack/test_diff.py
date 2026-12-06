"""`stack diff OLD [NEW]` is the review view: `git range-diff` between the branches two revisions of the stack make.

Between a revision and the next where one patch was edited, only that patch shows a change (`!` with the change to
the patch); the others show as one `=` line each. Design: `_docs/design/001-patch-stack-fork.md` ("Commands").

Tier: process (real git on temporary repositories).
"""
import contextlib
import io
import sys
import unittest

from toy_fork import SCRIPTS, ToyFork

sys.path.insert(0, str(SCRIPTS))
import patchstack  # noqa: E402


class RangeDiff(unittest.TestCase):
    def setUp(self):
        self.fork = ToyFork()
        self.addCleanup(self.fork.close)
        self.fork.add_patch("p1", "submit", {2: "two"})
        self.fork.add_patch("p2", "carry", {10: "ten"})
        self.fork.add_patch("p3", "submit", {18: "eighteen"})
        self.old = self.fork.commit_notes("three patches")

    def test_shows_only_the_changed_patch(self):
        """With p2 edited in the working tree, p2 is the one pair marked changed, and only its edit is shown."""
        patch = self.fork.changes / "p2" / "p2.patch"
        patch.write_text(patch.read_text().replace("+ten", "+TEN"))
        with contextlib.redirect_stdout(io.StringIO()):
            text = patchstack.range_diff(self.fork.stack_file, self.fork.checkout, self.fork.scratch, self.old)
        pairs = [line for line in text.splitlines() if line[:1].isdigit()]
        self.assertEqual([(p.split()[2], p.split()[-2]) for p in pairs], [("=", "p1"), ("!", "p2"), ("=", "p3")])
        self.assertIn("+TEN", text)
        self.assertNotIn("two", text)
        self.assertNotIn("eighteen", text)


if __name__ == "__main__":
    unittest.main()
