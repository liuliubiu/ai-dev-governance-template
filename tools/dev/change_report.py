"""Compare planned features with observed Git edits. No runtime inference."""
from __future__ import annotations

import argparse
import io
from contextlib import redirect_stdout
import json
import re
import time
from collections import defaultdict
from pathlib import Path

from tools.dev.plan_check import check_scope, git, git_paths, names, path_allowed, private_receipt
from tools.dev.plan_utils import plan_hash, read_plan
from tools.dev.reports import folder
from tools.dev.worktree import load, output, save, state_path
from tools.dev.plan_check import prior_archive
from tools.dev.verify import change_key
from tools.governance.config import find_module_for_path, load_config
from tools.governance.features import FLOW, INDEX, catalog, render


def baseline():
    if INDEX in names("ls-tree", "-r", "--name-only", "-z", "HEAD", "--", INDEX):
        return json.loads(git("show", "HEAD:" + INDEX))
    saved = load(state_path("catalog"))
    if saved.get("head") == output("rev-parse", "HEAD") and saved.get("plan") == plan_hash(read_plan()[1]):
        return saved.get("data")
    return None


def hunks(path):
    diff = git("diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", "HEAD", "--", path)
    for match in re.finditer(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff, re.M):
        a, n, b, m = [int(x or 1) for x in match.groups()]
        yield ((a, a + n - 1), (b, b + m - 1))


def analyze(paths, current, previous, untracked, gaps=None):
    """Intersect both sides, splitting hunks at evidence boundaries to expose partial matches."""
    direct, uncertain, labels = defaultdict(set), defaultdict(set), {}
    related = defaultdict(set)
    changed, mapped, spans = set(paths), set(), {}
    for side, view in enumerate((previous, current)):
        if not view:
            continue
        owners = {}
        per_file = defaultdict(list)
        for feature in view["features"]:
            fid = feature["id"]
            labels[fid] = feature["name"]
            for part in feature["parts"]:
                owners[part["id"]] = fid
                if part["file"] in changed:
                    per_file[part["file"]].append((fid, part))
        for path, items in per_file.items():
            mapped.add(path)
            if path not in spans:
                if path in untracked:
                    with Path(path).open("rb") as stream:
                        spans[path] = [((1, 0), (1, sum(1 for _ in stream)))]
                else:
                    spans[path] = list(hunks(path))
            single = len({fid for fid, _ in items}) == 1
            for fid, part in items:
                uncertain[fid].add(f"{path} · {part['label']}")
            for pair in spans[path]:
                start, end = pair[side]
                cuts = {start, end + 1}
                for _, part in items:
                    if part["lines"]:
                        a, b = part["lines"]
                        cuts.update(i for i in (a, b + 1) if start < i <= end)
                bounds = sorted(cuts)
                for lo, hi in zip(bounds, bounds[1:]):
                    hits = [(fid, part) for fid, part in items
                            if (part["lines"] and part["lines"][0] <= lo <= part["lines"][1])
                            or (single and part.get("whole_file"))]
                    loc = f"{path} L{lo}" + (f"–{hi-1}" if hi > lo + 1 else "") + ("（原）" if not side else "")
                    if len({fid for fid, _ in hits}) == 1:
                        for fid, part in hits:
                            direct[fid].add(f"{loc} · {part['label']}")
                    elif gaps is not None:
                        gaps.add(loc + (" · 多功能重叠" if hits else " · 缺少范围依据"))
        for link in view["links"]:
            a, b = owners[link["from"]], owners[link["to"]]
            if a != b and link["kind"] not in FLOW:
                related[a].add((b, link["kind"]))
                related[b].add((a, link["kind"]))
    possible = defaultdict(set)
    for fid in direct:
        for other, kind in related[fid]:
            if other not in direct:
                possible[other].add(f"{labels[fid]} · {kind}")
    return labels, direct, uncertain, possible, changed - mapped


