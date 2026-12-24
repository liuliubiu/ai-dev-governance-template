"""Worktree identity and local, atomic state. Never store a remote URL in receipts."""
import json
import os
import subprocess
import tempfile
from pathlib import Path


def output(*args, root=None):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"Git {args[0]} failed. Check branch, repository and configuration.")
    return result.stdout.decode("utf8").strip()


def identity(root=None, *, allow_detached=False):
    root = Path(root or ".").resolve()
    top = Path(output("rev-parse", "--show-toplevel", root=root)).resolve()
    if root != top:
        raise RuntimeError(f"Run from project root: {top}")
    branch = output("rev-parse", "--symbolic-full-name", "HEAD", root=root) if allow_detached else output(
        "symbolic-ref", "--quiet", "HEAD", root=root)
    return {"root": str(top),
            "git_dir": output("rev-parse", "--absolute-git-dir", root=root),
            "branch": branch}


def state_path(name):
    return Path(output("rev-parse", "--absolute-git-dir")) / ("governance-" + name + ".json")


def save(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(f.name, path)


def load(path):
    if not path.exists():
        return {}
    value = json.loads(path.read_text(encoding="utf8"))
    if not isinstance(value, dict):
        raise ValueError("Invalid state: " + path.name)
    return value
