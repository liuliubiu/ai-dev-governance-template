from __future__ import annotations

import subprocess
import sys

from tools.dev.accept_changes import verify
from tools.dev.plan_check import check_scope, git_paths, managed


def run(command: list[str], label: str) -> bool:
    print(f"\n== {label} ==")
    result = subprocess.run(command, check=False)
    return result.returncode == 0


def gate():
    paths = git_paths(True)
    issues = check_scope(paths, staged=True)
    if issues:
        raise RuntimeError("\n".join(issues))
    if managed(paths):
        verify()


def main() -> int:
    try:
        gate()
        if not run([sys.executable, "-m", "tools.dev.verify"], "Verification"):
            return 1
        gate()
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"Commit blocked: {exc}")
        return 1
    print("All pre-commit governance checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
