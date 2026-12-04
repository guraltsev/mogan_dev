"""Keeping the rolling fork in `src/` in step with upstream: sync `main`, prune merged branches.

Where it sits: the commands `sync-main` and `prune-merged`; the fork's rules are in the knowledge note
"Rolling fork" (`know search "rolling fork"`). History only grows; nothing is rewritten.
"""
import json
import subprocess

from .common import SRC, ToolError, git, git_ok, need_mogan_clone


def sync_main():
    """Fetches upstream, mirrors it in `upstream-main`, and merges `upstream-main` into `main`.

    `upstream-main` is a pure mirror of `upstream/main` (never has local commits), so moving it is safe. Stops on
    conflicts (resolve by hand, taking upstream's version where upstream squash-merged one of your PRs differently,
    then commit). Does not push: push `main` and `upstream-main` yourself.
    """
    need_mogan_clone()
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ToolError("working tree is not clean")
    if git("branch", "--show-current") != "main":
        raise ToolError("switch to main first")
    git("fetch", "upstream")
    git("branch", "-f", "upstream-main", "upstream/main")
    behind = int(git("rev-list", "--count", "main..upstream-main"))
    if behind == 0:
        print("main already contains upstream/main.")
        return
    print(f"Merging {behind} upstream commit(s) into main...")
    # A conflict leaves the merge open for the user; that is the intended stop, not an error to hide.
    if not git_ok("merge", "upstream-main", "-m", "Merge upstream-main into main"):
        raise ToolError("conflicts. Resolve, git add, git commit. Then run: mogan_dev prune-merged")
    print("\nDone. Next: mogan_dev prune-merged, mogan_dev fork-readme --commit, build/test, "
          "then push main and upstream-main to the fork.")


def prune_merged(apply=False, remote=False, author="guraltsev"):
    """Lists, and with `apply` deletes, the local `pr/*` branches whose PR upstream has merged.

    Squash merges are invisible to git, so GitHub is asked (`gh`). Deleting the branch is safe for `main`: the merged
    content is already in it. Fork copies (`github/<branch>`) are deleted only with `remote`.
    """
    need_mogan_clone()
    listing = subprocess.run(["gh", "pr", "list", "--repo", "MoganLab/mogan", "--author", author, "--state", "merged",
                              "--limit", "100", "--json", "number,headRefName"], cwd=SRC, capture_output=True, text=True)
    if listing.returncode:
        raise ToolError(f"gh pr list failed (is gh installed and logged in?):\n{listing.stderr.strip()}")
    for pr in json.loads(listing.stdout):
        branch = pr["headRefName"]
        has_local = bool(git("branch", "--list", branch))
        has_fork = bool(git("branch", "-r", "--list", f"github/{branch}"))
        if not (has_local or has_fork):
            continue
        where = " ".join(w for w, present in (("local", has_local), ("fork", has_fork)) if present)
        print(f"#{pr['number']} {branch}  [{where}]")
        if not apply:
            continue
        if has_local:
            git("branch", "-D", branch)
        if remote and has_fork:
            git("push", "github", "--delete", branch)
    if not apply:
        print("\nDry run. Add --apply (and --remote to delete fork copies).")
    print("\nOpen patches in main (pr/* branches not merged upstream):")
    for name in git("branch", "--list", "pr/*", "--format", "  %(refname:short)").splitlines():
        print(name)
