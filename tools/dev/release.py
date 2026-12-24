"""Read release policy and version from the reviewed Git tree, never a project's VERSION alone."""
import re

from tools.dev.worktree import output

POLICY = ".agent/release.yml"


def present(tree, path):
    return bool(output("ls-tree", "--name-only", tree, "--", path))


def version(tree):
    value = output("show", f"{tree}:VERSION")
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", value):
        raise ValueError("VERSION 需要形如 2.2.0 的版本号。")
    return tuple(map(int, value.split(".")))


def required_tag(tree, base):
    if not present(tree, POLICY):
        if base and present(base, POLICY):
            raise RuntimeError("不能在发布时移除模板发布策略。")
        return None
    if "policy: template-version" not in output("show", f"{tree}:{POLICY}").splitlines():
        raise ValueError("未知发布策略。")
    current = version(tree)
    if base and present(base, "VERSION") and current <= version(base):
        raise ValueError("模板发版必须先提高 VERSION 并同步版本文件。")
    number = ".".join(map(str, current))
    for path, line in (
        ("tools/dev/__init__.py", f'__version__ = "{number}"'),
        ("pyproject.toml", f'version = "{number}"'),
        ("scripts/adopt.sh", f'REF="v{number}"'),
        ("CHANGELOG.md", f"## v{number}"),
    ):
        if line not in output("show", f"{tree}:{path}").splitlines():
            raise ValueError(f"版本与 VERSION 不一致 · {path}")
    return f"refs/tags/v{number}"


def head_tag():
    parents = output("show", "-s", "--format=%P", "HEAD").split()
    return required_tag("HEAD", parents[0] if parents else None)


def check_refs(tag, refs):
    if tag and (len(refs) != 2 or tag not in refs or sum(r.startswith("refs/heads/") for r in refs) != 1):
        raise RuntimeError(f"模板发布必须同时推送一个分支和 {tag}。")


def tag_object(ref):
    if not output("tag", "--list", ref.removeprefix("refs/tags/")):
        return None
    return output("rev-parse", "--verify", ref)
