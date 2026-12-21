"""Human acceptance of exactly one reviewed Git tree on its current baseline."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from tools.dev.plan_check import check_scope, git, git_paths, managed, private_receipt, unstaged_paths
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
    dirty = sorted(p for p in unstaged_paths() if not private_receipt(p))
    if dirty:
        raise RuntimeError("Review unstaged/untracked files before acceptance: " + ", ".join(dirty))
    plan, raw = read_plan()
    return {
        "task_id": plan["task_id"],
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
        expected = "ACCEPT " + plan["task_id"]
        if input(f"确认已审查、试用并允许提交。推送需单独授权。请输入 {expected}  ").strip() != expected:
            raise RuntimeError("Acceptance cancelled.")
        if snapshot() != state:
            raise RuntimeError("Content changed during review.")
        receipt_path().write_text(json.dumps({
            "snapshot": state, "accepted_at": datetime.now(timezone.utc).isoformat()
        }, indent=2) + "\n", encoding="utf-8")
        print("Accepted for commit. No commit or push performed.")
        return 0
    except (RuntimeError, ValueError, OSError, EOFError) as exc:
        print(f"Acceptance failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
