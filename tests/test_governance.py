from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.governance.scanner import scan_project
from tools.architecture.validate import validate
from tools.dev.plan_utils import check_approval, plan_hash
import json


class GovernanceTests(unittest.TestCase):
    def make_workspace(self, base: Path):
        (base / "src" / "core").mkdir(parents=True)
        (base / "src" / "feature").mkdir(parents=True)
        (base / "architecture").mkdir()
        (base / "src" / "core" / "helper.py").write_text("def run():\n    return 1\n", encoding="utf-8")
        (base / "src" / "feature" / "main.py").write_text("from core.helper import run\nrun()\n", encoding="utf-8")
        (base / "architecture" / "project.yml").write_text(
            "project:\n  name: Test\n  source_roots: [src]\n  include_dirs: []\n  ignore_dirs: [__pycache__]\n  extensions:\n    .py: python\n", encoding="utf-8")
        (base / "architecture" / "modules.yml").write_text(
            "modules:\n  - id: core\n    name: Core\n    path: src/core\n    parent: null\n    responsibility: Core utilities\n    allowed_dependencies: []\n  - id: feature\n    name: Feature\n    path: src/feature\n    parent: null\n    responsibility: Feature behavior\n    allowed_dependencies: [core]\n", encoding="utf-8")
        (base / "architecture" / "constraints.yml").write_text(
            "validation:\n  enforce_allowed_dependencies: true\n  forbid_cycles: true\n  fail_on_unmapped_source_files: true\n  fail_on_unsupported_languages: false\n  fail_on_missing_module_paths: true\nrules: []\n", encoding="utf-8")
        from tools.governance.config import load_config
        return load_config(base)

    def test_python_dependency_is_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            config = self.make_workspace(Path(temp))
            report = scan_project(config)
            self.assertEqual(len(report["detected_edges"]), 1)
            self.assertEqual(report["detected_edges"][0]["from"], "feature")
            self.assertEqual(report["detected_edges"][0]["to"], "core")

    def test_allowed_dependency_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            config = self.make_workspace(Path(temp))
            report = scan_project(config)
            self.assertEqual(validate(config, report), [])

    def test_undeclared_dependency_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            config = self.make_workspace(Path(temp))
            config["modules"][1]["allowed_dependencies"] = []
            report = scan_project(config)
            issues = validate(config, report)
            self.assertTrue(any("Undeclared dependency" in issue for issue in issues))

    def test_unmapped_source_file_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            config = self.make_workspace(Path(temp))
            extra = config["root"] / "src" / "orphan.py"
            extra.write_text("x = 1\n", encoding="utf-8")
            report = scan_project(config)
            issues = validate(config, report)
            self.assertTrue(any("not owned by a registered module" in issue for issue in issues))

    def test_javascript_relative_dependency_is_detected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / "src" / "core").mkdir(parents=True)
            (base / "src" / "feature").mkdir(parents=True)
            (base / "architecture").mkdir()
            (base / "src" / "core" / "util.ts").write_text("export const value = 1;\n", encoding="utf-8")
            (base / "src" / "feature" / "index.ts").write_text("import { value } from '../core/util';\n", encoding="utf-8")
            (base / "architecture" / "project.yml").write_text(
                "project:\n  name: Test\n  source_roots: [src]\n  include_dirs: []\n  ignore_dirs: []\n  extensions:\n    .ts: typescript\n", encoding="utf-8")
            (base / "architecture" / "modules.yml").write_text(
                "modules:\n  - id: core\n    name: Core\n    path: src/core\n    parent: null\n    responsibility: Core\n    allowed_dependencies: []\n  - id: feature\n    name: Feature\n    path: src/feature\n    parent: null\n    responsibility: Feature\n    allowed_dependencies: [core]\n", encoding="utf-8")
            (base / "architecture" / "constraints.yml").write_text(
                "validation:\n  enforce_allowed_dependencies: true\n  forbid_cycles: true\n  fail_on_unmapped_source_files: true\n  fail_on_unsupported_languages: false\n  fail_on_missing_module_paths: true\nrules: []\n", encoding="utf-8")
            from tools.governance.config import load_config
            report = scan_project(load_config(base))
            self.assertEqual(report["detected_edges"][0]["from"], "feature")
            self.assertEqual(report["detected_edges"][0]["to"], "core")

    def test_approval_receipt_is_invalidated_when_plan_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            self.make_workspace(base)
            plans = base / ".agent" / "plans"
            plans.mkdir(parents=True)
            plan = {
                "task_id": "TASK-1", "title": "Test", "status": "pending_approval",
                "summary": "Add a tested feature.", "approved_modules": ["feature"],
                "allowed_paths": ["src/**", "tests/**"], "acceptance_criteria": ["Test passes"]
            }
            raw = (json.dumps(plan, indent=2) + "\n").encode("utf-8")
            (plans / "active.json").write_bytes(raw)
            (plans / "approval.json").write_text(json.dumps({"task_id": "TASK-1", "plan_sha256": plan_hash(raw)}), encoding="utf-8")
            valid, _, _ = check_approval(base)
            self.assertTrue(valid)
            (plans / "active.json").write_text(json.dumps({**plan, "summary": "Changed after approval"}), encoding="utf-8")
            valid, message, _ = check_approval(base)
            self.assertFalse(valid)
            self.assertIn("stale", message)


if __name__ == "__main__":
    unittest.main()
