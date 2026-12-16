from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from tools.dev.plan_utils import PLAN_PATH, APPROVAL_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a fresh pending development plan")
    parser.add_argument("--id", required=True, help="Task ID, e.g. TASK-2026-001")
    parser.add_argument("--title", required=True)
    parser.add_argument("--module", action="append", dest="modules", required=True, help="Module ID; repeat for multiple modules")
    args = parser.parse_args()
    root = Path.cwd()
    plan_file = root / PLAN_PATH
    plan_file.parent.mkdir(parents=True, exist_ok=True)
    if plan_file.exists():
        existing = json.loads(plan_file.read_text(encoding="utf-8"))
        if existing.get("task_id") not in {None, "NO-ACTIVE-TASK"}:
            print(f"Refusing to overwrite existing active plan {existing.get('task_id')}. Archive or finish it first.")
            return 1
    data = {
        "task_id": args.id,
        "title": args.title,
        "status": "pending_approval",
        "summary": "Describe the business requirement and proposed implementation.",
        "approved_modules": args.modules,
        "allowed_paths": ["src/**", "app/**", "lib/**", "packages/**", "backend/**", "tests/**", "architecture/**", "docs/**", "README.md", "AGENTS.md", "CHANGELOG.md", "requirements.txt", "pyproject.toml", "tools/**", "scripts/**", ".cursor/**", ".claude/**", ".githooks/**", ".agent/plans/**"],
        "risks": ["List compatibility and regression risks."],
        "acceptance_criteria": ["Replace this with measurable acceptance criteria."],
        "non_goals": [],
        "expected_dependency_changes": [],
        "expected_interface_changes": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    plan_file.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    approval_file = root / APPROVAL_PATH
    if approval_file.exists():
        approval_file.unlink()
    print(f"Created {PLAN_PATH}. Complete the plan, review it, then run: python -m tools.dev.approve_plan")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
