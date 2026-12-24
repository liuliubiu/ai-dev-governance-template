from __future__ import annotations

import argparse
import os
import subprocess

from tools.dev import __version__
from tools.dev.worktree import output
from pathlib import Path

OK = "[ok]  "
FAIL = "[FAIL]"

HOOK_MARKER = "ai-dev-governance-hook"


def _check_hooks_path(root: Path) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            ["git", "config", "--get", "core.hooksPath"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        value = result.stdout.strip()
    except FileNotFoundError:
        return False, "未找到 git，无法检查 core.hooksPath"
    if value == ".githooks":
        return True, "core.hooksPath = .githooks"
    if value:
        return False, f"core.hooksPath = {value}，请先合并现有钩子。"
    return False, "core.hooksPath 未设置，检查现有钩子后运行 python -m tools.dev.doctor --enable-hooks"


def hooks(root, enable=False):
    for name in ("pre-commit", "pre-push"):
        hook = root / ".githooks" / name
        regular = hook.is_file() and not hook.is_symlink() and not hook.parent.is_symlink()
        content = hook.read_text(encoding="utf8", errors="replace") if regular else ""
        ok = HOOK_MARKER in content and "tools.dev." + name.replace("-", "_") in content
        if enable and ok:
            hook.chmod(hook.stat().st_mode | 0o111)
        yield ok and os.access(hook, os.X_OK), str(hook) + " · 治理标记与执行权限"


def enable_hooks(root):
    if Path(output("rev-parse", "--show-toplevel")).resolve() != root:
        raise RuntimeError("请从项目根目录启用。")
    configured = subprocess.run(["git", "config", "--get", "core.hooksPath"], capture_output=True)
    if configured.returncode == 0:
        if configured.stdout.strip() != b".githooks":
            raise RuntimeError("请先合并原 core.hooksPath。")
    elif configured.returncode == 1:
        default = Path(output("rev-parse", "--path-format=absolute", "--git-path", "hooks"))
        if any(p.is_file() and not p.name.endswith(".sample") and os.access(p, os.X_OK) for p in default.glob("*")):
            raise RuntimeError("请先合并原 Git 钩子。")
    else:
        raise RuntimeError("无法核实 Git 配置。")
    if (root / ".githooks").is_symlink() or not all(ok for ok, _ in hooks(root, enable=True)):
        raise RuntimeError("请先安装两项治理钩子并保留原钩子。")
    output("config", "--local", "core.hooksPath", ".githooks")
    print("已配置 .githooks。请运行 doctor 核实各工作树。")


def worktrees(root):
    for field in output("worktree", "list", "--porcelain", "-z", root=root).split("\0"):
        if not field.startswith("worktree "):
            continue
        path = Path(field[9:]).resolve()
        if path == root:
            continue
        if not path.is_dir():
            yield False, f"{path} · 工作树不可用，请检查 git worktree list"
            continue
        ok, msg = _check_hooks_path(path)
        yield ok, f"{path} · {msg}"
        yield from hooks(path)
        marker = path / "tools/dev/__init__.py"
        if marker.is_file():
            yield f'__version__ = "{__version__}"' in marker.read_text(encoding="utf8"), f"{path} · 版本 v{__version__}"
        required = (".agent/PROTOCOL.md", "tools/dev/__init__.py", "tools/dev/pre_commit.py", "tools/dev/pre_push.py",
                    ".agent/plans/active.json", "architecture/project.yml")
        missing = [p for p in required if not (path / p).is_file()]
        yield not missing, f"{path} · 逐树安装并运行 doctor，缺失 " + (", ".join(missing) or "无")


def _check_architecture(root: Path) -> list[tuple[bool, str]]:
    results: list[tuple[bool, str]] = []
    try:
        from tools.architecture.generate import expected_outputs
        from tools.architecture.validate import validate
        from tools.governance.config import load_config
        from tools.governance.scanner import scan_project

        config = load_config(root)
        report = scan_project(config)
        issues = validate(config, report)
        if issues:
            results.append((False, "architecture.validate 失败：\n    - " + "\n    - ".join(issues)))
        else:
            results.append((
                True,
                f"architecture.validate 通过（{len(config['modules'])} 模块，"
                f"{report['scanned_files']} 文件，{len(report['detected_edges'])} 依赖边）",
            ))
        outputs = expected_outputs(config, report)
        stale = [
            rel for rel, content in outputs.items()
            if not (root / rel).is_file() or (root / rel).read_text(encoding="utf-8") != content
        ]
        if stale:
            results.append((False, "生成物缺失或过期：" + ", ".join(stale)
                            + "（运行: python -m tools.architecture.generate）"))
        else:
            results.append((True, "architecture 生成物是最新的（等价于 generate --check）"))
    except Exception as exc:  # noqa: BLE001 - doctor must report, not crash
        results.append((False, f"architecture 检查失败：{exc}"))
    return results


def run_doctor(root: Path | None = None) -> list[tuple[bool, str]]:
    root = (root or Path.cwd()).resolve()
    results: list[tuple[bool, str]] = []
    results.append(_check_hooks_path(root))
    results.extend(hooks(root))
    try:
        results.extend(worktrees(root))
    except (RuntimeError, OSError) as exc:
        results.append((False, str(exc)))

    try:
        import yaml  # noqa: F401
        results.append((True, f"PyYAML 可用（{yaml.__version__}）"))
        yaml_ok = True
    except Exception as exc:  # noqa: BLE001
        results.append((False, f'PyYAML 不可用：{exc}（pip install "PyYAML>=6.0,<7.0"）'))
        yaml_ok = False

    if yaml_ok:
        results.extend(_check_architecture(root))
    else:
        results.append((False, "跳过 architecture 校验（缺 PyYAML）"))
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--enable-hooks", action="store_true")
    if parser.parse_args().enable_hooks:
        try:
            enable_hooks(Path.cwd().resolve())
            return 0
        except (RuntimeError, OSError) as exc:
            print(exc)
            return 1
    print(f"模板 v{__version__}")
    results = run_doctor(Path.cwd())
    failed = 0
    for ok, message in results:
        print(f"{OK if ok else FAIL} {message}")
        failed += 0 if ok else 1
    print()
    if failed:
        print(f"Doctor 发现 {failed} 项问题。")
        return 1
    print("Doctor 全部通过：治理门禁已接通。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
