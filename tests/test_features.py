from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml

from tools.architecture.generate import expected_outputs
from tools.architecture.validate import validate
from tools.dev import accept_changes, archive_plan, change_report, pre_commit
from tools.dev.plan_check import check_scope, git, git_paths, managed, path_allowed
from tools.dev.plan_utils import APPROVAL_PATH, PLAN_PATH, plan_hash
from tools.governance.config import load_config
from tools.governance.features import CATALOG, HTML, INDEX, catalog, diagram, routes, views


class FeatureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        # Do not inherit the calling pre-commit hook's index or repository.
        env = patch.dict(os.environ, {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        for folder in ["src", "web", "deploy", "architecture", ".agent/plans"]:
            Path(folder).mkdir(parents=True)
        self.put("architecture/project.yml", "project: {name: 示例, source_roots: [src], extensions: {.py: python}}")
        self.put("architecture/modules.yml", "modules: [{id: app, path: src, responsibility: 处理请求}]")
        self.put("architecture/constraints.yml", "validation: {}")
        self.put("src/shared.py", "def load():\n    return 1\ndef save():\n    return 2\n")
        self.put("web/页面.js", "load()")
        self.put("deploy/service.yml", "image: app")
        self.doc = yaml.safe_load("""
inventory: [src, web, deploy]
features:
  - id: query
    name: 查询
    group: 操作
    purpose: 查看数据
    parts:
      - {id: page, role: 前端, file: web/页面.js, label: 点击查询}
      - {id: read, role: 后端, file: src/shared.py, label: 读取, anchor: 'def load', through: 'return 1'}
  - id: store
    name: 写入
    group: 操作
    purpose: 保存数据
    parts:
      - {id: save, role: 后端, file: src/shared.py, label: 存储, anchor: 'def save', through: 'return 2'}
links:
  - {from: page, to: read, kind: 请求, evidence: load}
  - {from: read, to: save, kind: 调用, evidence: 示例}
""")
        self.save()
        self.config = load_config()
        self.plan = dict(task_id="T1", title="修改", status="pending_approval", summary="更新读取",
                         approved_modules=["app"], expected_features=["query"], expected_files=["src/shared.py"],
                         downstream_impact=["检查写入"], manual_checks=["运行示例"], acceptance_criteria=["核对返回值"],
                         allowed_paths=["src/**", "web/**", ".agent/plans/**"])
        self.approve()

    def put(self, path, text):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text, encoding="utf-8")

    def save(self):
        self.put(CATALOG, yaml.safe_dump(self.doc, allow_unicode=True))

    def approve(self):
        self.put(PLAN_PATH, json.dumps(self.plan))
        self.put(APPROVAL_PATH, json.dumps(dict(task_id="T1", plan_sha256=plan_hash(PLAN_PATH.read_bytes()))))

    def repo(self):
        for path, content in expected_outputs(self.config).items():
            self.put(path, content)
        git("init", "-q")
        git("config", "user.email", "test@example.invalid")
        git("config", "user.name", "test")
        self.put(".gitignore", ".agent/plans/**/approval.json\n")
        git("add", ".")
        # Synthetic baseline only inside this disposable fixture.
        base = git("commit-tree", git("write-tree").decode().strip(), "-m", "fixture").decode().strip()
        git("update-ref", "HEAD", base)

    def test_offline_and_legacy(self):
        self.doc["features"][0]["name"] = "</script><script>alert(0)"
        self.save()
        outputs = expected_outputs(self.config)
        self.assertNotIn("</script><script>", outputs[HTML])
        self.assertNotIn("return 1", outputs[INDEX])
        self.assertEqual(json.loads(outputs[INDEX])["uncovered"], ["deploy/service.yml"])
        self.assertEqual(catalog(self.config)["features"][0]["parts"][1]["lines"], [1, 2])
        Path(CATALOG).unlink()
        self.assertEqual(len(expected_outputs(self.config)), 4)
        self.assertFalse(validate(self.config))

    def test_architecture_uses_evidence_not_workflow_or_file_names(self):
        data = catalog(self.config)
        stack = views(data)["architecture"]
        sectors = {s["id"]: s["parts"] for s in stack["nodes"]}
        self.assertEqual(sectors, {"ui": ["page"], "dev": ["read", "save"], "data": [],
                                   "test": [], "deploy": [], "maint": []})
        self.assertEqual(stack["edges"], [{"from": "ui", "to": "dev", "index": 0}])
        for role, key in [("数据库", "db"), ("运行时", "runtime"), ("测试", "suite"),
                          ("部署", "release"), ("监控", "monitor")]:
            data["features"][1]["parts"].append({"role": role, "id": key})
        for a, b, kind in [("read", "db", "读取"), ("suite", "read", "验证"),
                           ("release", "runtime", "安装"), ("monitor", "db", "监控"),
                           ("page", "save", "下一步"), ("db", "read", "退回")]:
            data["links"].append({"from": a, "to": b, "kind": kind, "evidence": "示例"})
        stack = views(data)["architecture"]
        self.assertEqual(stack["nodes"][1]["parts"][0], "runtime")
        self.assertEqual([(e["from"], e["to"], e["index"]) for e in stack["edges"]],
                         [("ui", "dev", 0), ("dev", "data", 2), ("test", "dev", 3),
                          ("deploy", "dev", 4), ("maint", "data", 5)])

    def test_map_bundles_both_views_without_remote_assets(self):
        page = expected_outputs(self.config)[HTML]
        for token in ("__STYLES__", "__LAYOUT__", "__APP__", "__DATA__", "<script src=", "<link "):
            self.assertNotIn(token, page)
        for token in ("功能地图", "项目架构", "function wirePlan(", "function draw(", "default-src 'none'"):
            self.assertIn(token, page)
        self.assertEqual(page.count("</script>"), 1)

    def test_technical_links_never_imply_sequence(self):
        data = catalog(self.config)
        self.assertEqual(views(data)["steps"], [[], []])
        self.assertEqual(views(data)["cross"], [])
        self.assertNotIn("-->", diagram(data))
        data["links"][0]["kind"] = "下一步"
        data["links"][1]["kind"] = "通过"
        self.assertEqual(views(data)["steps"][0], [{"rows": [["page"], ["read"]]}])
        self.assertEqual(views(data)["cross"][0]["to"], "store")
        _, _, _, possible, _ = change_report.analyze(["web/页面.js"], data, None, {"web/页面.js"})
        self.assertEqual(dict(possible), {})

    def test_branches_join_return_and_unknown_order(self):
        edges = [{"from": a, "to": b, "kind": kind} for a, b, kind in (
            ("a", "b", "并行"), ("a", "c", "并行"), ("d", "a", "退回"),
            ("b", "d", "汇合"), ("c", "d", "汇合"), ("d", "e", "读取"),
        )]
        ids = list("dbcae")
        self.assertEqual(routes(ids, edges), [{"rows": [["a"], ["b", "c"], ["d"]]}])
        edges[2]["kind"] = "下一步"
        self.assertEqual(routes(ids, edges), [{"rows": []}])

    def test_reads_are_separate_from_approval_order(self):
        ids = ["approve", "plan", "create", "verify", "receipt"]
        edges = [{"from": a, "to": b, "kind": k} for a, b, k in (
            ("approve", "plan", "读取"), ("create", "plan", "写入"),
            ("create", "approve", "下一步"), ("approve", "receipt", "写入"),
            ("verify", "receipt", "读取"), ("approve", "verify", "通过"),
            ("verify", "approve", "退回")
        )]
        self.assertEqual(routes(ids, edges), [{"rows": [["create"], ["approve"], ["verify"]]}])

    def test_invalid_evidence(self):
        part = self.doc["features"][0]["parts"][1]
        for key, value in [("file", "../other"), ("file", "src/missing"), ("file", ".env"),
                           ("anchor", "return"), ("anchor", "missing"), ("id", "save")]:
            with self.subTest(value=value), patch.dict(part, {key: value}):
                self.save()
                self.assertTrue(validate(self.config))
        self.doc["links"][0]["to"] = "unknown"
        self.save()
        self.assertTrue(validate(self.config))

    def test_scope_includes_new_renamed_and_deleted(self):
        self.repo()
        git("mv", "web/页面.js", "web/列表.js")
        Path("src/shared.py").unlink()
        self.put("deploy/环境.yml", "test")
        self.assertEqual(set(git_paths(True)), {"web/页面.js", "web/列表.js"})
        self.assertEqual(set(git_paths(False)), {"web/页面.js", "web/列表.js", "src/shared.py", "deploy/环境.yml"})
        self.assertIn("deploy/环境.yml", check_scope(git_paths(False))[0])
        self.assertTrue(check_scope(["deploy/service.yml"]))
        self.assertTrue(check_scope(["tests/new.test"]))
        self.assertTrue(check_scope([APPROVAL_PATH.as_posix()], staged=True))
        self.plan.update(approved_modules=[], no_source=True)
        self.approve()
        self.assertTrue(check_scope(["src/shared.py"]))
        self.assertFalse(check_scope(["web/列表.js"]))

    def test_report_shared_and_deleted(self):
        self.repo()
        self.put("src/shared.py", "def load():\n    value = 3\n    return 1\ndef save():\n    return 2\n")
        Path("web/页面.js").unlink()
        self.doc["features"][0]["parts"].pop(0)
        self.doc["links"].pop(0)
        self.save()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(change_report.report(["example passed"], True), 1)
        report = out.getvalue()
        self.assertIn("按计划改动\n- 查询", report)
        self.assertIn("页面.js · 点击查询", report)
        self.assertIn("待核实 · 仅文件相关\n- 写入", report)
        self.assertIn("可能波及 · 相邻功能\n- 写入", report)
        self.assertIn("example passed", report)
        self.assertIn("预计文件外", report)
        self.assertIn("按计划改动", Path("architecture/diagrams/changes.html").read_text(encoding="utf-8"))

    def test_commit_gate_and_archive(self):
        self.repo()
        self.put("web/页面.js", "new")
        git("add", "web")
        with patch.object(pre_commit, "run", return_value=True), redirect_stdout(io.StringIO()):
            self.assertEqual(pre_commit.main(), 1)
            with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="ACCEPT T1"):
                self.assertEqual(accept_changes.main(), 0)
            self.assertEqual(pre_commit.main(), 0)
            self.put("web/页面.js", "later")
            self.assertEqual(pre_commit.main(), 1)
            git("add", "web")
            self.assertEqual(pre_commit.main(), 1)
            self.plan["summary"] = "changed"
            self.approve()
            with self.assertRaises(RuntimeError):
                accept_changes.verify()
            with patch("builtins.input", return_value="ARCHIVE T1"):
                self.assertEqual(archive_plan.main(), 0)
            self.assertFalse(managed([PLAN_PATH.as_posix(), ".agent/plans/archive/T1/active.json"]))
            self.assertTrue(check_scope(["deploy/service.yml"]))

    def test_plan_fields_and_globs(self):
        from tools.dev.plan_utils import plan_issue
        self.plan["acceptance_criteria"] = ["ATbdx 可正常启动"]
        self.assertIsNone(plan_issue(self.plan, self.config["root"]))
        self.assertFalse(path_allowed("deploy/sub/extra.yml", ["deploy/*.yml"]))
        self.assertTrue(path_allowed("deploy/sub/extra.yml", ["deploy/**/*.yml"]))
        self.plan["manual_checks"] = []
        self.assertTrue(plan_issue(self.plan, self.config["root"]))

    def test_new_base_invalidates_acceptance(self):
        self.repo()
        self.put("web/页面.js", "changed")
        git("add", "web")
        accepted = accept_changes.snapshot()
        self.put(accept_changes.receipt_path(), json.dumps({"snapshot": accepted}))
        tree = git("rev-parse", "HEAD^{tree}").decode().strip()
        new_base = git("commit-tree", tree, "-p", "HEAD", "-m", "next").decode().strip()
        git("update-ref", "HEAD", new_base)
        with self.assertRaisesRegex(RuntimeError, "baseline"):
            accept_changes.verify()

    def test_no_ui_and_unplanned_features(self):
        self.repo()
        self.put("src/shared.py", "def load():\n    return 1\ndef save():\n    x = 3\n    return 2\n")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(change_report.report([]), 0)
        self.assertIn("计划外命中\n- 写入", out.getvalue())
        self.assertIn("运行示例", out.getvalue())
