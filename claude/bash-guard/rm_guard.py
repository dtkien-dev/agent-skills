#!/usr/bin/env python3
"""PreToolUse guard: deny forced file removal (Bash and PowerShell tools).

  - rm with -f in any form (-f, -rf, -fr, -Rfv, -r -f, --force).
  - Remove-Item and its aliases (ri, rm, del, erase, rd, rmdir) with -Force
    or an abbreviation of it (-fo, -for, -forc, -Force:$true).
  - cmd del/erase with /F (also /Q/F, //F from Git Bash).
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kill_guard import commands, deny, read_command  # noqa: E402

RM_NAMES = {"rm", "remove-item", "ri", "del", "erase", "rd", "rmdir"}


def force_flag(name, args):
    for a in args:
        if a == "--":
            return None  # everything after is a path
        key = a.lower().split(":", 1)[0]
        if len(key) >= 3 and "-force".startswith(key):
            return a
        if name == "rm" and (a == "--force" or (re.fullmatch(r"-[A-Za-z]+", a) and "f" in a[1:])):
            return a
        if name in ("del", "erase") and re.fullmatch(r"(/{1,2}[a-z](:[^/]*)?)+", key) \
                and "f" in re.findall(r"/{1,2}([a-z])", key):
            return a
    return None


def main():
    cmd, powershell = read_command()
    if not cmd or not re.search(r"\b(rm|remove-item|ri|del|erase|rd|rmdir)\b", cmd, re.I):
        return 0
    for name, args, _prev, _ps in commands(cmd, powershell):
        flag = name in RM_NAMES and force_flag(name, args)
        if flag:
            deny(f"rm-guard: `{name} ... {flag}` forces deletion and is blocked "
                 "(rm -f/-rf/--force, Remove-Item -Force, del /F). Drop the force option "
                 "and delete specific paths after checking what they contain.")
            return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
