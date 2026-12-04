#!/usr/bin/env python3
"""mogan.py: build, run and maintain Mogan STEM (the clone in src/) on Linux and Windows.

Where it sits: the one entry point of this repository; the commands live in scripts/mogan_dev/.

    mogan.py build [MODE] [--clean] [--checkout DIR] [--no-fedora-patch]
    mogan.py run [--mode MODE] [--checkout DIR] [--isolated] [--] [MOGAN ARGUMENTS...]
    mogan.py configure                          (Windows: configure src/ only)
    mogan.py worktree add REF | build REF [MODE] [--clean] [--no-fedora-patch] | remove REF [--force]
    mogan.py sync-main
    mogan.py prune-merged [--apply] [--remote] [--author NAME]
    mogan.py fork-readme [--commit]
    mogan.py make-patches [--base REF] [BRANCH...]

MODE is release, releasedbg (default on Linux) or debug (Linux only); on Windows the default is release.
Run `mogan.py COMMAND --help` for the options of a command; scripts/README.md has the overview.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

from mogan_dev.build import DEFAULT_MODE, build, configure_windows, run_mogan  # noqa: E402
from mogan_dev.common import SRC, ToolError  # noqa: E402
from mogan_dev.fork import prune_merged, sync_main  # noqa: E402
from mogan_dev.patches import make_patches  # noqa: E402
from mogan_dev.worktrees import add_worktree, build_worktree, remove_worktree  # noqa: E402


def main(argv):
    """Runs the command named by argv[0]; returns the process exit code (0 success, 1 error, 2 usage)."""
    # `run` hands everything after its own options to Mogan, whose options (-headless, -c, -x) would
    # confuse argparse, so it is parsed by hand before argparse sees the line.
    try:
        if argv and argv[0] == "run":
            return _run_command(argv[1:])
        args = _parser().parse_args(argv)
        _dispatch(args)
        return 0
    except ToolError as error:
        print(f"mogan.py: {error}", file=sys.stderr)
        return 1


def _dispatch(args):
    """Calls the function behind the parsed command."""
    if args.command == "build":
        build(args.mode, Path(args.checkout).resolve(), args.clean, not args.no_fedora_patch)
    elif args.command == "configure":
        configure_windows()
    elif args.command == "worktree":
        if args.action == "add":
            add_worktree(args.ref)
        elif args.action == "build":
            build_worktree(args.ref, args.mode, args.clean, not args.no_fedora_patch)
        else:
            remove_worktree(args.ref, args.force)
    elif args.command == "sync-main":
        sync_main()
    elif args.command == "prune-merged":
        prune_merged(args.apply, args.remote, args.author)
    elif args.command == "fork-readme":
        script = ROOT / "scripts" / "update-fork-readme.py"
        sys.exit(subprocess.run([sys.executable, str(script), *args.rest]).returncode)
    else:
        make_patches(args.branches, args.base)


def _run_command(argv):
    """Parses `run`'s own options by hand and starts Mogan with the rest of the line."""
    mode, checkout, isolated = DEFAULT_MODE, SRC, False
    while argv:
        if argv[0] == "--mode" and len(argv) > 1:
            mode, argv = argv[1], argv[2:]
        elif argv[0] == "--checkout" and len(argv) > 1:
            checkout, argv = Path(argv[1]).resolve(), argv[2:]
        elif argv[0] == "--isolated":
            isolated, argv = True, argv[1:]
        elif argv[0] == "--":
            argv = argv[1:]
            break
        else:
            break
    return run_mogan(argv, mode, checkout, isolated)


def _parser():
    """The argparse parser of every command except `run`."""
    parser = argparse.ArgumentParser(prog="mogan.py", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    build_cmd = commands.add_parser("build", help="build a checkout with xmake")
    build_cmd.add_argument("mode", nargs="?", default=DEFAULT_MODE)
    build_cmd.add_argument("--clean", action="store_true", help="force a full reconfigure (Linux)")
    build_cmd.add_argument("--checkout", default=str(SRC), help="checkout to build (default: src/)")
    build_cmd.add_argument("--no-fedora-patch", action="store_true", help="do not apply changes/linux-system-qt/")

    commands.add_parser("run", help="start the built Mogan (see the top of this file)")
    commands.add_parser("configure", help="Windows: configure src/ without building")

    worktree = commands.add_parser("worktree", help="temporary worktrees of src/ in worktrees/")
    actions = worktree.add_subparsers(dest="action", required=True)
    actions.add_parser("add", help="create the worktree of a branch or commit").add_argument("ref")
    wt_build = actions.add_parser("build", help="build a worktree")
    wt_build.add_argument("ref")
    wt_build.add_argument("mode", nargs="?", default=DEFAULT_MODE)
    wt_build.add_argument("--clean", action="store_true")
    wt_build.add_argument("--no-fedora-patch", action="store_true")
    wt_remove = actions.add_parser("remove", help="delete a worktree (the branch stays)")
    wt_remove.add_argument("ref")
    wt_remove.add_argument("--force", action="store_true", help="discard uncommitted changes")

    commands.add_parser("sync-main", help="merge upstream into the fork's main")
    prune = commands.add_parser("prune-merged", help="delete pr/* branches that upstream merged")
    prune.add_argument("--apply", action="store_true", help="delete (default: dry run)")
    prune.add_argument("--remote", action="store_true", help="also delete the fork's copies")
    prune.add_argument("--author", default="guraltsev")
    readme = commands.add_parser("fork-readme", help="regenerate the fork section of src/README.md")
    readme.add_argument("rest", nargs=argparse.REMAINDER, help="passed to scripts/update-fork-readme.py")
    patches = commands.add_parser("make-patches", help="export pr/* branches into changes/<name>/patches/")
    patches.add_argument("--base", default="upstream/main", help="branch the PRs are meant for")
    patches.add_argument("branches", nargs="*")
    return parser


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
