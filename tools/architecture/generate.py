from __future__ import annotations

import argparse
import json

from tools.governance.config import load_config, GovernanceError
from tools.governance import features
from tools.governance.scanner import scan_project
from tools.governance.graph import hierarchy_diagram, dependencies_diagram, allowed_dependencies_diagram


def expected_outputs(config: dict, report=None) -> dict[str, str]:
    modules = config["modules"]
    if report is None:
        report = scan_project(config)
    project_name = str(config["project"].get("name", "UnnamedProject"))
    return {
        **features.outputs(config),
        "architecture/generated/dependency-report.json": json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        "architecture/diagrams/hierarchy.mmd": hierarchy_diagram(project_name, modules),
        "architecture/diagrams/dependencies.mmd": dependencies_diagram(modules, report["detected_edges"]),
        "architecture/diagrams/allowed-dependencies.mmd": allowed_dependencies_diagram(modules),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate architecture dependency report and Mermaid diagrams")
    parser.add_argument("--check", action="store_true", help="Check generated files are current without writing")
    parser.add_argument("--quiet", action="store_true", help="Reduce normal output; suitable for hooks")
    args = parser.parse_args()
    config = load_config()
    try:
        outputs = expected_outputs(config)
    except GovernanceError as exc:
        print(exc)
        return 1
    if features.HTML not in outputs:
        leftovers = [name for name in (features.HTML, features.DIAGRAM, features.INDEX)
                     if (config["root"] / name).exists()]
        if leftovers:
            print("Feature catalog missing. Restore features.yml or review obsolete outputs: " + ", ".join(leftovers))
            return 1
    stale = []
    for relative, content in outputs.items():
        path = config["root"] / relative
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(relative)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            if not args.quiet:
                print(f"Updated {relative}")
    if args.check and stale:
        print("Generated architecture files are missing or stale:")
        for item in stale:
            print(f"  - {item}")
        print("Run: python -m tools.architecture.generate")
        return 1
    if not args.quiet:
        if args.check:
            print("Generated architecture files are up to date.")
        else:
            print("Architecture diagrams and dependency report generated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
