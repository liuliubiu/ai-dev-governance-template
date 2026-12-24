"""Check *every* update Git sends on stdin, including implicit tag pushes."""
import hashlib
import sys

from tools.dev.authorize_push import destination
from tools.dev.release import check_refs, head_tag
from tools.dev.worktree import identity, load, output, save, state_path


def reviewed_commit(receipt):
    state = receipt.get("snapshot", {})
    head = output("rev-parse", "--verify", "HEAD")
    if (state.get("context") != identity() or state.get("tree") != output("rev-parse", "HEAD^{tree}")
            or state.get("base") != output("show", "-s", "--format=%P", "HEAD")):
        raise RuntimeError("Expected the single new commit from the accepted tree, branch and base.")
    return head


def check(remote, url, lines):
    updates = [line.split() for line in lines if line.strip()]
    if not updates:
        return
    if any(len(row) != 4 for row in updates):
        raise ValueError("Invalid ref update.")
    permitted = load(state_path("push"))
    accepted = load(state_path("acceptance"))
    pending = accepted.get("push")
    refs = [row[2] for row in updates]
    tag = head_tag()
    check_refs(tag, refs)
    actual = destination(remote, refs)
    if actual["url_hash"] != hashlib.sha256(url.encode()).hexdigest():
        raise RuntimeError("Push URL differs from configured destination.")
    for local, obj, ref, old in updates:
        if local == "(delete)" or obj != actual["refs"][ref]:
            raise RuntimeError("Deletion or unreviewed object blocked.")
        if old != "0" * len(obj):
            if ref.startswith("refs/tags/"):
                raise RuntimeError("Replacing an existing tag is not authorized.")
            output("merge-base", "--is-ancestor", old, obj)
    before = permitted.pop("before", None)
    if actual == permitted:
        if before is not None and any(old != before.get(ref, "0" * len(obj))
                                      for _, obj, ref, old in updates):
            raise RuntimeError("Remote state changed after authorization.")
        if tag and output("cat-file", "-t", tag) != "tag":
            raise RuntimeError("An annotated release tag is required.")
        return
    if (not tag and not accepted.get("automatic") and pending and pending["remote"] == remote
            and pending["url_hash"] == actual["url_hash"] and set(pending["refs"]) == set(refs)):
        head = reviewed_commit(accepted)
        binding = state_path("combined")
        bound = load(binding)
        if (head != actual["head"] or pending.get("context") != actual["context"]
                or pending.get("head") != accepted["snapshot"]["base"]
                or (bound.get("receipt") == accepted.get("accepted_at") and bound.get("commit") != head)):
            raise RuntimeError("Commit changed. Re-authorize push.")
        # Convert the reviewed tree + parent into an immutable commit ID.
        save(binding, {"receipt": accepted["accepted_at"], "commit": head})
        save(state_path("push"), actual)
        return
    raise RuntimeError("No matching authorization. Use python -m tools.dev.authorize_push REMOTE refs/heads/BRANCH")


def main():
    try:
        check(sys.argv[1], sys.argv[2], sys.stdin)
        return 0
    except (RuntimeError, ValueError, OSError, KeyError, IndexError, TypeError) as exc:
        print("Push blocked:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
