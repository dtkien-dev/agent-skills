# Mode Guard (Claude Code)

Claude Code port of `kiro/mode-guard/`: optional hooks that enforce the `Mode Anchor` rules of the `discuss`, `plan`, and `execute` skills. This directory is not a skill (it has no `SKILL.md`, so `scripts/sync-claude-skill.sh` skips it). One script, `mode_guard.py`, handles four hooks and dispatches on `hook_event_name`:

| Event | Matcher | Behavior |
|---|---|---|
| `Stop` | — | Reads the last assistant reply from `transcript_path` and records the trailing `Mode: /<mode> · <tracker> · Next: ...` line; `Mode: /<mode> exited` clears it. A reply without the line while a mode is active is flagged as drift, so a mode entered through `Skill` or `/<mode>` is flagged from its first reply. A reply that ends a turn whose work was not followed by a bundle write is blocked once (`decision: block`, skipped while `stop_hook_active`); in observer state it is only flagged for the next prompt. |
| `UserPromptSubmit` | — | Typing `/discuss`, `/plan`, or `/execute` activates that mode. While a mode is active, prints a reminder that Claude Code adds to context, with Git/PR routing and a warning after drift, unrecorded work, or an unrecovered compaction. A prompt that hands bundle writes to another session ("không cần ghi vào bundle", "do not write the bundle") switches to observer reminders, which ask the agent to take the writer role back once that session is idle or done; a prompt asking to write or update the bundle ends it. |
| `PostToolUse` | `Write\|Edit\|MultiEdit\|Bash\|PowerShell\|Read\|Skill` | A `Skill` call for `discuss`, `plan`, or `execute` activates that mode, so the guard works even when the agent never prints the mode line. Complete reads clear the recovery gate below. Notes Write/Edit writes inside a `discussion/<name>/` or `plans/<name>/` bundle; other file writes, Git/PR, test, and build commands, and Bash commands that write a bundle (bundles are written with file tools) count as work the bundle must record. |
| `PreToolUse` | `Write\|Edit\|MultiEdit\|Bash\|PowerShell` | Blocks commit, push, merge, PR/MR create or merge, and worktree removal (exit 2) until the current turn has written the bundle; an `/execute` merge also needs `references/post-merge-cleanup.md` in the bundle's `index.md`. Also enforces the recovery gate below. |

State is kept per `session_id` under `~/.claude/mode-guard/state/` (override with `CLAUDE_MODE_GUARD_HOME`). Any unexpected error exits 0, so a broken guard never breaks a session.

## Compaction recovery gate

While a mode is active the guard follows `transcript_path` incrementally for `compact_boundary` entries, so it works with compaction plugins as well as the built-in compactor. A boundary opens the gate: file writes and mutating shell commands (Git/PR, tests and builds, redirects, `python`, `rm`, and similar) exit 2 until the agent has read the complete `SKILL.md` of the mode and, when the bundle is known, its `index.md`. Other commands stay allowed. The `Skill` tool, a `Read` without `offset` or `limit`, and `cat`, `type`, or `Get-Content` of the literal path count; `grep`, `sed`, a pipe into `head`, and partial reads do not. A bundle read at a new path updates the recorded bundle. An exit line ends the gate with the mode. The gate checks these two files only; the skill's other required references remain the agent's duty.

## Phase completion gate

Each Write or Edit of a bundle's `phases/P<NN>-*.md` is reread. A phase at `Status: Completed` whose `## Tasks` section still holds `[ ]` or `[~]` items, or a newly completed phase whose bundle `index.md` (Active Snapshot and Resume Checkpoint) has not been written since, opens the gate: file writes outside the bundle and mutating shell commands exit 2, the reply's end is blocked once (`Stop`), and the next prompt carries a warning naming the phase, until the checklist is ticked (`[x]`, or `[!]` with its blocker) and `index.md` is written. Bundle reads and writes stay allowed so the agent can fix the record. Checkboxes outside `## Tasks`, such as `## Verification`, do not count. The check is mechanical: a write of `index.md` clears it whatever that write contains. Observer sessions are only reminded.

The gate also works when a bundle moves between sessions:

- `PreToolUse` reads a phase file's status before each Write or Edit, so only a real transition to `Completed` asks for `index.md`; editing a phase another session completed does not.
- When a session binds a bundle (its first bundle write, or a compaction recovery read of `index.md`), every `phases/P*.md` is scanned and a `Completed` phase with open tasks left by an earlier session gates the new one.
- Open gates are rechecked from disk on every prompt, tool call, and reply end; a phase fixed by another session lifts the gate, and an `index.md` modified after the phase file clears the `index.md` check.

A bundle without `phases/P*.md` files keeps its one linear checklist in `plan.md`. Each Write or Edit of its `index.md`, `plan.md`, or `verification.md`, and binding the bundle, rereads them: while `index.md` is at `Status: Implemented` and either file still holds `[ ]` or `[~]` items anywhere, the same gate opens until each item is ticked (`[x]`, or `[!]` with its blocker) or the status is set back.

## Install

```sh
claude/mode-guard/install.sh                      # user settings: ~/.claude/settings.json
claude/mode-guard/install.sh --project            # ./.claude/settings.json of the current directory
claude/mode-guard/install.sh path/to/settings.json
```

On Windows, `claude\mode-guard\install.ps1` does the same (`-Project` replaces `--project`).

The installer copies `mode_guard.py` to `~/.claude/hooks/mode-guard/` and adds the four hook entries to each settings file without touching other settings or hooks. It refuses a settings file that is not valid JSON, backs up an existing one to `<file>.bak`, and is idempotent; rerunning it widens the `PostToolUse` and `PreToolUse` matchers of an older install. Restart running Claude Code sessions to load the hooks. Uninstall by removing the `mode_guard.py` entries from the settings file and deleting `~/.claude/hooks/mode-guard/`.

## Differences from the Kiro guard

- Session state is keyed on the stdin `session_id`, not `KIRO_SESSION_ID`.
- The `Stop` handler reads the reply from `transcript_path` (or `last_assistant_message` when present), not `assistant_response`.
- The write handler reads `tool_input.file_path`, not `tool_input.path`.
- Mode lines use `/<mode>`; `$<mode>` is still accepted.

## Test

```sh
cd claude/mode-guard && python3 -m unittest test_mode_guard
```
