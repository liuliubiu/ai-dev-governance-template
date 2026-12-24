"""Open an independent user terminal without injecting input or waiting for a receipt."""
import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from tools.dev.worktree import identity

ACTIONS = {"plan": "approve_plan", "accept": "accept_changes", "archive": "archive_plan",
           "push": "authorize_push", "resume": "delivery"}


def launch(action, extra, preview=False):
    root = Path(__file__).resolve().parents[2]
    context = identity(root)
    args = [sys.executable, "-m", "tools.dev." + ACTIONS[action], *extra]
    print(root, context["branch"])
    if preview:
        print(args)
        return 0
    if action in ("plan", "accept"):
        from tools.dev.change_report import report
        from tools.dev.plan_utils import plan_hash, read_plan
        from tools.dev.reports import folder
        from tools.dev.worktree import load, output
        from tools.dev.plan_check import git_paths, prior_archive, private_receipt
        from tools.dev.verify import change_key
        plan, raw = read_plan()
        page = folder(plan) / ("planned-impact.html" if action == "plan" else "impact-diff.html")
        saved = load(page.with_suffix(".json"))
        if action == "accept":
            paths = [p for p in git_paths(False) if not private_receipt(p) and not prior_archive(p)]
            if (not saved.get("changes") or saved["changes"] != change_key(paths)
                    or saved.get("issues") or saved.get("head") != output("rev-parse", "HEAD")
                    or saved.get("plan") != plan_hash(raw) or not page.exists()):
                raise RuntimeError("请先核对当前版本并刷新验收报告。")
        elif report([], html=True, planned=True, brief=True):
            return 1
        print("请核对任务图", page.resolve())
    if os.name == "nt":
        # Direct argv (no cmd interpolation of paths, remote or ref names).
        subprocess.Popen([sys.executable, "-m", "tools.dev.terminal", action, "--inside", *extra],
                         cwd=root, creationflags=subprocess.CREATE_NEW_CONSOLE)
    elif sys.platform == "darwin":
        command = "cd " + shlex.quote(str(root)) + " && " + shlex.join(args)
        subprocess.run(["osascript", "-e", "on run argv", "-e",
                        'tell application "Terminal" to do script (item 1 of argv)', "-e",
                        "end run", "--", command], check=True)
    elif (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")) and shutil.which("x-terminal-emulator"):
        subprocess.Popen(["x-terminal-emulator", "-e", *args], cwd=root)
    else:
        print("请本人在交互终端运行：cd " + shlex.quote(str(root)) + " && " + shlex.join(args))
        return 1
    print("已请求打开用户终端。本人确认后执行所选操作，勿重复提交或推送。")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("extra", nargs="*")
    opt = parser.parse_intermixed_args()
    if (opt.action == "push" and len(opt.extra) < 2) or (opt.extra and opt.action != "push"):
        parser.error("push REMOTE refs/heads/BRANCH [refs/tags/TAG]")
    try:
        if not opt.inside:
            return launch(opt.action, opt.extra, opt.preview)
        if not sys.stdin.isatty():
            raise RuntimeError("Interactive terminal required")
        print(identity()["root"], opt.action)
        # Keep feedback visible even if the command is cancelled.
        result = subprocess.call([sys.executable, "-m", "tools.dev." + ACTIONS[opt.action], *opt.extra])
        input("回车关闭窗口 ")
        return result
    except (OSError, EOFError, RuntimeError, subprocess.CalledProcessError) as exc:
        print("终端不可用，请本人在项目根目录运行相应命令。", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
