from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any, Iterable

from .config import find_module_for_path, rel_posix


JS_IMPORT_RE = re.compile(
    r"(?:\bfrom\s*|\bimport\s*\(|\brequire\s*\()\s*['\"]([^'\"]+)['\"]"
)
JAVA_IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.*]+)\s*;", re.MULTILINE)
GO_IMPORT_RE = re.compile(r"^\s*import\s+(?:\w+\s+)?\"([^\"]+)\"", re.MULTILINE)
GO_BLOCK_IMPORT_RE = re.compile(r"import\s*\((.*?)\)", re.DOTALL)
CPP_INCLUDE_RE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.MULTILINE)
CS_USING_RE = re.compile(r"^\s*using\s+(?!static\b|var\b)([A-Za-z_][\w.]*)\s*;", re.MULTILINE)
RUST_MOD_RE = re.compile(r"^\s*mod\s+([A-Za-z_][\w]*)\s*;", re.MULTILINE)


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _resolve_file(base: Path, extensions: Iterable[str]) -> Path | None:
    extensions = list(extensions)
    candidates = [base] if base.suffix else [base.with_suffix(ext) for ext in extensions]
    candidates += [base / f"index{ext}" for ext in extensions]
    candidates += [base / "__init__.py"]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def _python_targets(file_path: Path, source_roots: list[Path]) -> list[tuple[Path, str]]:
    try:
        tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    except (SyntaxError, UnicodeDecodeError):
        return []
    results: list[tuple[Path, str]] = []
    for node in ast.walk(tree):
        candidates: list[tuple[str, int]] = []
        if isinstance(node, ast.Import):
            candidates.extend((alias.name, 0) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            candidates.append((node.module or "", node.level))
            if not node.module:
                candidates.extend((alias.name, node.level) for alias in node.names)
        else:
            continue
        for name, level in candidates:
            if not name and level == 0:
                continue
            for source_root in source_roots:
                if not _inside(file_path, source_root):
                    continue
                if level:
                    rel = file_path.relative_to(source_root).with_suffix("")
                    parts = list(rel.parts)
                    if parts and parts[-1] == "__init__":
                        package = parts[:-1]
                    else:
                        package = parts[:-1]
                    remove = max(level - 1, 0)
                    if remove:
                        package = package[:-remove] if remove <= len(package) else []
                    target_parts = package + ([p for p in name.split(".") if p] if name else [])
                    base = source_root.joinpath(*target_parts)
                else:
                    base = source_root.joinpath(*name.split("."))
                resolved = _resolve_file(base, [".py", ".pyi"])
                if resolved:
                    results.append((resolved, name or "."))
                    break
    return results


def _js_targets(file_path: Path, source_roots: list[Path]) -> list[tuple[Path, str]]:
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    results = []
    exts = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".json"]
    for spec in JS_IMPORT_RE.findall(content):
        if not spec.startswith("."):
            continue
        target = _resolve_file((file_path.parent / spec).resolve(), exts)
        if target:
            results.append((target, spec))
    return results


def _java_targets(file_path: Path, source_roots: list[Path]) -> list[tuple[Path, str]]:
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    results = []
    for imported in JAVA_IMPORT_RE.findall(content):
        wildcard = imported.endswith(".*")
        parts = imported.removesuffix(".*").split(".")
        for root in source_roots:
            candidate_dirs = [parts] if wildcard else [parts[:-1], parts]
            found = False
            for package_parts in candidate_dirs:
                if not package_parts:
                    continue
                target_dir = root.joinpath(*package_parts)
                if target_dir.is_dir():
                    # Import of a concrete class maps to its containing package directory.
                    for target in sorted(target_dir.glob("*.java")):
                        results.append((target.resolve(), imported))
                    found = True
                    break
            if found:
                break
    return results


def _go_targets(file_path: Path, source_roots: list[Path], module_prefix: str) -> list[tuple[Path, str]]:
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    imports = GO_IMPORT_RE.findall(content)
    for block in GO_BLOCK_IMPORT_RE.findall(content):
        imports.extend(re.findall(r'"([^"]+)"', block))
    results = []
    if not module_prefix:
        return results
    for spec in imports:
        if spec == module_prefix:
            suffix = ""
        elif spec.startswith(module_prefix.rstrip("/") + "/"):
            suffix = spec[len(module_prefix.rstrip("/")) + 1:]
        else:
            continue
        for root in source_roots:
            target_dir = (root / suffix).resolve()
            if target_dir.is_dir():
                for target in sorted(target_dir.glob("*.go")):
                    results.append((target.resolve(), spec))
                break
    return results


def _cpp_targets(file_path: Path, include_dirs: list[Path]) -> list[tuple[Path, str]]:
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    results = []
    search_dirs = [file_path.parent, *include_dirs]
    for spec in CPP_INCLUDE_RE.findall(content):
        for directory in search_dirs:
            candidate = (directory / spec).resolve()
            if candidate.is_file():
                results.append((candidate, spec))
                break
    return results


