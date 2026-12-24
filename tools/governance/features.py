"""Language-neutral, evidence-linked feature catalog and offline views."""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path, PureWindowsPath
from typing import Any

from tools.governance.config import GovernanceError, find_module_for_path, load_yaml

CATALOG = "architecture/features.yml"
INDEX = "architecture/generated/features.json"
HTML = "architecture/diagrams/features.html"
DIAGRAM = "architecture/diagrams/features.mmd"


def require(condition, reason):
    if not condition:
        raise GovernanceError(f"{CATALOG}: {reason}")


def fields(row, *keys):
    require(isinstance(row, dict), "expected a mapping")
    for key in keys:
        require(isinstance(row.get(key), str) and row[key].strip(), f"missing text field {key} in {row.get('id', '?')}")


def safe_path(root: Path, name: str) -> Path:
    parts = name.split("/")
    require(not PureWindowsPath(name).drive and "\\" not in name and ":" not in name
            and not {"", ".", "..", ".git"}.intersection(parts), f"invalid relative path {name}")
    path = root / name
    require(path.resolve().is_relative_to(root), f"path outside repository: {name}")
    require(not sensitive(path), f"private file: {name}")
    return path


def sensitive(path: Path) -> bool:
    name = path.name.lower()
    return (name.startswith(".env") and name != ".env.example") or name in {
        "approval.json", "credentials.json", "id_rsa", "id_ed25519"
    } or path.suffix.lower() in {".key", ".pem", ".p12", ".pfx"}


def function_end(name, lines, start):
    """Only extend declaration anchors. For unsupported syntax prefer an explicit through."""
    ext = Path(name).suffix
    if ext == ".py":
        try:
            for node in ast.walk(ast.parse("\n".join(lines))):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.lineno == start:
                    return node.end_lineno
        except (SyntaxError, ValueError):
            pass
    if ext in {".go", ".js", ".ts", ".mjs"}:
        first = lines[start - 1]
        decl = r"^(\s*)(?:func\s+|(?:export\s+)?(?:async\s+)?function\s+|(?:export\s+)?(?:const|let)\s+\w+\s*=.*=>)"
        match = re.match(decl, first)
        if match and first.rstrip().endswith("{"):
            indent = match[1]
            for index, line in enumerate(lines[start:], start + 1):
                if line.strip() and not line.startswith((indent + " ", indent + "\t")):
                    return index if line.rstrip() in (indent + "}", indent + "};") else start
    return start


def location(part, lines):
    def locate(key):
        fields(part, key)
        hits = [i for i, line in enumerate(lines, 1) if part[key] in line]
        require(len(hits) == 1, f"{part['id']}: {key} must match exactly one line ({len(hits)} found)")
        return hits[0]
    start = locate("anchor")
    end = locate("through") if "through" in part else function_end(part["file"], lines, start)
    require(start <= end, f"{part['id']}: reversed range")
    return [start, end]


def catalog(config: dict) -> dict[str, Any] | None:
    root = config["root"]
    if not (root / CATALOG).exists():
        return None
    doc = load_yaml(root / CATALOG)
    items = doc.get("features")
    links = doc.get("links", [])
    require(isinstance(items, list) and items, "features must be a nonempty list")
    require(isinstance(links, list), "links must be a list")
    ids, parts, files, cache = set(), set(), set(), {}
    for item in items:
        fields(item, "id", "group", "name", "purpose")
        require(item["id"] not in ids, f"duplicate feature {item['id']}")
        ids.add(item["id"])
        require(isinstance(item.get("parts"), list) and item["parts"], f"{item['id']}: missing parts")
        for key in list(item):
            if key not in {"id", "name", "purpose", "group", "parts"}:
                del item[key]
        for part in item["parts"]:
            fields(part, "id", "role", "file", "label")
            require(part["id"] not in parts, f"duplicate part {part['id']}")
            parts.add(part["id"])
            name = part["file"]
            path = safe_path(root, name)
            require(path.is_file(), f"missing evidence file {name}")
            files.add(name)
            part["module"] = find_module_for_path(name, config["modules"])
            # Only export declared descriptions and locations, never source lines.
            if "anchor" in part or "through" in part:
                if name not in cache:
                    try:
                        cache[name] = path.read_text(encoding="utf-8-sig").splitlines()
                    except UnicodeError as exc:
                        raise GovernanceError(f"{name}: anchors require UTF-8 text") from exc
                part["lines"] = location(part, cache[name])
            else:
                part["lines"] = None
            if "whole_file" in part:
                require(type(part["whole_file"]) is bool and not part["lines"], "whole_file requires an unanchored file")
            for key in list(part):
                if key not in {"id", "role", "file", "label", "module", "lines", "symbol", "whole_file"}:
                    del part[key]
            if "symbol" in part:
                fields(part, "symbol")
    for link in links:
        fields(link, "from", "to", "kind", "evidence")
        for key in list(link):
            if key not in {"from", "to", "kind", "evidence"}:
                del link[key]
        require(link["from"] in parts and link["to"] in parts, "unknown part in link")
    inventory = doc.get("inventory", [])
    require(isinstance(inventory, list), "inventory must be a list of paths")
    ignored = set(config["project"].get("ignore_dirs", [])) | {".git", "__pycache__"}
    uncovered = set()
    for name in inventory:
        require(isinstance(name, str), "inventory path must be text")
        base = safe_path(root, name)
        require(base.exists(), f"missing inventory path {name}")
        for path in base.rglob("*") if base.is_dir() else [base]:
            rel = path.relative_to(root)
            if (not ignored.intersection(rel.parts) and path.is_file() and not sensitive(path)
                    and path.resolve().is_relative_to(root) and path.name != ".gitkeep"):
                uncovered.add(rel.as_posix())
    if "title" in doc:
        fields(doc, "title")
    return {"project": doc.get("title", config["project"].get("name", "项目")), "features": items, "links": links,
            "inventory": inventory, "uncovered": sorted(uncovered - files)}


