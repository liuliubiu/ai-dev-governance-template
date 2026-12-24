from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from tools.dev.worktree import identity, save
from tools.dev.plan_utils import PLAN_PATH, APPROVAL_PATH, read_plan, plan_hash, plan_issue


def main() -> int:
    root = Path.cwd()
    try:
        if not sys.stdin.isatty():
            raise RuntimeError("Approval requires an interactive terminal.")
        context = identity(root)
        print(context["root"], context["branch"])
        plan, raw = read_plan(root)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1
    task_id = str(plan.get("task_id", ""))
    issue = plan_issue(plan, root)
    if issue:
        print(issue, file=sys.stderr)
        return 1
    print("测试等级", plan.get("test_tier", "T3"))
    modules = plan.get("approved_modules") or ["no source edits"]
    for key in ("expected_features", "expected_files", "downstream_impact", "manual_checks", "allowed_paths"):
        if plan.get(key):
            print(f"{key}: {plan[key]}")
    print(f"Task: {task_id}\nTitle: {plan.get('title', '')}\nModules: {', '.join(map(str, modules))}")
    print(f"Summary: {plan.get('summary', '')}")
    print("\nReview the full file before approving: " + str(PLAN_PATH))
    expected = f"APPROVE {task_id}"
    try:
        answer = input(f"\nType exactly '{expected}' to approve this plan: ").strip()
    except EOFError:
        print("Approval cancelled: no interactive input.", file=sys.stderr)
        return 1
    if answer != expected:
        print("Approval cancelled.", file=sys.stderr)
        return 1
    approver = os.environ.get("GOVERNANCE_APPROVER") or os.environ.get("USERNAME") or os.environ.get("USER") or "local-user"
    if identity(root) != context or read_plan(root)[1] != raw:
        print("Plan or branch changed. Review again.")
        return 1
    receipt = {
        "context": context,
        "task_id": task_id,
        "plan_sha256": plan_hash(raw),
        "approved_by": approver,
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "method": "interactive-terminal-confirmation",
    }
    approval_path = root / APPROVAL_PATH
    save(approval_path, receipt)
    print(f"Approval receipt created: {APPROVAL_PATH}")
    print("Any subsequent change to active.json invalidates this receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
