# Skill Re-read Reminder (Claude Code)

A `UserPromptSubmit` hook that reminds the agent to re-read its skills after a conversation compaction. This directory is not a skill (it has no `SKILL.md`, so `scripts/sync-claude-skill.sh` skips it).

Compaction, especially an aggressive one such as a plugin that drops tool results without writing a summary, can remove the `SKILL.md` text that a `Skill` call loaded earlier. The agent then keeps working from memory and skips steps the skill requires. On the first prompt after each `compact_boundary` entry in `transcript_path`, the hook lists the skills used before the boundary and not loaded again after it: `Skill` tool calls, `SKILL.md` reads (the `Read` tool on either path style, or a complete `cat`, `type`, or `Get-Content`; `grep`, `sed`, and a pipe into `head` do not count), and `/<name>` commands the user typed when `<name>` is an installed skill under `~/.claude/skills/` or the project's `.claude/skills/` (built-in commands such as `/model` are ignored). Records the compactor keeps are re-appended with their original timestamps, so only records newer than the boundary count as a reload. It injects `additionalContext` telling the agent to re-read each skill's full `SKILL.md`, its required references, and any active workflow bundle before doing substantive work. It reminds once per boundary and keeps that state in `~/.claude/hooks/skill-reread/state/<session_id>.json`.

The hook runs on `UserPromptSubmit`, which Claude Code also fired for a background-task notification in an observed session, so the reminder can arrive mid-task. It is advisory and fires once: the agent can ignore it. For `discuss`, `plan`, and `execute`, the recovery gate in [`claude/mode-guard/`](../mode-guard/README.md) enforces the re-read. Requires `python3`; no other dependencies.

## Install

```sh
claude/skill-reread/install.sh                      # user settings: ~/.claude/settings.json
claude/skill-reread/install.sh --project            # ./.claude/settings.json of the current directory
claude/skill-reread/install.sh path/to/settings.json
```

On Windows, `claude\skill-reread\install.ps1` does the same (`-Project` replaces `--project`).

The installer copies `skill_reread.py` to `~/.claude/hooks/skill-reread/` and adds one `UserPromptSubmit` entry to each settings file, leaving other settings and hooks untouched. It refuses a settings file that is not valid JSON, backs up an existing one to `<file>.bak`, and is idempotent. Restart running sessions, or open `/hooks` once, to load the hook. Uninstall by removing the entry whose command runs `skill_reread.py` and deleting `~/.claude/hooks/skill-reread/`.

## Test

```sh
python3 -m unittest discover -s claude/skill-reread
```
