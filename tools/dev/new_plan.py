from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from tools.dev.plan_utils import PLAN_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a fresh pending development plan")
    parser.add_argument("--id", required=True, help="Task ID, e.g. TASK-2026-001")
    parser.add_argument("--tier", choices=["T1", "T2", "T3"], default="T2")
    parser.add_argument("--title", required=True)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--module", action="append", dest="modules", help="Repeat for each source module")
    scope.add_argument("--no-source", action="store_true", help="Only files outside managed source code")
    parser.add_argument("--feature", action="append", default=[], help="Expected feature ID, repeatable")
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
        "workflow_version": "2.2",
        "test_tier": args.tier,
        "title": args.title,
        "status": "pending_approval",
        "summary": "Describe the business requirement and proposed implementation.",
        "approved_modules": args.modules or [],
        "no_source": args.no_source,
        "expected_features": args.feature,
        "expected_files": [],
        "downstream_impact": [],
        "manual_checks": [],
        "allowed_paths": [".agent/plans/**", "architecture/**"],
        "risks": ["List compatibility and regression risks."],
        "acceptance_criteria": ["Replace this with measurable acceptance criteria."],
        "non_goals": [],
        "expected_dependency_changes": [],
        "expected_interface_changes": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    plan_file.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Created {PLAN_PATH}. Complete the plan, review it, then run: python -m tools.dev.approve_plan")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
