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
        from tools.dev import delivery, release

        message = f"{plan['title']} ({plan['task_id']})"
        if not message.isprintable() or len(message) > 500:
            raise ValueError("请核实提交说明。")
        default = delivery.upstream()
        print("提交说明", message)
        print("默认推送目标", "/".join([default[0], default[1][11:]]) if default else "未配置，选择推送后填写")
        if release.present(state["tree"], release.POLICY):
            print("模板推送时同时发布版本标签 · v" + ".".join(map(str, release.version(state["tree"]))))
        print("1 仅提交   2 提交并推送   3 自选推送目标   其他取消")
        print("仅在本地提交不会创建标签。推送包含已有历史，可能触发远端流水线。")
        action = input("已试用并核对报告后请选择：").strip()
        target, tag, before = None, None, {}
        automatic = action in {"1", "2", "3"}
        if automatic:
            delivery.require_hooks()
            if action != "1":
                if default and action == "2":
                    remote, ref = default
                else:
                    remote = input("远端名（例如 origin）：").strip()
                    ref = "refs/heads/" + input("目标分支（例如 main）：").strip()
                tag = release.required_tag(state["tree"], state["base"])
                refs = [ref, tag] if tag else [ref]
                target = destination(remote, refs, pending=True)
                describe(target)
                if tag:
                    print("模板发布 · 将创建附注标签", tag[10:], "与分支一起原子推送。")
                before = delivery.check_remote(target, tag)
            archive = input("成功后自动归档？y 启用，回车保留当前任务：").strip().lower() == "y"
            print("即将执行", "提交并推送" if target else "仅提交", "· 自动归档" if archive else "· 手动归档")
            expected = "ACCEPT " + plan["task_id"]
            if input(f"输入 {expected} 立即执行，其他输入取消：").strip() != expected:
                return 1
        elif action == "ACCEPT " + plan["task_id"] and not plan.get("workflow_version"):
            archive = False  # Legacy confirmation only records commit permission.
        else:
            print("已取消，没有提交或推送。")
            return 1
        if snapshot() != state or (target and destination(remote, refs, pending=True) != target):
            raise RuntimeError("验收期间内容或目标已变更。")
        receipt = {
            "snapshot": state, "accepted_at": datetime.now(timezone.utc).isoformat(),
            "push": target, "archive": archive, "message": message, "automatic": automatic, "tag": tag,
        }
        save(receipt_path(), receipt)
        if automatic:
            delivery.start(target, tag, before, receipt)
        else:
            print("旧版确认词只记录提交许可，尚未提交。")
        return 0
    except (RuntimeError, ValueError, OSError, EOFError) as exc:
        print("验收或交付未完成", exc, file=sys.stderr)
        print("如已提交，核对结果后可用 python -m tools.dev.terminal resume 继续。", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
