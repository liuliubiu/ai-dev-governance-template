from __future__ import annotations

import json
import sys
from pathlib import Path

from tools.dev.plan_check import check_scope, private_receipt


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
    root = Path.cwd().resolve()
    relevant = []
    for raw in paths:
        try:
            rel = Path(raw).resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        if private_receipt(rel):
            print("Approval receipts are user-only.", file=sys.stderr)
            return 2
        if rel != ".agent/plans/active.json":
            relevant.append(rel)
    try:
        issues = check_scope(relevant)
    except RuntimeError as exc:
        issues = [str(exc)]
    if issues:
        print("\n".join(issues), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
