"""Governance acceptance fixtures. No user repository, receipt or network endpoint is used."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools.architecture.generate import expected_outputs
from tools.dev import accept_changes, approve_plan, authorize_push, change_report, delivery, doctor, finish, release, terminal, verify
from tools.dev.plan_utils import APPROVAL_PATH, PLAN_PATH, check_approval
from tools.dev.worktree import load, output, save, state_path
from tools.governance.config import load_config
from tools.governance.features import function_end

ROOT = Path(__file__).resolve().parents[1]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        self.parent = Path(tmp.name).resolve()
        root = self.parent / "project space"
        root.mkdir()
        os.chdir(root)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", PYTHONUTF8="1")
        env["PYTHONPATH"] = str(ROOT)
        e = patch.dict(os.environ, env, clear=True)
        e.start()
        self.addCleanup(e.stop)
        sink = redirect_stdout(io.StringIO())
        sink.__enter__()
        self.addCleanup(sink.__exit__, None, None, None)

    def put(self, name, text):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf8", newline="\n")

    def git(self, *args, fail=False):
        result = subprocess.run(["git", *args], capture_output=True)
        self.assertEqual(result.returncode != 0, fail, (args, result.stdout, result.stderr))
        return result.stderr.decode("utf8", "replace")

    def repo(self, template=False):
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")
        self.put("architecture/project.yml", "project: {name: Demo, source_roots: [src], extensions: {.py: python}}")
        self.put("architecture/modules.yml", "modules: [{id: app, path: src, responsibility: Demo}]")
        self.put("architecture/constraints.yml", "validation: {}")
        self.put("src/app.py", "a=1\n")
        self.put("tests/test_sample.py", "import unittest\nfrom pathlib import Path\nclass Test(unittest.TestCase):\n def test_ok(self):\n  with Path('.git/runs').open('a') as f: f.write('x')\n")
        self.put(".gitignore", ".agent/plans/**/approval.json\n.agent/reports/\narchitecture/diagrams/changes.html\n__pycache__/\n")
        self.plan = dict(task_id="TMP-1", workflow_version="2.1", test_tier="T2", status="pending_approval",
                         title="Demo", summary="change input", approved_modules=["app"], expected_features=[],
                         expected_files=["src/app.py"], downstream_impact=[], manual_checks=["check"],
                         allowed_paths=["src/**"], acceptance_criteria=["checked"])
        if template:
            self.put("VERSION", "2.1.0\n")
            self.put(".agent/release.yml", "policy: template-version\n")
            self.plan["allowed_paths"].extend(["VERSION", "CHANGELOG.md", "tools/dev/__init__.py",
                                               "scripts/adopt.sh", "pyproject.toml"])
        save(PLAN_PATH, self.plan)
        for path, text in expected_outputs(load_config()).items():
            self.put(path, text)
        for hook in ("pre-commit", "pre-push"):
            name = ".githooks/" + hook
            self.put(name, (ROOT / name).read_text(encoding="utf8"))
            Path(name).chmod(0o755)
        self.put(".githooks/pre-push.repo", '#!/bin/sh\nread local id ref old && test "$ref" = refs/heads/main && echo "$id" > .git/old-hook\n')
        self.put(".githooks/pre-commit.repo", '#!/bin/sh\necho checked > .git/old-commit\n')
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.git("config", "core.hooksPath", ".githooks")

    def confirm(self, command, *answers):
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=answers):
            return command()

    def stage(self):
        self.assertEqual(self.confirm(approve_plan.main, "APPROVE TMP-1"), 0)
        self.put("src/app.py", "a=2\n")
        self.git("add", "src")
        if Path(".agent/release.yml").exists():
            for name, text in {"VERSION": "2.2.0", "CHANGELOG.md": "## v2.2.0",
                               "tools/dev/__init__.py": '__version__ = "2.2.0"',
                               "scripts/adopt.sh": 'REF="v2.2.0"', "pyproject.toml": 'version = "2.2.0"'}.items():
                self.put(name, text + "\n")
                self.git("add", name)

    def remote(self):
        bare = self.parent / "remote.git"
        self.git("init", "--bare", str(bare))
        self.git("remote", "add", "origin", bare.as_posix())
        return bare

    def test_git_delivery(self):
        self.repo()
        target = self.remote()
        self.stage()
        self.assertIn("Missing user acceptance", self.git("commit", "-m", "refused", fail=True))
        self.assertEqual(self.confirm(accept_changes.main, "cancel"), 1)
        self.assertFalse(state_path("acceptance").exists())
        self.assertEqual(self.confirm(accept_changes.main, "2", "origin", "main", "y", "ACCEPT TMP-1"), 0)
        self.assertTrue(Path(".git/old-commit").exists())
        self.assertEqual(Path(".git/runs").read_text(), "x")
        self.git("push", "origin", "HEAD:refs/heads/other", fail=True)
        self.git("tag", "demo")
        self.git("push", "origin", "refs/tags/demo", fail=True)
        head = output("rev-parse", "HEAD")
        self.assertEqual(output("rev-parse", "refs/heads/main", root=target), head)
        self.assertEqual(Path(".git/old-hook").read_text().strip(), head)
        self.assertEqual(load(state_path("push"))["head"], head)
        self.assertEqual(load(PLAN_PATH)["status"], "idle")
        from tools.dev.plan_check import prior_archive
        self.assertTrue(prior_archive(next(Path(".agent/plans/archive").glob("*/delivery.json")).as_posix()))
        self.assertEqual(load(next(Path(".agent/plans/archive").glob("*/delivery.json")))["commit"], head)

    def test_separate_push(self):
        self.repo()
        self.remote()
        self.stage()
        self.assertEqual(self.confirm(accept_changes.main, "1", "", "ACCEPT TMP-1"), 0)
        self.assertEqual(output("rev-list", "--count", "HEAD"), "2")
        self.assertEqual(output("ls-remote", "--refs", "origin"), "")
        self.git("push", "origin", "main", fail=True)
        with patch.object(sys, "argv", ["authorize_push", "origin", "refs/heads/main"]):
            self.assertEqual(self.confirm(authorize_push.main, "PUSH " + output("rev-parse", "HEAD")[:12]), 0)
        self.assertIn(output("rev-parse", "HEAD"), output("ls-remote", "--refs", "origin"))
        self.git("init", "--bare", str(self.parent / "second.git"))
        self.git("remote", "set-url", "origin", "../second.git")
        self.git("push", "origin", "main", fail=True)
        self.git("remote", "set-url", "origin", (self.parent / "remote.git").as_posix())
        self.assertEqual(output("rev-parse", "HEAD"), output("ls-remote", "origin", "refs/heads/main").split()[0])
        finish.finish()
        self.assertEqual(load(PLAN_PATH)["status"], "pending_approval")

    def test_release_recovery(self):
        self.repo(template=True)
        bare = self.remote()
        base = output("rev-parse", "HEAD")
        self.git("-C", str(bare), "fetch", Path.cwd().as_posix(), "refs/heads/main:refs/heads/main")
        self.git("config", "branch.main.remote", "origin")
        self.git("config", "branch.main.merge", "refs/heads/main")
        self.stage()
        self.assertEqual(delivery.upstream(), ("origin", "refs/heads/main"))
        tag = "refs/tags/v" + Path("VERSION").read_text().strip()
        self.git("-C", str(bare), "config", "receive.advertiseAtomic", "false")
        self.assertEqual(self.confirm(accept_changes.main, "2", "y", "ACCEPT TMP-1"), 1)
        head = output("rev-parse", "HEAD")
        self.assertEqual(output("rev-list", "--count", "HEAD"), "2")
        self.assertEqual(output("ls-remote", "--refs", "origin"), base + "\trefs/heads/main")
        self.assertEqual(load(PLAN_PATH)["status"], "pending_approval")
        self.assertEqual(output("cat-file", "-t", tag), "tag")
        self.git("push", "origin", "main", fail=True)
        self.git("tag", "extra")
        self.git("push", "origin", "main", tag, "refs/tags/extra", fail=True)
        self.git("-C", str(bare), "config", "receive.advertiseAtomic", "true")
        self.assertEqual(self.confirm(delivery.resume, "RESUME " + head[:12]), 0)
        self.assertEqual(output("rev-parse", "refs/heads/main", root=bare), head)
        self.assertEqual(output("rev-parse", tag + "^{commit}", root=bare), head)
        self.assertEqual(load(PLAN_PATH)["status"], "idle")
        self.assertEqual(Path(".git/runs").read_text(), "x")
        with self.assertRaises(RuntimeError):
            delivery.resume()

    def test_template_separate_release(self):
        self.repo(template=True)
        bare = self.remote()
        self.stage()
        self.assertEqual(self.confirm(accept_changes.main, "1", "", "ACCEPT TMP-1"), 0)
        head = output("rev-parse", "HEAD")
        self.assertEqual(output("tag", "--list"), "")
        self.assertEqual(output("ls-remote", "--refs", "origin"), "")
        with patch.object(sys, "argv", ["authorize_push", "origin", "refs/heads/main"]):
            self.assertEqual(self.confirm(authorize_push.main, "cancel"), 1)
            self.assertEqual(output("tag", "--list"), "")
            self.assertEqual(self.confirm(authorize_push.main, "PUSH " + head[:12]), 0)
        self.assertEqual(output("rev-parse", "refs/tags/v2.2.0^{commit}", root=bare), head)
        self.assertEqual(output("rev-parse", "refs/heads/main", root=bare), head)
        self.assertEqual(Path(".git/runs").read_text(), "x")

    def test_version_conflict_and_content_change(self):
        self.repo(template=True)
        self.remote()
        self.stage()
        tag = release.required_tag(output("write-tree"), "HEAD")
        self.git("tag", tag[10:])
        self.assertEqual(self.confirm(accept_changes.main, "2", "origin", "main"), 1)
        self.assertFalse(state_path("acceptance").exists())
        self.put("VERSION", "2.1.0\n")
        self.git("add", "VERSION")
        with self.assertRaises(ValueError):
            release.required_tag(output("write-tree"), "HEAD")
        def changed(prompt):
            if "立即执行" in prompt:
                self.put("src/app.py", "a=3")
                self.git("add", "src")
                return "ACCEPT TMP-1"
            return "1" if "请选择" in prompt else ""
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=changed):
            self.assertEqual(accept_changes.main(), 1)
        self.assertEqual(output("rev-list", "--count", "HEAD"), "1")
        self.assertFalse(state_path("acceptance").exists())

    def test_worktree(self):
        self.repo()
        self.stage()
        other = self.parent / "second"
        self.git("worktree", "add", "-b", "second", str(other))
        shutil.copyfile(APPROVAL_PATH, other / APPROVAL_PATH)
        self.assertFalse(check_approval(other)[0])
        self.assertTrue(check_approval()[0])
        (other / ".githooks/pre-push").unlink()
        self.assertTrue(any(not ok and "pre-push" in msg for ok, msg in doctor.worktrees(Path.cwd())))
        with patch.object(terminal.subprocess, "Popen") as popen, patch.object(terminal, "identity", return_value={"branch": "main"}):
            self.assertEqual(terminal.launch("plan", [], True), 0)
            popen.assert_not_called()

    def test_map_fallback_and_scope(self):
        self.repo()
        self.assertEqual(change_report.report([], True, True), 0)
        self.assertFalse(APPROVAL_PATH.exists())
        self.stage()
        self.put("other.txt", "new")
        self.assertEqual(change_report.report([], True), 1)
        doc = load(Path(".agent/reports/TMP-1/impact-diff.json"))
        self.assertTrue(doc["matched"])
        self.assertTrue(doc["issues"])
        self.assertEqual(doc["outside_expected"], ["other.txt"])

    def test_stale_results_and_fixes(self):
        self.repo()
        self.stage()
        changed = verify.change_key(["src/app.py"])
        self.put("src/app.py", "a=3\n")
        self.assertNotEqual(changed, verify.change_key(["src/app.py"]))
        row = dict(name="test", argv=["python", "-c", "import pathlib,sys;sys.exit(int(pathlib.Path('exit').read_text()))"])
        self.put("exit", "1")
        context = {"environment": "local"}
        failed = verify.execute(row, context, {})
        self.put("exit", "0")
        fixed = verify.execute(row, context, {"head": "original", "failures": {"test": failed}})
        self.assertEqual(fixed["status"], "已修复")
        self.assertEqual(fixed["baseline"], "original")

    def test_overlap_and_indirect(self):
        a = dict(id="a", label="A", file="a.py", lines=[1, 4])
        b = dict(id="b", label="B", file="a.py", lines=[3, 6])
        c = dict(id="c", label="C", file="c.py", lines=[1, 3])
        view = dict(features=[dict(id=p["id"], name=p["label"], parts=[p]) for p in (a, b, c)],
                    links=[{"from": "a", "to": "c", "kind": "读取"}])
        gaps = set()
        with patch.object(change_report, "hunks", return_value=[((0, 0), (1, 4))]):
            _, direct, uncertain, indirect, _ = change_report.analyze(["a.py"], view, None, set(), gaps)
            self.assertEqual(set(direct), {"a"})
            self.assertIn("b", uncertain)
            self.assertIn("c", indirect)
            self.assertIn("a.py L3–4 · 多功能重叠", gaps)

    def test_evidence(self):
        for path, source in [("a.go", "func read() {\n    return\n}\nfunc other() {"),
                             ("a.js", "function read() {\n  return 1;\n}\nfunction other() {"),
                             ("a.py", "def read():\n    n=1\n    return n\ndef other(): pass")]:
            self.assertEqual(function_end(path, source.splitlines(), 1), 3)
        parts = [dict(id="a", label="shared", file="index.html", lines=None),
                 dict(id="b", label="app", file="a.go", lines=[1, 3])]
        view = dict(features=[dict(id="demo", name="Demo", parts=parts)], links=[])
        gaps = set()
        with patch.object(change_report, "hunks", return_value=[((0, 0), (2, 8))]):
            _, direct, uncertain, _, _ = change_report.analyze(["index.html"], view, None, set(), gaps)
            self.assertFalse(direct)
            self.assertIn("demo", uncertain)
            _, direct, _, _, _ = change_report.analyze(["a.go"], view, None, set(), gaps)
            self.assertIn("demo", direct)
            self.assertIn("a.go L4–8 · 缺少范围依据", gaps)

    def test_checks(self):
        self.repo()
        row = dict(name="app", argv=["python", "-c", "print('ok')"], files=["src/**"],
                   env=["SAMPLE"], inputs=["src/*.py"], cache_seconds=120, min_tier="T2")
        doc = dict(checks=[row], full_on=["auth/**"])
        self.assertIn("跳过", verify.selection(dict(test_tier="T1"), ["src/app.py"], None, doc)[2][0][1])
        self.assertIn("路径相关", verify.selection(self.plan, ["src/app.py"], None, doc)[2][0][1])
        self.assertEqual(verify.selection(self.plan, ["auth/a.py"], None, doc)[0], "T3")
        def run(baseline=None):
            return verify.execute(row, {"environment": "test"}, baseline or {})
        self.assertEqual(run()["status"], "通过")
        self.assertEqual(run()["status"], "复用通过")
        self.put("src/app.py", "a=3\n")
        self.assertEqual(run()["status"], "通过")
        with patch.dict(os.environ, SAMPLE="changed"):
            self.assertEqual(run()["status"], "通过")
        row["argv"][-1] = "import sys;sys.exit(1)"
        failed = run()
        baseline = dict(head="abc", failures={"app": failed})
        self.assertEqual(run(baseline)["status"], "已知失败")
        row["argv"][-1] = "import sys;sys.exit(2)"
        self.assertIn("新增", run(baseline)["status"])
        row["argv"] = ["missing-utility-example-112233"]
        self.assertIn("环境", run()["status"])

    @unittest.skipUnless(shutil.which("sh") and (ROOT / "scripts/adopt.sh").exists(), "requires template & sh")
    def test_adopt(self):
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")
        self.git("commit", "--allow-empty", "-m", "baseline")
        self.put("architecture/project.yml", "project: {name: Existing}")
        self.put(".githooks/pre-push", "#!/bin/sh\nexit 3\n")
        self.put(".githooks/pre-commit", "#!/bin/sh\nexit 4\n")
        cmd = ["sh", "scripts/adopt.sh", "--target", Path.cwd().as_posix(), "--mode", "shared"]
        def adopt(*options, fail=False):
            proc = subprocess.run([*cmd, *options], cwd=ROOT, capture_output=True)
            self.assertEqual(proc.returncode != 0, fail, proc.stderr)
        with patch.dict(os.environ, ADOPT_DEBUG_FAIL_POINT="final"):
            adopt(fail=True)
        self.assertFalse(Path(".githooks/pre-push.repo").exists())
        self.assertIn("exit 3", Path(".githooks/pre-push").read_text())
        adopt("--force")
        self.assertFalse(Path(".agent/release.yml").exists())
        self.assertIn("Existing", Path("architecture/project.yml").read_text())
        self.assertIn("exit 3", Path(".githooks/pre-push.repo").read_text())
        self.assertIn("exit 4", Path(".githooks/pre-commit.repo").read_text())
        self.assertEqual(output("config", "core.hooksPath"), ".githooks")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")
        self.git("add", "architecture/project.yml")
        self.git("-c", "core.hooksPath=unused", "commit", "-m", "fixture")
        tree = self.parent / "linked"
        self.git("worktree", "add", "-b", "other", str(tree))
        cmd[3], cmd[5] = tree.as_posix(), "local"
        adopt()
        self.assertTrue((tree / ".githooks/pre-push").is_file())
        self.assertEqual(output("status", "--short", root=tree), "")
        self.put(tree / "tools/dev/doctor.py", "# project modification")
        self.git("-C", str(tree), "add", "-f", "tools/dev/doctor.py")
        adopt("--upgrade", "--from-ref", "v2.1.0", fail=True)
        self.assertEqual((tree / "tools/dev/doctor.py").read_text(), "# project modification")
