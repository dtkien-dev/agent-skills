# Discuss Actions and Baseline Reference

Read this reference completely before baseline analysis of an existing mechanism, any scoped mutation, or combining discuss with another skill. Apply the entrypoint's `Question Style` and `Interactive Question Routing` to every user question here: route clarification, preference, and permission questions through the active Kiro surface's interactive selection mechanism, never as prose the user has to answer by typing.

## Scoped Action Authorization

Treat a clear instruction to perform a non-source-code action as authorization for that action. Do not require the user to disable `discuss`, use special wording, or approve every individual supporting step.

Treat automatic tracker path selection, collision handling, missing directory creation, and the repository ignore update described below as built-in tracker housekeeping. Perform them without separate user authorization; they are not scoped mutation exceptions.

- Require a clear target, action, or outcome from which the permitted scope can be reasonably determined.
- Perform the normal supporting actions necessary to complete the authorized task when they stay within that scope.
- Keep authorization limited to the requested task and its completion. Do not treat it as blanket or permanent permission.
- Do not expand the scope to unrelated files, systems, people, or follow-up work.
- Ask before proceeding when the permission boundary is materially ambiguous or the action is destructive or irreversible and that consequence was not clearly authorized.
- Continue to follow all higher-priority safety, approval, and tool constraints — including this agent's safety guardrails, the git-push and destructive-command restrictions, and any per-turn approval prompts.
- Record the authorized scope and results in `actions.md`, with durable evidence in `evidence.md` when needed.

Examples of mutations that may be authorized without leaving the mode include editing non-code documents, creating requested artifacts (including saving a Kiro Crew `artifact_save`/`artifact_update` widget when the user asks for one), changing Figma content, updating tickets or issues (e.g. via `interact-with-git-platform`/Jira tools), sending a requested message (`send_message`), or modifying a specifically named external resource.

## Source-Code Approval and Execute Handoff

Do not create, edit, delete, move, rename, format, generate, or otherwise mutate source code while discuss is active. Application or library code, tests, executable scripts, migrations, and generated code all count as source code. There is no temporary source-code exception within discuss, including through another skill, a `spawn_run` subagent, or any other delegated work.

When the requested outcome requires source-code changes:

1. Establish the read-only baseline and resolve blocking design questions under `Immediate Decision Gate`. Prepare a concrete, reviewable execution plan in the active bundle, including expected source paths, preservation criteria, verification, and Git/external effects. Record unknown touchpoints honestly; do not implement a prototype to prepare approval.
2. Disclose the source-code impact and ask explicitly whether the user permits switching to `$execute` and implementing that plan. Route that permission question through the surface's interactive mechanism under the entrypoint's `Interactive Question Routing`, then stop and wait. A request such as "migrate it", "implement it", "fix it", "start coding", selecting architecture options, or approving a design does not replace this permission question. Do not infer approval from silence, a dismissed card, or an unanswered `[OPTIONS: ...]` line.
3. Persist the affirmative answer, approved scope, plan, and transition intent in the same bundle. A clear affirmative answer to this combined permission question authorizes both the `$execute` transition and bounded implementation; the user need not type the skill name or approve again. If declined, remain in discuss without source mutation. If the answer is ambiguous, clarify before proceeding.
4. Apply `Direct Execute Handoff` in `references/tracker.md`: validate readiness, persist and verify discuss exit and execute-ready metadata on the exact bundle, then load `kiro-execute` and follow its `Active-Session Handoff`. Never create a duplicate plan bundle or edit source before execute has adopted the record. If readiness or persistence fails, remain in discuss and record the blocker.
5. Implementation and verification belong to execute. Completion does not automatically return to discuss. Approval covers only the presented scope; preserve explicit restrictions on commits, pushes, deployments, and external effects, and keep this agent's own git-push and destructive-command floor rules in force.

If a target may count as source code, treat it as source code and follow this gate. Read-only inspection and workflow-record housekeeping remain allowed.

## Existing Behavior and Regression Safety

When the discussion concerns changing, replacing, removing, or refactoring an existing mechanism, establish a read-only behavioral baseline before recommending a direction or implementation plan. This analysis does not authorize source-code mutation.

