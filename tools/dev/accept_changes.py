"""Human acceptance of exactly one reviewed Git tree on its current baseline."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from tools.dev.plan_check import check_scope, git, git_paths, managed, private_receipt, prior_archive, unstaged_paths
from tools.dev.authorize_push import describe, destination
from tools.dev.worktree import identity, save
from tools.dev.plan_utils import check_approval, plan_hash, read_plan


def receipt_path() -> Path:
    return Path(git("rev-parse", "--git-path", "governance-acceptance.json").decode().strip())


def snapshot():
    paths = git_paths(True)
    issues = check_scope(paths, staged=True)
    if issues:
        raise RuntimeError("\n".join(issues))
    if not managed(paths):
        raise RuntimeError("No managed changes staged.")
    ok, message, _ = check_approval()
    if not ok:
        raise RuntimeError(message)
    dirty = sorted(p for p in unstaged_paths() if not private_receipt(p) and not prior_archive(p))
    if dirty:
        raise RuntimeError("Review unstaged/untracked files before acceptance: " + ", ".join(dirty))
    plan, raw = read_plan()
    return {
        "task_id": plan["task_id"],
        "context": identity(),
        "plan_sha256": plan_hash(raw),
        "base": git("rev-parse", "--verify", "HEAD").decode().strip(),
        "tree": git("write-tree").decode().strip(),
    }


def verify():
    path = receipt_path()
    if not path.is_file():
        raise RuntimeError("Missing user acceptance. Review and run python -m tools.dev.accept_changes")
    accepted = json.loads(path.read_text(encoding="utf-8"))
    if accepted.get("snapshot") != snapshot():
        raise RuntimeError("Plan, baseline or content changed. Review and accept again.")


def main():
    try:
        state = snapshot()
        plan, _ = read_plan()
        print(f"{plan['task_id']} · {plan['title']} · {state['tree'][:12]}")
        print(git("-c", "core.quotePath=false", "diff", "--cached", "--stat").decode("utf-8", "replace"))
        for step in plan.get("manual_checks") or plan["acceptance_criteria"]:
            print("- " + step)
        if not sys.stdin.isatty():
            raise RuntimeError("Acceptance requires an interactive terminal.")
        print(state["context"]["root"], state["context"]["branch"], "基线", state["base"][:12])
        print("本次验收不授权部署。推送将包含目标分支尚无的历史提交。")
        action = input("已试用并核对报告？ 1 仅提交 / 2 提交并推送 / 其他取消：").strip()
        target = None
        if action == "2":
            remote = input("远端名：").strip()
            ref = "refs/heads/" + input("目标分支名：").strip()
            target = destination(remote, [ref], pending=True)
            describe(target)
        if action in {"1", "2"}:
            archive = input("交付成功后自动归档？输入 y 启用，回车保留手动归档：").strip() == "y"
            expected = "ACCEPT " + plan["task_id"]
            if input(f"输入 {expected} 确认以上选择，其他输入取消：").strip() != expected:
                return 1
        elif action == "ACCEPT " + plan["task_id"] and not plan.get("workflow_version"):
            archive = False  # v2.0 terminal compatibility, commit only
        else:
            raise RuntimeError("Acceptance cancelled.")
        if snapshot() != state or (target and destination(remote, [ref], pending=True) != target):
            raise RuntimeError("Content or target changed during review.")
        save(receipt_path(), {
            "snapshot": state, "accepted_at": datetime.now(timezone.utc).isoformat(),
            "push": target, "archive": archive,
        })
        print("已记录授权。尚未提交或推送。")
        return 0
    except (RuntimeError, ValueError, OSError, EOFError) as exc:
        print(f"Acceptance failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
