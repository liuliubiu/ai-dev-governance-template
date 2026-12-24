"""Run only a freshly confirmed delivery. A retry never creates a second commit."""
from pathlib import Path
import subprocess

from tools.dev import release
from tools.dev.authorize_push import destination
from tools.dev.doctor import hooks, _check_hooks_path
from tools.dev.plan_check import git_paths, prior_archive
from tools.dev.plan_utils import plan_hash, read_plan
from tools.dev.pre_push import reviewed_commit
from tools.dev.worktree import identity, load, output, save, state_path


def require_hooks():
    root = Path.cwd().resolve()
    checks = [_check_hooks_path(root), *hooks(root)]
    if not all(ok for ok, _ in checks):
        raise RuntimeError("双钩子未生效。请检查 python -m tools.dev.doctor，不会绕过钩子。")


def upstream():
    branch = identity()["branch"]
    value = output("for-each-ref", "--format=%(refname) %(upstream:remotename) %(upstream:remoteref)", branch)
    for line in value.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == branch and parts[1] != "." and parts[2].startswith("refs/heads/"):
            return parts[1], parts[2]
    return None


def remote_refs(target):
    remote = target["remote"]
    if output("remote", "get-url", remote) != output("remote", "get-url", "--push", remote):
        raise RuntimeError("读取与推送地址不同，无法安全核对交付。")
    refs = list(target["refs"])
    patterns = refs + [r + "^{}" for r in refs if r.startswith("refs/tags/")]
    lines = output("ls-remote", remote, *patterns).splitlines()
    return {ref: obj for obj, ref in (line.split("\t") for line in lines)}


def check_remote(target, tag):
    refs = remote_refs(target)
    if tag and (release.tag_object(tag) or tag in refs):
        raise RuntimeError(f"{tag} 已存在，禁止重用或覆盖。")
    for ref in target["refs"]:
        old = refs.get(ref)
        if ref.startswith("refs/heads/"):
            if old:
                output("merge-base", "--is-ancestor", old, target["head"])
                count = output("rev-list", "--count", old + ".." + target["head"])
                print(f"该分支尚未收到的已有提交 · {count}")
            else:
                print("目标为新分支，将推送当前分支的可达历史。")
    return refs


def confirmed(actual, tag, refs=None):
    if refs is None:
        refs = remote_refs(actual)
    if any(refs.get(ref) != obj for ref, obj in actual["refs"].items()):
        return False
    return not tag or refs.get(tag + "^{}") == actual["head"]


def checkpoint(job, **updates):
    job.update(updates)
    save(state_path("delivery"), job)


def ensure_target(job):
    target = job["target"]
    if target:
        # Recompute the URL and context even when recovering from a failed push.
        observed = destination(target["remote"], list(target["refs"]), pending=True)
        if any(observed[k] != target[k] for k in ("remote", "context", "url_hash")):
            raise RuntimeError("推送目标或工作树变化，已停止。")


