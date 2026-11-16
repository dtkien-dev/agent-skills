---
name: kiro-plan
description: Plan-first collaboration workflow for Kiro / Kiro Crew. Creates one dated, daily-sequenced version 4 Markdown plan bundle under ./plans/, keeps it active through approval and execute handoff, and stores every declared phase in its own self-contained, stable-ID Markdown file under phases/. Use for reviewed implementation planning and durable cross-session handoff. Kiro port of the Codex `plan` skill.
---

# Plan (Kiro / Kiro Crew)

This is the Kiro-native port of the Codex `plan` skill. Same persistent Markdown
plan-bundle contract; every question routes through the interactive selection mechanism of
the active Kiro surface — `ask_question` on a Kiro Crew dashboard session, the runtime's own
`AskUserQuestion` card in Kiro IDE and Kiro CLI, a trailing `[OPTIONS: ...]` line where
neither exists — and phase delegation routes through Kiro Crew's `spawn_run` instead of a
Codex-specific subagent tool.

## Mode Anchor

While plan mode is active, these two rules apply to every turn, including after approval:

- **Every request belongs to the mode.** Treat each user request as a plan request against the bound bundle, including commit, push, PR/MR work, merge, cleanup, follow-up questions, and edits that look unrelated. Before acting, reread the Active Snapshot and check the request against `Plan-First Boundary`: record plan revisions in the bundle, and hand implementation or other prohibited work to `$execute` only after the approved, execute-ready handoff is durable. Never perform Git, platform, or file operations outside the mode, and never treat a request that seems outside the workflow as an implicit exit.
- **End every reply with the mode line.** Close every user-facing response with `Mode: $plan · <tracker ID> · Next: <next safe action>`, placed immediately before any trailing `[OPTIONS: ...]` line, otherwise as the last line. When a previous reply in this conversation carries that line and no persisted `$execute` handoff followed it, plan is still active: recover the bound bundle before substantive work. After the handoff, the `$execute` mode line replaces this one.

Optional kiro-cli mode-guard hooks enforce both rules for the discuss, plan, and execute modes. They are installed separately from the skills repository's `kiro/mode-guard/` (see its `README.md`), not shipped with any skill. A `[MODE GUARD]` context block or a blocked tool call carrying that prefix comes from those hooks: follow it.

## Skill-Managed Lifecycle

Apply this skill directly through conversation state and its Markdown record. The bundle files are the state machine; do not invent an external control script or hook system for the mode lifecycle. Continue to respect independently enforced runtime restrictions (safety guardrails, git-push protections, destructive-command denials); this instruction does not authorize bypassing them.

- On entry, resume, and after compaction, read this complete entrypoint, every currently required reference, `index.md`, and every manifest file before substantive work. For a new bundle, read the initialization guidance first, create the bundle, then verify its complete contents.
- Treat compaction recovery as a hard gate, not as optional rereading. Before the first substantive tool call after compaction (or a `REINJECTED AFTER COMPACTION` / `SESSION RESUMED` marker), recover the active mode, canonical bundle root, and tracker ID from durable state; read and validate the bundle; reconcile pending questions, lifecycle transitions, and any completed but unrecorded work; and verify the Active Snapshot, Resume Checkpoint, plan status, and next safe action. If the exact active bundle cannot be resolved, do not guess from the newest directory: ask for its path through the surface's interactive mechanism under `Interactive Question Routing`, offering the candidate bundles you can see as options, and stop substantive work.
- On later turns, reuse current context only while it remains reliable. Reread the Active Snapshot for snapshot-only changes; reread the complete bundle when record content changes outside known writes or its state is uncertain.
- Treat a record write transaction as one coordinated file update: read the affected current files, declare new Markdown files in the manifest, update all affected content and cross-links, then verify identity, metadata, phase links, dependencies, and evidence agree. Finish or repair that update before unrelated mutation, handoff, or a final response. If persistence fails, report the blocker instead of treating unsaved state as durable.
- Before every user-facing response, persist material turn deltas and the resume checkpoint. A genuinely unchanged turn requires only verifying that the saved state remains accurate.
- Keep the exact canonical bundle root and tracker ID in the durable resume instruction and checkpoint so compaction can preserve the recovery key. A compacted conversation summary is context only; the validated bundle is authoritative workflow state. Optionally mirror the bundle root into this session's `session_ledger_record` (`artifacts.bundle_root`) as a fast pointer — never as a substitute for rereading the bundle.

On fresh entry, capture the `session anchor` under the saving rules in [references/plan-record.md](references/plan-record.md), then reserve and initialize the draft bundle at that location before substantive inspection. Keep that exact bundle through approval and execute handoff. On entry from `$discuss`, require its persisted handoff and create a separate plan bundle under the saving rules. Hand off to `$execute` only after approval and execute-ready metadata are durable; upgrade the profile to `Durable` unless already `Audited`. Approval alone does not authorize implementation.

New plans use a version 4 bundle and the `Lightweight` profile. Profiles affect reread and persistence cadence only. Single-file and pre-v4 records are unsupported.

