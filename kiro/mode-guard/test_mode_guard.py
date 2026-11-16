"""Tests for mode_guard.py. Run: python3 -m unittest test_mode_guard (from this directory)."""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "mode_guard.py"


class ModeGuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.env = dict(os.environ, KIRO_MODE_GUARD_HOME=str(self.home / "guard"), KIRO_SESSION_ID="sess-1")

    def tearDown(self):
        self.tmp.cleanup()

    def fire(self, event, **extra_env):
        env = dict(self.env, **extra_env)
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], input=json.dumps(event), capture_output=True, text=True, env=env
        )
        return proc.returncode, proc.stdout, proc.stderr

    def state(self):
        path = self.home / "guard" / "state" / "sess-1.json"
        return json.loads(path.read_text()) if path.exists() else None

    def activate(self, mode="execute"):
        reply = f"Done.\n\nMode: ${mode} · DISC-1 · Next: open the PR\n[OPTIONS: a | b]"
        self.assertEqual(self.fire({"hook_event_name": "stop", "assistant_response": reply})[0], 0)

    def test_stop_records_and_exit_clears(self):
        self.activate()
        self.assertEqual(self.state()["mode"], "execute")
        self.assertEqual(self.state()["tracker"], "DISC-1")
        self.assertEqual(self.state()["next"], "open the PR")
        self.fire({"hook_event_name": "stop", "assistant_response": "Mode: $execute exited · DISC-1"})
        self.assertIsNone(self.state())

    def test_no_state_is_silent(self):
        code, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "merge it"})
        self.assertEqual((code, out), (0, ""))
        code, _, _ = self.fire({"hook_event_name": "preToolUse", "tool_input": {"command": "git push origin x"}})
        self.assertEqual(code, 0)

    def test_prompt_reminder_routing_and_drift(self):
        self.activate()
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "tạo PR giúp mình"})
        self.assertIn("[MODE GUARD] $execute is active (DISC-1)", out)
        self.assertIn("post-merge-cleanup.md", out)
        self.assertNotIn("WARNING", out)
        self.fire({"hook_event_name": "stop", "assistant_response": "PR created."})
        self.assertTrue(self.state()["drift"])
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "ok"})
        self.assertIn("WARNING", out)

    def test_pre_tool_gate(self):
        self.activate()
        self.fire({"hook_event_name": "userPromptSubmit", "prompt": "commit it"})
        push = {"hook_event_name": "preToolUse", "tool_name": "execute_bash",
                "tool_input": {"command": "GIT_SSH_COMMAND='ssh -i k' git -C /r push origin feat"}}
        code, _, err = self.fire(push)
        self.assertEqual(code, 2)
        self.assertIn("has not written the bound bundle", err)
        # Unguarded commands pass.
        self.assertEqual(self.fire({"hook_event_name": "preToolUse",
                                    "tool_input": {"command": "git log --grep merge"}})[0], 0)
        bundle = self.home / "repo" / "discussion" / "2026-09-29-x"
        bundle.mkdir(parents=True)
        (bundle / "index.md").write_text("## Required references\n- references/completion.md\n")
        self.fire({"hook_event_name": "postToolUse", "tool_name": "fs_write",
                   "tool_input": {"command": "strReplace", "path": str(bundle / "index.md")}})
        self.assertEqual(self.state()["bundle"], bundle.as_posix())
        self.assertEqual(self.fire(push)[0], 0)
        merge = {"hook_event_name": "preToolUse", "tool_input": {"command": "tea pr merge 16"}}
        code, _, err = self.fire(merge)
        self.assertEqual(code, 2)
        self.assertIn("post-merge-cleanup.md", err)
        (bundle / "index.md").write_text("- references/post-merge-cleanup.md\n")
        self.assertEqual(self.fire(merge)[0], 0)

    def test_discuss_and_plan_modes_and_handoff(self):
        self.activate("discuss")
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "commit giúp mình"})
        self.assertIn("[MODE GUARD] $discuss is active", out)
        self.assertIn("Scoped Action Authorization", out)
        self.assertEqual(self.fire({"hook_event_name": "preToolUse",
                                    "tool_input": {"command": "git commit -m x"}})[0], 2)
        self.activate("plan")
        self.assertEqual(self.state()["mode"], "plan")
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "push it"})
        self.assertIn("Plan-First Boundary", out)
        self.activate("execute")
        self.assertEqual(self.state()["mode"], "execute")

    def test_shell_bundle_write_and_unrecorded_work(self):
        self.activate()
        self.fire({"hook_event_name": "userPromptSubmit", "prompt": "run the tests"})
        self.fire({"hook_event_name": "postToolUse", "tool_name": "execute_bash",
                   "tool_input": {"command": "cd app && npm test"}})
        self.activate()
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "ok"})
        self.assertIn("did work", out)
        self.fire({"hook_event_name": "postToolUse", "tool_name": "execute_bash",
                   "tool_input": {"command": "cd /r/plans/2026-10-08-no2-x && python3 - <<'EOF'\nx\nEOF"}})
        self.activate()
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "ok"})
        self.assertIn("file tools, not shell scripts", out)
        self.fire({"hook_event_name": "postToolUse", "tool_name": "fs_write",
                   "tool_input": {"command": "strReplace", "path": "/r/plans/2026-10-08-no2-x/evidence.md"}})
        self.activate()
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "ok"})
        self.assertNotIn("did work", out)

    def test_observer_reminds_and_reclaims(self):
        self.activate()
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit",
                               "prompt": "từ bây giờ bạn sẽ không cần ghi vào bundle nữa"})
        self.assertIn("Observer:", out)
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "s2 is idle now"})
        self.assertIn("take the writer role back now", out)
        self.fire({"hook_event_name": "userPromptSubmit", "prompt": "please update the bundle"})
        self.assertFalse(self.state()["observer"])

    def write_phase(self, bundle, status, tasks):
        phase = bundle / "phases" / "P01-model.md"
        phase.parent.mkdir(parents=True, exist_ok=True)
        phase.write_text(f"# P01: model\n\nStatus: {status}\nDepends on: None\n\n## Tasks\n{tasks}\n"
                         "## Verification\n- [ ] phase check run at the wave gate\n", encoding="utf-8")
        self.fire({"hook_event_name": "postToolUse", "tool_name": "fs_write",
                   "tool_input": {"command": "strReplace", "path": str(phase)}})

    def shell(self, command):
        return self.fire({"hook_event_name": "preToolUse", "tool_name": "execute_bash",
                          "tool_input": {"command": command}})

    def test_completed_phase_with_open_tasks_blocks_shell_work(self):
        bundle = self.home / "repo" / "plans" / "p-1"
        self.activate()
        self.write_phase(bundle, "In progress", "- [x] add model\n- [~] add tests\n")
        self.assertEqual(self.shell("npm test")[0], 0)
        self.write_phase(bundle, "Completed", "- [x] add model\n1. [ ] add tests\n")
        code, _, err = self.shell("npm test")
        self.assertEqual(code, 2)
        self.assertIn("P01 is `Status: Completed` but 1 task item(s)", err)
        self.assertEqual(self.shell("git status")[0], 0)
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "next phase"})
        self.assertIn("task item(s)", out)
        self.write_phase(bundle, "Completed", "- [x] add model\n- [x] add tests\n")
        code, _, err = self.shell("git commit -m x")
        self.assertEqual(code, 2)
        self.assertIn("index.md (Active Snapshot and Resume Checkpoint) has not been updated", err)
        self.fire({"hook_event_name": "postToolUse", "tool_name": "fs_write",
                   "tool_input": {"command": "strReplace", "path": str(bundle / "index.md")}})
        self.assertNotIn("phase_gate", self.state())
        self.assertEqual(self.shell("npm test")[0], 0)

    def test_phase_gate_across_sessions(self):
        bundle = self.home / "repo" / "plans" / "p-1"
        (bundle / "phases").mkdir(parents=True)
        index = bundle / "index.md"
        index.write_text("# index\n")

        def phase(pid, status, tasks):
            path = bundle / "phases" / f"{pid}-x.md"
            path.write_text(f"# {pid}\n\nStatus: {status}\n\n## Tasks\n{tasks}\n", encoding="utf-8")
            return path

        def wrote(session, path):
            self.fire({"hook_event_name": "postToolUse", "tool_name": "fs_write",
                       "tool_input": {"command": "strReplace", "path": str(path)}}, KIRO_SESSION_ID=session)

        def test_run(session):
            return self.fire({"hook_event_name": "preToolUse", "tool_name": "execute_bash",
                              "tool_input": {"command": "npm test"}}, KIRO_SESSION_ID=session)

        def start(session):
            reply = "Mode: $execute · DISC-1 · Next: P02"
            self.fire({"hook_event_name": "stop", "assistant_response": reply}, KIRO_SESSION_ID=session)

        p01 = phase("P01", "Completed", "- [x] a\n")
        start("A")
        wrote("A", phase("P02", "Completed", "- [ ] a\n"))
        self.assertIn("P02 is `Status: Completed`", test_run("A")[2])
        start("B")
        wrote("B", bundle / "evidence.md")
        self.assertIn("P02 is `Status: Completed`", test_run("B")[2])
        wrote("B", phase("P02", "Completed", "- [x] a\n"))
        self.assertIn("P02 was marked Completed", test_run("B")[2])
        wrote("B", index)
        fixed_at = os.path.getmtime(bundle / "phases" / "P02-x.md")
        os.utime(index, (fixed_at, fixed_at))
        self.assertEqual(test_run("B")[0], 0)
        self.assertEqual(test_run("A")[0], 0)
        phase("P01", "Completed", "- [x] a\n\nNote: verified again\n")
        wrote("B", p01)
        self.assertEqual(test_run("B")[0], 0)

    def test_linear_plan_gate_without_phases(self):
        bundle = self.home / "repo" / "plans" / "p-1"
        bundle.mkdir(parents=True)

        def write(name, text):
            (bundle / name).write_text(text, encoding="utf-8")
            self.fire({"hook_event_name": "postToolUse", "tool_name": "fs_write",
                       "tool_input": {"command": "strReplace", "path": str(bundle / name)}})

        self.activate()
        write("plan.md", "# Plan\n\n- [x] S1 api\n- [ ] S2 tests\n")
        write("verification.md", "# Verification\n\n- [~] V1 unit\n")
        write("index.md", "# Plan Record\n\nStatus: In progress\n")
        self.assertEqual(self.shell("npm test")[0], 0)
        write("index.md", "# Plan Record\n\nStatus: Implemented\n")
        code, _, err = self.shell("git commit -m x")
        self.assertEqual(code, 2)
        self.assertIn("index.md is `Status: Implemented` but 2 checklist item(s)", err)
        self.assertEqual(self.shell("git status")[0], 0)
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "commit đi"})
        self.assertIn("checklist item(s) in plan.md or verification.md", out)
        write("plan.md", "# Plan\n\n- [x] S1 api\n- [x] S2 tests\n")
        self.assertIn("1 checklist item(s)", self.shell("npm test")[2])
        write("verification.md", "# Verification\n\n- [!] V1 unit (blocked: no fixture)\n")
        self.assertNotIn("phase_gate", self.state())
        self.assertEqual(self.shell("npm test")[0], 0)
        # A bundle with phase files keeps the per-phase gate only.
        write("plan.md", "# Plan\n\n- [ ] S3 later\n")
        self.assertEqual(self.shell("npm test")[0], 2)
        (bundle / "phases").mkdir()
        (bundle / "phases" / "P01-x.md").write_text("Status: In progress\n\n## Tasks\n- [ ] a\n", encoding="utf-8")
        write("index.md", "# Plan Record\n\nStatus: Implemented\n")
        self.assertEqual(self.shell("npm test")[0], 0)

    def test_bad_input_never_breaks(self):
        proc = subprocess.run([sys.executable, str(SCRIPT)], input="not json", capture_output=True,
                              text=True, env=self.env)
        self.assertEqual(proc.returncode, 0)

    @unittest.skipIf(os.name == "nt", "Windows installs .cmd wrappers; see test_windows_install_writes_cmd_wrappers")
    def test_install_is_idempotent(self):
        agent = self.home / "agent.json"
        agent.write_text(json.dumps({"name": "a", "hooks": {"postToolUse": [{"command": "audit"}]}}))
        args = [sys.executable, str(SCRIPT), "install", "--hooks-dir", str(self.home / "hooks"), "--agent", str(agent)]
        subprocess.run(args, check=True, capture_output=True)
        subprocess.run(args, check=True, capture_output=True)
        hooks = json.loads(agent.read_text())["hooks"]
        self.assertEqual(hooks["postToolUse"][0], {"command": "audit"})
        self.assertEqual(len(hooks["postToolUse"]), 3)
        self.assertEqual(hooks["postToolUse"][2]["matcher"], "execute_bash")
        for trigger in ("userPromptSubmit", "stop", "preToolUse"):
            self.assertEqual(len(hooks[trigger]), 1)
        wrapper = self.home / "hooks" / "mode-guard-pre.sh"
        self.assertIn("# event: preToolUse", wrapper.read_text())
        self.assertTrue(os.access(wrapper, os.X_OK))

    def test_windows_bundle_path_and_console_encoding(self):
        # A cp1252 console must neither garble the `·` of a mode line nor drop the reminder.
        self.env["PYTHONIOENCODING"] = "cp1252"
        self.activate()
        self.assertEqual(self.state()["tracker"], "DISC-1")
        _, out, _ = self.fire({"hook_event_name": "userPromptSubmit", "prompt": "tạo PR giúp mình"})
        self.assertIn("Mode: $execute · DISC-1", out)
        self.fire({"hook_event_name": "postToolUse",
                   "tool_input": {"path": "C:\\repo\\discussion\\2026-10-12-x\\index.md"}})
        self.assertEqual(self.state()["bundle"], "C:/repo/discussion/2026-10-12-x")
        self.assertEqual(self.fire({"hook_event_name": "preToolUse",
                                    "tool_input": {"command": "git.exe push origin feat"}})[0], 0)
        self.fire({"hook_event_name": "userPromptSubmit", "prompt": "merge"})
        self.assertEqual(self.fire({"hook_event_name": "preToolUse",
                                    "tool_input": {"command": "glab.exe mr merge 5"}})[0], 2)

    def test_windows_install_writes_cmd_wrappers(self):
        spec = importlib.util.spec_from_file_location("mode_guard", SCRIPT)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        agent = self.home / "agent.json"
        agent.write_text(json.dumps({"name": "a"}))
        crew = self.home / "config.json"
        crew.write_text(json.dumps({"agent": {"kiro_hooks": {"stop": [{"command": "C:/x.cmd"}]}}}))
        hooks_dir = self.home / "my hooks"
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(2):
                guard.install(hooks_dir, [agent], [crew], windows=True)
        self.assertFalse(list(hooks_dir.glob("*.sh")))
        body = (hooks_dir / "mode-guard-pre.cmd").read_bytes().decode("utf-8")
        self.assertIn("rem event: preToolUse\r\nrem matcher: execute_bash\r\n", body)
        self.assertIn(f'"{hooks_dir / "mode-guard" / "mode_guard.py"}"', body)
        self.assertTrue(body.endswith("exit /b %ERRORLEVEL%\r\n"))
        pre = str(hooks_dir / "mode-guard-pre.cmd")
        self.assertEqual(json.loads(agent.read_text())["hooks"]["preToolUse"],
                         [{"command": f'"{pre}"', "matcher": "execute_bash"}])
        crew_hooks = json.loads(crew.read_text())["agent"]["kiro_hooks"]
        self.assertEqual(crew_hooks["preToolUse"], [{"command": pre, "matcher": "execute_bash"}])
        self.assertEqual(len(crew_hooks["stop"]), 2)


if __name__ == "__main__":
    unittest.main()
