---
name: kiro-simplify
description: Simplify RECENTLY CHANGED code (the current diff, branch or just-finished change) while preserving behavior, with domain-aware review passes (parallel when the scope justifies it) for reuse, behavior preservation, quality, and efficiency, then apply focused fixes. Use when the user asks to simplify, clean up, deduplicate, reduce state or indirection, or make their change smaller/clearer before commit or review, including frontend, backend, shared, infrastructure, or test code. Not for refactoring an existing named class, component or module that is not part of the current change - use surgical-coding for that. Kiro port of the Codex `simplify` skill.
metadata:
  short-description: Simplify changed code without behavior drift
---

# Simplify Changed Code (Kiro / Kiro Crew)

This is the Kiro-native port of the Codex `simplify` skill. The four review angles,
target resolution, and behavior-preservation contract are unchanged; independent-review
delegation routes through Kiro Crew's `spawn_run` instead of a Codex-specific subagent
mechanism, and this is the required post-implementation pass invoked by `kiro-execute`.

Improve the quality of changed code through reuse, simplification, efficiency, and correct architectural placement. Preserve externally observable behavior unless the user explicitly requests a behavior change. This is a transformation workflow, not a general bug hunt: report an incidental correctness or security defect, but do not silently broaden cleanup into a code review or security audit.

When the user asks to simplify, clean up, refactor, or deduplicate, apply verified in-scope improvements. When the user asks only for an audit, analysis, or recommendations, return findings without editing.

## Load References

Read all runtime references before reviewing or editing:

- [target-and-scope.md](references/target-and-scope.md) for target resolution, ownership, and baselines.
- [review-angles.md](references/review-angles.md) for the four cleanup angles and domain overlays.
- [behavior-preservation.md](references/behavior-preservation.md) for proposal verification and equivalence evidence.
- [application-and-verification.md](references/application-and-verification.md) when edits are authorized.

For maintenance comparisons with the Codex `simplify` skill this was ported from, use [upstream-crosswalk.md](references/upstream-crosswalk.md). It is provenance documentation; do not load it during ordinary simplification work.

## Resolve Scope

Resolve the exact target and create the scope manifest and working-tree baseline described in `target-and-scope.md`. Explicit historical targets do not include unrelated working-tree changes unless the user requests both. Treat user paths, exclusions, behavior changes, and public-contract constraints as hard boundaries.

Only propose or apply improvements introduced by the resolved change or directly necessary to simplify it. Do not refactor unrelated code, remove pre-existing dead code, or rewrite surrounding modules merely because a broader design looks preferable.

## Review Independently

Classify each changed file or hunk as frontend/UI, backend/service, shared/library, infrastructure/configuration, or test-only, with mixed classifications when boundaries cross. Run all four angles from `review-angles.md` independently so one pass does not suppress another:

1. reuse;
2. simplification;
3. efficiency;
4. altitude.

Use independent reviewer-only `spawn_run` passes when the scope is large enough to justify it and session policy permits delegation. Check `resource_status` first for a wide wave. Schedule them within actual concurrency limits; the root (this session) may perform one or more passes while other reviewers work. Do not require a fixed worker count, omit an angle because slots are limited, or claim independent review for a same-context pass. Give each reviewer the same compact scope manifest, changed-file classifications, diffstat, relevant hunks or excerpts, touched symbols, and only its assigned angle — pass all reviewer tasks in one `spawn_run` `tasks` batch, then end the turn and wait for `[Subagent completion event]` messages. Set `include_lessons=true` for a reviewer that may also apply edits later in the same conversation, `include_memory=false` when the task text is fully self-contained. If delegation cannot run (unavailable, refused as back-pressure, or not worth the round-trip for a small diff), perform separate sequential passes locally and disclose that provenance — never a single subagent standing in for "the whole simplify pass."

Each pass returns candidate records containing:

- `file` and the smallest relevant changed `line`;
- `summary` and angle `category`;
- `concrete_cost`: duplication, state, indirection, boundary leakage, wasted work, or maintenance divergence;
- `recommended_change`;
- `behavior_invariants` that the change must preserve;
- `evidence_needed` for unresolved assumptions;
- `origin_reviewer` when delegated.

