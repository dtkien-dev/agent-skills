#!/usr/bin/env python3
"""PreToolUse guard: deny broad process-kill commands (Bash and PowerShell tools).

macOS / Linux / Git Bash:
  - pkill (or pgrep feeding kill) with an option AFTER the pattern: BSD getopt
    stops at the first operand, so `pkill -f cat -P 123` ignores `-P 123` and
    kills every process whose argv contains "cat".
  - pkill -f with a short pattern (< 6 chars) and no -P/-g/-t/... filter.
  - pkill/killall restricted only by user (-u/-U) with no pattern.
  - killall -m (regex match on names).
  - kill targeting -1 (every process the user owns).
Windows:
  - taskkill /IM with a broad wildcard (`*`, `*.exe`, `a*`).
  - taskkill /FI on a broad property (USERNAME, STATUS, ...) without /PID or /IM.
  - Stop-Process (aliases spps, kill) -Name with a broad wildcard, and
    `Get-Process | Stop-Process` with no name or a broad wildcard.
  - wmic process ... delete/terminate without a where clause.
Nested commands (`bash -c`, `cmd /c`, `powershell -Command`) are checked too.
"""
import json
import re
import shlex
import sys

TOOLS = {"Bash", "PowerShell"}
WRAPPERS = {"sudo", "doas", "command", "exec", "nohup", "time", "env", "xargs", "builtin"}
POSIX_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
PS_SHELLS = {"powershell", "pwsh"}
FILTER_OPTS = set("PuUgGtsFn")  # pkill options that narrow the target set
PKILL_VALUE_OPTS = set("PuUgGtFsJ")  # options taking an argument
MIN_F_PATTERN = 6
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def norm(token):
    """Command name without directory, `.exe`, or letter case."""
    name = re.split(r"[\\/]", token)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def strip_heredocs(cmd):
    """Drop heredoc bodies: they are data, not commands."""
    out, lines, i = [], cmd.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        for m in HEREDOC.finditer(line):
            while i < len(lines) and lines[i].strip() != m.group(2):
                i += 1
            i += 1
    return "\n".join(out)


def segments(cmd, powershell=False):
    """Yield (tokens, piped) per simple command; piped is True when it reads a pipe."""
    cmd = cmd.replace("\r\n", "\n")
    if powershell:
        cmd = cmd.replace("`\n", " ")  # backtick line continuation
    else:
        cmd = strip_heredocs(cmd).replace("\\\n", " ").replace("`", " ; ")
    cmd = cmd.replace("\n", " ; ").replace("$(", " ; ")
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    lex.commenters = ""
    if powershell:
        lex.escape = ""  # backslashes are path separators, not escapes
    try:
        tokens = list(lex)
    except ValueError:
        tokens = cmd.split()
    seg, piped = [], False
    for t in tokens:
        if set(t) <= set(";&|()"):
            if seg:
                yield seg, piped
            seg, piped = [], t in ("|", "|&")
        else:
            seg.append(t)
    if seg:
        yield seg, piped


def unwrap(seg):
    while seg:
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", seg[0]):
            seg = seg[1:]
            continue
        if norm(seg[0]) in WRAPPERS:
            seg = seg[1:]
            while seg and seg[0].startswith("-"):
                seg = seg[1:]
            continue
        break
    return seg


def nested(name, args):
    """Inner command of `bash -c`, `cmd /c`, `powershell -Command`: (text, powershell)."""
    low = [a.lower() for a in args]
    if name in POSIX_SHELLS:
        for i, a in enumerate(args):
            if re.fullmatch(r"-[a-z]*c[a-z]*", a) and i + 1 < len(args):
                return args[i + 1], False
    if name == "cmd":
        for i, a in enumerate(low):
            if a in ("/c", "/k", "//c", "//k"):
                return " ".join(args[i + 1:]), True
    if name in PS_SHELLS:
        for i, a in enumerate(low):
            if a in ("-c", "-command") or (len(a) >= 4 and "-command".startswith(a)):
                return " ".join(args[i + 1:]), True
    return None


def commands(cmd, powershell=False, depth=0):
    """Yield (name, args, piped_from, powershell) for every command in cmd."""
    prev = None
    for seg, piped in segments(cmd, powershell):
        seg = unwrap(seg)
        if not seg:
            prev = None
            continue
        name, args = norm(seg[0]), seg[1:]
        inner = nested(name, args) if depth < 3 else None
        if inner:
            yield from commands(inner[0], inner[1], depth + 1)
            prev = None
            continue
        yield name, args, (prev if piped else None), powershell
        prev = (name, args)


def read_command():
    """Return (command, is_powershell) from the hook payload, or (None, False)."""
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        return None, False
    tool = data.get("tool_name")
    if tool not in TOOLS:
        return None, False
    return (data.get("tool_input") or {}).get("command") or "", tool == "PowerShell"


