from __future__ import annotations

import argparse
import fnmatch
import subprocess
from pathlib import Path

from tools.dev.plan_utils import check_approval
from tools.governance.config import load_config, find_module_for_path


def git_paths(staged: bool) -> list[str]:
    args = ["git", "diff", "--cached", "--name-only"] if staged else ["git", "diff", "--name-only", "HEAD"]
    try:
        result = subprocess.run(args, check=False, capture_output=True, text=True)
    except FileNotFoundError:
        return []
    if result.returncode != 0:
        return []
    return [line.strip().replace("\\", "/") for line in result.stdout.splitlines() if line.strip()]


def path_allowed(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, pattern) or (pattern.endswith("/**") and path.startswith(pattern[:-3] + "/")) for pattern in patterns)


def check_scope(paths: list[str], staged: bool = False) -> list[str]:
    if not paths:
        return []
    config = load_config()
    modules = config["modules"]
    source_roots = [str(p).replace("\\", "/").strip("/") for p in config["project"].get("source_roots", [])]
    extensions = {str(ext).lower() for ext in config["project"].get("extensions", {})}
    extensions.update(str(ext).lower() for ext in config["project"].get("code_extensions", []))
    code_paths = [
        path for path in paths
        if Path(path).suffix.lower() in extensions
        and any(path == sr or path.startswith(sr + "/") for sr in source_roots)
    ]
    architecture_paths = {
        "architecture/modules.yml", "architecture/project.yml", "architecture/constraints.yml"
    }
    governance_changed = any(path in architecture_paths for path in paths)
    if not code_paths and not governance_changed:
        return []

    ok, message, plan = check_approval()
    if not ok:
        return [message]
    assert plan is not None
    approved = set(str(x) for x in plan.get("approved_modules", []))
    patterns = [str(x) for x in plan.get("allowed_paths", [])]
    issues = []
    for path in paths:
        if not path_allowed(path, patterns):
            issues.append(f"Changed path is outside plan.allowed_paths: {path}")
    for path in code_paths:
        module_id = find_module_for_path(path, modules)
        if not module_id:
            issues.append(f"Changed source file is not assigned to a module: {path}")
        elif "*" not in approved and module_id not in approved:
            issues.append(f"Changed module '{module_id}' was not approved: {path}")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Check approval receipt and optionally changed-file scope")
    parser.add_argument("--check-scope", action="store_true")
    parser.add_argument("--staged", action="store_true", help="Check staged Git files")
    args = parser.parse_args()
    if args.check_scope:
        paths = git_paths(args.staged)
        issues = check_scope(paths, staged=args.staged)
        if issues:
            print("Plan scope check failed:")
            for issue in issues:
                print("  - " + issue)
            return 1
        print(f"Plan scope check passed ({len(paths)} changed paths checked).")
        return 0

    ok, message, _plan = check_approval()
    if not ok:
        print("Approval check failed: " + message)
        return 1
    print("Approval check passed: " + message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
