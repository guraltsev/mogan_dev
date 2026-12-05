"""`stack apply` makes a branch from the series: the recorded base plus one commit per series line, in order.

The same files give the same commit ids on every machine, so two machines can compare branches by hash. A build
(`--build NAME`) takes only the patches its line in the builds file lists, always in series order. Apply refuses to
replace a branch that holds commits not exported yet, and names them. Design: `_docs/design/001-patch-series-fork.md`
("Commands", "Patch format").

Tier: process (real git on temporary repositories).
"""
import sys
import unittest

from toy_fork import SCRIPTS, ToyFork, git

sys.path.insert(0, str(SCRIPTS))
import patchstack  # noqa: E402


class Apply(unittest.TestCase):
    def setUp(self):
        self.fork = ToyFork()
        self.addCleanup(self.fork.close)
        self.fork.add_patch("p1", "submit", {2: "two"})
        self.fork.add_patch("p2", "carry", {10: "ten"})
        self.fork.add_patch("p3", "submit", {18: "eighteen"})

    def apply(self, checkout=None, **options):
        return patchstack.apply(self.fork.series, checkout or self.fork.checkout, options.pop("branch", "main"),
                                self.fork.scratch, **options)

    def test_one_commit_per_line_on_the_base_with_the_same_ids_elsewhere(self):
        """The branch is the base plus one commit per series line, and another clone gets the same commit ids."""
        tip = self.apply()
        self.assertEqual(self.fork.subjects("main"), ["p1 change", "p2 change", "p3 change"])
        self.assertEqual(git(self.fork.checkout, "rev-parse", "main~3"), self.fork.base)
        second = self.fork.clone("second-machine")
        git(second, "config", "user.name", "Somebody Else")
        self.assertEqual(self.apply(second), tip)

    def test_a_build_takes_only_its_patches_in_series_order(self):
        """A build applies only the patches its line lists, in series order whatever their order on the line."""
        self.fork.write_builds("# name: patches\nlate-first: p3 p1\n")
        self.apply(branch="build/late-first", build="late-first")
        self.assertEqual(self.fork.subjects("build/late-first"), ["p1 change", "p3 change"])

    def test_refuses_to_discard_unexported_commits(self):
        """A commit made on the branch since it was applied stops apply, which names it and leaves the branch."""
        self.apply()
        (self.fork.checkout / "f.txt").write_text("my work\n")
        git(self.fork.checkout, "commit", "-q", "-am", "my unexported work")
        tip = git(self.fork.checkout, "rev-parse", "main")
        with self.assertRaisesRegex(patchstack.StackError, "my unexported work"):
            self.apply()
        self.assertEqual(git(self.fork.checkout, "rev-parse", "main"), tip)


if __name__ == "__main__":
    unittest.main()
