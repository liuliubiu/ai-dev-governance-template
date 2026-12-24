from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
from pathlib import Path

from tools.dev.plan_utils import check_approval, read_plan
from tools.governance.config import load_config, find_module_for_path


def git(*args: str) -> bytes:
    try:
        result = subprocess.run(["git", "--literal-pathspecs", *args], capture_output=True)
    except OSError as exc:
        raise RuntimeError(str(exc)) from exc
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or "Git command failed")
    return result.stdout


def names(*args: str) -> set[str]:
    return set(git(*args).decode("utf-8").split("\0")) - {""}


def unstaged_paths() -> set[str]:
    return names("diff", "--no-renames", "--name-only", "-z") | names("ls-files", "--others", "--exclude-standard", "-z")


def prior_archive(path):
    """An untracked, unchanged copy of a committed plan can remain outside the index."""
    if re.fullmatch(r"\.agent/plans/archive/[\w.-]+-\d{8}T\d{6}Z/delivery\.json", path):
        try:
            metadata = json.loads(Path(path).read_text(encoding="utf8"))
            commit = metadata["commit"]
            if set(metadata) != {"commit"}:
                return False
            archived = str(Path(path).with_name("active.json").as_posix())
            return (not Path(path).is_symlink() and not git("ls-files", "--", path)
                    and re.fullmatch(r"[0-9a-f]{40,64}", commit)
                    and json.loads(git("show", commit + ":.agent/plans/active.json"))
                    == json.loads(Path(archived).read_bytes()) and prior_archive(archived))
        except (OSError, ValueError, KeyError, RuntimeError, TypeError):
            return False
    if not re.fullmatch(r"\.agent/plans/archive/[\w.-]+-\d{8}T\d{6}Z/active\.json", path):
        return False
    if Path(path).is_symlink() or not Path(path).is_file() or git("ls-files", "--", path):
        return False
    blob = git("hash-object", "--", path).decode().strip()
    return bool(git("log", "-1", "--format=%H", "--find-object=" + blob, "HEAD", "--", ".agent/plans/active.json"))


def git_paths(staged: bool) -> list[str]:
    # Keep both sides of renames and staged edits subsequently undone in the worktree.
    paths = names("diff", "--cached", "--no-renames", "--name-only", "-z")
    if not staged:
        paths.update(unstaged_paths())
    return sorted(paths)


def path_allowed(path: str, patterns: list[str]) -> bool:
    # A single * matches just one path component. ** may match a subtree.
    def matches(parts, tokens):
        if not tokens:
            return not parts
        if tokens[0] == "**":
            return any(matches(parts[i:], tokens[1:]) for i in range(len(parts) + 1))
        return bool(parts) and fnmatch.fnmatchcase(parts[0], tokens[0]) and matches(parts[1:], tokens[1:])
    return any(matches(path.split("/"), pattern.split("/")) for pattern in patterns)


def private_receipt(path: str) -> bool:
    return path.startswith(".agent/plans/") and path.endswith("/approval.json")


def managed(paths: list[str]) -> bool:
    # Archiving an already committed task must not require a new plan.
    if not paths or all(p == ".agent/plans/active.json" or re.fullmatch(
            r"\.agent/plans/archive/[\w.-]+/(?:active|delivery)\.json", p) for p in paths):
        return False
    plan, _ = read_plan()
    if plan.get("task_id") != "NO-ACTIVE-TASK":
        return True
    return any(not (p == "README.md" or (p.startswith("docs/") and p.endswith(".md"))) for p in paths)


def check_scope(paths: list[str], staged: bool = False) -> list[str]:
    if staged and any(private_receipt(p) or p.startswith(".agent/reports/") or p == "architecture/diagrams/changes.html" for p in paths):
        return ["Do not commit approval receipts or local reports. Remove them from the index."]
    paths = [p for p in paths if not private_receipt(p)]
    if not managed(paths):
        return []
    ok, message, plan = check_approval()
    if not ok:
        return [message]
    assert plan is not None
    config = load_config()
    project = config["project"]
    roots = [str(p).replace("\\", "/").strip("/") for p in project.get("source_roots", [])]
    extensions = {str(ext).lower() for ext in [*project.get("extensions", {}), *project.get("code_extensions", [])]}
    approved = set(plan["approved_modules"])
    issues = []
    for path in paths:
        if not staged and prior_archive(path):
            continue
        if not path_allowed(path, plan["allowed_paths"]):
            issues.append(f"Changed path is outside plan.allowed_paths: {path}")
        if Path(path).suffix.lower() not in extensions or not any(
            sr in ("", ".") or path == sr or path.startswith(sr + "/") for sr in roots
        ):
            continue
        module_id = find_module_for_path(path, config["modules"])
        if not module_id:
            issues.append(f"Changed source file is not assigned to a module: {path}")
        elif "*" not in approved and module_id not in approved:
            issues.append(f"Changed module '{module_id}' was not approved: {path}")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Check approval and changed-file scope")
    parser.add_argument("--check-scope", action="store_true")
    parser.add_argument("--staged", action="store_true", help="Check staged files only")
    args = parser.parse_args()
    if args.check_scope:
        try:
            paths = git_paths(args.staged)
            issues = check_scope(paths, staged=args.staged)
        except RuntimeError as exc:
            issues = [str(exc)]
        if issues:
            print("Plan scope check failed:")
            for issue in issues:
                print("  - " + issue)
            return 1
        print(f"Plan scope check passed ({len(paths)} changed paths checked).")
        return 0
    ok, message, _plan = check_approval()
    print(("Approval check passed: " if ok else "Approval check failed: ") + message)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