def deny(reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


def broad_wildcard(value):
    """True for `*`, `*.exe`, `a*`: a wildcard with under 4 literal characters."""
    literal = re.sub(r"\.exe$", "", value.strip("'\""), flags=re.I)
    return "*" in literal and len(re.sub(r"[*?]", "", literal)) < 4


def check_pkill(name, args):
    opts, pattern, after = set(), None, []
    i = 0
    while i < len(args):
        a = args[i]
        if pattern is None:
            if a == "--":
                if i + 1 < len(args):
                    pattern = args[i + 1]
                    after = args[i + 2:]
                break
            if a.startswith("-") and len(a) > 1 and not re.fullmatch(r"-\d+", a):
                letters = a[1:]
                for j, c in enumerate(letters):
                    opts.add(c)
                    if c in PKILL_VALUE_OPTS:
                        if j == len(letters) - 1:
                            i += 1  # value is the next arg
                        break
                i += 1
                continue
            if re.fullmatch(r"-\d+", a) or re.fullmatch(r"-[A-Z]+", a):
                i += 1
                continue
            pattern = a
            after = args[i + 1:]
            break
        i += 1

    late = [a for a in after if a.startswith("-")]
    if pattern is not None and late:
        return (f"`{name}` has option(s) {late} AFTER the pattern '{pattern}'. "
                "On macOS/BSD option parsing stops at the pattern, so they are "
                "treated as extra patterns and the filter is ignored. Put all "
                f"options before the pattern, e.g. `{name} {' '.join(late)} ... '{pattern}'`.")
    narrowed = bool(opts & FILTER_OPTS - {"u", "U"})
    if "f" in opts and pattern is not None and len(pattern) < MIN_F_PATTERN and not narrowed:
        return (f"`{name} -f '{pattern}'` matches any full command line containing "
                f"'{pattern}' (e.g. '/Applications/...'), which can kill most apps. "
                "Use the exact PID, `-P <ppid>` before the pattern, or a longer, specific pattern.")
    if pattern is None and opts & {"u", "U"} and not narrowed:
        return f"`{name}` filtered only by user would kill every process of that user."
    return None


def check_taskkill(args):
    opts = {}
    i = 0
    while i < len(args):
        m = re.match(r"^(?://|/|-)([a-z]+)$", args[i], re.I)
        key = m.group(1).lower() if m else None
        if key in ("pid", "im", "fi", "s", "u", "p") and i + 1 < len(args):
            opts.setdefault(key, []).append(args[i + 1])
            i += 2
            continue
        i += 1
    for value in opts.get("im", []):
        if broad_wildcard(value):
            return (f"`taskkill /IM {value}` matches almost every process by wildcard. "
                    "Use /PID or an exact image name.")
    if opts.get("fi") and not opts.get("pid") and not opts.get("im"):
        for flt in opts["fi"]:
            m = re.match(r"\s*(\w+)\s+(\w+)\s+(.+?)\s*$", flt.strip("'\""))
            specific = m and m.group(2).lower() == "eq" and (
                m.group(1).lower() == "pid"
                or (m.group(1).lower() == "imagename" and not broad_wildcard(m.group(3))))
            if not specific:
                return (f"`taskkill /FI \"{flt}\"` selects processes by a broad property and "
                        "can kill many of them. Use /PID or an exact /IM.")
    return None


def ps_names_and_target(args):
    """Parse Stop-Process / Get-Process args: (names, has_id_or_object)."""
    names, target, i = [], False, 0
    while i < len(args):
        a = args[i]
        key = a.lower().split(":", 1)[0]
        if key.startswith("-"):
            if key.startswith("-i") or key.startswith("-pid"):
                target = True
                i += 2
                continue
            if key.startswith("-n") or (len(key) >= 3 and "-processname".startswith(key)):
                if i + 1 < len(args):
                    names.extend(args[i + 1].split(","))
                i += 2
                continue
            i += 1
            continue
        names.append(a)
        i += 1
    return [n for n in names if n], target


def check_stop_process(args, prev):
    names, target = ps_names_and_target(args)
    for n in names:
        if broad_wildcard(n):
            return (f"`Stop-Process -Name {n}` matches almost every process by wildcard. "
                    "Use -Id or an exact name.")
    if not names and not target and prev and prev[0] in ("get-process", "gps", "ps"):
        gp_names, gp_target = ps_names_and_target(prev[1])
        if not gp_target and (not gp_names or any(broad_wildcard(n) for n in gp_names)):
            return ("`Get-Process | Stop-Process` without a specific name stops every "
                    "process you can reach. Filter by -Id or an exact -Name.")
    return None


def check_command(name, args, prev, powershell, whole):
    if name == "pkill":
        return check_pkill(name, args)
    if name == "pgrep" and re.search(r"\bkill\b", whole, re.I):
        return check_pkill(name, args)
    if name == "killall":
        flags = "".join(a[1:] for a in args if a.startswith("-") and not re.fullmatch(r"-\d+|-[A-Z]+", a))
        if "m" in flags:
            return "`killall -m` matches process names by regex and can kill far more than intended."
        names = [a for a in args if not a.startswith("-")]
        if "u" in flags and len(names) <= 1:
            return "`killall -u <user>` without a process name kills every process of that user."
        return None
    if name == "taskkill":
        return check_taskkill(args)
    if name in ("stop-process", "spps") or (name == "kill" and powershell):
        return check_stop_process(args, prev)
    if name == "kill":
        rest = args
        if rest and rest[0] in ("-s", "-n") and len(rest) > 1:
            rest = rest[2:]
        elif rest and rest[0].startswith("-") and rest[0] not in ("--", "-1"):
            rest = rest[1:]
        if rest and rest[0] == "--":
            rest = rest[1:]
        if "-1" in rest:
            return "`kill ... -1` signals EVERY process you own (all apps). Target specific PIDs."
        return None
    if name == "wmic":
        low = [a.lower() for a in args]
        if "process" in low and ("delete" in low or "terminate" in low) and "where" not in low:
            return "`wmic process delete` without a where clause terminates every process."
    return None


def main():
    cmd, powershell = read_command()
    if not cmd or not re.search(r"kill|pgrep|stop-process|spps|wmic", cmd, re.I):
        return 0
    for name, args, prev, ps in commands(cmd, powershell):
        reason = check_command(name, args, prev, ps, cmd)
        if reason:
            deny("kill-guard: " + reason)
            return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
