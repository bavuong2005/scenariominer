"""Regression checks for Gemini agent-panel transcript discovery (no IDE needed)."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "log_antigravity", Path(__file__).resolve().parents[1] / "scripts/log_antigravity.py",
)
logger = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(logger)


class AntigravityLogTests(unittest.TestCase):
    def test_gemini_path_without_cwd_and_utf8_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            brain = Path(tmp)
            transcript = brain / "conversation" / ".system_generated/logs/transcript.jsonl"
            transcript.parent.mkdir(parents=True)
            entries = [
                {"type": "USER_INPUT", "source": "USER_EXPLICIT", "step_index": 0,
                 "content": "<USER_REQUEST>Sửa giao diện</USER_REQUEST>", "created_at": "2026-11-28T06:00:00Z"},
                {"type": "PLANNER_RESPONSE", "tool_calls": [
                    {"name": "read_file", "args": {"Path": json.dumps(r"D:\study\Vin\P-055\app.py")}},
                ]},
            ]
            transcript.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8-sig")
            found = list(logger.iter_user_inputs([brain], None, None, logger._normalize(r"D:\study\Vin\P-055")))
            self.assertEqual([e["text"] for e in found], ["Sửa giao diện"])
            other = list(logger.iter_user_inputs([brain], None, None, logger._normalize(r"D:\study\Vin\P-999")))
            self.assertEqual(other, [])

    def test_legacy_cwd_and_new_paths(self):
        for key in ("Cwd", "cwd", "AbsolutePath", "DirectoryPath", "SearchPath", "Path"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                transcript = Path(tmp) / "transcript.jsonl"
                transcript.write_text(json.dumps({"tool_calls": [{"args": {key: r"D:\study\Vin\P-055"}}]}))
                self.assertTrue(logger._conv_matches_repo(logger._conv_cwds(transcript), logger._normalize(r"D:\study\Vin\P-055")))

    def test_prompt_text_is_not_workspace_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = Path(tmp) / "transcript.jsonl"
            transcript.write_text(json.dumps({"content": r"Check D:\study\Vin\P-055", "tool_calls": [{"args": {"Path": "relative.py"}}]}))
            self.assertEqual(logger._conv_cwds(transcript), set())

    def test_archived_ids_are_not_imported_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "archive").mkdir()
            (root / "archive/2026-11-28.jsonl").write_text(
                json.dumps({"entry_id": "antigravity-conversation-00000"}), encoding="utf-8-sig",
            )
            self.assertIn("antigravity-conversation-00000", logger.get_logged_entry_ids(root / "session.jsonl"))


if __name__ == "__main__":
    unittest.main()