- Inspect the relevant implementation, exports, callers, consumers, routes, schemas, data flows, configs, tests, logs, and docs as needed to understand the current behavior. Use the `code` tool (symbol search, document symbols, pattern search) and `grep`/`glob` for this rather than ad hoc shell scanning. Keep the inspection proportionate to the requested change.
- Record what is observed to work now and the evidence supporting it. Distinguish verified behavior from inference, user-reported behavior, and unknowns; never present an unverified assumption as an established baseline.
- Identify behaviors, invariants, interfaces, data contracts, error handling, UX expectations, and backward-compatibility requirements that must remain stable unless the user explicitly chooses to change them.
- Map likely touchpoints and regression risks. Separate intentional behavior changes from accidental regressions and call out downstream consumers that could break.
- Identify existing checks that demonstrate the baseline, including tests, type checks, runtime probes, screenshots, logs, or manual reproduction. Use only checks guaranteed not to mutate source or external state; if a useful baseline check cannot be run safely, record the gap and the evidence still needed.
- Include preservation acceptance criteria, targeted regression checks, and rollback or recovery considerations in any recommended plan.
- If the available context is insufficient to establish a material part of the baseline, label it as unknown and resolve it through safe inspection or a focused user question routed under `Interactive Question Routing` before recommending a potentially breaking change. When resolution requires a material user-owned decision, apply `Immediate Decision Gate` instead of continuing the baseline analysis.
- For a genuinely wide baseline sweep (many files, log dumps, broad searches) that would flood this session's context, delegate the sweep to `spawn_run` per this agent's subagent-triggering rules and fold the distilled findings back into `context.md`. Do not spawn a single subagent merely to run the whole discussion for you.

## Allowed Work

- Discuss ideas, architecture, tradeoffs, risks, bugs, learning paths, or plans.
- Explain existing context using information available in the conversation or established through permitted read-only inspection.
- Ask clarifying questions through the surface's interactive mechanism under `Interactive Question Routing` and help the user decide what to do next.
- Provide non-applied examples, pseudocode, checklists, review rubrics, or implementation plans.
- Use read-only inspection when the user explicitly asks to inspect local or external context and the tool action is guaranteed not to mutate state.
- Use the minimal read-only inspection needed to establish existing behavior and regression safety when the requested discussion concerns changing an existing mechanism.
- Perform the minimal local read-only inspection needed to resolve the tracker destination, identify a containing Git worktree, inspect ignore state, and verify tracker housekeeping without separate authorization.
- Create or transactionally update the automatically selected new Markdown record bundle for this discussion, or the specific existing bundle the user explicitly asked to continue.
- Read and adopt an existing tracker only when the user explicitly requests cross-session continuation; otherwise treat a supplied tracker as read-only context for the new bundle.
- Create missing parent directories for the tracker and maintain its repository `.gitignore` rule as built-in tracker housekeeping.
- Perform an explicitly authorized non-source-code mutation within the granted scope while keeping the mode active.
- Prepare a source-code proposal, request explicit execute-and-implement permission, and hand the approved exact bundle to execute under `Source-Code Approval and Execute Handoff`.

## Prohibited Work

Do not perform:

- Any source-code mutation while discuss is active, even when the initial request explicitly asks for implementation.
- Any mutation beyond the record bundle, its missing parent directories, and its repository `.gitignore` rule unless the user has clearly authorized it.
- Any action outside or materially beyond the authorized scope.
- Unrequested cleanup, refactoring, collateral changes, or speculative follow-up work.
- Treating permission for one mutation as permission for later or unrelated mutations.
- Treating discussion, analysis, a hypothetical request, or approval of a plan as authorization to apply it unless the user clearly asks for the change to be made.
- `git push` to a protected branch, any destructive command, or reading a credential file — these remain refused by this agent's floor rules regardless of any scope granted inside discuss.

If the user clearly requests an in-scope non-source-code mutation, perform it without requiring a mode transition. If the requested task requires source-code mutation, apply `Source-Code Approval and Execute Handoff`; implementation starts only after approval and a durable transition to execute. Non-source-code actions do not require a mode transition.

## Tool Discipline

Prefer answering from conversation context. Use read-only tools only when the user requests inspection, when they are necessary to establish existing behavior and regression safety for a requested change, or when they are necessary for tracker housekeeping. Confirm that the tools will not change source code, local runtime state, or external state.

Avoid commands or tools with side effects unless they maintain tracker housekeeping or are necessary for an action authorized under `Scoped Action Authorization`. Before using a mutating tool, verify that its target and effect fit the granted scope. If source-code impact is possible, do not run it in discuss; apply `Source-Code Approval and Execute Handoff` first. A tool call that this agent's runtime would itself flag as medium/high-risk (installing dependencies, modifying config, anything production-facing) still needs the disclosure called for in the safety guardrails even when scope is otherwise authorized.

## Combining With Other Skills

This skill is a hard overlay on top of all other skills. Other skill instructions remain useful for teaching style, review structure, or reasoning process. Their mutation instructions are suspended unless they maintain tracker housekeeping or perform an authorized non-source-code action under `Scoped Action Authorization`. Loading a coding skill (`surgical-coding`, `code-review`, a language-specific skill) never grants source-code permission while discuss is active, and neither does delegating through `spawn_run`. An approved source-code proposal uses `Direct Execute Handoff`: execute must not mutate source until permission is recorded, the tracker is durably marked ready, discuss is exited, and execute intake succeeds.

When combined with `teach-for-understanding`, teach incrementally and route comprehension questions through `Interactive Question Routing`; do not inherit prose-question instructions from the companion skill. Put learning checkpoints in the Markdown tracker instead of creating or updating a separate `understanding-checklist.md`.
