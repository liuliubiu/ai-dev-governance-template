from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
from typing import Any

from tools.governance.config import load_config, module_path, GovernanceError
from tools.governance.features import catalog
from tools.governance.scanner import scan_project


def _cycle_nodes(graph: dict[str, set[str]]) -> list[list[str]]:
    visiting: list[str] = []
    visited: set[str] = set()
    cycles: list[list[str]] = []

    def visit(node: str) -> None:
        if node in visiting:
            start = visiting.index(node)
            cycle = visiting[start:] + [node]
            if cycle not in cycles:
                cycles.append(cycle)
            return
        if node in visited:
            return
        visiting.append(node)
        for neighbor in sorted(graph.get(node, set())):
            visit(neighbor)
        visiting.pop()
        visited.add(node)

    for node in sorted(graph):
        visit(node)
    return cycles


def validate(config: dict[str, Any], report: dict[str, Any] | None = None) -> list[str]:
    root = config["root"]
    modules = config["modules"]
    validation = config["validation"]
    issues: list[str] = []
    try:
        catalog(config)
    except GovernanceError as exc:
        issues.append(str(exc))
    by_id: dict[str, dict[str, Any]] = {}

    for index, module in enumerate(modules):
        module_id = str(module.get("id", "")).strip()
        if not module_id:
            issues.append(f"Module entry #{index + 1} is missing id")
            continue
        if module_id in by_id:
            issues.append(f"Duplicate module id: {module_id}")
        by_id[module_id] = module
        path = module_path(module)
        if not path:
            issues.append(f"Module {module_id} is missing path")
        elif validation.get("fail_on_missing_module_paths", True) and not (root / path).exists():
            issues.append(f"Module path does not exist: {module_id} -> {path}")
        if not module.get("responsibility"):
            issues.append(f"Module {module_id} is missing responsibility")

    for module_id, module in by_id.items():
        parent = module.get("parent")
        if parent is not None and str(parent) not in by_id:
            issues.append(f"Module {module_id} references unknown parent: {parent}")
        for dep in (module.get("allowed_dependencies", []) or []) + (module.get("forbidden_dependencies", []) or []):
            if str(dep) not in by_id:
                issues.append(f"Module {module_id} references unknown dependency: {dep}")
        if module_id in (module.get("allowed_dependencies", []) or []):
            issues.append(f"Module {module_id} cannot allow itself as a dependency")

    # Check containment cycles separately from dependency cycles.
    parent_graph: dict[str, set[str]] = {module_id: set() for module_id in by_id}
    for module_id, module in by_id.items():
        parent = module.get("parent")
        if parent and str(parent) in by_id:
            parent_graph[module_id].add(str(parent))
    for cycle in _cycle_nodes(parent_graph):
        issues.append("Parent/child containment cycle: " + " -> ".join(cycle))

    if report is None:
        report = scan_project(config)

    if validation.get("fail_on_unmapped_source_files", True):
        for path in report.get("unmapped_source_files", []):
            issues.append(f"Source file is not owned by a registered module: {path}")

    if validation.get("fail_on_unsupported_languages", False):
        for extension in report.get("unsupported_extensions", []):
            issues.append(f"Unsupported source extension: {extension}")

    dependency_graph: dict[str, set[str]] = {module_id: set() for module_id in by_id}
    for edge in report.get("detected_edges", []):
        source, target = edge["from"], edge["to"]
        dependency_graph.setdefault(source, set()).add(target)
        source_module = by_id.get(source, {})
        allowed = set(str(x) for x in (source_module.get("allowed_dependencies", []) or []))
        forbidden = set(str(x) for x in (source_module.get("forbidden_dependencies", []) or []))
        if target in forbidden:
            evidence = edge.get("evidence", [{}])[0].get("file", "unknown file")
            issues.append(f"Forbidden dependency: {source} -> {target} (evidence: {evidence})")
        elif validation.get("enforce_allowed_dependencies", True) and target not in allowed:
            evidence = edge.get("evidence", [{}])[0].get("file", "unknown file")
            issues.append(f"Undeclared dependency: {source} -> {target} (evidence: {evidence}); add it to allowed_dependencies only after design review")

    if validation.get("forbid_cycles", True):
        for cycle in _cycle_nodes(dependency_graph):
            issues.append("Circular module dependency: " + " -> ".join(cycle))

    # Optional declarative rules: {from: module_id, forbidden: [module_id, ...]}.
    for rule in config.get("rules", []) or []:
        if not isinstance(rule, dict):
            continue
        source = str(rule.get("from", ""))
        forbidden = set(str(x) for x in (rule.get("forbidden", []) or []))
        for target in dependency_graph.get(source, set()) & forbidden:
            issues.append(f"Rule {rule.get('id', '<unnamed>')} violated: {source} -> {target}")

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate module registry and static dependencies")
    parser.add_argument("--json", action="store_true", help="Print issues as JSON")
    args = parser.parse_args()
    config = load_config()
    report = scan_project(config)
    issues = validate(config, report)
    if args.json:
        import json
        print(json.dumps({"ok": not issues, "issues": issues}, ensure_ascii=False, indent=2))
    elif issues:
        print("Architecture validation failed:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("Architecture validation passed.")
        print(f"Modules: {len(config['modules'])}; scanned files: {report['scanned_files']}; static edges: {len(report['detected_edges'])}")
        if report.get("unsupported_extensions"):
            print("Note: unsupported source extensions were not analyzed: " + ", ".join(report["unsupported_extensions"]))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
