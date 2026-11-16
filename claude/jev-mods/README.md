# Jev mods (Claude Code mods)

Five Claude Code mods (plugins of function hooks) that call **Jev**, TypeSafe's
judgment model, for small decisions a session makes all the time. This
directory is not a skill (it has no `SKILL.md`, so `scripts/sync-claude-skill.sh`
skips it).

| Mod | What it does |
|---|---|
| `jev-find` | `find_files` tool: ripgrep collects candidate files from keywords, Jev scores each against a plain-language question (0 to 3), the agent opens the top few. Kept in the prompt's tool list rather than behind ToolSearch. |
| `jev-skill-picker` | On each typed prompt, Jev picks the skill or MCP prompt that fits, reading the previous agent message so short replies ("do option 1") still match, and adds a hint for the agent. A band above the prompt shows the pick while the turn runs. |
| `jev-logs` | `triage_logs` tool: reads the project's newest log files, folds repeated lines, scores every entry against the reported symptom, and probes the newest exported video (ffprobe streams, ffmpeg loudness). When a prompt says the user just tried something in the app, it points the agent at the tool first. |
| `jev-next` | After each agent turn, shows up to three likely next prompts as buttons above the prompt: options the answer offered, plus commit / push / restart habits gated by `git` state. In an empty prompt, `1`–`3` fills one; Enter sends it. |
| `jev-test` | Add-on for the `interactive-test` skill, active only when that skill loads: deferred `review_scenario` (Jev scores a drafted scenario's coverage and lists likely gaps) and `judge_case` (Jev judges whether a case's observation proves its expected outcome, as an advisory second opinion, and points at `triage_logs` on a failure when `jev-logs` is configured), plus a screen that denies `Write`/`Edit` of hardcoded credentials under `test-runs/`, `api-collection/`, `plans/` and `discussion/`. |

## Requirements

- Claude Code with function hooks (mods).
- `python3` for the installer.
- `TYPESAFE_API_KEY`: without it the mods load but skip their Jev calls (`jev-find` and `jev-logs` fall back to keyword hits and errors/warnings; `jev-test` still denies conclusive secrets such as JWTs and private keys, and only warns about the rest).
- `rg` (ripgrep) for `jev-find`, falling back to `git grep` then `grep -r` when it is missing; `git` for `jev-next`; `ffprobe`/`ffmpeg` optional for `jev-logs`.

## Install

```sh
claude/jev-mods/install.sh                                  # every mod, ~/.claude/settings.json
claude/jev-mods/install.sh --only jev-find,jev-next         # a subset
claude/jev-mods/install.sh --settings path/to/settings.json # another user-level settings file
claude/jev-mods/install.sh --uninstall                      # remove them again
```

On Windows, `claude\jev-mods\install.ps1` does the same with `-Only jev-find,jev-next`,
`-Settings path\to\settings.json`, and `-Uninstall`.

The installer copies each `mods/<name>/` to `~/.claude/mods/<name>/` and appends
that folder to `env.CLAUDE_CODE_PLUGIN_DIRS` in user settings (project settings
are not read for this variable). It stores `TYPESAFE_API_KEY` in the same `env`
block when the settings file has none, taking it from the environment or
asking with hidden input. It refuses a settings file that is not valid JSON,
backs up an existing one to `<file>.bak`, and is idempotent. New sessions load
the mods. For one terminal session only, use
`claude --plugin-dir claude/jev-mods/mods/<name>` instead.

A machine that already has a plugin of the same name installed from a
marketplace (`claude plugin list`) should uninstall that copy first, or the
mod loads twice.

### `jev-test` and `interactive-test`

`jev-test` changes nothing in the skill's files. Its `skill.prompt` hook appends a
short "Jev add-on" section to `interactive-test` as the skill loads, naming the two
tools; without the mod the skill loads unchanged. Tool inputs pass through secret
redaction before reaching the Jev API, and the write screen sends Jev only the
line with each candidate value replaced by its shape (length and character classes).

### `jev-logs` per project

`jev-logs` registers its tool only in a project that has `.claude/jev-logs.json`.
Copy [`examples/jev-logs.json`](examples/jev-logs.json) there and point it at the app:

```json
{
  "logs": ["~/Library/Application Support/@storycapture/desktop/logs"],
  "media": ["~/StoryCapture/*/exports"],
  "maxFiles": 4
}
```

`logs` and `media` take files or folders; a `*` segment matches every folder at
that level. `maxFiles` caps how many of the newest log files are read (default 4, at most 12).

## Layout

| Path | Purpose |
|---|---|
| `mods/<name>/.claude-plugin/plugin.json` | Plugin manifest |
| `mods/<name>/hooks/hooks.json` | Names the hooks module |
| `mods/<name>/hooks/register.ts[x]` | The hooks |
| `mods/jev-logs/hooks/lib.ts`, `mods/jev-next/hooks/lib.ts`, `mods/jev-test/hooks/lib.ts` | Pure helpers (log parsing, candidate extraction, secret detection) |
| `mods/<name>/hooks/*.test.ts[x]` | `claude plugin test` suites |
| `mods/<name>/types/index.d.ts` | `$.state` contract for the mods that draw a band |

## Validate

```sh
for m in claude/jev-mods/mods/*; do claude plugin validate "$m"; done
claude plugin test claude/jev-mods/mods/jev-logs
claude plugin test claude/jev-mods/mods/jev-next
claude plugin test claude/jev-mods/mods/jev-test
```

The tests mock the engine and the Jev API; they check parsing, ranking order,
fallbacks and the `jev-next` band on the terminal and desktop surfaces, not
live Jev answers.
