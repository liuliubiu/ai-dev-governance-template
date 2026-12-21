from __future__ import annotations

import subprocess
import sys

from tools.dev.accept_changes import verify
from tools.dev.plan_check import git_paths, managed


def run(command: list[str], label: str) -> bool:
    print(f"\n== {label} ==")
    result = subprocess.run(command, check=False)
    return result.returncode == 0


def has_staged_changes() -> bool:
    result = subprocess.run(["git", "diff", "--cached", "--quiet"], check=False)
    return result.returncode != 0


def main() -> int:
    try:
        in_git = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True).returncode == 0
    except FileNotFoundError:
        in_git = False
    if not in_git:
        print("Not inside a Git working tree; run this script manually for non-Git checks.")
    commands = [
        ([sys.executable, "-m", "tools.architecture.validate"], "Architecture validation"),
        ([sys.executable, "-m", "tools.architecture.generate", "--check"], "Generated architecture files"),
        ([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], "Template tests"),
    ]
    for command, label in commands:
        if not run(command, label):
            return 1
    if in_git and has_staged_changes():
        if not run([sys.executable, "-m", "tools.dev.plan_check", "--check-scope", "--staged"], "Approved plan and staged-file scope"):
            return 1
        try:
            if managed(git_paths(True)):
                verify()
        except (RuntimeError, ValueError, OSError) as exc:
            print(f"Commit blocked: {exc}")
            return 1
    print("\nAll pre-commit governance checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
