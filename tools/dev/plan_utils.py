from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.governance.config import load_config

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
    if not plan.get("task_id") or plan.get("task_id") == "NO-ACTIVE-TASK":
        return False, "No active development task is defined.", plan
    if plan.get("status") != "pending_approval":
        return False, "Plan status must be pending_approval before user approval.", plan
    summary = str(plan.get("summary", "")).strip()
    if not summary or any(token in summary.lower() for token in ("todo", "describe the business", "replace this", "fill in")):
        return False, "Plan summary is incomplete or still contains a placeholder.", plan
    modules = plan.get("approved_modules", [])
    if not isinstance(modules, list) or not modules:
        return False, "Plan must list at least one approved_modules entry.", plan
    criteria = plan.get("acceptance_criteria")
    if not isinstance(criteria, list) or not criteria or any(any(token in str(item).lower() for token in ("replace this", "todo", "tbd")) for item in criteria):
        return False, "Plan must contain concrete acceptance_criteria, not placeholders.", plan
    if not isinstance(plan.get("allowed_paths"), list) or not plan["allowed_paths"]:
        return False, "Plan must contain allowed_paths patterns.", plan

    config = load_config(root)
    known = {str(m.get("id")) for m in config["modules"]}
    unknown = [str(module) for module in modules if str(module) not in known and str(module) != "*"]
    if unknown:
        return False, "Plan references unknown modules: " + ", ".join(unknown), plan

    approval = read_approval(root)
    if not approval:
        return False, "No user approval receipt exists. Review the plan and run tools.dev.approve_plan.", plan
    current_hash = plan_hash(raw)
    if approval.get("plan_sha256") != current_hash:
        return False, "Approval receipt is stale: the plan changed after approval. Re-review and approve again.", plan
    if approval.get("task_id") != plan.get("task_id"):
        return False, "Approval receipt task_id does not match the active plan.", plan
    return True, "Approval receipt is valid.", plan
