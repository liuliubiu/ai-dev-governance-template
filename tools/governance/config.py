from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml


class GovernanceError(RuntimeError):
    """Raised for invalid governance configuration or project state."""


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise GovernanceError(f"Required configuration file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise GovernanceError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise GovernanceError(f"YAML root must be a mapping: {path}")
    return data


def project_root() -> Path:
    # All supported commands are intended to run from the repository root.
    return Path.cwd().resolve()


def load_config(root: Path | None = None) -> dict[str, Any]:
    root = (root or project_root()).resolve()
    project_doc = load_yaml(root / "architecture" / "project.yml")
    modules_doc = load_yaml(root / "architecture" / "modules.yml")
    constraints_doc = load_yaml(root / "architecture" / "constraints.yml")

    project = project_doc.get("project", {})
    modules = modules_doc.get("modules", [])
    validation = constraints_doc.get("validation", {})
    if not isinstance(project, dict):
        raise GovernanceError("architecture/project.yml: project must be a mapping")
    if not isinstance(modules, list):
        raise GovernanceError("architecture/modules.yml: modules must be a list")
    if not isinstance(validation, dict):
        raise GovernanceError("architecture/constraints.yml: validation must be a mapping")

    normalized_modules = []
    for item in modules:
        if not isinstance(item, dict):
            raise GovernanceError("Each modules.yml entry must be a mapping")
        normalized_modules.append(item)

    return {
        "root": root,
        "project": project,
        "modules": normalized_modules,
        "validation": validation,
        "rules": constraints_doc.get("rules", []),
    }


def rel_posix(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def module_path(module: dict[str, Any]) -> str:
    return str(module.get("path", "")).replace("\\", "/").strip("/")


def find_module_for_path(relative_path: str, modules: list[dict[str, Any]]) -> str | None:
    rel = relative_path.replace("\\", "/").strip("/")
    matches: list[tuple[int, str]] = []
    for module in modules:
        path = module_path(module)
        if path and (rel == path or rel.startswith(path + "/")):
            matches.append((len(Path(path).parts), str(module.get("id"))))
    return max(matches)[1] if matches else None
