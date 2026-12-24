"""Impact-based local checks. Cache successful, opted-in tests only."""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

from tools.architecture.generate import expected_outputs
from tools.architecture.validate import validate
from tools.dev.plan_check import git_paths, names, path_allowed, prior_archive, private_receipt
from tools.dev.plan_utils import read_plan
from tools.dev.reports import folder
from tools.dev.worktree import identity, load, output, save, state_path
from tools.governance.config import load_config, load_yaml
from tools.governance.features import HTML, INDEX, DIAGRAM
from tools.governance.scanner import scan_project

CONFIG = Path("architecture/verification.yml")
TIERS = ("T1", "T2", "T3")


def policy():
    doc = load_yaml(CONFIG) if CONFIG.exists() else {}
    rows = doc.get("checks", [])
    if not isinstance(rows, list):
        raise ValueError("checks must be a list")
    if not isinstance(doc.get("full_on", []), list) or not all(isinstance(p, str) for p in doc.get("full_on", [])):
        raise ValueError("full_on must be a list of patterns")
    seen = {"架构与生成一致性", "治理测试", "治理测试及完整 unittest"}
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get("name"), str)
                or not row["name"] or row["name"] in seen or row.get("min_tier", "T1") not in TIERS):
            raise ValueError("Invalid check name or tier")
        seen.add(row["name"])
        for key in ("argv", "files", "features", "env", "inputs"):
            values = row.get(key, [])
            if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
                raise ValueError(f"{key} must be a string list")
        if not row.get("argv") or row.get("timeout", 300) <= 0:
            raise ValueError("Each check requires argv and a positive timeout")
        if row.get("cache_seconds", 0) and not (row.get("inputs") and "env" in row):
            raise ValueError("Cached checks must declare inputs and env")
    return doc


