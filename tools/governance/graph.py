from __future__ import annotations

from pathlib import Path
from typing import Any
import re


def mermaid_id(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", value)
    if not cleaned or cleaned[0].isdigit():
        cleaned = "m_" + cleaned
    return cleaned


def mermaid_label(value: str) -> str:
    return value.replace('"', "'").replace("[", "(").replace("]", ")").replace("\n", " ")


def hierarchy_diagram(project_name: str, modules: list[dict[str, Any]]) -> str:
    lines = ["flowchart TB", f'    PROJECT["{mermaid_label(project_name)}"]']
    for module in modules:
        mid = mermaid_id(str(module["id"]))
        label = mermaid_label(str(module.get("name", module["id"])))
        lines.append(f'    {mid}["{label}"]')
    known = {str(m["id"]) for m in modules}
    for module in modules:
        mid = mermaid_id(str(module["id"]))
        parent = module.get("parent")
        if parent and str(parent) in known:
            lines.append(f"    {mermaid_id(str(parent))} --> {mid}")
        else:
            lines.append(f"    PROJECT --> {mid}")
    return "\n".join(lines) + "\n"


def dependencies_diagram(modules: list[dict[str, Any]], edges: list[dict[str, Any]]) -> str:
    lines = ["flowchart LR"]
    for module in modules:
        mid = mermaid_id(str(module["id"]))
        label = mermaid_label(str(module.get("name", module["id"])))
        lines.append(f'    {mid}["{label}"]')
    for edge in edges:
        lines.append(f"    {mermaid_id(edge['from'])} --> {mermaid_id(edge['to'])}")
    if not edges:
        lines.append('    EMPTY["No cross-module static dependencies detected"]')
    return "\n".join(lines) + "\n"


def allowed_dependencies_diagram(modules: list[dict[str, Any]]) -> str:
    lines = ["flowchart LR"]
    for module in modules:
        mid = mermaid_id(str(module["id"]))
        label = mermaid_label(str(module.get("name", module["id"])))
        lines.append(f'    {mid}["{label}"]')
    count = 0
    for module in modules:
        for target in module.get("allowed_dependencies", []) or []:
            lines.append(f"    {mermaid_id(str(module['id']))} -. allowed .-> {mermaid_id(str(target))}")
            count += 1
    if not count:
        lines.append('    EMPTY["No cross-module dependencies allowed"]')
    return "\n".join(lines) + "\n"
