# Claude Code CLI Handoff Contract

## Ownership Transfer

The parent is the sole coordinator before and after the worker interval. The independent worker becomes the sole writer only for that bounded interval. Before launch, persist an open workflow action containing:

- canonical bundle root and tracker ID;
- source repository, dedicated worktree, branch, and starting `HEAD` for every target;
- preflight classification and constraints;
- effective model, reasoning effort, permission mode, and timeout;
- exact runtime directory and the paths of `worker-state.json`, `worker.log`, `worker-receipt.json`, and the receipt schema;
- authorized mutations and explicit exclusions;
- a resume checkpoint that identifies the handoff as pending or active.

Verify the saved action before launch. After launch, record the worker PID and session ID from `worker-state.json` in a separate record update before entering the read-only wait. While the worker is active, the parent must not edit source, Git state, external resources, or the bundle. Read-only process monitoring is allowed.

## Launch

Use `scripts/launch_worker.py`; do not assemble the prompt in the shell. Pass absolute paths for the bundle, worktree(s), and runtime directory. The runtime directory must be outside every repository, dedicated worktree, and workflow bundle. Preserve it until reconciliation is complete.

The launcher reads `config/worker.toml` unless explicit, user-supplied `--model` or `--reasoning-effort` overrides are provided. It validates the settings, generates a session ID, writes `worker-state.json` with the PID and session ID, and runs a command equivalent to:

```sh
cd <worktree> && claude -p \
  --model <model> \
  --effort <effort> \
  --permission-mode <permission_mode> \
  --session-id <uuid> \
  --disallowedTools Agent \
  --output-format stream-json --verbose \
  --json-schema <receipt schema> \
  --add-dir <bundle-root> [--add-dir <extra-worktree> ...]
```

The prompt is written to stdin. Do not use `--permission-mode bypassPermissions`, `--dangerously-skip-permissions`, or `--fallback-model`. The user's Claude Code settings and higher-priority runtime restrictions remain authoritative. If non-interactive execution encounters a required approval it cannot obtain, the worker must stop and report it.

`--add-dir <bundle-root>` is required when the execution record is outside the dedicated worktree so the worker can perform `/execute`'s transactional record updates. It grants access only; it does not broaden the user's authorization.

The launcher runs the worker in its own process group, terminates it after `timeout_minutes`, and forwards `SIGINT`/`SIGTERM` to it, recording the reason in `worker-state.json`.

## Worker Prompt Requirements

The prompt must direct the new session to:

- invoke `/execute`, never `/handoff-execute`;
- adopt only the exact bundle root and tracker ID;
- read repository instructions and all `/execute` references required by the record;
- implement the entire accepted scope sequentially in the supplied dedicated worktree(s);
- remain the sole writer and preserve unrelated work;
- not spawn subagents or delegate implementation to another agent/session;
- make only authorized local commits and never push, deploy, merge, rewrite history, or perform destructive/external actions without explicit authorization;
- update the execution bundle transactionally throughout implementation;
- run phase-local and final verification;
- complete `/execute`'s required `simplify` pass, apply and commit verified cleanup when authorized, verify again, and record the results before handoff;
- return one structured receipt matching `references/worker-receipt.schema.json`.

The parent runs a second, independent `simplify` pass after reconciliation. It applies any resulting fixes itself and does not prompt or resume the worker during the normal completion path.

## Monitoring and Reconciliation

The launcher streams worker events to stdout and `worker.log`, extracts the final `result` event's structured output into `worker-receipt.json`, and records `exit_code` and any `receipt_problems` in `worker-state.json`. Waiting must follow the actual process (the background `Bash` task notification); do not infer completion from silence or use a fixed sleep as the state machine.

After the process terminates, the parent must read `worker-state.json` and the receipt, then independently inspect:

- the complete execution record and every action marker;
- source/worktree/branch mappings and current `HEAD` values;
- commits and subjects against the recorded starting heads;
- staged, unstaged, untracked, and out-of-scope changes;
- phase checklist, dependency, integration, verification, and blocker states;
- whether the worker respected authorization and exclusions.

Reclaim write ownership only after confirming that no worker process is still writing. Close the handoff action as completed, failed, or blocked and record discrepancies. Never equate process exit code zero, a valid receipt, or a worker claim with accepted implementation.