Do not force every cleanup into a bug-shaped failure scenario. Include `failure_scenario` only when an observable runtime failure is part of the evidence.

## Reconcile and Verify Proposals

Pool all candidates after every angle finishes. Merge only candidates with the same opportunity, location, and mechanism; preserve complementary rationale and reviewer provenance. Resolve conflicting recommendations by this priority:

1. requested behavior and public contracts;
2. security, authorization, resource ownership, cancellation, and ordering;
3. runtime and domain boundaries;
4. fewer sources of truth, states, and execution paths;
5. reuse and deduplication;
6. readability and conceptual surface;
7. demonstrated hot-path or resource cost;
8. line-count reduction.

Verify each proposed transformation with `behavior-preservation.md` and classify it as `VERIFIED`, `NEEDS_DECISION`, or `REJECTED`. Apply `VERIFIED` proposals. Resolve missing repository evidence when cheap, then handle each remaining `NEEDS_DECISION` proposal as described below. Drop `REJECTED` proposals without editing.

- **Invoked from `kiro-execute`:** resolve a `NEEDS_DECISION` proposal yourself whenever a behavior-preserving choice exists. Pick the option that keeps current observable behavior, public contracts, and security posture within the approved execution scope, confirm it with the narrowest meaningful check, apply it, and record the chosen option and its rationale in the execution bundle. If the check fails, undo that unit and treat the proposal as unresolved. Ask the user under `Question Routing` only for a proposal you cannot resolve this way, such as one whose improvement requires changing observable behavior, a public contract, or security, authorization, or data-ownership semantics.
- **Otherwise:** ask the user under `Question Routing` before applying a `NEEDS_DECISION` proposal whose intended behavior or tradeoff cannot be inferred.

## Question Routing

Every question this skill puts to the user carries concrete options and is routed through the interactive selection mechanism of the active Kiro surface. Never hand the user a decision as prose they have to answer by typing.

- **Kiro Crew dashboard session:** call `ask_question` with exactly one question and 2-4 options, marking the recommended one in its `description`, then **end the turn in the same step**. The tool is non-blocking: the selection arrives as the user's next message, never as the tool's result. Do not also print the question or its option list as chat text.
- **Kiro IDE or Kiro CLI (`kiro-cli` runtime):** raise the runtime's own `AskUserQuestion` card with the same one-question, 2-4-option shape. That card is blocking, so continue in the same turn when the selection returns instead of ending the turn first. If the turn already ended when the user answers, treat the answer as an ordinary next message.
- **A Kiro surface offering neither tool:** put the choices in one trailing `[OPTIONS: A | B | C]` line as the very last line of the message, with nothing after it. Write each label in the user's voice and self-contained, because the label is sent verbatim as the user's next message.
- **Plain numbered prose is a last resort, not a style choice.** Use it only when an interactive call is denied, errors as unavailable, or the surface renders no options at all. State that the interactive question was unavailable and give each option its own consecutively numbered line.

Ask one `NEEDS_DECISION` question at a time, the one blocking the earliest proposal. A dismissed, unanswered, or ambiguous answer is not approval: leave that proposal unapplied and report it as a skipped decision. When invoked from a workflow with a record bundle, such as `kiro-execute`, write the question, its numbered options, and the user's exact selection into that bundle so a resumed session does not depend on the surface's card history.

## Apply and Finish

When edits are authorized, follow `application-and-verification.md`: keep an edit ledger, apply focused coherent units, run narrow checks, compare against the baseline, and remove only dead code created by the simplification. A change is successful when it reduces conceptual or operational cost without violating an invariant; fewer lines alone is not evidence of improvement.

Report applied improvements, skipped decisions, checks run, and meaningful residual risk. If no verified improvement exists, say the scoped code is already sufficiently simple rather than manufacturing cleanup. After any file change, show the required `diff` block per this agent's own output-format rules unless the runtime already renders a structured diff card for that edit.
