"""Private task output paths shared by verification and map commands."""
import re
from pathlib import Path


def valid_key(key):
    return (isinstance(key, str) and re.fullmatch(r"[\w.-]+", key) and not key.endswith(".")
            and not re.match(r"^(?:aux|nul|com\d|lpt\d|prn|con)(?:\.|$)", key, re.I))


def folder(plan):
    key = plan["task_id"]
    if not valid_key(key):
        raise ValueError("Unsafe task id.")
    path = Path(".agent/reports") / key
    if path.resolve() != Path.cwd().resolve() / path:
        raise ValueError("Unsafe task report directory.")
    return path
