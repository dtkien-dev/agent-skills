# Bash Guard (Claude Code)

Two `PreToolUse` hooks on the `Bash` and `PowerShell` tools that deny process-kill and file-removal commands broad enough to take down the whole desktop session, on macOS, Linux, and Windows. This directory is not a skill (it has no `SKILL.md`, so `scripts/sync-claude-skill.sh` skips it).

The kill guard exists because of a real incident: an agent ran `pkill -f 'cat' -P 83612` to stop one child process. macOS `pkill` uses BSD `getopt`, which stops reading options at the first operand, so `-P 83612` became extra patterns and the command signalled every process whose full command line contains `cat`, including everything under `/Applications/`. Every app closed at once.

Each hook splits the command on new lines, `;`, `&&`, `||`, `|`, `&`, and `$(...)`, skips heredoc bodies and wrappers such as `sudo`, `env`, `command`, and `xargs`, and checks each command it finds. It also checks the inner command of `bash -c`, `cmd /c` (`cmd //c` from Git Bash), and `powershell`/`pwsh -Command`. Command names match without their directory, `.exe` suffix, or letter case, so `C:\Windows\System32\TASKKILL.EXE` counts as `taskkill`. For the `PowerShell` tool, backslashes are path separators rather than escapes. A match returns `permissionDecision: "deny"` with the reason, which the agent sees and can act on. Anything else passes silently.

`kill_guard.py` denies:

| Command | Why |
|---|---|
| `pkill … <pattern> -P …` (an option after the pattern), also `pgrep` when the command contains `kill` | BSD `getopt` ignores the option and treats it as another pattern |
| `pkill -f <pattern>` with a pattern under 6 characters and no `-P`, `-g`, `-G`, `-t`, `-s`, `-F`, or `-n` | Matches almost any full command line |
| `pkill -u <user>` or `killall -u <user>` with no process name | Signals every process of that user |
| `killall -m` | Regex match on names reaches far more than intended |
| `kill … -1` (`kill -9 -1`, `kill -- -1`, `kill -s TERM -1`) in Bash | Signals every process you own |
| `taskkill /IM` with a broad wildcard (`*`, `*.exe`, `n*`: fewer than 4 literal characters) | Matches almost every process |
| `taskkill /FI` on anything other than `PID eq` or an exact `IMAGENAME eq`, without `/PID` or `/IM` | `USERNAME`, `STATUS`, and similar filters select many processes |
| `Stop-Process` (`spps`, and `kill` in PowerShell) with `-Name` set to a broad wildcard | Matches almost every process |
| `Get-Process \| Stop-Process` where `Get-Process` has no name, `-Id`, or only a broad wildcard | Stops every process you can reach |
| `wmic process … delete` or `terminate` without `where` | Terminates every process |

Options are accepted with `/`, `//` (Git Bash), or `-`, in any case: `taskkill //F //IM *` is denied like `taskkill /F /IM *`.

`rm_guard.py` denies forced deletion:

- `rm` with the force option in any form: `-f`, `-rf`, `-fr`, `-Rfv`, `-r -f`, `--force`, or `-f` after a path.
- `Remove-Item` and its aliases `ri`, `rm`, `del`, `erase`, `rd`, `rmdir` with `-Force` in any case or abbreviation (`-fo`, `-for`, `-Force:$true`).
- cmd `del` or `erase` with `/F`, alone or combined (`/Q/F`, `//F`).

Arguments after `--` are paths, so `rm -- -f` is allowed. `git rm -f`, `docker rm -f`, `grep -rf`, and cmd `rd /s /q` (which has no force option) are not affected.

The hooks see only the command text the agent sends to the `Bash` or `PowerShell` tool. They do not inspect scripts that command runs, and they do not affect your own terminal. If a hook fails, Claude Code lets the command run, so a bug in a guard cannot block every shell call. Requires Python 3; no other dependencies.

## Install

```sh
claude/bash-guard/install.sh                      # user settings: ~/.claude/settings.json
claude/bash-guard/install.sh --project            # ./.claude/settings.json of the current directory
claude/bash-guard/install.sh path/to/settings.json
```

On Windows, `claude\bash-guard\install.ps1` does the same (`-Project` replaces `--project`). It needs `python3`, `python`, or `py` on `PATH` and writes the resolved interpreter path into the hook command.

The installer copies both scripts to `~/.claude/hooks/bash-guard/` and adds one `PreToolUse` entry with matcher `Bash|PowerShell` to each settings file, leaving other settings and hooks untouched. It refuses a settings file that is not valid JSON, backs up an existing one to `<file>.bak`, and is idempotent: a script whose name already appears in a `PreToolUse` command is not added again. Open `/hooks` once, or restart running sessions, to load the hooks. Uninstall by removing the entries whose commands run `kill_guard.py` and `rm_guard.py` and deleting `~/.claude/hooks/bash-guard/`.

## Test

```sh
python3 -m unittest discover -s claude/bash-guard
```