# Only these explicit action labels carry time semantics. All other kinds
# describe use of another component or artifact, never an inferred sequence.
FORWARD = ("下一步", "通过", "可选", "分支", "并行", "汇合")
FLOW = (*FORWARD, "退回")
SUPPORT = ("安装", "部署", "验证", "测试", "启动", "检查", "触发检查", "提交前校验")


def routes(ids, links):
    """Group explicit paths by connected component and lay out forward steps.

    A shared row never implies concurrency. Only a labelled fork does.
    Backward transitions are displayed next to the step that can trigger them.
    """
    allowed = set(ids)
    neighbors = {key: set() for key in ids}
    parents = {key: set() for key in ids}
    for edge in links:
        a, b = edge["from"], edge["to"]
        if edge["kind"] not in FORWARD or a not in allowed or b not in allowed:
            continue
        neighbors[a].add(b)
        neighbors[b].add(a)
        parents[b].add(a)
    result, visited = [], set()
    for key in ids:
        if key in visited or not neighbors[key]:
            continue
        pending, group = [key], set()
        while pending:
            current = pending.pop()
            if current not in group:
                group.add(current)
                pending.extend(neighbors[current] - group)
        visited.update(group)
        rows = []
        while group:
            row = [node for node in ids if node in group and not parents[node] & group]
            if not row:
                # A loop can be explicit in older data. Do not guess its entry.
                rows = []
                break
            rows.append(row)
            group.difference_update(row)
        result.append({"rows": rows})
    return result


# Map real components to a project-wide view. Do not infer a framework from
# the list of languages the scanner happens to support.
SECTORS = (
    ("ui", "界面与交互", ("前端", "界面", "客户端")),
    ("dev", "开发与运行", ("运行时", "框架", "开发", "后端", "服务")),
    ("data", "数据库与存储", ("数据库", "存储", "缓存")),
    ("test", "测试与验证", ("测试", "验证")),
    ("deploy", "部署与接入", ("部署", "构建", "发布")),
    ("maint", "维护与运维", ("维护", "运维", "监控")),
)


def architecture_view(data):
    """Use the same file evidence as the feature view; expose coverage gaps."""
    nodes, membership = [], {}
    for key, title, roles in SECTORS:
        # Put runtimes, frameworks and databases ahead of lower-level details.
        ids = [p["id"] for role in roles for f in data["features"] for p in f["parts"] if p["role"] == role]
        membership.update(dict.fromkeys(ids, key))
        nodes.append({"id": key, "title": title, "parts": ids})
    edges = []
    for index, edge in enumerate(data["links"]):
        a, b = membership.get(edge["from"]), membership.get(edge["to"])
        if a and b and a != b and edge["kind"] not in FLOW:
            edges.append({"from": a, "to": b, "index": index})
    return {"nodes": nodes, "edges": edges}


def views(data):
    owners = {p["id"]: f["id"] for f in data["features"] for p in f["parts"]}
    cross = []
    for edge in data["links"]:
        source, target = owners[edge["from"]], owners[edge["to"]]
        if source != target and edge["kind"] in FLOW:
            cross.append({**edge, "from": source, "to": target})
    return {
        "architecture": architecture_view(data),
        "forward": FORWARD, "support": SUPPORT, "cross": cross,
        "steps": [routes([p["id"] for p in f["parts"]], data["links"]) for f in data["features"]],
    }


def diagram(data):
    """Mermaid companion: containment through groups, only temporal arrows."""
    def label(value):
        return re.sub(r'[^ \w\u4e00-\u9fff.,，。/（）()·-]', lambda m: f"#{ord(m[0])};", value)
    lines = ["flowchart TB", "    %% 实线按条件前进，虚线退回。依赖和部署请在离线网页分开查看。"]
    nodes = {}
    for i, feature in enumerate(data["features"]):
        lines.append(f'    subgraph f{i}["{label(feature["name"])}"]')
        for part in feature["parts"]:
            node = nodes[part["id"]] = f"p{len(nodes)}"
            lines.append(f'        {node}["{label(part["role"])} · {label(part["label"])}"]')
        lines.append("    end")
    for link in data["links"]:
        kind = link["kind"]
        if kind in FLOW:
            style = "-.->" if kind == "退回" else "-->"
            text = kind if kind == "下一步" else kind + " · " + link["evidence"]
            lines.append(f'    {nodes[link["from"]]} {style}|"{label(text)}"| {nodes[link["to"]]}')
    return "\n".join(lines) + "\n"


def render(data, changes=None, report=""):
    payload = json.dumps(dict(data, views=views(data), changes=changes, report=report),
                         ensure_ascii=False).replace("<", "\\u003c")
    assets = Path(__file__).resolve().parents[2] / "architecture" / "views"
    try:
        page = (assets / "map.html").read_text(encoding="utf-8")
        for token, name in (("__STYLES__", "map.css"), ("__LAYOUT__", "layout.js"), ("__APP__", "map.js")):
            page = page.replace(token, (assets / name).read_text(encoding="utf-8"))
    except OSError as exc:
        raise GovernanceError(f"Missing map assets in architecture/views: {exc}") from exc
    return page.replace("__DATA__", payload)


def outputs(config):
    data = catalog(config)
    if data is None:
        return {}
    return {HTML: render(data), DIAGRAM: diagram(data),
            INDEX: json.dumps(data, ensure_ascii=False, indent=2) + "\n"}
