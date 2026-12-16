from __future__ import annotations

import json
from pathlib import Path
from tools.governance.config import load_config
from tools.governance.scanner import scan_project


def main() -> int:
    root = Path.cwd()
    config = load_config(root)
    report = scan_project(config)
    output = root / "architecture" / "generated" / "dependency-report.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Scanned {report['scanned_files']} files; detected {len(report['detected_edges'])} cross-module edges.")
    if report["unmapped_source_files"]:
        print(f"Unmapped source files: {len(report['unmapped_source_files'])}")
    if report["unsupported_extensions"]:
        print("Unsupported extensions: " + ", ".join(report["unsupported_extensions"]))
    print(f"Wrote {output.relative_to(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
