from __future__ import annotations

import json
import sys

from tools.dev.reports import valid_key
from datetime import datetime, timezone
from pathlib import Path

from tools.dev.plan_utils import PLAN_PATH, APPROVAL_PATH, read_plan


def main() -> int:
    root = Path.cwd()
    try:
        plan, _ = read_plan(root)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1
    task_id = str(plan.get("task_id", ""))
    if task_id in {"", "NO-ACTIVE-TASK"}:
        print("There is no active task to archive.")
        return 1
    if not valid_key(task_id):
        print("Unsafe task id.")
        return 1
    expected = f"ARCHIVE {task_id}"
    print(f"Task: {task_id} — {plan.get('title', '')}")
    try:
        answer = input(f"After verifying the task is complete and committed, type '{expected}': ").strip()
    except EOFError:
        print("Archive cancelled: no interactive input.", file=sys.stderr)
        return 1
    if answer != expected:
        print("Archive cancelled.", file=sys.stderr)
        return 1
    return archive(plan)


def archive(plan, commit=None):
    root = Path.cwd()
    task_id = plan["task_id"]
    if not valid_key(task_id) or read_plan()[0] != plan:
        raise RuntimeError("Unsafe or changed task")
    archive_root = root / ".agent" / "plans" / "archive"
    archive_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = archive_root / f"{task_id}-{stamp}"
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "active.json").write_bytes((root / PLAN_PATH).read_bytes())
    if commit:
        (destination / "delivery.json").write_text(json.dumps({"commit": commit}) + "\n", encoding="utf8")
    approval_path = root / APPROVAL_PATH
    if approval_path.is_file():
        (destination / "approval.json").write_bytes(approval_path.read_bytes())
        approval_path.unlink()
    idle = {
        "task_id": "NO-ACTIVE-TASK",
        "title": "No active task",
        "status": "idle",
        "summary": "Create a plan with tools.dev.new_plan before an L2/L3 development task.",
        "approved_modules": [],
        "allowed_paths": [],
        "risks": [],
        "acceptance_criteria": [],
        "non_goals": [],
        "created_at": None,
    }
    (root / PLAN_PATH).write_text(json.dumps(idle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Archived task to {destination.relative_to(root)}")
    print("Active plan reset. You can now create the next plan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
