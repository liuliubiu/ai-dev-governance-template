from __future__ import annotations

import subprocess
from pathlib import Path

from tools.governance.config import load_config, find_module_for_path


def main() -> int:
    try:
        result = subprocess.run(["git", "diff", "--name-only", "HEAD"], capture_output=True, text=True, check=False)
    except FileNotFoundError:
        print("Git is not installed or not on PATH.")
        return 1
    if result.returncode != 0:
        print("Unable to read Git diff. Initialize Git and create an initial commit first.")
        return 1
    paths = [p.strip().replace("\\", "/") for p in result.stdout.splitlines() if p.strip()]
    config = load_config()
    modules = config["modules"]
    module_paths: dict[str, list[str]] = {}
    for path in paths:
        module_id = find_module_for_path(path, modules)
        if module_id:
            module_paths.setdefault(module_id, []).append(path)
    print("# Change report\n")
    print(f"Changed paths: {len(paths)}")
    print("\n## Modules\n")
    if module_paths:
        for module_id, changed in sorted(module_paths.items()):
            print(f"- **{module_id}**: {len(changed)} file(s)")
    else:
        print("- No changed source files mapped to registered modules.")
    print("\n## Files\n")
    for path in paths:
        print(f"- `{path}`")
    print("\nThis report lists Git changes only; it does not prove semantic impact or runtime call coverage.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
