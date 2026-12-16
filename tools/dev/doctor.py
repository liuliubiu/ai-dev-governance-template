from __future__ import annotations

import subprocess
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
        return False, f"core.hooksPath = {value}（应为 .githooks；运行: git config core.hooksPath .githooks）"
    return False, "core.hooksPath 未设置（运行: git config core.hooksPath .githooks）"


def _check_hook_file(root: Path) -> tuple[bool, str]:
    hook = root / ".githooks" / "pre-commit"
    if not hook.is_file():
        return False, "缺少 .githooks/pre-commit（重新引入模板或手动恢复）"
    text = hook.read_text(encoding="utf-8", errors="replace")
    if HOOK_MARKER not in text:
        return False, ".githooks/pre-commit 不是治理钩子版本（未含标记 ai-dev-governance-hook）"
    return True, ".githooks/pre-commit 已安装（含治理标记）"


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
        outputs = expected_outputs(config)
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
    results.append(_check_hook_file(root))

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
