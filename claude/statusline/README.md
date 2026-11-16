# Status Line (Claude Code)

A Claude Code status line that shows agent state, context window usage, compaction count, plan usage limits, and session ID on one line. This directory is not a skill (it has no `SKILL.md`, so `scripts/sync-claude-skill.sh` skips it).

```text
⚙️ working · ctx 45k/200k (22%) · compact 1 · 5h 37% (2h10m) · 7d 12% (4d3h) · id 8cdcdd0a-c1c8-42d8-95ad-7029f01fbded
```

| Segment | Source |
|---|---|
| `⏳ thinking` / `⚙️ working` / `✅ ready` | Inferred from the last main-thread user/assistant entry in `transcript_path`: a user entry or thinking block is `thinking`, a `tool_use` block is `working`, a final reply is `ready`. |
| `ctx used/size (pct)` | `context_window` from the stdin JSON; falls back to the last assistant `usage` in the transcript. |
| `compact N` | Count of `compact_boundary` entries in the transcript. |
| `5h` / `7d` | `rate_limits.five_hour` / `rate_limits.seven_day`, with time left until reset. Shown only for claude.ai subscription accounts after the first API response. |
| `id` | `session_id` from the stdin JSON, in full so it can be passed to `claude --resume`. |

Agent state is an estimate: Claude Code redraws the status line only when the conversation changes, so it can lag during a long tool call, and background subagents are not counted. Requires `python3`; no other dependencies.

## Install

```sh
claude/statusline/install.sh                      # user settings: ~/.claude/settings.json
claude/statusline/install.sh --project            # ./.claude/settings.json of the current directory
claude/statusline/install.sh path/to/settings.json
```

On Windows, `claude\statusline\install.ps1` does the same (`-Project` replaces `--project`).

The installer copies `statusline.py` to `~/.claude/statusline/` and sets the `statusLine` key in each settings file, replacing any existing status line but leaving other settings untouched. It refuses a settings file that is not valid JSON, backs up an existing one to `<file>.bak`, and is idempotent. Uninstall by removing the `statusLine` key and deleting `~/.claude/statusline/`.

## Test

```sh
echo '{"context_window":{"total_input_tokens":45000,"context_window_size":200000}}' | python3 claude/statusline/statusline.py
```