def _csharp_targets(file_path: Path, source_roots: list[Path]) -> list[tuple[Path, str]]:
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    results = []
    for namespace in CS_USING_RE.findall(content):
        for root in source_roots:
            target_dir = root.joinpath(*namespace.split("."))
            if target_dir.is_dir():
                for target in sorted(target_dir.glob("*.cs")):
                    results.append((target.resolve(), namespace))
                break
    return results


def _rust_targets(file_path: Path, source_roots: list[Path]) -> list[tuple[Path, str]]:
    # Minimal support for explicit `mod foo;` declarations. `use` and macro-driven
    # module resolution are deliberately not inferred in this first version.
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    results = []
    for name in RUST_MOD_RE.findall(content):
        candidates = [file_path.parent / f"{name}.rs", file_path.parent / name / "mod.rs"]
        for candidate in candidates:
            if candidate.is_file():
                results.append((candidate.resolve(), name))
                break
    return results


def scan_project(config: dict[str, Any]) -> dict[str, Any]:
    root: Path = config["root"]
    project = config["project"]
    modules = config["modules"]
    extensions: dict[str, str] = project.get("extensions", {})
    code_extensions = {str(ext).lower() for ext in project.get("code_extensions", [])}
    source_roots = [(root / p).resolve() for p in project.get("source_roots", []) if (root / p).exists()]
    include_dirs = [(root / p).resolve() for p in project.get("include_dirs", []) if (root / p).exists()]
    ignored = set(project.get("ignore_dirs", []))

    go_mod_file = root / project.get("go_mod_file", "go.mod")
    go_prefix = ""
    if go_mod_file.is_file():
        match = re.search(r"^module\s+([^\s]+)", go_mod_file.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)
        go_prefix = match.group(1) if match else ""

    source_files: list[Path] = []
    unsupported: set[str] = set()
    for source_root in source_roots:
        for current, dirs, names in __import__("os").walk(source_root):
            dirs[:] = [d for d in dirs if d not in ignored and not d.startswith(".")]
            for name in names:
                path = Path(current) / name
                if path.suffix.lower() in extensions or path.suffix.lower() in code_extensions:
                    source_files.append(path.resolve())
                    if path.suffix.lower() not in extensions:
                        unsupported.add(path.suffix.lower())
                elif path.suffix and path.suffix.lower() not in {".md", ".txt", ".yaml", ".yml", ".json", ".xml", ".toml", ".lock", ".map"}:
                    unsupported.add(path.suffix.lower())

    edges: dict[tuple[str, str], list[dict[str, Any]]] = {}
    unmapped: set[str] = set()
    supported_count = 0
    for file_path in sorted(set(source_files)):
        rel_file = rel_posix(file_path, root)
        source_module = find_module_for_path(rel_file, modules)
        if not source_module:
            unmapped.add(rel_file)
            continue
        language = extensions.get(file_path.suffix.lower(), "").lower()
        targets: list[tuple[Path, str]] = []
        if language == "python":
            targets = _python_targets(file_path, source_roots)
        elif language in {"javascript", "typescript"}:
            targets = _js_targets(file_path, source_roots)
        elif language == "java":
            targets = _java_targets(file_path, source_roots)
        elif language == "go":
            targets = _go_targets(file_path, source_roots, go_prefix)
        elif language == "cpp":
            targets = _cpp_targets(file_path, include_dirs)
        elif language == "csharp":
            targets = _csharp_targets(file_path, source_roots)
        elif language == "rust":
            targets = _rust_targets(file_path, source_roots)
        else:
            unsupported.add(file_path.suffix.lower())
        if language in {"python", "javascript", "typescript", "java", "go", "cpp", "csharp", "rust"}:
            supported_count += 1
        for target_path, specifier in targets:
            target_module = find_module_for_path(rel_posix(target_path, root), modules)
            if not target_module or target_module == source_module:
                continue
            key = (source_module, target_module)
            evidence = {
                "file": rel_file,
                "line": None,
                "specifier": specifier,
                "language": language,
            }
            if evidence not in edges.setdefault(key, []):
                edges[key].append(evidence)

    edge_rows = [
        {"from": source, "to": target, "kind": "static-import", "evidence": sorted(evidence, key=lambda x: (x["file"], str(x["specifier"]))) }
        for (source, target), evidence in sorted(edges.items())
    ]
    return {
        "schema_version": 1,
        "project": project.get("name", "UnnamedProject"),
        "source_roots": [rel_posix(p, root) for p in source_roots],
        "scanned_files": len(source_files),
        "analyzed_files": supported_count,
        "detected_edges": edge_rows,
        "unmapped_source_files": sorted(unmapped),
        "unsupported_extensions": sorted(unsupported),
        "notes": [
            "Static source analysis only; runtime calls, reflection, dependency injection, RPC and plugin registration may be missed.",
            "Only edges that resolve to a registered local module are reported.",
        ],
    }