Use this skill to turn an ambiguous or important request into an approved execution plan while keeping one durable Markdown bundle from the beginning of planning.

## Bundle Writes

Write bundle files with the `write` tool: `strReplace`/`insert` for changes to existing files and a whole-file write for new or fully rewritten files, one file per call. Do not write bundle files through `shell` scripts, heredocs, redirections, `sed -i`, or similar commands: file-tool writes stay visible to the user and to the mode-guard hooks, which treat a shell write to a bundle as unrecorded work. Keep the existing authorization, decision, and handoff gates unchanged.

- Read each affected file before editing it, and pick replacement text that matches exactly one place. Preserve unrelated content, newline style, and the manifest's path allowlist; never write outside the bound bundle root or follow an escaping symlink.
- Treat one record update as a coordinated sequence of file writes: update affected content and cross-links first and `index.md` last. Per-file writes do not make a multi-file bundle atomic; if a sequence stops partway, reread the affected files and finish or repair the update before other work. Keep one writer for the bundle; if a file changed since you read it, reread and reconcile instead of overwriting.
- Exception: when the same mechanical change must be repeated across five or more bundle files, a short `shell` script with explicit UTF-8 encoding, a literal script input, and an explicit path allowlist is allowed. Record the reason in `evidence.md` with a file-tool write in the same update.
- After writing, read back the changed files and revalidate identity, manifest, metadata, links, question mappings, and phase/dependency/evidence consistency where applicable. Report validation failures accurately.

## Reference Routing

Remove a conditional reference from `Required references` only after its stage and any dependent work have ended; persist and verify the set change under the record persistence contract. After compaction, reread every reference still required.

Load only the reference needed for the current stage, and read it completely before applying it.

- Read [references/plan-record.md](references/plan-record.md) before creating, updating, approving, or handing off the Markdown plan.
- Read [references/phase-planning.md](references/phase-planning.md) only when phases, dependencies, waves, or subagent eligibility materially improve the plan.
- Read [references/planning-workflow.md](references/planning-workflow.md) before creating or revising a plan, baseline analysis, or requesting approval.
- Keep `Required references` minimal: always `references/plan-record.md`; add `references/planning-workflow.md` while creating or revising a plan, analyzing its baseline, or obtaining approval; add `references/phase-planning.md` while phases, dependencies, waves, or subagent eligibility are in use. Persist and verify each set change and read the new reference before continuing.

## Plan-First Boundary

Follow the `$plan` workflow directly without attempting to switch or discuss the runtime's collaboration mode.

- Do not make production code edits, run destructive commands, commit, push, deploy, or implement the planned work while using this skill.
- After saving the approved plan, begin implementation only when the user explicitly requests execution; hand the saved plan to `$execute` for that work.
- Read and respect repository instructions (project `.kiro/steering/*.md`), this agent's own system prompt, learned corrections (`learn_list`), and active safety guardrails.

## Relationship to Direct Discuss Handoffs

`$plan` remains the full plan-first workflow when the user wants a separate reviewed handoff. It is not mandatory between `$discuss` and `$execute`: an execution-ready discussion bundle may be adopted directly. Do not create a duplicate plan bundle for that route.

## Discuss Fallback

Follow the conversational restrictions and question style of `$discuss` before planning when the current session has no reliable clue about what the user wants, or when the agent is confused about the right direction. Do not activate a separate discuss tracker lifecycle during this fallback; the already-created `$plan` draft remains the only Markdown planning artifact.

Use this fallback when:

- The user's goal is too vague to form an actionable plan.
- The workspace or task context is missing and cannot be inferred safely.
- Multiple materially different approaches are possible and choosing one would be guesswork.
- The agent feels uncertain, stuck, or confused about the user's intent.
- More conversation is needed before writing a useful "How to do it" handoff plan.

While in this fallback, keep using the already established draft plan as the planning record:

- Do not edit source files, create unrelated artifacts, implement changes, or mutate external state. Draft-plan housekeeping and persistence remain required.
- Ask concise clarifying questions and follow the mandatory `Question and Open-Issue Contract` below.
- Help the user choose the target outcome, constraints, and preferred approach.
- Summarize the agreed direction before returning to the `$plan` workflow.

## Conversation Workflow

Before creating or revising a plan, establishing its baseline, or requesting approval, read and follow [references/planning-workflow.md](references/planning-workflow.md). Keep the `Plan-First Boundary` and `Question and Open-Issue Contract` in force.

## Question and Open-Issue Contract

Every question that requires a user response must include concrete options. Do not ask a bare open-ended question, including when requesting clarification, confirmation, or approval. Never ask a storage-choice question for the plan bundle.

### Interactive Question Routing

Never hand the user a decision as prose they have to answer by typing. Route every question through the interactive selection mechanism of the active Kiro surface, chosen by surface rather than by preference:

