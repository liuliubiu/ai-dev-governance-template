from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from tools.dev.plan_utils import PLAN_PATH, APPROVAL_PATH, read_plan, plan_hash, check_approval


def main() -> int:
    root = Path.cwd()
    try:
        plan, raw = read_plan(root)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1
    task_id = str(plan.get("task_id", ""))
    if plan.get("status") != "pending_approval":
        print("Plan status must be pending_approval before approval.", file=sys.stderr)
        return 1
    # Validate the plan's required fields and module IDs before asking for approval.
    from tools.governance.config import load_config
    config = load_config(root)
    known = {str(item.get("id")) for item in config["modules"]}
    modules = plan.get("approved_modules", [])
    if not isinstance(modules, list) or not modules or any(str(item) not in known and str(item) != "*" for item in modules):
        print("Plan must list valid approved_modules IDs.", file=sys.stderr)
        return 1
    summary = str(plan.get("summary", "")).strip()
    if not summary or any(token in summary.lower() for token in ("todo", "describe the business", "replace this", "fill in")):
        print("Complete the plan summary before approval.", file=sys.stderr)
        return 1
    criteria = plan.get("acceptance_criteria")
    if not isinstance(criteria, list) or not criteria or any(any(token in str(item).lower() for token in ("replace this", "todo", "tbd")) for item in criteria):
        print("Add concrete acceptance criteria before approval.", file=sys.stderr)
        return 1
    if not isinstance(plan.get("allowed_paths"), list) or not plan["allowed_paths"]:
        print("Add allowed_paths before approval.", file=sys.stderr)
        return 1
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
    receipt = {
        "task_id": task_id,
        "plan_sha256": plan_hash(raw),
        "approved_by": approver,
        "approved_at": datetime.now(timezone.utc).isoformat(),
        "method": "interactive-terminal-confirmation",
    }
    approval_path = root / APPROVAL_PATH
    approval_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Approval receipt created: {APPROVAL_PATH}")
    print("Any subsequent change to active.json invalidates this receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
