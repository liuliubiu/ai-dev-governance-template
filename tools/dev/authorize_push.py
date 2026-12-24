"""Authorize exact remote destinations and tip objects from an interactive terminal."""
import argparse
import hashlib
import sys

from tools.dev.worktree import identity, output, save, state_path


def destination(remote, refs, pending=False):
    if remote.startswith("-") or remote not in output("remote").splitlines():
        raise RuntimeError("Choose a configured Git remote.")
    urls = output("remote", "get-url", "--push", "--all", remote).splitlines()
    if len(urls) != 1:
        raise RuntimeError("A single push URL is required.")
    context = identity()
    head = output("rev-parse", "--verify", "HEAD")
    objects = {}
    for ref in refs:
        output("check-ref-format", ref)
        if ref.startswith("refs/heads/"):
            objects[ref] = None if pending else head
        elif not pending and ref.startswith("refs/tags/"):
            if output("rev-parse", "--verify", ref + "^{commit}") != head:
                raise RuntimeError("Tag must point at the reviewed commit.")
            objects[ref] = output("rev-parse", "--verify", ref)
        else:
            raise RuntimeError("Use refs/heads/... or separately authorize an existing refs/tags/... after commit.")
    if not objects:
        raise RuntimeError("Missing target ref.")
    return dict(context=context, remote=remote, url_hash=hashlib.sha256(urls[0].encode()).hexdigest(),
                refs=objects, head=head)


def describe(target):
    print(target["context"]["root"], target["context"]["branch"], target["head"])
    print("推送到", target["remote"], " · ".join(target["refs"]), "地址指纹", target["url_hash"][:12])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("remote")
    parser.add_argument("refs", nargs="+")
    args = parser.parse_args()
    try:
        if not sys.stdin.isatty():
            raise RuntimeError("Interactive approval required.")
        target = destination(args.remote, args.refs)
        describe(target)
        print(output("show", "--no-patch", "--format=%h %s", "HEAD"))
        expected = "PUSH " + target["head"][:12]
        if input(f"输入 {expected} 批准上述目标，其他输入取消：").strip() != expected:
            return 1
        if target != destination(args.remote, args.refs):
            raise RuntimeError("Target changed. Review again.")
        save(state_path("push"), target)
        print("已记录推送授权，尚未推送。")
        return 0
    except (ValueError, OSError, EOFError, RuntimeError) as exc:
        print("Push approval cancelled:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
