# Execute Parallel Execution

Read this reference completely before evaluating delegation for eligible phases, dispatching `Agent` subagents, or recovering their work. Add `references/parallel-execution.md` through a normal record transaction and verify the saved Required references before dispatch or related mutation. Keep this reference required while delegated work or its integration/recovery remains active.

## Parallel Phase Scheduling

Treat `Subagent: Eligible` as permission, not a mandate. Build a dependency-ready set from phases whose prerequisites are completed and accepted, then form the safest useful execution wave from that set.

Delegate an eligible phase only when all of these are true:

- The phase has a bounded task, stable inputs, a concrete output contract, and phase-local verification.
- Its write ownership does not overlap another active phase or pre-existing user work that cannot be preserved safely.
- It neither consumes another same-wave phase's output nor mutates a shared contract, migration, lockfile, generated artifact, external resource, persistent test data, stateful process, or similarly coupled resource without an explicit safe coordination strategy.
- Delegation is likely to improve speed or quality enough to justify coordination, and runtime capacity does not make serial execution safer.

Use one `Agent` call (usually `subagent_type: general-purpose`) per eligible phase, launched together with any other ready phase in the **same message** so they run concurrently. The main agent (this session) may execute another dependency-ready, non-conflicting phase concurrently while subagents run. Subagents notify on completion; do not poll them, and do not duplicate a dispatched phase's work by doing it yourself. Subagent final reports are not visible to the user, so the main agent relays what matters.

If delegation is unavailable, unsafe, or not worthwhile, execute the eligible phase sequentially and add a concise plan note when the reason matters for handoff. Lack of subagent capacity (an unavailable or refused `Agent` call) is not a blocker — it is a decision to take the lighter, serial path.

## Coordinator and Subagent Ownership

The main agent (this session) is the sole writer of the execution bundle. Subagents spawned via the `Agent` tool never edit `index.md`, `plan.md`, `verification.md`, `evidence.md`, or phase status metadata — they are not given those paths or that authority in their task text.

Assume subagents share the current workspace/checkout unless explicitly isolated. For parallel writers that could collide, give each its own git worktree under `<worktree-anchor>/.worktrees/`, following `Dedicated Worktree` in [implementation.md](implementation.md), and have the coordinator integrate their results into the recorded dedicated worktree. Use `isolation: "worktree"` only when it passes that section's placement check. Enforce one writer per file or mutable touchpoint within a wave.

Before dispatch, mark the phase in progress and give the subagent a bounded, self-contained task (the `prompt` of the `Agent` call; a non-fork subagent does not see this conversation) containing:

- The exact phase ID, goal, satisfied dependencies, and authoritative inputs
- Allowed files, modules, services, or mutable resources, plus explicit exclusions
- Required repository instructions (`CLAUDE.md`/`AGENTS.md`) and read-before-write context
- The expected output or handoff contract and phase-local checks
- A requirement not to edit the execution record, broaden scope, or run commits, pushes, deployments, destructive commands, broad formatters, or other operations outside its ownership unless separately authorized
- A return contract covering summary, files or resources changed, checks and results, assumptions, risks, and blockers

Require a subagent to stop and report before touching an unassigned or overlapping resource or materially changing the approved approach — put this instruction directly in the task prompt, since a running subagent cannot be reliably steered mid-run. Review its reported output and actual changed files/diff before accepting the phase; never treat a successful agent completion event as sufficient verification on its own.

If a dispatched phase is heading the wrong direction while still running, stop it (`TaskStop`), inspect its partial changes, and re-dispatch with a corrected task or finish it locally. If a finished phase's subagent needs a follow-up question about the same work (not a new mutation), continue it with `SendMessage` using its agent ID instead of spawning a fresh one.
