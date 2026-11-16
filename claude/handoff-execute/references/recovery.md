# Worker Recovery

Read this reference before acting on an interrupted, crashed, timed-out, missing, or uncertain Claude Code CLI worker.

## Establish State

Recover the exact canonical bundle root, tracker ID, runtime directory, `worker-state.json`, log, receipt, dedicated worktree mappings, branches, starting heads, and open handoff action from durable evidence. Do not infer a different record or runtime directory by recency.

Use the recorded `pid` and `session_id` to determine through read-only checks whether the worker is still active, for example `ps -p <pid> -o pid,command` and confirming the command contains the recorded `--session-id`. A reused PID without that session ID is not the worker. If it may still be writing, keep the parent read-only. Do not launch a replacement, simplify, commit, or repair the bundle concurrently. Stop a live worker only with the user's direction.

## Reconcile an Inactive Worker

When the worker is confirmed inactive:

1. Read `worker-state.json` (`status`, `exit_code`, `receipt_problems`), the full log, and the receipt when present; treat a malformed or absent receipt as incomplete evidence.
2. Read and validate the complete bundle, including open action markers and the resume checkpoint.
3. Inspect each recorded worktree's branch, `HEAD`, status, diff, untracked paths, and commits since its starting head.
4. Match observable changes and checks to plan items and evidence; preserve coherent partial work.
5. Repair incomplete record transactions only after comparing all current files and ruling out another writer. Never blindly restore an old snapshot over newer work.
6. Close or supersede the handoff action with the actual result and record residual work.

Resume the recorded session (`claude -p --resume <session_id>` with the same model, effort, permission mode, and directories) only when its ownership can be exclusive and continuing it is safer than a fresh run. Otherwise the parent may complete recoverable in-scope work locally under `/execute`, but do not automatically launch another worker. Ask the user through `AskUserQuestion` when choosing a replacement model/session or materially different approach changes the agreed handoff.

Worker failure, timeout, a failed check, or partial implementation is not by itself a genuine blocker. Continue safe independent recovery work; use `Blocked` only under `/execute`'s genuine blocker definition.
