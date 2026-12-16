from __future__ import annotations

import json
import sys
from pathlib import Path

from tools.dev.plan_utils import check_approval
from tools.governance.config import load_config, find_module_for_path


def _collect_paths(value, found: list[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key.lower() in {"file_path", "filepath", "path", "filename", "target_path"} and isinstance(child, str):
                found.append(child)
            else:
                _collect_paths(child, found)
    elif isinstance(value, list):
        for child in value:
            _collect_paths(child, found)


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except Exception:
        # Do not make unrelated hook invocations fail because the payload is absent.
        return 0
    paths: list[str] = []
    _collect_paths(event.get("tool_input", event), paths)
    if not paths:
        return 0
    config = load_config()
    source_roots = [str(p).replace("\\", "/").strip("/") for p in config["project"].get("source_roots", [])]
    modules = config["modules"]
    root = Path.cwd().resolve()
    relevant = []
    for raw in paths:
        candidate = Path(raw)
        try:
            rel = candidate.resolve().relative_to(root).as_posix() if candidate.is_absolute() else candidate.as_posix()
        except ValueError:
            continue
        rel = rel.replace("\\", "/").lstrip("./")
        if any(rel == sr or rel.startswith(sr + "/") for sr in source_roots):
            relevant.append(rel)
    if not relevant:
        return 0

    ok, message, plan = check_approval(root)
    if not ok:
        print("Blocked application-code edit: " + message, file=sys.stderr)
        return 2
    assert plan is not None
    approved = set(str(x) for x in plan.get("approved_modules", []))
    for rel in relevant:
        module_id = find_module_for_path(rel, modules)
        if not module_id or ("*" not in approved and module_id not in approved):
            print(f"Blocked application-code edit outside approved modules: {rel} (module={module_id})", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
