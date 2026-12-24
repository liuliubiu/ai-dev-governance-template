"""Finalize only the delivery explicitly selected at acceptance."""
import sys

from tools.dev.archive_plan import archive
from tools.dev.authorize_push import destination
from tools.dev.plan_check import git_paths, prior_archive
from tools.dev.plan_utils import read_plan, plan_hash
from tools.dev.pre_push import reviewed_commit
from tools.dev.worktree import load, output, state_path


def finish():
    receipt = load(state_path("acceptance"))
    if receipt.get("archive") is not True:
        print("未选择自动归档，保留当前计划。")
        return
    head = reviewed_commit(receipt)
    plan, raw = read_plan()
    state = receipt["snapshot"]
    if state["plan_sha256"] != plan_hash(raw) or any(not prior_archive(p) for p in git_paths(False)):
        raise RuntimeError("Plan or working tree changed. Review before archiving.")
    target = receipt.get("push")
    if target:
        remote, refs = target["remote"], list(target["refs"])
        actual = destination(remote, refs)
        grant = load(state_path("push"))
        grant.pop("before", None)
        if actual != grant or actual["url_hash"] != target["url_hash"]:
            raise RuntimeError("Unverified destination. Keep the task open.")
        if output("remote", "get-url", remote) != output("remote", "get-url", "--push", remote):
            raise RuntimeError("Different read and push URLs. Verify and archive manually.")
        from tools.dev.delivery import confirmed
        if not confirmed(actual, receipt.get("tag")):
            raise RuntimeError("Remote confirmation missing. Keep the task open.")
    if read_plan()[1] != raw or reviewed_commit(receipt) != head or any(not prior_archive(p) for p in git_paths(False)):
        raise RuntimeError("Content changed while verifying delivery.")
    archive(plan, head)


if __name__ == "__main__":
    try:
        finish()
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        sys.exit(str(exc))