def summarize(results, planned=False):
    config = load_config()
    plan, raw = read_plan()
    target = folder(plan)
    paths = [] if planned else [p for p in git_paths(False) if not private_receipt(p)]
    issues = [] if planned else check_scope(paths)
    excluded = [p for p in paths if prior_archive(p)]
    paths = sorted(set(paths) - set(excluded))
    try:
        current = catalog(config)
    except RuntimeError as exc:
        if planned:
            raise
        issues.append("当前清单无效，使用基线与文件核对 · " + str(exc))
        current = None
    previous = baseline()
    if planned and not previous and current:
        previous = current
        save(state_path("catalog"), dict(head=output("rev-parse", "HEAD"), plan=plan_hash(raw), data=current))
    untracked = names("ls-files", "--others", "--exclude-standard", "-z")
    gaps = set()
    labels, direct, uncertain, possible, unmapped = analyze(paths, current, previous, untracked, gaps)
    expected = set(plan.get("expected_features", []))
    files = plan.get("expected_files", [])
    status = {}
    before = previous or current
    graph = dict((before if planned else current) or dict(project=config["project"].get("name", "项目"),
                 features=[], links=[], inventory=[], uncovered=[]))
    graph["features"] = list(graph["features"])
    known = {f["id"] for f in graph["features"]}
    for fid in sorted((expected | direct.keys() | uncertain.keys() | possible.keys()) - known):
        graph["features"].append(dict(id=fid, name=labels.get(fid, fid), group="删除或缺少清单",
                                      purpose="当前图中无此功能，见报告中的原位置或计划。", parts=[]))
    if not before or not current:
        # No invented edges. Group file changes under known modules when possible.
        buckets = defaultdict(list)
        for path in sorted(set(paths + files)):
            buckets[find_module_for_path(path, config["modules"]) or "未登记模块"].append(path)
        for i, (name, group) in enumerate(buckets.items()):
            fid = f"@module-{i}"
            while fid in labels or fid in expected:
                fid += "_"
            labels[fid] = name
            if set(group).intersection(files) or any(path_allowed(p, files) for p in group):
                expected.add(fid)
            found = set(group).intersection(paths)
            if found:
                direct[fid].update(found)
            graph["features"].append(dict(id=fid, name=name, group="按模块和文件展示",
                purpose="缺少功能清单，仅对照路径。", parts=[
                    dict(id=f"@file-{i}-{j}", label=p, file=p, module=name, role="文件", lines=None)
                    for j, p in enumerate(group)]))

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
    print("\n预计文件 · " + ("、".join(files) or "未登记"))
    print("允许范围 · " + "、".join(plan["allowed_paths"]))
    if excluded:
        print("保留的既有计划副本 · " + "、".join(excluded))
    if not current:
        print("缺少功能清单，仅核对模块与文件，不推断功能。")
    if planned:
        section("预计修改", expected)
    elif "expected_features" in plan:
        section("按计划改动", expected & direct.keys(), direct)
        section("计划外命中", direct.keys() - expected, direct)
        section("预计修改但未命中", expected - direct.keys() - uncertain.keys())
    else:
        section("实际命中（旧计划无功能对照）", direct.keys(), direct)
    if gaps:
        print("\n## 待核实 · 未覆盖或歧义行")
        grouped = defaultdict(list)
        for gap in sorted(gaps):
            path, loc = gap.rsplit(" L", 1)
            grouped[path].append(loc)
        for path, locs in grouped.items():
            print(f"- {path} · {len(locs)} 段 · " + "、".join("L" + item for item in locs[:3])
                  + (" … 完整位置见 impact-diff.json" if len(locs) > 3 else ""))
    for fid in sorted(direct.keys() & uncertain.keys()):
        for item in sorted(uncertain[fid]):
            if not any(ref.split(" L")[0] == item.split(" · ")[0] for ref in direct[fid]):
                print(f"- 另需核实 · {item}")
    section("可能波及 · 相邻功能", possible.keys(), possible)
    section("待核实 · 仅文件相关", uncertain.keys() - direct.keys(), uncertain)
    if not planned:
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
    if not planned:
        print("\n## 本机验证")
        run = load(target / "verification.json")
        if (run.get("changes") and run["changes"] == change_key(paths) and run["plan"] == plan_hash(raw)
                and run["head"] == output("rev-parse", "HEAD")):
            print(run["tier"], run["reason"], "· 最近一次执行，提交前需重新核验")
            for row in run["checks"]:
                print("-", row["name"], row["status"], row["seconds"], "秒", row["reason"])
        else:
            print("当前计划、基线和改动没有匹配的执行记录，需重新验证")
        for result in results or []:
            print("- 补充记录 · " + result)
    print("\n## 请手动验收")
    for step in plan.get("manual_checks") or plan.get("acceptance_criteria", []):
        print("- [ ] " + step)
    if not planned:
        print("\n对照 HEAD 与当前工作区。命中代码位置不代表行为已改变。相邻关系仅提示复查，未覆盖动态调用。")
    if issues:
        print("\n## 超出范围或审批无效")
        print("\n".join(issues))
    impact = dict(task=plan["task_id"], plan=plan_hash(raw), changes=change_key(paths),
                  head=output("rev-parse", "HEAD"), planned=sorted(expected), actual=sorted(direct),
                  matched=sorted(expected & direct.keys()), unexpected=sorted(direct.keys() - expected),
                  untouched=sorted(expected - direct.keys() - uncertain.keys()),
                  uncertain=sorted(uncertain.keys() - direct.keys()), indirect=sorted(possible),
                  evidence={k: sorted(v) for k, v in direct.items()}, gaps=sorted(gaps),
                  files=paths, expected_files=files, allowed_paths=plan["allowed_paths"],
                  outside_expected=[p for p in paths if files and not path_allowed(p, files)],
                  issues=issues, unmapped=sorted(unmapped), excluded=excluded, preview=planned,
                  compared="expected_features" in plan)
    graph["impact"] = impact
    return int(bool(issues)), graph, status


def report(results, html=False, planned=False, brief=False):
    start = time.perf_counter()
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code, graph, status = summarize(results, planned)
    text = buffer.getvalue()
    info = graph["impact"]
    if not brief:
        print(text, end="")
    else:
        print(info["task"], " · ".join(f"{label} {len(info[key])}" for label, key in (
            [("预计", "planned")] if planned else [("如期", "matched"), ("计划外", "unexpected"),
            ("未动", "untouched"), ("待核实", "uncertain"), ("间接", "indirect"),
            ("待核实行段", "gaps"), ("未归类文件", "unmapped")])))
        for issue in info["issues"]:
            print(issue)
    if html:
        target = folder({"task_id": info["task"]})
        name = "planned-impact" if planned else "impact-diff"
        page = render(graph, status, text)
        save(target / (name + ".json"), info)
        (target / ("plan.md" if planned else "report.md")).write_text(text, encoding="utf8")
        out = target / (name + ".html")
        out.write_text(page, encoding="utf8")
        if not planned:
            compat = Path("architecture/diagrams/changes.html")
            compat.parent.mkdir(parents=True, exist_ok=True)
            compat.write_text(page, encoding="utf8")
        print(f"任务地图 · {out} · {time.perf_counter()-start:.2f}s")
    return code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-result", action="append")
    parser.add_argument("--html", action="store_true")
    parser.add_argument("--planned", action="store_true")
    parser.add_argument("--brief", action="store_true")
    args = parser.parse_args()
    try:
        return report(args.test_result, args.html, args.planned, args.brief)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"无法生成报告 · {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
