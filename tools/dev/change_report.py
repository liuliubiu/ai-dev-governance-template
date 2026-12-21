"""Compare planned features with observed Git edits. No runtime inference."""
from __future__ import annotations

import argparse
import io
from contextlib import redirect_stdout
import json
import re
from collections import defaultdict
from pathlib import Path

from tools.dev.plan_check import check_scope, git, git_paths, names, path_allowed, private_receipt
from tools.dev.plan_utils import read_plan
from tools.governance.config import find_module_for_path, load_config
from tools.governance.features import FLOW, INDEX, catalog, render


def baseline():
    if INDEX in names("ls-tree", "-r", "--name-only", "-z", "HEAD", "--", INDEX):
        return json.loads(git("show", "HEAD:" + INDEX))
    return None


def hunks(path):
    diff = git("diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", "HEAD", "--", path)
    for match in re.finditer(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff, re.M):
        a, n, b, m = [int(x or 1) for x in match.groups()]
        yield ((a, a + n - 1), (b, b + m - 1))


def analyze(paths, current, previous, untracked):
    """Match both sides so deleted parts and shifted lines survive the comparison."""
    direct, uncertain, labels = defaultdict(set), defaultdict(set), {}
    related = defaultdict(set)
    changed = set(paths)
    spans = {}
    mapped = set()
    for side, view in enumerate((previous, current)):
        if not view:
            continue
        owners = {}
        per_file = defaultdict(set)
        for feature in view["features"]:
            fid = feature["id"]
            labels[fid] = feature["name"]
            for part in feature["parts"]:
                owners[part["id"]] = fid
                per_file[part["file"]].add(fid)
        for feature in view["features"]:
            fid = feature["id"]
            for part in feature["parts"]:
                path = part["file"]
                if path not in changed:
                    continue
                mapped.add(path)
                lines = part["lines"]
                hit = (side == 1 and path in untracked) or (not lines and len(per_file[path]) == 1)
                ref = path
                if lines:
                    if path not in spans:
                        spans[path] = list(hunks(path))
                    for pair in spans[path]:
                        start, end = pair[side]
                        if max(start, lines[0]) <= min(end, lines[1]):
                            ref += f" L{max(start, lines[0])}" + ("（原）" if not side else "")
                            hit = True
                            break
                (direct if hit else uncertain)[fid].add(f"{ref} · {part['label']}")
        for link in view["links"]:
            a, b = owners[link["from"]], owners[link["to"]]
            # Sequence alone is not technical coupling.
            if a != b and link["kind"] not in FLOW:
                related[a].add((b, link["kind"]))
                related[b].add((a, link["kind"]))
    possible = defaultdict(set)
    for fid in direct:
        for other, kind in related[fid]:
            if other not in direct:
                possible[other].add(f"{labels[fid]} · {kind}")
    return labels, direct, uncertain, possible, changed - mapped


def summarize(results):
    config = load_config()
    plan, _ = read_plan()
    paths = [p for p in git_paths(False) if not private_receipt(p)]
    issues = check_scope(paths)
    current = catalog(config)
    untracked = names("ls-files", "--others", "--exclude-standard", "-z")
    labels, direct, uncertain, possible, unmapped = analyze(paths, current, baseline(), untracked)
    expected = set(plan.get("expected_features", []))
    files = plan.get("expected_files", [])
    status = {}

    def section(title, ids, evidence=None):
        print("\n## " + title)
        if not ids:
            print("- 无")
        for fid in sorted(ids):
            status[fid] = " · ".join(filter(None, (status.get(fid), title)))
            print(f"- {labels.get(fid, fid)} ({fid})")
            if evidence:
                for item in sorted(evidence[fid]):
                    print(f"  - {item}")

    print(f"# {plan['task_id']} · {plan['title']}\n{plan['summary']}")
    if "expected_features" in plan:
        section("按计划改动", expected & direct.keys(), direct)
        section("计划外命中", direct.keys() - expected, direct)
        section("预计修改但未命中", expected - direct.keys() - uncertain.keys())
    else:
        section("实际命中（旧计划无功能对照）", direct.keys(), direct)
    section("可能波及 · 相邻功能", possible.keys(), possible)
    section("待核实 · 仅文件相关", uncertain.keys() - direct.keys(), uncertain)
    modules = {find_module_for_path(p, config["modules"]) for p in paths} - {None}
    print("\n## 技术模块对照")
    print("实际改动 · " + ("、".join(sorted(modules)) or "无已登记模块"))
    approved = set(plan.get("approved_modules", []))
    if "*" not in approved:
        print("获准但未改 · " + ("、".join(sorted(approved - modules)) or "无"))
    print("\n## 文件与技术模块")
    staged = set(git_paths(True))
    unstaged = names("diff", "--no-renames", "--name-only", "-z")
    for p in paths:
        module = find_module_for_path(p, config["modules"])
        flags = [label for flag, label in (
            (p in staged, "已暂存"), (p in unstaged, "未暂存"), (p in untracked, "新增未跟踪"),
            (not Path(p).exists(), "删除或移出"), (p in unmapped, "未关联功能"),
            (files and not path_allowed(p, files), "预计文件外"), (module, module)
        ) if flag]
        print(f"- {p} · {' / '.join(flags)}")
    for pattern in files:
        if not any(path_allowed(p, [pattern]) for p in paths):
            print(f"- 预计但未改动 · {pattern}")
    print("\n## 计划中的间接影响")
    for note in plan.get("downstream_impact", []):
        print("- " + note)
    print("\n## 测试记录（由报告人提供）")
    for result in results or ["未提供执行结果"]:
        print("- " + result)
    print("\n## 请手动验收")
    for step in plan.get("manual_checks") or plan.get("acceptance_criteria", []):
        print("- [ ] " + step)
    print("\n对照 HEAD 与当前工作区。命中代码位置不代表行为已改变。相邻关系仅提示复查，未覆盖动态调用。")
    if issues:
        print("\n## 超出范围或审批无效")
        print("\n".join(issues))
    return int(bool(issues)), current, status


def report(results, html=False):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code, current, status = summarize(results)
    text = buffer.getvalue()
    print(text, end="")
    if html and not current:
        print("未登记功能，本次未生成地图。")
    if html and current:
        out = Path("architecture/diagrams/changes.html")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(current, status, text), encoding="utf-8")
        print(f"本次功能地图 · {out}")
    return code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-result", action="append", help="Observed command and result (repeatable)")
    parser.add_argument("--html", action="store_true", help="Also create a local change map")
    args = parser.parse_args()
    try:
        return report(args.test_result, args.html)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"无法生成报告 · {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
