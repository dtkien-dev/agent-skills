import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "launch_worker.py"
sys.path.insert(0, str(SCRIPT.parent))

import launch_worker  # noqa: E402


class LaunchWorkerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.bundle = root / "bundle"
        self.worktree = root / "worktree"
        self.runtime = root / "runtime"
        self.skill = root / "SKILL.md"
        self.bundle.mkdir()
        self.worktree.mkdir()
        (self.bundle / "index.md").write_text("# index\n", encoding="utf-8")
        self.skill.write_text("# execute\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *extra):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--bundle", str(self.bundle), "--tracker-id", "T-1",
             "--worktree", str(self.worktree), "--runtime-dir", str(self.runtime),
             "--execute-skill", str(self.skill), *extra],
            capture_output=True, text=True,
        )

    def test_dry_run_uses_auto_without_writing_runtime(self):
        result = self.run_script("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        state = json.loads(result.stdout)
        command = state["command"]
        self.assertEqual(command[command.index("--model") + 1], "auto")
        self.assertIn("--trust-tools=fs_read,fs_write,execute_bash", command)
        self.assertNotIn("--trust-all-tools", command)
        self.assertNotIn("--effort", command)
        self.assertFalse(self.runtime.exists())

    def test_non_auto_model_is_rejected(self):
        config = Path(self.tmp.name) / "worker.toml"
        config.write_text('model = "claude-sonnet-5"\ntrusted_tools = ["fs_read"]\n', encoding="utf-8")
        result = self.run_script("--dry-run", "--config", str(config))
        self.assertEqual(result.returncode, 2)
        self.assertIn("must be 'auto'", result.stderr)

    def test_model_override_flag_does_not_exist(self):
        self.assertEqual(self.run_script("--dry-run", "--model", "claude-haiku-4.5").returncode, 2)

    def test_runtime_inside_worktree_is_rejected(self):
        self.runtime = self.worktree / "rt"
        self.assertEqual(self.run_script("--dry-run").returncode, 2)

    def test_receipt_extraction_and_validation(self):
        schema = json.loads(launch_worker.RECEIPT_SCHEMA.read_text(encoding="utf-8"))
        receipt = {key: [] for key in schema["required"]}
        receipt.update(status="implemented")
        self.assertEqual(launch_worker.validate_receipt(receipt), [])
        parsed, problems = launch_worker.extract_receipt({"finalText": "```json\n" + json.dumps(receipt) + "\n```"})
        self.assertEqual((parsed, problems), (receipt, []))
        prose = "Reading {the skill}.\n\n" + json.dumps(receipt, indent=2)
        self.assertEqual(launch_worker.extract_receipt({"finalText": prose}), (receipt, []))
        parsed, problems = launch_worker.extract_receipt({"finalText": json.dumps(receipt) + " done", "finalTextTruncated": True})
        self.assertIsNone(parsed)
        self.assertEqual(problems, ["final text was truncated", "final text does not end with a JSON object"])


if __name__ == "__main__":
    unittest.main()
