from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from tools.governance.config import load_config
from tools.dev.worktree import identity
from tools.dev.reports import valid_key

PLAN_PATH = Path(".agent/plans/active.json")
APPROVAL_PATH = Path(".agent/plans/approval.json")


def read_plan(root: Path | None = None) -> tuple[dict[str, Any], bytes]:
    root = root or Path.cwd()
    path = root / PLAN_PATH
    if not path.is_file():
        raise RuntimeError(f"Active plan not found: {PLAN_PATH}")
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Invalid active plan JSON: {exc}") from exc
    return data, raw


def plan_hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_approval(root: Path | None = None) -> dict[str, Any] | None:
    path = (root or Path.cwd()) / APPROVAL_PATH
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def check_approval(root: Path | None = None) -> tuple[bool, str, dict[str, Any] | None]:
    root = (root or Path.cwd()).resolve()
    try:
        plan, raw = read_plan(root)
    except RuntimeError as exc:
        return False, str(exc), None
    issue = plan_issue(plan, root)
    if issue:
        return False, issue, plan

    approval = read_approval(root)
    if not approval:
        return False, "No user approval receipt exists. Review the plan and run tools.dev.approve_plan.", plan
    current_hash = plan_hash(raw)
    if approval.get("plan_sha256") != current_hash:
        return False, "Approval receipt is stale: the plan changed after approval. Re-review and approve again.", plan
    if approval.get("task_id") != plan.get("task_id"):
        return False, "Approval receipt task_id does not match the active plan.", plan
    if "context" in approval or plan.get("workflow_version"):
        try:
            if approval.get("context") != identity(root):
                return False, "Plan approval belongs to another repository, worktree or branch.", plan
        except RuntimeError as exc:
            return False, str(exc), plan
    return True, "Approval receipt is valid.", plan


def plan_issue(plan: dict, root: Path) -> str | None:
    if not plan.get("task_id") or plan.get("task_id") == "NO-ACTIVE-TASK":
        return "No active development task is defined."
    if not re.fullmatch(r"[\w.-]+", str(plan["task_id"])):
        return "Use letters, numbers, dots, underscores or hyphens in task_id."
    if not valid_key(plan["task_id"]):
        return "Unsafe task id."
    if plan.get("workflow_version") and (plan["workflow_version"] not in {"2.1", "2.2"} or plan.get("test_tier") not in ("T1", "T2", "T3")):
        return "Invalid workflow version or verification tier."
    if plan.get("status") != "pending_approval":
        return "Plan status must be pending_approval before user approval."
    summary = str(plan.get("summary", "")).strip()
    if not summary or any(token in summary.lower() for token in ("todo", "describe the business", "replace this", "fill in")):
        return "Plan summary is incomplete or still contains a placeholder."
    modules = plan.get("approved_modules", [])
    if plan.get("no_source") is True:
        if modules != []:
            return "no_source requires an empty module list."
    elif not isinstance(modules, list) or not modules:
        return "Plan must list at least one approved_modules entry."
    criteria = plan.get("acceptance_criteria")
    if not isinstance(criteria, list) or not criteria or any(not isinstance(item, str) or not item.strip() or re.search(r"\b(?:replace this|todo|tbd)\b", item, re.I) for item in criteria):
        return "Plan must contain concrete acceptance_criteria, not placeholders."
    if (not isinstance(plan.get("allowed_paths"), list) or not plan["allowed_paths"]
            or any(not isinstance(p, str) or not p.strip() for p in plan["allowed_paths"])):
        return "Plan must contain allowed_paths patterns."

    config = load_config(root)
    known = {str(m.get("id")) for m in config["modules"]}
    unknown = [str(module) for module in modules if str(module) not in known and str(module) != "*"]
    if unknown:
        return "Plan references unknown modules: " + ", ".join(unknown)

    if "expected_features" in plan:
        for field in ("expected_features", "expected_files", "manual_checks", "downstream_impact"):
            values = plan.get(field)
            if not isinstance(values, list) or any(not isinstance(x, str) or not x.strip() for x in values):
                return f"{field} must be a list of nonempty strings."
        if not plan["expected_files"] or not plan["manual_checks"]:
            return "List expected_files and manual_checks before approval."
    return None
