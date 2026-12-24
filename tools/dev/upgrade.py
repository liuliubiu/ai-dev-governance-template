"""Build a read-only allowlist of installed files matching an earlier template tag."""
from __future__ import annotations

import io
import re
import subprocess
import sys
import tarfile
from pathlib import Path


def installed(root):
    marker = root / "tools/dev/__init__.py"
    if marker.is_file() and marker.resolve().is_relative_to(root):
        match = re.search(r'^__version__\s*=\s*["\x27](\d+\.\d+\.\d+)["\x27]', marker.read_text(encoding="utf8"), re.M)
        if match:
            return "v" + match[1]
    return None


def compare(target, repository, source, out, old):
    if target == repository or target == source:
        raise ValueError("禁止对模板自身执行引入。")
    found, new = installed(target), installed(source)
    if found and old and found != old:
        raise ValueError("旧版标签与目标版本不一致。")
    old = old or found
    if not old or not re.fullmatch(r"v\d+\.\d+\.\d+", old):
        raise ValueError("请核对原始模板版本，指定 --from-ref vX.Y.Z。")
    if not new or tuple(map(int, new[1:].split("."))) < tuple(map(int, old[1:].split("."))):
        raise ValueError("无法确认新版或检测到降级，已停止。")
    print(f"模板升级 {old} → {new}，只覆盖与旧标签相同的工具文件。")
    result = subprocess.run(["git", "archive", "--format=tar", "refs/tags/" + old, "--",
                             ".agent", ".githooks", "architecture/views", "architecture/decisions/README.md", "tools", "tests", "scripts", "AGENTS.md"],
                            capture_output=True, cwd=repository)
    if result.returncode:
        raise ValueError("本地模板库缺少旧标签，请使用带有该标签的完整模板仓库。")
    matches, unchanged = [], []
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as archive:
        for entry in archive:
            if not entry.isfile() or "\n" in entry.name or entry.name.startswith((".agent/plans/", ".agent/reports/")):
                continue
            path = target / entry.name
            if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(target):
                continue
            data = archive.extractfile(entry).read()
            local = path.read_bytes().replace(b"\r\n", b"\n")
            latest = source / entry.name
            if (latest.is_file() and latest.resolve().is_relative_to(source)
                    and latest.read_bytes().replace(b"\r\n", b"\n") == local):
                unchanged.append(entry.name)
            if data.replace(b"\r\n", b"\n") == local:
                matches.append(entry.name)
    out.with_name("unchanged").write_text("".join(p + "\n" for p in unchanged), encoding="utf8", newline="\n")
    out.write_text("".join(p + "\n" for p in matches), encoding="utf8", newline="\n")


if __name__ == "__main__":
    try:
        compare(*(Path(v).resolve() for v in sys.argv[1:5]), sys.argv[5])
    except (OSError, ValueError, tarfile.TarError) as exc:
        sys.exit(str(exc))
