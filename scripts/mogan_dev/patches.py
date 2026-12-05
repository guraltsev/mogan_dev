"""The Fedora build patch: apply it to a checkout before a Linux build, and take it out again.

Where it sits: `apply_fedora_patch` runs at the start of a Linux build, and `revert_fedora_patch` before the `stack`
commands that need a clean tree.
"""
from .common import ROOT, ToolError, git, git_ok
from .system import is_fedora

CHANGES = ROOT / "changes"
# The change whose patch (linux-system-qt.patch) lets Mogan build against the system Qt on Fedora.
FEDORA_CHANGE = CHANGES / "linux-system-qt"


def apply_fedora_patch(checkout):
    """Applies the Fedora build patch to the working tree of `checkout`; does nothing on other systems.

    A patch that is already applied is skipped, so running a build twice is safe. Raises ToolError when a patch
    neither applies nor is applied (the checkout has moved on: the patch has to be ported, see
    changes/linux-system-qt/status.md).
    """
    if not is_fedora():
        return
    for patch in sorted(FEDORA_CHANGE.glob("*.patch")):
        # A reverse dry run succeeds exactly when the patch is already in the tree.
        if git_ok("apply", "--reverse", "--check", str(patch), cwd=checkout):
            continue
        if not git_ok("apply", "--check", str(patch), cwd=checkout):
            raise ToolError(f"the Fedora build patch {patch} does not apply to {checkout}; port it "
                            f"({FEDORA_CHANGE / 'status.md'}) or build with --no-fedora-patch")
        git("apply", str(patch), cwd=checkout)
        print(f"applied {patch.name} to {checkout}")


def revert_fedora_patch(checkout):
    """Takes the Fedora build patch out of the working tree of `checkout` where it is applied, on any system.

    The `stack` commands need a clean tree; the next build applies the patch again. A tree without uncommitted
    changes is left alone: there the patch, if present, is part of the checked-out commit, not added by a build.
    """
    if git_ok("diff", "--quiet", "HEAD", cwd=checkout):
        return
    for patch in sorted(FEDORA_CHANGE.glob("*.patch"), reverse=True):
        if git_ok("apply", "--reverse", "--check", str(patch), cwd=checkout):
            git("apply", "--reverse", str(patch), cwd=checkout)
            print(f"took {patch.name} out of {checkout} (the build puts it back)")

