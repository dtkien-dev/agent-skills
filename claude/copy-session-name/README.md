# Copy Session Name (Claude Code mod)

A Claude Code mod (a plugin of function hooks) that adds `/copy-name`: it copies the current session's name, such as `my-session-2e`, to the clipboard and prints it. This directory is not a skill.

The command is not `/name` because that is an alias of the built-in `/rename`, and Claude Code refuses to register it.

The plugin API has no call for the session's name, so the mod reads the `name` field of the matching record in `<config dir>/sessions/<pid>.json`. This is an internal file of Claude Code: if a later version changes it, `/copy-name` reports that no name was found rather than copying a wrong one.

## Layout

| File | Purpose |
|---|---|
| `mod/.claude-plugin/plugin.json` | Plugin manifest |
| `mod/hooks/hooks.json` | Names the hooks module |
| `mod/hooks/register.ts` | `session.start` registers `/copy-name`; `command.run` answers it |
| `mod/hooks/register.test.ts` | Tests for the command, against a mocked session record |

## Install

```sh
claude/copy-session-name/install.sh                       # ~/.claude/settings.json
claude/copy-session-name/install.sh path/to/settings.json
```

On Windows, `claude\copy-session-name\install.ps1 [path\to\settings.json]` does the same.

The installer copies `mod/` to `~/.claude/mods/copy-session-name/` and appends that folder to `env.CLAUDE_CODE_PLUGIN_DIRS` in user settings. Restart Claude Code afterwards.

## Validate

```sh
claude plugin validate claude/copy-session-name/mod
claude plugin test claude/copy-session-name/mod
```
