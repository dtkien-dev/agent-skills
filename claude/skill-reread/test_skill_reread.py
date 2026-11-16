import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skill_reread.py")


def skill_call(name):
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Skill", "input": {"skill": name}}]}}


BOUNDARY = {"type": "system", "subtype": "compact_boundary", "uuid": "b1", "timestamp": "2026-01-01T00:00:01Z"}


class SkillRereadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = dict(os.environ, HOME=self.tmp.name, USERPROFILE=self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, records):
        path = os.path.join(self.tmp.name, "t.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(json.dumps(r) for r in records) + "\n")
        payload = json.dumps({"session_id": "s", "transcript_path": path})
        out = subprocess.run([sys.executable, SCRIPT], input=payload, capture_output=True,
                             text=True, env=self.env, check=True).stdout
        return json.loads(out) if out.strip() else None

    def test_no_compaction_is_silent(self):
        self.assertIsNone(self.run_hook([skill_call("plan")]))

    def test_reminds_once_per_boundary(self):
        records = [skill_call("execute"), skill_call("deliver-change"), BOUNDARY]
        context = self.run_hook(records)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("/execute", context)
        self.assertIn("/deliver-change", context)
        self.assertIsNone(self.run_hook(records))

    def test_user_slash_command_counts_only_for_installed_skills(self):
        os.makedirs(os.path.join(self.tmp.name, ".claude", "skills", "deliver-change"))
        open(os.path.join(self.tmp.name, ".claude", "skills", "deliver-change", "SKILL.md"), "w").close()
        typed = lambda name: {"type": "user", "message": {"content": f"<command-name>/{name}</command-name>"}}
        out = self.run_hook([typed("deliver-change"), typed("model"), BOUNDARY])
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("/deliver-change", context)
        self.assertNotIn("/model", context)

    def test_kept_old_record_after_boundary_is_not_a_reload(self):
        kept = dict(skill_call("execute"), timestamp="2026-01-01T00:00:00Z")
        context = self.run_hook([kept, BOUNDARY, kept])["hookSpecificOutput"]["additionalContext"]
        self.assertIn("/execute", context)

    def test_skill_reloaded_after_boundary_is_skipped(self):
        out = self.run_hook([skill_call("execute"), skill_call("plan"), BOUNDARY,
                            dict(skill_call("execute"), timestamp="2026-01-01T00:00:02Z")])
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("/execute", context)
        self.assertIn("/plan", context)

    def test_windows_read_of_skill_md_counts(self):
        read = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {
            "file_path": "C:\\Users\\u\\.claude\\skills\\execute\\SKILL.md"}}]}}
        context = self.run_hook([read, BOUNDARY])["hookSpecificOutput"]["additionalContext"]
        self.assertIn("/execute", context)
        self.assertIsNone(self.run_hook([read, dict(BOUNDARY, uuid="b2"), dict(read, timestamp="2026-01-01T00:00:02Z")]))

    def test_complete_shell_read_is_a_reload_and_partial_is_not(self):
        def shell(command, tool="Bash"):
            return {"type": "assistant", "timestamp": "2026-01-01T00:00:02Z", "message": {"content": [
                {"type": "tool_use", "name": tool, "input": {"command": command}}]}}
        path = "~/.claude/skills/execute/SKILL.md"
        for uuid, command in (("c1", f"grep -n Mode {path}"), ("c2", f"sed -n '1,5p' {path}"),
                              ("c3", f"cat {path} | head -5")):
            context = self.run_hook([skill_call("execute"), dict(BOUNDARY, uuid=uuid), shell(command)])
            self.assertIn("/execute", context["hookSpecificOutput"]["additionalContext"], command)
        self.assertIsNone(self.run_hook([skill_call("execute"), dict(BOUNDARY, uuid="c4"), shell(f'cat "{path}"')]))
        self.assertIsNone(self.run_hook([skill_call("execute"), dict(BOUNDARY, uuid="c5"),
                                         shell(f"Get-Content {path}", "PowerShell")]))


if __name__ == "__main__":
    unittest.main()
