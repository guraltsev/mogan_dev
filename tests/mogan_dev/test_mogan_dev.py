"""Tests of the pure parts of scripts/mogan_dev: os-release detection, worktree names and listings,
the main checkout seen from a worktree of this repository, what `build --clean` deletes, how a build learns which Qt
its program loads; and of `build` (the check of src/ against the patch stack, named builds) and `run --build`.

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

from mogan_dev import build, common, system, worktrees  # noqa: E402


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


class CleanBuild(unittest.TestCase):
    """`build --clean` (and `--reset`) deletes everything xmake made in the checkout: its configuration `.xmake/` and
    each build folder a configuration names (`builddir`, default `build/`), so no object, cache or package of an
    earlier build survives; a build folder outside the checkout is refused before anything is deleted."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.checkout = Path(folder.name).resolve() / "mogan"
        (self.checkout / "build" / ".packages" / "l").mkdir(parents=True)
        (self.checkout / "TeXmacs").mkdir()

    def configure(self, builddir):
        conf = self.checkout / ".xmake" / "linux" / "x86_64" / "xmake.conf"
        conf.parent.mkdir(parents=True, exist_ok=True)
        conf.write_text(f'{{\n    builddir = "{builddir}",\n    mode = "releasedbg",\n}}\n')

    def test_clean_deletes_the_configuration_and_the_build_folders_it_names(self):
        self.configure("out")
        (self.checkout / "out" / ".objs").mkdir(parents=True)
        build.remove_build_output(self.checkout)
        self.assertEqual(sorted(p.name for p in self.checkout.iterdir()), ["TeXmacs"])

    def test_clean_refuses_a_build_folder_outside_the_checkout(self):
        self.configure("../elsewhere")
        with self.assertRaisesRegex(common.ToolError, "not inside"):
            build.remove_build_output(self.checkout)
        self.assertTrue((self.checkout / "build").is_dir())


class LoadedQt(unittest.TestCase):
    """A Linux build fails unless its program loads the Qt xmake configured: the `qt` folder of xmake.conf against
    the file `ldd` resolves libQt6Core to."""

    def test_the_configured_qt_is_the_qt_entry_of_xmake_conf(self):
        conf = '{\n    mode = "releasedbg",\n    qt = "/home/u/.xmake/packages/q/qt6base/6.11.3/abc",\n}\n'
        self.assertEqual(build.configured_qt(conf), "/home/u/.xmake/packages/q/qt6base/6.11.3/abc")
        self.assertIsNone(build.configured_qt('{\n    mode = "release",\n}\n'))

    def test_the_loaded_qtcore_is_the_file_ldd_resolves_it_to(self):
        ldd = ("\tlibQt6Gui.so.6 => /usr/lib64/libQt6Gui.so.6 (0x1)\n"
               "\tlibQt6Core.so.6 => /usr/lib64/libQt6Core.so.6 (0x2)\n")
        self.assertEqual(build.loaded_qt_core(ldd), "/usr/lib64/libQt6Core.so.6")
        self.assertIsNone(build.loaded_qt_core("\tlibQt6Core.so.6 => not found\n"))


class Build(unittest.TestCase):
    """`build` builds src/ only when it is what the patch stack describes, unless `--allow-dirty`; `--reset` first makes
    it so (uncommitted work to the git stash, then `stack apply --discard`). `build --build NAME`
    makes the named build of changes/builds in the Mogan worktree worktrees/build-<name> and builds there, so src/ and
    its build folder stay as they are; `run --build NAME` starts the program of that worktree.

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
        (changes / "stack").write_text(f"# upstream: {upstream} main\n# base: {git('rev-parse', 'HEAD', cwd=upstream)}\n")
        (changes / "builds").write_text("upstream:\n")

    def mogan_dev(self, *args):
        return subprocess.run([sys.executable, str(self.repo / "mogan_dev"), *args], capture_output=True, text=True)

    def test_build_builds_the_named_build_in_its_own_worktree(self):
        result = self.mogan_dev("build", "--build", "upstream")
        worktree = self.repo / "worktrees" / "build-upstream"
        self.assertIn(f"not a Mogan checkout: {worktree}", result.stderr)
        self.assertEqual(self.git("branch", "--show-current", cwd=worktree), "build/upstream")
        self.assertEqual(self.git("branch", "--show-current", cwd=self.repo / "src"), "main")

    def test_build_refuses_src_with_uncommitted_changes_and_names_them(self):
        self.mogan_dev("stack", "apply", "--discard")
        (self.repo / "src" / "f.txt").write_text("edited\n")
        result = self.mogan_dev("build")
        self.assertIn("src/ is not what the patch stack", result.stderr)
        self.assertIn("f.txt", result.stderr)
        self.assertIn("--allow-dirty", result.stderr)
        self.assertNotIn("not a Mogan checkout", result.stderr)

    def test_build_with_allow_dirty_builds_src_as_it_is(self):
        self.mogan_dev("stack", "apply", "--discard")
        (self.repo / "src" / "f.txt").write_text("edited\n")
        result = self.mogan_dev("build", "--allow-dirty")
        self.assertIn("f.txt", result.stdout)
        self.assertIn(f"not a Mogan checkout: {self.repo / 'src'}", result.stderr)

    def test_build_goes_ahead_on_src_made_by_stack_apply(self):
        self.mogan_dev("stack", "apply", "--discard")
        result = self.mogan_dev("build")
        self.assertIn(f"not a Mogan checkout: {self.repo / 'src'}", result.stderr)

    def test_build_with_reset_stashes_uncommitted_work_drops_unexported_commits_and_builds_the_stack(self):
        src = self.repo / "src"
        self.mogan_dev("stack", "apply", "--discard")
        stack_tree = self.git("rev-parse", "HEAD^{tree}", cwd=src)
        (src / "f.txt").write_text("committed\n")
        self.git("-c", "user.email=t@example.org", "-c", "user.name=t", "commit", "-q", "-am", "local", cwd=src)
        (src / "f.txt").write_text("uncommitted\n")
        (src / "new.txt").write_text("untracked\n")
        result = self.mogan_dev("build", "--reset")
        self.assertIn(f"not a Mogan checkout: {src}", result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD^{tree}", cwd=src), stack_tree)
        self.assertEqual(self.git("status", "--porcelain", cwd=src), "")
        self.assertEqual(self.git("show", "stash@{0}:f.txt", cwd=src), "uncommitted")
        self.assertEqual(self.git("show", "stash@{0}^3:new.txt", cwd=src), "untracked")
        self.assertIn("stash", result.stdout)

    def test_build_with_reset_refuses_a_checkout_other_than_src(self):
        result = self.mogan_dev("build", "--reset", "--build", "upstream")
        self.assertIn("--reset acts on src/ only", result.stderr)
        self.assertFalse((self.repo / "worktrees" / "build-upstream").exists())

    def test_run_starts_the_program_of_the_named_build(self):
        result = self.mogan_dev("run", "--build", "upstream")
        self.assertIn(f"not built: {self.repo / 'worktrees' / 'build-upstream' / 'build'}", result.stderr)


if __name__ == "__main__":
    unittest.main()
