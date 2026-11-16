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
        self.bundle.mkdir()
        self.worktree.mkdir()
        (self.bundle / "index.md").write_text("# index\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *extra):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--bundle", str(self.bundle), "--tracker-id", "T-1",
             "--worktree", str(self.worktree), "--runtime-dir", str(self.runtime), *extra],
            capture_output=True, text=True,
        )

    def test_dry_run_uses_configured_sonnet_without_writing_runtime(self):
        result = self.run_script("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        state = json.loads(result.stdout)
        self.assertEqual(state["model"], "sonnet")
        command = state["command"]
        self.assertEqual(command[command.index("--model") + 1], "sonnet")
        self.assertIn("Agent", command)
        self.assertEqual(command[command.index("--add-dir") + 1], str(self.bundle.resolve()))
        self.assertNotIn("--fallback-model", command)
        self.assertFalse(self.runtime.exists())

    def test_override_and_invalid_effort(self):
        state = json.loads(self.run_script("--dry-run", "--model", "opus").stdout)
        self.assertEqual(state["model"], "opus")
        self.assertEqual(self.run_script("--dry-run", "--reasoning-effort", "huge").returncode, 2)

    def test_runtime_inside_worktree_is_rejected(self):
        self.runtime = self.worktree / "rt"
        self.assertEqual(self.run_script("--dry-run").returncode, 2)

    def test_receipt_validation(self):
        schema = json.loads(launch_worker.RECEIPT_SCHEMA.read_text(encoding="utf-8"))
        receipt = {key: [] for key in schema["required"]}
        receipt.update(status="implemented")
        self.assertEqual(launch_worker.validate_receipt(receipt), [])
        self.assertIn("invalid status: 'done'", launch_worker.validate_receipt({**receipt, "status": "done"}))
        self.assertEqual(launch_worker.extract_receipt({"result": json.dumps(receipt)}), receipt)


if __name__ == "__main__":
    unittest.main()