- **Kiro Crew dashboard session:** call `ask_question` with exactly one question and 2-4 options, marking the recommended one in its `description`, then **end the turn in the same step**. The tool is non-blocking: it returns as soon as the card is requested, and the selection arrives as the user's next message, never as the tool's result. Do not also print the question or its option list as chat text.
- **Kiro IDE or Kiro CLI (`kiro-cli` runtime):** raise the runtime's own `AskUserQuestion` card with the same one-question, 2-4-option shape. That card is blocking: it is raised while the turn is still running, and the selection is steered back into the waiting turn, so continue in the same turn when it returns instead of ending the turn first. If the turn already ended when the user answers, treat the answer as an ordinary next message and resume from the checkpoint.
- **A Kiro surface offering neither tool:** put the choices in one trailing `[OPTIONS: A | B | C]` line as the very last line of the message, with nothing after it. Write each label in the user's voice and self-contained, because the label is sent verbatim as the user's next message.
- **Plain numbered prose is a last resort, not a style choice.** Use it only when an interactive call is denied, errors as unavailable, or the surface renders no options at all. State that the interactive question was unavailable, then apply the recorded format below to the chat message as well.

On a card surface the user supplies a free-form answer through the card's own custom-answer field, so `Other — specify` needs no separately typed instruction; it still counts toward the 2-4 options and is still saved as a numbered option. Use `multiSelect` only when the options can genuinely be combined — an approval question stays single-select.

Prefer concrete selectable options so the user can answer without typing. Use the free-form path only when the listed choices may not cover their intent or the value is one only they can supply; never invent that value.

If the interactive call returns without an answer, the card is dismissed, or the surface reports a timeout, stop substantive work for the turn. Persist the unanswered question, its displayed options in order, and the exact resume checkpoint, then send a brief awaiting-answer status without repeating the question. Do not apply a recommendation or default, resend the question in the same turn, treat silence as approval, or begin dependent work. Keep plan mode active and retain the plan's existing lifecycle status; resume only after the user answers or explicitly changes the request. The same stop rule applies to an unanswered plan-approval question.

Timeout duration and cancellation belong to the runtime. Do not invent a timeout parameter for `ask_question` or `AskUserQuestion`, claim a configurable waiting period, or start background work — including `spawn_run` delegation — while an answer is outstanding.

Always mirror the question, its options, and the eventual answer into the saved `Open Questions` section using the numbered mapping below, whichever surface presented it: a future session with no card history must still be able to read the record.

### Recorded Question Format

- Present each distinct issue as a separate question block. Do not combine unrelated decisions under one option list.
- Provide 2-4 total practical, mutually distinguishable options that answer that question, counting `Other — specify` toward the total.
- In the saved record, and in a last-resort chat message, put each option on its own line with an explicit consecutive number: `1.`, `2.`, `3.`, `4.` as needed. Start at `1.`, leave a blank line between the question and its list, and never substitute bullets (`-`, `*`, `•`), checkboxes, letters, inline choices, or repeated `1.` markers. This is a required record format, not merely an example style.
- Keep only one user-facing question awaiting an answer at a time so a short reply is unambiguous. A record may retain multiple open questions, each with its own numbered options and stable question ID; present only the next question to the user.
- Accept a selection in whatever form it arrives: a card answer, a clicked `[OPTIONS:]` label sent verbatim, a bare number such as `1`, or a number plus detail such as `4. đánh giá lại phương án fix`. Apply any supplied qualification; do not require the user to repeat the option label. A bare selection of `Other` or an option needing a value does not supply the missing detail: ask a focused follow-up question through the same interactive route. If the answer is out of range or its question is ambiguous, clarify with a new interactive question instead of guessing.
- Preserve the pending question's number-to-option mapping in the record so resumed sessions interpret short replies consistently. If choices must change, present the revised question before accepting a selection against it.
- Mark one option as `Recommended` or `Default` when there is a reasonable choice.
- Include `Other — specify` when the listed choices may not cover the user's intent.
- When the user must supply a free-form value unrelated to plan-file storage, such as a URL or external resource name, offer useful defaults or actions first and include an option to provide a different value. Never invent the free-form value.
- If a question is non-blocking, state which default the agent will use if the user does not answer.
- Apply these rules to every question put to the user and to every item in the proposed or saved plan's `Open Questions` section.
- For each open question in a plan, record its options, recommendation/default when applicable, and whether it blocks execution.
- Before sending a response or saving a plan, check that the question was routed through the surface's interactive mechanism, that every user-facing question and open issue has its own consecutively numbered option list in the record, and that only one question is pending. Rewrite any bulleted choices before sending.

Recorded and last-resort format (wording and language may adapt to the user):

```text
Bạn muốn xử lý bản kế hoạch này thế nào?

1. Duyệt kế hoạch: chốt bản hiện tại, chưa triển khai. Recommended.
2. Sửa cục bộ: bạn nêu phần cần điều chỉnh.
3. Lập lại kế hoạch: đánh giá lại hướng tiếp cận.
4. Khác: bạn mô tả hướng bạn muốn.
```

The user can reply `1` or `4. đánh giá lại phương án fix`. A selection of `1` in this example approves the plan only; it does not request execution. The same choices written with `-` bullets do not satisfy this contract, and neither does presenting this block in chat while `ask_question` or `AskUserQuestion` was available.
