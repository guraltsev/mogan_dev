"""`stack roll`: move the fork onto a newer upstream commit with `git rebase`, then export and check.

Where it sits: one of the six operations; it chains `apply`, a rebase, `export` and `check`.
"""
from .apply import apply
from .check import check
from .checkout import fetch_upstream, roll_base_ref
from .export import export
from .gitcmd import StackError, git, git_bytes, resolve
from .series import Stack


def roll(series_path, checkout, branch, scratch, ref=None):
    """Rebases `branch` onto `ref` (default: the tip of the upstream branch), exports the result and checks it.

    The branch is first applied from the files, so the rebase starts from what the series says (and refuses, like
    apply, to drop unexported commits). git drops the patches upstream already has; they are reported, `submit` and
    `carry` apart, a dropped `carry` patch being unexpected. On a conflict git stops in the rebase in `checkout` and
    StackError says how to go on; the files are untouched until `export`. Returns the result of `check`.
    """
    apply(series_path, checkout, branch, scratch)
    stack = Stack(series_path)
    upstream_tip = fetch_upstream(checkout, stack)
    target = resolve(checkout, ref) if ref else upstream_tip
    if not target:
        raise StackError(f"unknown commit {ref}")

    # Remember the target, so an export after a conflict knows the new base; then rebase.
    git(checkout, "update-ref", roll_base_ref(branch), target)
    code, _, err = git_bytes(checkout, "rebase", "--quiet", "--no-autosquash", "--no-update-refs", "--no-autostash",
                             "--empty=drop", "--onto", target, stack.base, branch)
    if code:
        raise StackError(f"{err.strip()}\n\nThe rebase onto {target[:12]} stopped in {checkout}. Resolve the conflict "
                         "and run `git rebase --continue` (or `git rebase --skip` for a patch upstream merged in another "
                         "form), then `stack export` and `stack check`; `git rebase --abort` gives up. "
                         "The files are unchanged.")

    dropped = export(series_path, checkout, scratch)
    print(f"rolled {branch} onto {target[:12]}")
    if dropped["submit"]:
        print(f"merged upstream (submit, expected): {', '.join(dropped['submit'])}")
    if dropped["carry"]:
        print(f"CHECK: carried patches git found upstream (carry, unexpected): {', '.join(dropped['carry'])}")
    return check(series_path, checkout, scratch)

