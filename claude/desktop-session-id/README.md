# Desktop Session ID (Claude Code mod)

A Claude Code mod (a plugin of function hooks) that shows the Claude desktop app's session ID, the `local_...` ID that cross-session messaging needs, instead of the CLI session ID. This directory is not a skill (it has no `SKILL.md`, so `scripts/sync-claude-skill.sh` skips it).

- Status line: `desktop: local_...` from session start.
- `/did`: prints `Desktop session ID: local_...` and copies the ID to the clipboard.

The ID comes from the `CLAUDE_CODE_HOST_SESSION_ID` environment variable, which the desktop app sets; outside the desktop app the status line stays empty and `/did` says there is no ID.

## Layout

| File | Purpose |
|---|---|
| `mod/.claude-plugin/plugin.json` | Plugin manifest |
| `mod/hooks/hooks.json` | Names the hooks module |
| `mod/hooks/register.ts` | `session.start` sets the status line and registers `/did`; `command.run` answers it |

A `command.run` matcher keys on `command`, not `name`: `{ command: 'did' }`. With the wrong key the command registers but nothing answers it, and `claude plugin validate` does not catch that.

## Install

```sh
claude/desktop-session-id/install.sh                       # ~/.claude/settings.json
claude/desktop-session-id/install.sh path/to/settings.json
```

On Windows, `claude\desktop-session-id\install.ps1 [path\to\settings.json]` does the same.

The installer copies `mod/` to `~/.claude/mods/desktop-session-id/` and appends that folder to `env.CLAUDE_CODE_PLUGIN_DIRS` in user settings (project settings are not read for this variable). It refuses a settings file that is not valid JSON, backs up an existing one to `<file>.bak`, and is idempotent. New sessions load the mod; for one terminal session only, use `claude --plugin-dir claude/desktop-session-id/mod` instead. Uninstall by removing the folder from `CLAUDE_CODE_PLUGIN_DIRS` and deleting `~/.claude/mods/desktop-session-id/`.

## Validate

```sh
claude plugin validate claude/desktop-session-id/mod
```
