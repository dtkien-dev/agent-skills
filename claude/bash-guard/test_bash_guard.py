import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KILL = os.path.join(HERE, "kill_guard.py")
RM = os.path.join(HERE, "rm_guard.py")


def blocked(script, command, tool="Bash"):
    payload = json.dumps({"tool_name": tool, "tool_input": {"command": command}})
    out = subprocess.run([sys.executable, script], input=payload, capture_output=True,
                         text=True, check=True).stdout
    if not out.strip():
        return False
    decision = json.loads(out)["hookSpecificOutput"]
    return decision["permissionDecision"] == "deny"


class KillGuardTest(unittest.TestCase):
    def test_blocks(self):
        for cmd in [
            "pkill -f 'cat' -P 83612 2>/dev/null; pkill -P 83612 cat",
            "pkill -f cat",
            "pkill -9 -f node",
            "pgrep -f cat -P 1 | xargs kill",
            "killall -m 'Brave.*'",
            "kill -9 -1",
            "kill -- -1",
            "kill -s TERM -1",
            "sudo pkill -u someone",
            "echo hi && $(pkill -f vite)",
        ]:
            with self.subTest(cmd=cmd):
                self.assertTrue(blocked(KILL, cmd))

    def test_allows(self):
        for cmd in [
            "pkill -P 83612 cat",
            "pkill -P 83612 -f cat",
            "pkill -f 'scratchpad/linux.sh'",
            "pkill -f final.sh",
            "kill 12345",
            "kill -9 12345 67890",
            "kill -HUP 4242",
            "pgrep -f cat",
            "killall Finder",
            "docker kill qg-integration-run",
            "ls -la",
        ]:
            with self.subTest(cmd=cmd):
                self.assertFalse(blocked(KILL, cmd))


class KillGuardWindowsTest(unittest.TestCase):
    def test_blocks(self):
        for tool, cmd in [
            ("Bash", "taskkill /F /IM *"),
            ("Bash", "taskkill //F //IM '*.exe'"),
            ("Bash", "C:/Windows/System32/TASKKILL.EXE /f /im n*"),
            ("Bash", 'taskkill /F /FI "USERNAME eq me"'),
            ("Bash", 'cmd //c "taskkill /F /IM *"'),
            ("PowerShell", "Stop-Process -Name * -Force"),
            ("PowerShell", "Get-Process | Stop-Process -Force"),
            ("PowerShell", "gps * | spps"),
            ("PowerShell", "kill -Name '*'"),
            ("PowerShell", r"& C:\Windows\System32\taskkill.exe /F /IM *"),
            ("PowerShell", 'powershell -Command "Get-Process | Stop-Process"'),
            ("Bash", "wmic process delete"),
        ]:
            with self.subTest(tool=tool, cmd=cmd):
                self.assertTrue(blocked(KILL, cmd, tool))

    def test_allows(self):
        for tool, cmd in [
            ("Bash", "taskkill /F /PID 4242"),
            ("Bash", "taskkill /F /IM node.exe"),
            ("Bash", 'taskkill /F /FI "PID eq 4242"'),
            ("PowerShell", "Stop-Process -Id 4242 -Force"),
            ("PowerShell", "Stop-Process -Name node -Force"),
            ("PowerShell", "Get-Process node | Stop-Process"),
            ("PowerShell", "Get-Process | Where-Object CPU -gt 100 | Stop-Process"),
            ("PowerShell", "kill 4242"),
            ("PowerShell", "Get-Process | Sort-Object CPU"),
        ]:
            with self.subTest(tool=tool, cmd=cmd):
                self.assertFalse(blocked(KILL, cmd, tool))

    def test_multiline_and_nested(self):
        self.assertTrue(blocked(KILL, "echo start\nkill -9 -1"))
        self.assertTrue(blocked(KILL, "bash -c 'pkill -f cat'"))
        self.assertFalse(blocked(KILL, "cat > notes.md <<'EOF'\nkill -9 -1\nEOF"))


class RmGuardTest(unittest.TestCase):
    def test_blocks(self):
        for cmd in [
            "rm -f a.txt",
            "rm -rf build",
            "rm -fr build",
            "rm -Rfv dist",
            "rm -r -f dist",
            "rm --force x",
            "rm a -f",
            "/bin/rm -rf /tmp/x",
            "sudo rm -rf /x",
            "find . -name '*.o' | xargs rm -f",
            "cd x && rm -rf node_modules",
            "echo $(rm -f y)",
        ]:
            with self.subTest(cmd=cmd):
                self.assertTrue(blocked(RM, cmd))

    def test_allows(self):
        for cmd in [
            "rm a.txt",
            "rm -r build",
            "rm -i x",
            "rm -- -f",
            "git rm -f file",
            "docker rm -f c1",
            "grep -rf patterns.txt .",
            "echo 'rm -rf is dangerous'",
            "ls -la",
        ]:
            with self.subTest(cmd=cmd):
                self.assertFalse(blocked(RM, cmd))

    def test_ignores_other_tools(self):
        payload = json.dumps({"tool_name": "Write", "tool_input": {"command": "rm -rf /"}})
        out = subprocess.run([sys.executable, RM], input=payload, capture_output=True,
                             text=True, check=True).stdout
        self.assertEqual(out.strip(), "")


class RmGuardWindowsTest(unittest.TestCase):
    def test_blocks(self):
        for tool, cmd in [
            ("PowerShell", r"Remove-Item -Recurse -Force C:\tmp\x"),
            ("PowerShell", "remove-item x -FORCE"),
            ("PowerShell", "rm -r -fo build"),
            ("PowerShell", "ri x -Force:$true"),
            ("PowerShell", "del x -for"),
            ("PowerShell", "rd dist -Recurse -Force"),
            ("Bash", "cmd //c del /F /Q x.txt"),
            ("Bash", 'cmd /c "del /q/f build\\*"'),
            ("Bash", "C:/msys64/usr/bin/RM.EXE -rf x"),
            ("Bash", "bash -c 'rm -rf x'"),
            ("Bash", "echo a\nrm -rf x"),
            ("PowerShell", 'pwsh -Command "Remove-Item x -Force"'),
        ]:
            with self.subTest(tool=tool, cmd=cmd):
                self.assertTrue(blocked(RM, cmd, tool))

    def test_allows(self):
        for tool, cmd in [
            ("PowerShell", r"Remove-Item -Recurse C:\tmp\x"),
            ("PowerShell", "Remove-Item x -Filter *.log"),
            ("PowerShell", "rd dist -Recurse"),
            ("Bash", "cmd //c del /Q x.txt"),
            ("Bash", "cmd /c rd /s /q build"),
            ("Bash", "cat > s.sh <<'EOF'\nrm -rf \"$tmp\"\nEOF"),
        ]:
            with self.subTest(tool=tool, cmd=cmd):
                self.assertFalse(blocked(RM, cmd, tool))


if __name__ == "__main__":
    unittest.main()