def push(job):
    require_hooks()
    target, tag, head = job["target"], job["tag"], job["commit"]
    ensure_target(job)
    if output("rev-parse", "HEAD") != head:
        raise RuntimeError("当前提交已改变。")
    if tag != release.head_tag():
        raise RuntimeError("模板版本与授权不一致。")
    release.check_refs(tag, target["refs"])
    observed = remote_refs(target)
    if tag and not job.get("tag_id"):
        if release.tag_object(tag) or tag in observed:
            raise RuntimeError(f"标签冲突 · {tag}")
        name = tag.removeprefix("refs/tags/")
        output("tag", "-a", name, "-m", f"Release {name}", head)
        checkpoint(job, tag_id=release.tag_object(tag))
    if tag and (not job.get("tag_id") or release.tag_object(tag) != job["tag_id"]):
        raise RuntimeError("本地附注标签已变化。")
    actual = destination(target["remote"], list(target["refs"]))
    if actual["head"] != head or actual["url_hash"] != target["url_hash"] or actual["context"] != target["context"]:
        raise RuntimeError("推送内容或地址已变化。")
    for ref, obj in target["refs"].items():
        if obj and actual["refs"][ref] != obj:
            raise RuntimeError("已授权的引用已变化。")
    if not confirmed(actual, tag, observed):
        if observed != job["before"]:
            raise RuntimeError("远端已变化，请重新核对目标。")
        save(state_path("push"), dict(actual, before=observed))
        specs = [f"{obj}:{ref}" for ref, obj in actual["refs"].items()]
        args = ["git", "push", "--no-follow-tags"]
        if len(specs) > 1:
            args.append("--atomic")
        print("正在推送", actual["remote"], *actual["refs"], flush=True)
        result = subprocess.run([*args, actual["remote"], *specs])
        if result.returncode or not confirmed(actual, tag):
            raise RuntimeError("推送未成功或远端结果未确认，保留本地提交和标签。")
    print("已核对远端", actual["remote"], *actual["refs"], head)
    checkpoint(job, pushed=True)


def deliver(job, receipt=None):
    require_hooks()
    ensure_target(job)
    if receipt:
        if (not receipt.get("automatic") or receipt.get("push") != job["target"]
                or receipt.get("tag") != job["tag"]):
            raise RuntimeError("交付方式与本次授权不匹配。")
        from tools.dev.accept_changes import verify
        from tools.dev.finish import finish
        if receipt != load(state_path("acceptance")) or job["accepted_at"] != receipt["accepted_at"]:
            raise RuntimeError("验收记录已改变。")
        state = receipt["snapshot"]
        if not job.get("commit"):
            verify()
            if job["target"] and job["target"]["head"] != state["base"]:
                raise RuntimeError("验收基线变化。")
            print("正在提交，Git 钩子将执行范围、验收和测试检查。完整回归可能需要几分钟，请保持窗口打开。", flush=True)
            if subprocess.run(["git", "commit", "-m", receipt["message"]]).returncode:
                raise RuntimeError("提交失败，未推送。请核对错误后再验收。")
            checkpoint(job, commit=reviewed_commit(receipt))
        if (reviewed_commit(receipt) != job["commit"] or plan_hash(read_plan()[1]) != state["plan_sha256"]
                or any(not prior_archive(p) for p in git_paths(False))):
            raise RuntimeError("提交、计划或工作区变化，交付停止。")
        print("本地提交已核实", job["commit"])
    if job["target"]:
        push(job)
    if receipt:
        finish()
    checkpoint(job, completed=True)
    print("交付完成。")


def start(target, tag, before, receipt=None):
    job = dict(version="2.2", target=target, tag=tag, before=before, completed=False,
               accepted_at=receipt["accepted_at"] if receipt else None,
               commit=None if receipt else target["head"])
    checkpoint(job)
    deliver(job, receipt)


def resume():
    job = load(state_path("delivery"))
    if job.get("version") != "2.2" or not job.get("commit") or job.get("completed"):
        raise RuntimeError("没有待恢复的已提交任务。")
    head = job["commit"]
    receipt = load(state_path("acceptance")) if job["accepted_at"] else None
    if job["accepted_at"] and (not receipt or receipt.get("accepted_at") != job["accepted_at"]):
        raise RuntimeError("原验收记录不可用。")
    target = job["target"]
    print(identity()["root"], "仅继续本次未完成的交付，不重复提交", head)
    if target:
        print(target["remote"], *target["refs"])
    expected = "RESUME " + head[:12]
    if input(f"输入 {expected} 继续，其他取消：").strip() != expected:
        return 1
    deliver(job, receipt)
    return 0


if __name__ == "__main__":
    import sys
    if not sys.stdin.isatty():
        sys.exit("Interactive terminal required.")
    try:
        sys.exit(resume())
    except (RuntimeError, ValueError, OSError, EOFError) as exc:
        sys.exit(str(exc))
