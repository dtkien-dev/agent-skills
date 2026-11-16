# Mode Guard Hooks

Optional kiro-cli agent hooks that enforce the `Mode Anchor` rules of the discuss, plan, and execute skills outside the model's own memory. This directory is not a skill (it has no `SKILL.md`, so `scripts/sync-kiro-skill.sh` skips it); one installation covers all three modes. State is keyed by `KIRO_SESSION_ID`, so parallel sessions and subagents do not share it.

Per mode, the reminder and the pre-tool block route Git, PR/MR, merge, and cleanup requests to that mode's gate: discuss to `Scoped Action Authorization` or `Source-Code Approval and Execute Handoff`, plan to `Plan-First Boundary`, and execute to `Amendment and Evidence Gate` with `completion.md` and `post-merge-cleanup.md`. The `$discuss` → `$plan` → `$execute` handoff is followed automatically, because each reply's mode line replaces the recorded mode.

| Hook | Wrapper | Does |
|---|---|---|
| `stop` | `mode-guard-stop.sh` | Records the reply's `Mode: $<mode> · <tracker> · Next: ...` line; `Mode: $<mode> exited` clears it; a reply without the line while a mode is active is flagged as drift, and a turn whose work was not followed by a bundle write is flagged as unrecorded. |
| `userPromptSubmit` | `mode-guard-prompt.sh` | While a mode is active, adds a reminder to the turn's context, with routing for Git, PR/MR, merge, and cleanup wording and a warning after drift or unrecorded work. A prompt that hands bundle writes to another session ("không cần ghi vào bundle", "do not write the bundle") switches to observer reminders, which ask the agent to take the writer role back once that session is idle or done; a prompt asking to write or update the bundle ends it. |
| `postToolUse` (`fs_write`) | `mode-guard-post.sh` | Notes writes under a `discussion/<name>/` or `plans/<name>/` bundle; other file writes count as work the bundle must record. |
| `postToolUse` (`execute_bash`) | `mode-guard-post-shell.sh` | Git/PR, test, and build commands, and shell commands that write a bundle (bundles are written with file tools), count as work the bundle must record. |
| `preToolUse` (`execute_bash`) | `mode-guard-pre.sh` | Blocks commit, push, merge, PR/MR create or merge, and `git worktree remove` until the turn has written the bundle; an execute merge also needs `references/post-merge-cleanup.md` in the bundle's `index.md`. |

Any guard error exits 0, so a broken guard never blocks a session.

## Phase completion gate

Each `fs_write` of a bundle's `phases/P<NN>-*.md` is reread. A phase at `Status: Completed` whose `## Tasks` section still holds `[ ]` or `[~]` items, or a newly completed phase whose bundle `index.md` (Active Snapshot and Resume Checkpoint) has not been written since, opens the gate until the checklist is ticked (`[x]`, or `[!]` with its blocker) and `index.md` is written. While it is open, `preToolUse` blocks Git/PR, test, build, and file-writing shell commands, and the next prompt carries a warning naming the phase. The `preToolUse` hook only covers `execute_bash`, so `fs_write` edits outside the bundle are not blocked, and kiro-cli's `stop` hook cannot hold a reply. Checkboxes outside `## Tasks` do not count; a write of `index.md` clears the second check whatever it contains. Observer sessions are only reminded.

When a session binds a bundle (its first bundle write), every `phases/P*.md` is scanned: a `Completed` phase with open tasks left by an earlier session gates the new one, and phases already `Completed` are not treated as new completions when edited later. Open gates are rechecked from disk on every prompt and shell call, so a phase fixed by another session, or an `index.md` modified after the phase file, lifts the gate. Without a pre-write hook for `fs_write`, the first write of the phase file being written when the bundle is bound still counts as a new completion.

A bundle without `phases/P*.md` files keeps its one linear checklist in `plan.md`. Each `fs_write` of its `index.md`, `plan.md`, or `verification.md`, and binding the bundle, rereads them: while `index.md` is at `Status: Implemented` and either file still holds `[ ]` or `[~]` items anywhere, the same gate opens until each item is ticked (`[x]`, or `[!]` with its blocker) or the status is set back.

## Install

```sh
kiro/mode-guard/install.sh                       # Kiro CLI default agent, when it exists
kiro/mode-guard/install.sh ~/.kiro/agents/x.json # a named agent
```

The installer copies `mode_guard.py` to `~/.kiro/hooks/mode-guard/`, writes the five wrappers to `~/.kiro/hooks/`, and appends them to each named agent's `hooks`, leaving other hooks untouched. Without arguments it hooks `~/.kiro/agents/default.json` if that file exists, and otherwise writes only the hook files. Rerunning is idempotent.

- **Kiro CLI:** the agent file change applies to running sessions through config hot-reload.
- **Kiro Crew:** do not edit the managed `kirocrew.json`; Crew auto-imports executable `~/.kiro/hooks/*.sh` wrappers (their `# event:` and `# matcher:` headers) into it on its next agent rebuild, such as a gateway restart. `agent.kiro_hooks_autoimport: false` in `~/.kiro/crew/config.json` disables that import.
- **Kiro IDE:** uses its own `.kiro/hooks` format and is not covered.

### Windows

Windows runs hook commands through `cmd.exe`, which cannot run a `.sh` file, so use `install.ps1` (Windows PowerShell 5.1 or later, with `python3`, `python`, or `py` on `PATH`):

```powershell
.\kiro\mode-guard\install.ps1                       # Kiro CLI default agent, when it exists
.\kiro\mode-guard\install.ps1 -Crew                 # Kiro Crew: ~/.kiro/crew/config.json
.\kiro\mode-guard\install.ps1 path\to\agent.json    # a named agent
```

It writes `~/.kiro/hooks/mode-guard-*.cmd` wrappers instead of `.sh` ones, backs up every file it changes to `<file>.bak`, and refuses a file that is not valid JSON. Kiro Crew auto-imports only `*.sh` wrappers, so `-Crew` adds the `.cmd` wrappers to `agent.kiro_hooks` in `~/.kiro/crew/config.json` instead; they reach `kirocrew.json` on Crew's next agent rebuild, such as a gateway restart. Crew accepts only a hook path without spaces, so keep `%USERPROFILE%` free of spaces or the entries are dropped. If script execution is blocked, run `powershell -ExecutionPolicy Bypass -File kiro\mode-guard\install.ps1`. Uninstall by also removing the wrappers from `agent.kiro_hooks` and deleting `~/.kiro/hooks/mode-guard*`.

State lives in `~/.kiro/mode-guard/state/<session>.json` (override the root with `KIRO_MODE_GUARD_HOME`); files older than 14 days are pruned. Uninstall by removing the wrappers from the agent files and deleting `~/.kiro/hooks/mode-guard*`.

## Test

```sh
cd kiro/mode-guard && python3 -m unittest test_mode_guard
```