def selection(plan, paths, data, doc, requested=None):
    tier = plan.get("test_tier", "T3")
    if tier not in TIERS:
        raise ValueError("Unknown test tier")
    reason = "计划等级" if plan.get("test_tier") else "旧计划或无计划，保守全检"
    if requested and requested > tier:
        tier, reason = requested, "命令行加严"
    critical = [CONFIG.as_posix(), "tools/dev/**", "tools/governance/**", "tools/architecture/**",
                "tests/test_workflow.py", "tests/test_governance.py", "tests/test_features.py",
                ".githooks/**", "scripts/adopt.sh", "**/migrations/**"]
    if any(path_allowed(p, doc.get("full_on", []) + critical) for p in paths):
        tier, reason = "T3", "高风险路径"
    impacted = set(plan.get("expected_features", []))
    for f in (data or {}).get("features", []):
        if any(p["file"] in paths for p in f["parts"]):
            impacted.add(f["id"])
    checks = []
    for row in doc.get("checks", []):
        if tier == "T3":
            why = "全量回归"
        elif tier < row.get("min_tier", "T1"):
            why = "跳过 · 等级不足"
        elif not (row.get("files") or row.get("features")):
            why = "通用检查"
        elif any(path_allowed(p, row.get("files", [])) for p in paths):
            why = "路径相关"
        elif impacted.intersection(row.get("features", [])):
            why = "功能相关"
        elif row.get("features") and not data:
            why = "无功能清单，保守执行"
        else:
            why = "跳过 · 范围无关"
        checks.append((row, why))
    return tier, reason, checks


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def fingerprint(row, context):
    """Hash working bytes, not timestamps or the staging state. Unknown inputs disable reuse."""
    files = names("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    for pattern in ["tools/**/*.py", "tests/**/*.py", "architecture/views/*",
                    "architecture/*.yml", ".agent/plans/active.json", ".githooks/*", "scripts/*",
                    *row.get("inputs", [])]:
        if ".." in Path(pattern).parts or Path(pattern).is_absolute():
            raise ValueError("Cache inputs must stay inside the project")
        matches = [p for p in Path(".").glob(pattern) if p.is_file()]
        if not matches and pattern in row.get("inputs", []):
            return None
        files.update(p.as_posix() for p in matches)
    h = hashlib.sha256()
    for name in sorted(files):
        if private_receipt(name) or name.startswith(".agent/reports/") or name == "architecture/diagrams/changes.html":
            continue
        path = Path(name)
        if path.is_symlink() or path.is_dir():
            return None
        h.update(name.encode() + b"\0")
        if path.exists():
            stat = path.stat()
            h.update(f"{stat.st_mode}:{stat.st_size}:".encode())
            with path.open("rb") as stream:
                while block := stream.read(131072):
                    h.update(block)
        else:
            h.update(b"missing")
    exe = shutil.which(row["argv"][0])
    if not exe:
        return None
    stamp = Path(exe).stat()
    env = {k: os.getenv(k) for k in ["PATH", "VIRTUAL_ENV", "PYTHONPATH", "LANG", "PYTHONUTF8",
                                      "PYTHONHOME", "TZ", *row.get("env", [])]}
    return digest([context, row, h.hexdigest(), env, exe, stamp.st_size, stamp.st_mtime_ns])


def execute(row, context, baseline, fresh=False, verbose=False):
    started = time.perf_counter()
    name = row["name"]
    ttl = min(row.get("cache_seconds", 0), 3600)
    command = row["argv"].copy()
    if command[0] == "python":
        command[0] = sys.executable
    row = dict(row, argv=command)
    key = fingerprint(row, context) if ttl > 0 else None
    path = state_path("checks")
    cache = load(path) if key else {}
    entry = cache.get(name, {})
    test_id = digest([command, context["environment"], {k: os.getenv(k) for k in row.get("env", [])}])
    previous = baseline.get("failures", {}).get(name, {})
    old = previous.get("signature") if previous.get("test") == test_id else None
    result = dict(name=name, test=test_id)
    if old:
        result["baseline"] = baseline["head"]
    if key and not fresh and key == entry.get("key") and 0 <= time.time() - entry["time"] < ttl:
        result.update(status="复用通过", saved_seconds=entry["seconds"])
        if entry.get("count") is not None:
            result["count"] = entry["count"]
    else:
        if name in cache:
            del cache[name]
            save(path, cache)
        try:
            proc = subprocess.run(command, timeout=row.get("timeout", 300), stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if verbose:
                print(proc.stdout.decode("utf8", "replace")[-3000:])
            summary = re.search(rb"Ran (\d+) tests? in ", proc.stdout)
            if summary:
                result["count"] = int(summary[1])
            if proc.returncode:
                text = proc.stdout.decode("utf8", "replace")
                text = re.sub(r"Ran (\d+) tests? in [\d.]+s", r"Ran \1 tests", text)
                signature = digest([proc.returncode, text])
                result.update(status="已知失败" if old == signature else "新增或未建基线失败",
                              signature=signature, exit=proc.returncode)
            else:
                result["status"] = "已修复" if old else "通过"
                if key and fingerprint(row, context) == key:
                    cache[name] = dict(key=key, time=time.time(), count=result.get("count"),
                                       seconds=round(time.perf_counter()-started, 3))
                    save(path, cache)
        except (OSError, subprocess.TimeoutExpired) as exc:
            result.update(status="环境未执行或超时", error=type(exc).__name__)
    return dict(result, seconds=round(time.perf_counter() - started, 3))


def change_key(paths):
    """Identify the exact working changes shown beside the last test run."""
    h = hashlib.sha256()
    for name in sorted(paths):
        path = Path(name)
        if path.is_symlink() or path.is_dir():
            return None
        h.update(name.encode() + b"\0")
        if not path.exists():
            h.update(b"deleted")
            continue
        h.update(str(path.stat().st_size).encode() + b"\0")
        with path.open("rb") as stream:
            while block := stream.read(131072):
                h.update(block)
    return h.hexdigest()


def run(requested=None, fresh=False, record=False, verbose=False):
    start = time.perf_counter()
    plan, raw = read_plan()
    target = folder(plan)
    paths = [p for p in git_paths(False) if not private_receipt(p) and not prior_archive(p)]
    if record and paths:
        raise ValueError("Record a baseline on a clean checkout only")
    before = change_key(paths)
    doc = policy()
    config = load_config()
    scan = scan_project(config)
    issues = validate(config, scan)
    data = None
    if not issues:
        outputs = expected_outputs(config, scan)
        issues += ["过期 " + f for f, text in outputs.items()
                   if not Path(f).is_file() or Path(f).read_text(encoding="utf8") != text]
        if INDEX in outputs:
            data = json.loads(outputs[INDEX])
        else:
            issues += ["缺清单 " + f for f in (INDEX, HTML, DIAGRAM) if Path(f).exists()]
    tier, why, checks = selection(plan, paths, data, doc, "T3" if record else requested)
    print(tier, why, "·", len(paths), "条路径")
    if not any(not why.startswith("跳过") for _, why in checks) and tier != "T3":
        print("未配置项目专项测试，请根据计划另行验证业务。")
    results = [dict(name="架构与生成一致性", status="失败" if issues else "通过",
                    reason="必检", seconds=round(time.perf_counter()-start, 3))]
    for issue in issues[:8]:
        print(issue)
    environment = dict(python=sys.version.split()[0], os=platform.platform(), yaml=yaml.__version__,
                       git=output("--version"))
    context = dict(worktree=identity(allow_detached=True), head=output("rev-parse", "HEAD"), tier=tier,
                   plan=hashlib.sha256(raw).hexdigest(), environment=environment)
    baseline_path = state_path("baseline")
    baseline = load(baseline_path)
    suite = dict(name="治理测试", argv=[sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                 cache_seconds=doc.get("governance_cache_seconds", 0))
    # A full unittest discovery already covers the template's targeted unittest checks.
    if tier == "T3":
        for i, (row, reason) in enumerate(checks):
            args = row["argv"]
            if (args[:7] == ["python", "-m", "unittest", "discover", "-s", "tests", "-p"]
                    and len(args) == 8 and re.fullmatch(r"test_\w+\.py", args[-1])
                    and (Path("tests") / args[-1]).is_file()):
                checks[i] = (row, "跳过 · 已并入全量 unittest")
    if tier != "T3" and CONFIG.exists():
        # Do not discover unrelated project suites or spawn nested Git repositories on a UI edit.
        if not Path("tests/test_governance.py").is_file():
            raise RuntimeError("Missing governance smoke tests")
        suite["argv"].extend(["-p", "test_governance.py"])
    if tier == "T3" or not CONFIG.exists():
        known = {"tests/test_governance.py", "tests/test_features.py", "tests/test_workflow.py"}
        if any(p.as_posix() not in known for p in Path("tests").rglob("test*.py")):
            # Unconfigured application tests may depend on external services.
            suite["cache_seconds"] = 0
        suite["name"] = "治理测试及完整 unittest"
    for row, reason in [(suite, "必检"), *checks]:
        if reason.startswith("跳过"):
            result = dict(name=row["name"], status="跳过", seconds=0)
            reason = reason.removeprefix("跳过 · ")
        else:
            result = execute(row, context, baseline, fresh or record, verbose)
        results.append(dict(result, reason=reason))
    for r in results:
        print(f'{r["name"]} · {r["status"]} · {r["reason"]} · {r["seconds"]:.3f}s',
              f'{r["count"]} tests' if "count" in r else "", r.get("signature", "")[:12])
    if record:
        failures = {r["name"]: r for r in results if "signature" in r}
        if issues or any("error" in r for r in results) or git_paths(False) or output("rev-parse", "HEAD") != context["head"]:
            raise RuntimeError("Baseline not saved. Verify environment and clean checkout.")
        save(baseline_path, dict(failures=failures, head=context["head"]))
    ok = all(r["status"] in {"通过", "复用通过", "已修复", "跳过"} for r in results)
    total = round(time.perf_counter()-start, 3)
    save(target / "verification.json", dict(tier=tier, changes=before, reason=why, head=context["head"], plan=context["plan"],
                                           environment=environment, checks=results, passed=ok))
    save(target / "timing.json", dict(total_seconds=total, checks={r["name"]: r["seconds"] for r in results},
                                      reused_seconds=sum(r.get("saved_seconds", 0) for r in results)))
    print(f"总用时 {total:.3f}s", "· 检查失败，--verbose 在本机查看末尾输出" if not ok else "")
    return int(not ok)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tier", choices=TIERS)
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--record-baseline", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    try:
        return run(args.tier, args.fresh, args.record_baseline, args.verbose)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        print("验证未完成", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
