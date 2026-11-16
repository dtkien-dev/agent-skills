"""Tests for mode_guard.py. Run: python3 -m unittest test_mode_guard (from this directory)."""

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
        self.env = dict(os.environ, CLAUDE_MODE_GUARD_HOME=str(self.home / "guard"))
        self.transcript = self.home / "transcript.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def fire(self, event, session="sess-1"):
        event = dict(event, session_id=session)
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], input=json.dumps(event), capture_output=True, text=True, env=self.env
        )
        return proc.returncode, proc.stdout, proc.stderr

    def state(self, session="sess-1"):
        path = self.home / "guard" / "state" / f"{session}.json"
        return json.loads(path.read_text()) if path.exists() else None

    def stop(self, reply):
        lines = [
            {"type": "user", "message": {"role": "user", "content": "hi"}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}},
        ]
        self.transcript.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
        return self.fire({"hook_event_name": "Stop", "transcript_path": str(self.transcript)})

    def activate(self, mode="execute"):
        self.assertEqual(self.stop(f"Done.\n\nMode: /{mode} · DISC-1 · Next: open the PR")[0], 0)

    def test_stop_records_and_exit_clears(self):
        self.activate()
        self.assertEqual(self.state()["mode"], "execute")
        self.assertEqual(self.state()["tracker"], "DISC-1")
        self.assertEqual(self.state()["next"], "open the PR")
        self.stop("Mode: /execute exited · DISC-1")
        self.assertIsNone(self.state())

    def test_stop_accepts_last_assistant_message_and_kiro_token(self):
        self.fire({"hook_event_name": "Stop", "last_assistant_message": "Mode: $plan · P-1 · Next: approve"})
        self.assertEqual(self.state()["mode"], "plan")

    def test_state_is_per_session(self):
        self.activate()
        self.assertIsNone(self.state("sess-2"))
        code, _, _ = self.fire({"hook_event_name": "PreToolUse", "tool_input": {"command": "git push"}}, "sess-2")
        self.assertEqual(code, 0)

    def test_no_state_is_silent(self):
        code, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "merge it"})
        self.assertEqual((code, out), (0, ""))
        code, _, _ = self.fire({"hook_event_name": "PreToolUse", "tool_input": {"command": "git push origin x"}})
        self.assertEqual(code, 0)

    def test_prompt_reminder_routing_and_drift(self):
        self.activate()
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "tạo PR giúp mình"})
        self.assertIn("[MODE GUARD] /execute is active (DISC-1)", out)
        self.assertIn("post-merge-cleanup.md", out)
        self.assertNotIn("WARNING", out)
        self.stop("PR created.")
        self.assertTrue(self.state()["drift"])
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "ok"})
        self.assertIn("WARNING", out)

    def test_pre_tool_gate(self):
        self.activate()
        self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "commit it"})
        push = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                "tool_input": {"command": "GIT_SSH_COMMAND='ssh -i k' git -C /r push origin feat"}}
        code, _, err = self.fire(push)
        self.assertEqual(code, 2)
        self.assertIn("has not written the bound bundle", err)
        # Unguarded commands pass.
        self.assertEqual(self.fire({"hook_event_name": "PreToolUse",
                                    "tool_input": {"command": "git log --grep merge"}})[0], 0)
        bundle = self.home / "repo" / "discussion" / "2026-09-29-x"
        bundle.mkdir(parents=True)
        (bundle / "index.md").write_text("## Required references\n- references/completion.md\n")
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "Edit",
                   "tool_input": {"file_path": str(bundle / "index.md")}})
        self.assertEqual(self.state()["bundle"], bundle.as_posix())
        self.assertEqual(self.fire(push)[0], 0)
        merge = {"hook_event_name": "PreToolUse", "tool_input": {"command": "tea pr merge 16"}}
        code, _, err = self.fire(merge)
        self.assertEqual(code, 2)
        self.assertIn("post-merge-cleanup.md", err)
        (bundle / "index.md").write_text("- references/post-merge-cleanup.md\n")
        self.assertEqual(self.fire(merge)[0], 0)

    def test_discuss_and_plan_modes_and_handoff(self):
        self.activate("discuss")
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "commit giúp mình"})
        self.assertIn("[MODE GUARD] /discuss is active", out)
        self.assertIn("Scoped Action Authorization", out)
        self.assertEqual(self.fire({"hook_event_name": "PreToolUse",
                                    "tool_input": {"command": "git commit -m x"}})[0], 2)
        self.activate("plan")
        self.assertEqual(self.state()["mode"], "plan")
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "push it"})
        self.assertIn("Plan-First Boundary", out)
        self.activate("execute")
        self.assertEqual(self.state()["mode"], "execute")

    def test_bash_bundle_write_is_unrecorded_work(self):
        self.activate()
        self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "merge it"})
        # A read of the bundle is neither a write nor work.
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "sed -n 1,80p /r/plans/2026-10-08-no2-x/index.md 2>/dev/null"}})
        self.assertNotIn("work_at", self.state())
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "cd /r/plans/2026-10-08-no2-x && python3 - <<'EOF'\nx\nEOF"}})
        self.assertNotIn("bundle_written_at", self.state())
        self.assertEqual(self.fire({"hook_event_name": "PreToolUse",
                                    "tool_input": {"command": "gh pr create"}})[0], 2)
        _, out, _ = self.stop("Done.\n\nMode: /execute · DISC-1 · Next: merge")
        self.assertIn("not shell scripts", json.loads(out)["reason"])

    def test_stop_blocks_unrecorded_work_once(self):
        self.activate()
        self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "run the tests"})
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "cd app && npm run test"}})
        code, out, _ = self.stop("Tests pass.\n\nMode: /execute · DISC-1 · Next: merge")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["decision"], "block")
        # The retry after a block is never blocked again; the next prompt warns instead.
        code, out, _ = self.fire({"hook_event_name": "Stop", "stop_hook_active": True,
                                  "last_assistant_message": "Mode: /execute · DISC-1 · Next: merge"})
        self.assertEqual(out, "")
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "ok"})
        self.assertIn("did work", out)
        # Recording the work clears it.
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "Bash",
                   "tool_input": {"command": "pytest -q"}})
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "Write",
                   "tool_input": {"file_path": "/r/plans/p1/verification.md"}})
        _, out, _ = self.stop("Recorded.\n\nMode: /execute · DISC-1 · Next: merge")
        self.assertEqual(out, "")

    def test_observer_reminds_and_reclaims(self):
        self.activate()
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit",
                               "prompt": "từ bây giờ bạn sẽ không cần ghi vào bundle nữa để tránh conflict"})
        self.assertTrue(self.state()["observer"])
        self.assertIn("Observer:", out)
        self.fire({"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": "pytest"}})
        _, out, _ = self.stop("Done.\n\nMode: /execute · DISC-1 · Next: watch")
        self.assertEqual(out, "")
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit",
                               "prompt": "[Cross-session idle notice] \"s2\" is idle now"})
        self.assertIn("take the writer role back now", out)
        self.assertIn("did work", out)
        self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "đừng quên cập nhật hiện trạng trong bundle nha"})
        self.assertFalse(self.state()["observer"])

    def compact(self):
        with self.transcript.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": "system", "subtype": "compact_boundary", "uuid": "b1"}) + "\n")

    def tool(self, event, tool_name, **tool_input):
        return self.fire({"hook_event_name": event, "tool_name": tool_name, "tool_input": tool_input,
                          "transcript_path": str(self.transcript)})

    def activate_with_bundle(self):
        self.tool("PostToolUse", "Skill", skill="execute")
        self.activate()
        self.tool("PostToolUse", "Write", file_path="D:\\r\\plans\\p-1\\evidence.md")

    def test_skill_call_activates_without_a_mode_line(self):
        self.tool("PostToolUse", "Skill", skill="simplify")
        self.assertIsNone(self.state())
        self.tool("PostToolUse", "Skill", skill="execute")
        self.assertEqual(self.state()["mode"], "execute")
        code, _, err = self.tool("PreToolUse", "Bash", command="git push origin feat")
        self.assertEqual(code, 2)
        self.assertIn("has not written the bound bundle", err)
        self.stop("Working on it.")
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "ok"})
        self.assertIn("previous reply dropped", out)

    def test_typed_mode_command_activates(self):
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "/plan fix the blur"})
        self.assertIn("[MODE GUARD] /plan is active", out)
        self.assertEqual(self.state()["mode"], "plan")

    def test_first_mode_line_keeps_a_bundle_written_after_activation(self):
        self.tool("PostToolUse", "Skill", skill="plan")
        self.tool("PostToolUse", "Write", file_path="/r/plans/p-1/index.md")
        self.activate("plan")
        self.assertEqual(self.state()["bundle"], "/r/plans/p-1")

    def test_compaction_blocks_writes_until_skill_and_bundle_are_read(self):
        self.activate_with_bundle()
        self.compact()
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/a.py")[0], 2)
        self.assertEqual(self.tool("PreToolUse", "PowerShell", command="gh pr edit 1 --body x")[0], 2)
        code, _, err = self.tool("PreToolUse", "Bash", command="gt pr merge 1 --merge --yes")
        self.assertEqual(code, 2)
        self.assertIn("/execute is not recovered", err)
        self.assertIn("D:/r/plans/p-1/index.md", err)
        self.assertEqual(self.tool("PreToolUse", "Bash", command="git status")[0], 0)
        skill = "C:\\Users\\u\\.claude\\skills\\execute\\SKILL.md"
        for partial in (
            ("Bash", {"command": "grep -n Mode ~/.claude/skills/execute/SKILL.md"}),
            ("Bash", {"command": "sed -n '/## Mode Exit/,$p' ~/.claude/skills/execute/SKILL.md"}),
            ("Bash", {"command": "cat ~/.claude/skills/execute/SKILL.md | head -20"}),
            ("PowerShell", {"command": "Get-Content ~/.claude/skills/execute/SKILL.md -TotalCount 20"}),
            ("Read", {"file_path": skill, "limit": 20}),
        ):
            self.tool("PostToolUse", partial[0], **partial[1])
        self.assertEqual(self.state()["recovery"], ["skill", "bundle"])
        self.tool("PostToolUse", "Read", file_path=skill)
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/a.py")[0], 2)
        self.tool("PostToolUse", "Bash", command="cat 'D:/moved/plans/p-1/index.md'")
        self.assertNotIn("recovery", self.state())
        self.assertEqual(self.state()["bundle"], "D:/moved/plans/p-1")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/a.py")[0], 0)

    def test_reloading_the_skill_tool_clears_the_skill_half(self):
        self.activate_with_bundle()
        self.compact()
        self.tool("PostToolUse", "Skill", skill="execute")
        self.assertEqual(self.state()["recovery"], ["bundle"])

    def test_prompt_after_compaction_warns(self):
        self.activate_with_bundle()
        self.compact()
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "ok",
                               "transcript_path": str(self.transcript)})
        self.assertIn("/execute is not recovered", out)

    def test_compaction_before_activation_or_quoted_in_output_does_not_gate(self):
        self.stop("no mode yet")
        self.compact()
        self.tool("PostToolUse", "Skill", skill="execute")
        with self.transcript.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"type": "user", "toolUseResult": '"subtype":"compact_boundary"'}) + "\n")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/a.py")[0], 0)

    def test_exit_line_ends_the_gate(self):
        self.activate_with_bundle()
        self.compact()
        self.stop("Mode: /execute exited · DISC-1")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/a.py")[0], 0)

    def write_phase(self, bundle, status, tasks):
        phase = bundle / "phases" / "P01-model.md"
        phase.parent.mkdir(parents=True, exist_ok=True)
        phase.write_text(f"# P01: model\n\nStatus: {status}\nDepends on: None\n\n## Tasks\n{tasks}\n"
                         "## Verification\n- [ ] phase check run at the wave gate\n", encoding="utf-8")
        self.tool("PostToolUse", "Edit", file_path=str(phase))

    def test_completed_phase_with_open_tasks_blocks_until_ticked(self):
        bundle = self.home / "r" / "plans" / "p-1"
        self.activate_with_bundle()
        self.write_phase(bundle, "In progress", "- [x] add model\n- [~] add tests\n")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 0)
        self.write_phase(bundle, "Completed", "- [x] add model\n1. [~] add tests\n")
        code, _, err = self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")
        self.assertEqual(code, 2)
        self.assertIn("P01 is `Status: Completed` but 1 task item(s)", err)
        self.assertEqual(self.tool("PreToolUse", "Bash", command="pytest -q")[0], 2)
        # Reading and writing the bundle stay allowed so the agent can fix it.
        self.assertEqual(self.tool("PreToolUse", "Bash", command="git status")[0], 0)
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path=str(bundle / "phases" / "P01-model.md"))[0], 0)
        _, out, _ = self.stop("P01 done.\n\nMode: /execute · DISC-1 · Next: P02")
        self.assertIn("task item(s)", json.loads(out)["reason"])
        # Ticking the checklist moves the gate to index.md; an unchecked Verification box does not count.
        self.write_phase(bundle, "Completed", "- [x] add model\n- [!] add tests (blocked: no fixture)\n")
        code, _, err = self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")
        self.assertEqual(code, 2)
        self.assertIn("index.md (Active Snapshot and Resume Checkpoint) has not been updated", err)
        self.tool("PostToolUse", "Edit", file_path=str(bundle / "index.md"))
        self.assertNotIn("phase_gate", self.state())
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 0)
        # Later edits of an already completed phase do not reopen the gate.
        self.write_phase(bundle, "Completed", "- [x] add model\n- [x] add tests\n")
        self.assertNotIn("phase_gate", self.state())

    def test_phase_gate_warns_on_prompt_and_spares_observer(self):
        bundle = self.home / "r" / "plans" / "p-1"
        self.activate_with_bundle()
        self.write_phase(bundle, "Completed", "- [x] add model\n")
        _, out, _ = self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "tiếp phase sau đi"})
        self.assertIn("P01 was marked Completed", out)
        self.fire({"hook_event_name": "UserPromptSubmit", "prompt": "bạn không cần ghi vào bundle nữa"})
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 0)
        _, out, _ = self.stop("Done.\n\nMode: /execute · DISC-1 · Next: P02")
        self.assertEqual(out, "")

    def test_phase_gate_across_sessions(self):
        bundle = self.home / "r" / "plans" / "p-1"
        (bundle / "phases").mkdir(parents=True)
        index = bundle / "index.md"
        index.write_text("# index\n")

        def phase(pid, status, tasks):
            path = bundle / "phases" / f"{pid}-x.md"
            path.write_text(f"# {pid}\n\nStatus: {status}\n\n## Tasks\n{tasks}\n", encoding="utf-8")
            return path

        def edit(session, path, status=None, tasks=None):
            event = {"tool_name": "Edit", "tool_input": {"file_path": str(path)}}
            self.fire(dict(event, hook_event_name="PreToolUse"), session)
            if status is not None:
                phase(path.name.split("-")[0], status, tasks)
            self.fire(dict(event, hook_event_name="PostToolUse"), session)

        def src(session):
            return self.fire({"hook_event_name": "PreToolUse", "tool_name": "Edit",
                              "tool_input": {"file_path": "/r/src/a.py"}}, session)

        def start(session):
            self.fire({"hook_event_name": "PostToolUse", "tool_name": "Skill", "tool_input": {"skill": "execute"}},
                      session)

        p01 = phase("P01", "Completed", "- [x] a\n")
        p02 = phase("P02", "In progress", "- [~] a\n")
        start("A")
        edit("A", p02, "Completed", "- [ ] a\n")
        self.assertIn("P02 is `Status: Completed` but 1 task item(s)", src("A")[2])
        # Session B finds a phase another session left inconsistent as soon as it binds the bundle.
        start("B")
        edit("B", bundle / "evidence.md")
        code, _, err = src("B")
        self.assertEqual(code, 2)
        self.assertIn("P02 is `Status: Completed`", err)
        # B fixes the record; the stale gate in A is rechecked from disk and lifts without a write by A.
        edit("B", p02, "Completed", "- [x] a\n")
        self.assertIn("P02 was marked Completed", src("B")[2])
        edit("B", index)
        fixed_at = os.path.getmtime(p02)
        os.utime(index, (fixed_at, fixed_at))  # written right after P02, even on a coarse-mtime filesystem
        self.assertEqual(src("B")[0], 0)
        self.assertEqual(src("A")[0], 0)
        # Editing a phase completed in an earlier session is not a new completion.
        edit("B", p01, "Completed", "- [x] a\n\nNote: verified again\n")
        self.assertEqual(src("B")[0], 0)
        # A real transition in the current session still needs index.md afterwards.
        p03 = phase("P03", "In progress", "- [~] a\n")
        edit("B", p03, "Completed", "- [x] a\n")
        self.assertIn("P03 was marked Completed", src("B")[2])

    def test_linear_plan_gate_without_phases(self):
        bundle = self.home / "r" / "plans" / "p-1"
        bundle.mkdir(parents=True)

        def write(name, text):
            (bundle / name).write_text(text, encoding="utf-8")
            self.tool("PostToolUse", "Edit", file_path=str(bundle / name))

        self.tool("PostToolUse", "Skill", skill="execute")
        self.activate()
        write("plan.md", "# Plan\n\n- [x] S1 api\n- [ ] S2 tests\n")
        write("verification.md", "# Verification\n\n- [~] V1 unit\n")
        write("index.md", "# Plan Record\n\nStatus: In progress\n")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 0)
        write("index.md", "# Plan Record\n\nStatus: Implemented\n")
        code, _, err = self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")
        self.assertEqual(code, 2)
        self.assertIn("index.md is `Status: Implemented` but 2 checklist item(s)", err)
        self.assertEqual(self.tool("PreToolUse", "Bash", command="git commit -m x")[0], 2)
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path=str(bundle / "plan.md"))[0], 0)
        _, out, _ = self.stop("Done.\n\nMode: /execute · DISC-1 · Next: commit")
        self.assertIn("checklist item(s) in plan.md or verification.md", json.loads(out)["reason"])
        write("plan.md", "# Plan\n\n- [x] S1 api\n- [x] S2 tests\n")
        self.assertIn("1 checklist item(s)", self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[2])
        write("verification.md", "# Verification\n\n- [!] V1 unit (blocked: no fixture)\n")
        self.assertNotIn("phase_gate", self.state())
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 0)
        # Fixed on disk by another session: the open gate lifts without a write here.
        write("plan.md", "# Plan\n\n- [ ] S3 later\n")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 2)
        (bundle / "plan.md").write_text("# Plan\n\n- [x] S3 later\n", encoding="utf-8")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 0)
        # A bundle with phase files keeps the per-phase gate only.
        write("plan.md", "# Plan\n\n- [ ] S4 later\n")
        (bundle / "phases").mkdir()
        (bundle / "phases" / "P01-x.md").write_text("Status: In progress\n\n## Tasks\n- [ ] a\n", encoding="utf-8")
        write("index.md", "# Plan Record\n\nStatus: Implemented\n")
        self.assertEqual(self.tool("PreToolUse", "Edit", file_path="/r/src/b.py")[0], 0)

    def test_compaction_recovery_rescans_phases(self):
        self.activate_with_bundle()
        moved =self.home / "moved" / "plans" / "p-1"
        (moved / "phases").mkdir(parents=True)
        (moved / "phases" / "P01-x.md").write_text("Status: Completed\n\n## Tasks\n- [~] a\n", encoding="utf-8")
        self.compact()
        self.tool("PostToolUse", "Skill", skill="execute")
        self.tool("PostToolUse", "Read", file_path=str(moved / "index.md"))
        code, _, err = self.tool("PreToolUse", "Edit", file_path="/r/a.py")
        self.assertEqual(code, 2)
        self.assertIn("P01 is `Status: Completed`", err)

    def test_bad_input_never_breaks(self):
        proc = subprocess.run([sys.executable, str(SCRIPT)], input="not json", capture_output=True,
                              text=True, env=self.env)
        self.assertEqual(proc.returncode, 0)

    def test_install_is_idempotent(self):
        settings = self.home / "settings.json"
        audit = {"matcher": "Write", "hooks": [{"type": "command", "command": "audit"}]}
        settings.write_text(json.dumps({"model": "x", "hooks": {"PostToolUse": [audit]}}))
        args = [sys.executable, str(SCRIPT), "install", "--hooks-dir", str(self.home / "hooks"),
                "--settings", str(settings)]
        subprocess.run(args, check=True, capture_output=True)
        subprocess.run(args, check=True, capture_output=True)
        config = json.loads(settings.read_text())
        self.assertEqual(config["model"], "x")
        hooks = config["hooks"]
        self.assertEqual(hooks["PostToolUse"][0], audit)
        self.assertEqual(len(hooks["PostToolUse"]), 2)
        self.assertEqual(hooks["PreToolUse"][0]["matcher"], "Write|Edit|MultiEdit|Bash|PowerShell")
        self.assertEqual(hooks["PostToolUse"][1]["matcher"], "Write|Edit|MultiEdit|Bash|PowerShell|Read|Skill")
        # Reinstalling over an older narrower matcher widens it in place.
        hooks["PostToolUse"][1]["matcher"] = "Write|Edit|MultiEdit"
        settings.write_text(json.dumps(config))
        subprocess.run(args, check=True, capture_output=True)
        config = json.loads(settings.read_text())
        hooks = config["hooks"]
        self.assertEqual(hooks["PostToolUse"][1]["matcher"], "Write|Edit|MultiEdit|Bash|PowerShell|Read|Skill")
        for event in ("UserPromptSubmit", "Stop", "PreToolUse"):
            self.assertEqual(len(hooks[event]), 1)
        self.assertTrue((self.home / "hooks" / "mode-guard" / "mode_guard.py").is_file())


if __name__ == "__main__":
    unittest.main()
