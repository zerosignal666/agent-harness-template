"""使用 Python 标准库验证 Harness 核心，不依赖目标项目技术栈。"""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import harness


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


class HarnessTests(unittest.TestCase):
    def test_schema_rejects_unknown_property(self):
        schema = {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
            "additionalProperties": False,
        }
        with self.assertRaisesRegex(harness.HarnessError, "H126"):
            harness.validate_schema({"name": "ok", "extra": True}, schema)

    def test_schema_rejects_empty_list(self):
        schema = {"type": "array", "items": {"type": "string"}, "minItems": 1}
        with self.assertRaisesRegex(harness.HarnessError, "H124"):
            harness.validate_schema([], schema)

    def test_project_identity_must_match_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project_file = root / ".harness" / "project.json"
            write_json(
                project_file,
                {
                    "project_id": "another-copy",
                    "edition": "test",
                    "harness_version": 2,
                    "template_mode": True,
                    "environment_checks": [],
                    "managed": {"root_files": [], "directories": [], "suffixes": [], "exclude_directories": []},
                    "checks": [{"name": "self", "command": ["echo", "ok"]}],
                },
            )
            with patch.object(harness, "ROOT", root), patch.object(harness, "PROJECT_FILE", project_file):
                with self.assertRaisesRegex(harness.HarnessError, "H104"):
                    harness.validate_project()

    def test_unfinished_feature_requires_verification(self):
        schema = {
            "type": "object",
            "properties": {"features": {"type": "array", "items": {"type": "object"}}},
            "required": ["features"],
        }
        feature = {
            "id": "feat-001", "name": "test", "description": "test",
            "dependencies": [], "status": "in-progress", "evidence": "",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_json(root / "feature_list.schema.json", schema)
            write_json(root / "feature_list.json", {"features": [feature]})
            with patch.object(harness, "ROOT", root):
                with self.assertRaisesRegex(harness.HarnessError, "H134"):
                    harness.validate_features()

    def test_tree_digest_is_order_independent(self):
        self.assertEqual(
            harness.tree_digest({"b": "2", "a": "1"}),
            harness.tree_digest({"a": "1", "b": "2"}),
        )

    def test_changed_since_session_uses_content_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            session_file = Path(directory) / "session.json"
            write_json(session_file, {"baseline_files": {"src/main.rs": "old-hash"}})
            with patch.object(harness, "SESSION_FILE", session_file), patch.object(
                harness,
                "snapshot",
                return_value={"src/main.rs": "new-hash"},
            ):
                self.assertEqual(harness.changed_since_session({}), ["src/main.rs"])

    def test_active_session_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            session_file = Path(directory) / "session.json"
            write_json(session_file, {"status": "active"})
            with patch.object(harness, "SESSION_FILE", session_file), patch.object(
                harness,
                "validate_state",
                return_value=({"project_id": "demo"}, {"id": "feat-001"}),
            ):
                with self.assertRaisesRegex(harness.HarnessError, "H211"):
                    harness.command_start(SimpleNamespace(feature="feat-001"))

    def test_suffixes_empty_manages_any_language(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src").mkdir()
            for name in ("main.rs", "index.ts", "Program.cs", "Main.java", "main.go"):
                (root / "src" / name).write_text(name, encoding="utf-8")
            project = {
                "managed": {
                    "root_files": [], "directories": ["src"],
                    "suffixes": [], "exclude_directories": [],
                }
            }
            with patch.object(harness, "ROOT", root):
                self.assertEqual(len(harness.managed_files(project)), 5)

    def test_nested_generated_directories_are_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tests" / "__pycache__").mkdir(parents=True)
            (root / "app" / "node_modules" / "pkg").mkdir(parents=True)
            (root / "tests" / "real.ts").write_text("ok", encoding="utf-8")
            (root / "tests" / "__pycache__" / "test.pyc").write_bytes(b"cache")
            (root / "app" / "node_modules" / "pkg" / "index.js").write_text("generated", encoding="utf-8")
            project = {
                "managed": {
                    "root_files": [], "directories": ["tests", "app"],
                    "suffixes": [], "exclude_directories": ["__pycache__", "node_modules"],
                }
            }
            with patch.object(harness, "ROOT", root):
                files = harness.managed_files(project)
            self.assertEqual([path.name for path in files], ["real.ts"])


if __name__ == "__main__":
    unittest.main()
