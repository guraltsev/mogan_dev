"""Tests of the pure parts of scripts/mogan_dev: os-release detection, worktree names and listings, patch application,
the main checkout seen from a worktree of this repository; and of named builds (`build --build`, `run --build`).

Run: python3 -m unittest discover -s tests/mogan_dev

Tier: process (real git on temporary repositories, and mogan_dev run as a program).
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from mogan_dev import common, patches, system, worktrees  # noqa: E402


class OsRelease(unittest.TestCase):
    def write(self, text):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "os-release"
        path.write_text(text)
        return path

    def test_fedora_is_recognised_by_its_id(self):
        self.assertTrue(system.is_fedora(self.write('NAME="Fedora Linux"\nID=fedora\n')))

    def test_a_derivative_is_recognised_by_id_like(self):
        self.assertTrue(system.is_fedora(self.write('ID=nobara\nID_LIKE="rhel fedora"\n')))

    def test_debian_is_not_fedora(self):
        self.assertFalse(system.is_fedora(self.write("ID=debian\n")))

    def test_a_missing_os_release_is_not_fedora(self):
        self.assertFalse(system.is_fedora(Path("/nonexistent/os-release")))

    def test_values_lose_their_quotes_and_comments_are_skipped(self):
        values = system.parse_os_release('# comment\nID="fedora"\nNAME=\'Fedora Linux\'\n')
        self.assertEqual(values, {"ID": "fedora", "NAME": "Fedora Linux"})


class WorktreeNames(unittest.TestCase):
    def test_characters_illegal_in_file_names_become_dashes(self):
        self.assertEqual(worktrees.worktree_path("pr/fix: a*b").name, "pr-fix--a-b")

    def test_a_plain_branch_name_is_kept(self):
        self.assertEqual(worktrees.worktree_path("upstream-main").name, "upstream-main")


class WorktreeListing(unittest.TestCase):
    LISTING = (
        "worktree /repo/src\nHEAD aaa\nbranch refs/heads/main\n\n"
        "worktree /repo/worktrees/pr-x\nHEAD bbb\nbranch refs/heads/pr/x\n\n"
        "worktree /repo/worktrees/abc\nHEAD ccc\ndetached\n"
    )

    def test_each_worktree_gives_its_path_head_and_branch(self):
        entries = worktrees.parse_worktree_list(self.LISTING)
        self.assertEqual([e["path"] for e in entries], ["/repo/src", "/repo/worktrees/pr-x", "/repo/worktrees/abc"])
        self.assertEqual(entries[1], {"path": "/repo/worktrees/pr-x", "head": "bbb", "branch": "refs/heads/pr/x"})

    def test_a_detached_worktree_has_no_branch(self):
        self.assertNotIn("branch", worktrees.parse_worktree_list(self.LISTING)[2])


class MainCheckout(unittest.TestCase):
    """The Mogan clone `src/` and the Mogan worktrees `worktrees/` are gitignored and exist only in the main checkout
    of this repository, so the tool finds them there also when it runs from a worktree of this repository."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.main = Path(folder.name).resolve() / "repo"
        self.main.mkdir()
        git = lambda *a: subprocess.run(["git", *a], cwd=self.main, check=True, capture_output=True)  # noqa: E731
        git("init", "-q")
        git("-c", "user.email=t@example.org", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
        git("worktree", "add", "-q", ".worktrees/task", "-b", "task")

    def test_a_repository_worktree_leads_to_the_main_checkout(self):
        self.assertEqual(common.main_checkout(self.main / ".worktrees" / "task"), self.main)

    def test_the_main_checkout_leads_to_itself(self):
        self.assertEqual(common.main_checkout(self.main), self.main)


class FedoraPatch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        self.checkout = base / "co"
        self.checkout.mkdir()
        self.git = lambda *a, cwd=self.checkout: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.org")
        self.git("config", "user.name", "t")
        (self.checkout / "f.txt").write_text("one\n")
        self.git("add", "f.txt")
        self.git("commit", "-q", "-m", "base")
        # The patch: change "one" to "two".
        (self.checkout / "f.txt").write_text("two\n")
        self.patch_dir = base / "patches"
        self.patch_dir.mkdir()
        diff = subprocess.run(["git", "diff"], cwd=self.checkout, capture_output=True, text=True, check=True).stdout
        (self.patch_dir / "0001-x.patch").write_text(diff)
        self.git("checkout", "-q", "f.txt")
        self.originals = (patches.FEDORA_CHANGE, patches.is_fedora)
        patches.FEDORA_CHANGE = self.patch_dir
        self.addCleanup(self.restore)

    def restore(self):
        patches.FEDORA_CHANGE, patches.is_fedora = self.originals

    def test_the_patch_is_applied_on_fedora(self):
        patches.is_fedora = lambda: True
        patches.apply_fedora_patch(self.checkout)
        self.assertEqual((self.checkout / "f.txt").read_text(), "two\n")

    def test_applying_twice_changes_nothing_more(self):
        patches.is_fedora = lambda: True
        patches.apply_fedora_patch(self.checkout)
        patches.apply_fedora_patch(self.checkout)
        self.assertEqual((self.checkout / "f.txt").read_text(), "two\n")

    def test_nothing_is_applied_on_other_systems(self):
        patches.is_fedora = lambda: False
        patches.apply_fedora_patch(self.checkout)
        self.assertEqual((self.checkout / "f.txt").read_text(), "one\n")

    def test_taking_the_patch_out_restores_the_committed_files(self):
        patches.is_fedora = lambda: True
        patches.apply_fedora_patch(self.checkout)
        patches.revert_fedora_patch(self.checkout)
        self.assertEqual((self.checkout / "f.txt").read_text(), "one\n")

    def test_a_patch_committed_in_the_checkout_is_not_taken_out(self):
        (self.checkout / "f.txt").write_text("two\n")
        self.git("commit", "-q", "-am", "the patch, committed")
        patches.revert_fedora_patch(self.checkout)
        self.assertEqual((self.checkout / "f.txt").read_text(), "two\n")

    def test_a_patch_that_does_not_fit_stops_with_an_error(self):
        patches.is_fedora = lambda: True
        (self.checkout / "f.txt").write_text("other\n")
        with self.assertRaises(patches.ToolError):
            patches.apply_fedora_patch(self.checkout)


class NamedBuild(unittest.TestCase):
    """`build --build NAME` makes the named build of changes/builds in the Mogan worktree worktrees/build-<name> and
    builds there, so src/ and its build folder stay as they are; `run --build NAME` starts the program of that worktree.

    The tool runs as a program on a copy of this repository whose src/ is a toy clone without xmake.lua, so the build
    stops, naming the checkout it would build, before xmake is called.
    """

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        self.repo = base / "repo"
        source = Path(__file__).resolve().parents[2]
        shutil.copytree(source / "scripts", self.repo / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(source / "mogan_dev", self.repo / "mogan_dev")
        git = lambda *a, cwd: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True,  # noqa: E731
                                             text=True).stdout.strip()
        upstream = base / "upstream"
        upstream.mkdir()
        git("init", "-q", "-b", "main", cwd=upstream)
        (upstream / "f.txt").write_text("one\n")
        git("add", "f.txt", cwd=upstream)
        git("-c", "user.email=t@example.org", "-c", "user.name=t", "commit", "-q", "-m", "base", cwd=upstream)
        git("clone", "-q", str(upstream), str(self.repo / "src"), cwd=base)
        self.git = git
        changes = self.repo / "changes"
        changes.mkdir()
        (changes / "series").write_text(f"# upstream: {upstream} main\n# base: {git('rev-parse', 'HEAD', cwd=upstream)}\n")
        (changes / "builds").write_text("upstream:\n")

    def mogan_dev(self, *args):
        return subprocess.run([sys.executable, str(self.repo / "mogan_dev"), *args], capture_output=True, text=True)

    def test_build_builds_the_named_build_in_its_own_worktree(self):
        result = self.mogan_dev("build", "--build", "upstream")
        worktree = self.repo / "worktrees" / "build-upstream"
        self.assertIn(f"not a Mogan checkout: {worktree}", result.stderr)
        self.assertEqual(self.git("branch", "--show-current", cwd=worktree), "build/upstream")
        self.assertEqual(self.git("branch", "--show-current", cwd=self.repo / "src"), "main")

    def test_run_starts_the_program_of_the_named_build(self):
        result = self.mogan_dev("run", "--build", "upstream")
        self.assertIn(f"not built: {self.repo / 'worktrees' / 'build-upstream' / 'build'}", result.stderr)


if __name__ == "__main__":
    unittest.main()
