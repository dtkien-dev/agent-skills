# kiro-cli Handoff Contract

## Ownership Transfer

The parent is the sole coordinator before and after the worker interval. The independent worker becomes the sole writer only for that bounded interval. Before launch, persist an open workflow action containing:

- canonical bundle root and tracker ID;
- source repository, dedicated worktree, branch, and starting `HEAD` for every target;
- preflight classification and constraints;
- worker model `auto (unresolved)`, trusted tools, and timeout;
- exact runtime directory and the paths of `worker-state.json`, `worker.log`, `worker-receipt.json`, and the receipt schema;
- authorized mutations and explicit exclusions;
- a resume checkpoint that identifies the handoff as pending or active.

Verify the saved action before launch. After launch, record the worker PID and, once it appears, the session ID from `worker-state.json` in a separate record update before entering the read-only wait. While the worker is active, the parent must not edit source, Git state, external resources, or the bundle. Read-only process monitoring is allowed.

## Launch

Use `scripts/launch_worker.py`; do not assemble the prompt in the shell. Pass absolute paths for the bundle, worktree(s), runtime directory, and the installed `kiro-execute` `SKILL.md`. The runtime directory must be outside every repository, dedicated worktree, and workflow bundle. Preserve it until reconciliation is complete.

The launcher reads `config/worker.toml`, rejects any model other than `auto`, writes `worker-state.json` with the PID, and runs a command equivalent to:

```sh
cd <worktree> && kiro-cli chat --no-interactive \
  --model auto \
  --trust-tools=<trusted_tools> \
  --output-format stream-json \
  <prompt>
```

The prompt is passed as one process argument, never through a shell. Do not use `--trust-all-tools`. The user's kiro-cli agent configuration, hooks, and higher-priority runtime restrictions remain authoritative. Tools outside `trusted_tools`, including subagent delegation, are denied in non-interactive mode; the worker must stop and report work that needs them.

kiro-cli has no directory allow-list flag; the trusted `fs_write` tool reaches the bundle by absolute path, as verified on kiro-cli 2.26. kiro-cli has no output-schema flag either, so the prompt embeds the receipt schema and the launcher validates the final message itself.

The launcher runs the worker in its own process group, terminates it after `timeout_minutes`, and forwards `SIGINT`/`SIGTERM` to it, recording the reason in `worker-state.json`.

## Worker Prompt Requirements

The prompt must direct the new session to:

- invoke `$kiro-execute` from the supplied entrypoint, never `$kiro-handoff-execute`;
- adopt only the exact bundle root and tracker ID;
- read repository instructions and all `$kiro-execute` references required by the record;
- implement the entire accepted scope sequentially in the supplied dedicated worktree(s);
- remain the sole writer and preserve unrelated work;
- not use `spawn_run`, `spawn_sub_agents`, or delegate implementation to another agent/session;
- make only authorized local commits and never push, deploy, merge, rewrite history, or perform destructive/external actions without explicit authorization;
- update the execution bundle transactionally throughout implementation;
- run phase-local and final verification;
- complete `$kiro-execute`'s required `$kiro-simplify` pass, apply and commit verified cleanup when authorized, verify again, and record the results before handoff;
- end with exactly one JSON receipt matching `references/worker-receipt.schema.json`.

The parent runs a second, independent `$kiro-simplify` pass after reconciliation. It applies any resulting fixes itself and does not prompt or resume the worker during the normal completion path.

## Monitoring and Reconciliation

The launcher streams the worker's ACP events to stdout and `worker.log`, records the `sessionId` from the first event that carries one, parses the JSON object that ends the `runFinished` event's `finalText` (which holds all assistant text of the run) into `worker-receipt.json`, and records `exit_code` and any `receipt_problems` (truncated final text, no trailing JSON object, non-`success` run status, schema violations) in `worker-state.json`. Waiting must follow the actual process; do not infer completion from silence or use a fixed sleep as the state machine.

After the process terminates, the parent must read `worker-state.json` and the receipt, then independently inspect:

- the complete execution record and every action marker;
- source/worktree/branch mappings and current `HEAD` values;
- commits and subjects against the recorded starting heads;
- staged, unstaged, untracked, and out-of-scope changes;
- phase checklist, dependency, integration, verification, and blocker states;
- whether the worker respected authorization and exclusions.

Reclaim write ownership only after confirming that no worker process is still writing. Close the handoff action as completed, failed, or blocked and record discrepancies. Never equate process exit code zero, a valid receipt, or a worker claim with accepted implementation.
