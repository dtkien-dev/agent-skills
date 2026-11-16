# Worker Recovery

Read this reference before acting on an interrupted, crashed, timed-out, missing, or uncertain kiro-cli worker.

## Establish State

Recover the exact canonical bundle root, tracker ID, runtime directory, `worker-state.json`, log, receipt, dedicated worktree mappings, branches, starting heads, and open handoff action from durable evidence. Do not infer a different record or runtime directory by recency.

Use the recorded `pid` and `session_id` to determine through read-only checks whether the worker is still active, for example `ps -p <pid> -o pid,lstart,command` and confirming it is a `kiro-cli chat --no-interactive` process started at the recorded `started_at`. A reused PID for another command is not the worker. `session_id` may be null if the worker died before its first event. If it may still be writing, keep the parent read-only. Do not launch a replacement, simplify, commit, or repair the bundle concurrently. Stop a live worker only with the user's direction.

## Reconcile an Inactive Worker

When the worker is confirmed inactive:

1. Read `worker-state.json` (`status`, `exit_code`, `receipt_problems`), the full log, and the receipt when present; treat a malformed or absent receipt as incomplete evidence.
2. Read and validate the complete bundle, including open action markers and the resume checkpoint.
3. Inspect each recorded worktree's branch, `HEAD`, status, diff, untracked paths, and commits since its starting head.
4. Match observable changes and checks to plan items and evidence; preserve coherent partial work.
5. Repair incomplete record transactions only after comparing all current files and ruling out another writer. Never blindly restore an old snapshot over newer work.
6. Close or supersede the handoff action with the actual result and record residual work.

Resume the recorded session (`kiro-cli chat --no-interactive --resume-id <session_id> --model auto` with the same `--trust-tools` from the worktree) only when its ownership can be exclusive and continuing it is safer than a fresh run. Otherwise the parent may complete recoverable in-scope work locally under `$kiro-execute`, but do not automatically launch another worker. Ask the user through the entrypoint's Question Routing when choosing a replacement model/session or materially different approach changes the agreed handoff.

Worker failure, timeout, a failed check, or partial implementation is not by itself a genuine blocker. Continue safe independent recovery work; use `Blocked` only under `$kiro-execute`'s genuine blocker definition.
