---
name: code-review
description: Review diffs, pull requests, branches, commits, or changed files for actionable correctness defects. Supports selectable review effort, distinct finder angles, three-state verification, and GitHub comments when explicitly requested.
---

# Code Review

Use this skill to review code for runtime correctness defects. Prioritize bugs a maintainer would act on: crashes, wrong outputs, lost invariants, data loss, security-sensitive bypasses, broken async/control flow, and compatibility regressions. Do not spend findings on style, naming, generic performance, missing tests, or speculative cleanup.

## Effort Selection

Choose the mode from the user's wording. If unspecified, use `medium`.

| Mode | Search Budget | Verification | Finding Cap |
| --- | --- | --- | --- |
| `low` | 1 diff pass | no separate verify pass | 4 |
| `medium` | 3 finder angles, up to 6 candidates each | three-state | 8 |
| `high` | 3 finder angles, up to 6 candidates each | recall-biased | 10 |
| `extra-high` | 5 finder angles, up to 8 candidates each | three-state + gap sweep | 15 |
| `max` / `maximum` | 5 finder angles, up to 8 candidates each | three-state + gap sweep | 15 |

At `medium`, favor precision. At `high`, `extra-high`, and `max`, favor recall: missed real bugs matter more than false positives, but every surfaced issue still needs a concrete failure mechanism.

## Diff Gathering

Read the review target before judging. For local repositories, gather:

- Changed-file summary.
- Unified diff against the requested base, otherwise upstream, otherwise working tree.
- Enclosing functions or nearby code for touched hunks when needed.
- Callers and callees for changed public or cross-file symbols.
- Relevant tests, fixtures, schemas, generated types, or config when they define behavior.

Keep raw command output out of the conversation when it is large. Summarize or index it, then retrieve only the sections needed for findings.

## Finder Angles

Run finder angles independently. Do not let one angle suppress another. Deduplicate only after candidate generation.

### Angle A: Line-by-Line Diff Scan

Read every hunk line by line, then inspect the enclosing function for each hunk. Bugs in unchanged lines of a touched function are in scope when the change re-exposes them or fails to fix them. For every line ask what input, state, timing, or platform makes it wrong. Look for inverted or wrong conditions, off-by-one errors, null or undefined dereferences, missing `await`, falsy-zero checks, wrong-variable copy-paste, swallowed errors, and unescaped regex metacharacters.

### Angle B: Removed-Behavior Auditor

For every deleted or replaced line, name the invariant or behavior it enforced, then search the new code for where that invariant is re-established. If it is missing, keep the candidate: removed guard, dropped error path, narrowed validation, or deleted test that covered real behavior.

### Angle C: Cross-File Tracer

For each changed function, find callers and check whether the change breaks any call site through a new precondition, changed return shape, new exception, timing dependency, or ordering dependency. Also inspect callees when a parallel change in the same diff can make a call unsafe.

### Angle D: Edge-Case Matrix

Stress changed logic across boundaries: empty input, singleton input, zero, negative values, missing optional fields, duplicate values, cold caches, retries, partial failures, concurrent requests, timezone and locale shifts, and platform-specific paths. Keep candidates only when the changed code does not exclude the state.

### Angle E: Contract and Test Comparator

Compare the diff against tests, API contracts, schemas, migrations, feature flags, validation rules, and docs that encode behavior. Look for tests updated to match a regression, contract drift, migrations that do not match code expectations, and compatibility changes not handled at boundaries.

## Verification

Deduplicate near-duplicates first: same defect, same location, same reason means keep one. For each remaining candidate, verify with one focused pass. If delegation is authorized and subagents or reviewer tools are available, independent verification can help; otherwise do a separate self-contained verification pass.

Use one of three states:

- `CONFIRMED`: the triggering inputs or state and the wrong output, crash, or broken effect can be named. Cite the line.
- `PLAUSIBLE`: the mechanism is real but trigger certainty depends on timing, environment, config, data shape, or runtime state. State what would confirm it.
- `REFUTED`: the claim is factually wrong, guarded elsewhere, provably impossible by type or invariant, already handled in the diff, or has no observable effect. Cite the line that refutes it.

Keep `CONFIRMED` and `PLAUSIBLE`. Drop `REFUTED`.

For recall-biased verification, default realistic runtime-state issues to `PLAUSIBLE`, not `REFUTED`: races, rare-but-reachable nullish values, error-handler paths, cold cache misses, missing optional fields, falsy-zero bugs, boundary off-by-one cases, retry storms, partial failures, or regex and allowlist anchor loss.

## Gap Sweep

For `extra-high` and `max`, after verification, do one final sweep over changed hunks and touched symbols. Ask what class of bug has not been searched yet: data shape, authorization, lifecycle ordering, cancellation, persistence, migration, cache invalidation, rollback, observability-impacting error handling, or compatibility. Add only candidates with a concrete failure scenario, then verify them before reporting.

## Reporting

Findings come first, ordered by severity. Each finding should include:

- File and line.
- Severity if useful (`P0` to `P3`, or plain severity labels if the repo uses them).
- A concise title.
- The concrete failure scenario and why the changed code causes it.
- The verification state when helpful, especially for plausible recall-mode issues.

If no actionable findings remain, say that clearly and mention the main residual risk or skipped checks. Keep summaries brief and secondary.

For `low`, report at most four one-line hunk-visible runtime findings in the form `path/to/file.ext:123 - what's wrong and the concrete failure`; output `(none)` if nothing qualifies.

## Optional GitHub Comments

If the user requests posting comments and the target is a GitHub PR, post one inline comment per finding with the available GitHub inline-comment tool. Include a suggestion block only when it fully fixes the issue. If the inline-comment tool is unavailable, use an appropriate GitHub CLI/API fallback when configured; otherwise print findings and state that comment posting was skipped. If the target is not a PR, print findings and state that comment posting was ignored.
