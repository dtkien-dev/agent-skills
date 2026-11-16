---
name: 'simplify'
description: Simplify recently changed code through reuse, behavior preservation, quality, and efficiency review, then apply focused fixes when requested. Use for scoped cleanup, refactoring, deduplication, or making a change smaller and clearer.
metadata:
  short-description: Simplify changed code with focused review
---

# Simplify: Code Review and Cleanup

Review changed files for reuse, behavior preservation, quality, and efficiency. If the user asked for edits, fix confirmed in-scope issues; otherwise return findings only.

## Phase 1: Identify Changes

Run `git status --short`, `git diff`, and `git diff --cached` to identify unstaged, staged, and untracked changes. Use `git diff HEAD` only when a single combined diff is useful. Include untracked files that were added for the current change. If there are no git changes, review the most recently modified files that the user mentioned or that you edited earlier in this conversation.

## Scope Guardrails

Only fix issues introduced by the current diff or directly blocking the requested simplification. Do not refactor unrelated code, delete pre-existing dead code, or broaden the change into a general cleanup.

## Phase 2: Review Changed Code

Perform the four review passes below. When delegation is authorized and available, independent reviewer-only agents can run passes in parallel within the available capacity. Skill activation alone does not authorize delegation. Give each reviewer a compact packet: changed file list, diffstat, relevant hunks or excerpts, touched symbols, and the pass-specific assignment. When no diff exists, include the relevant files and why they are in scope. Request candidate findings with `file`, `line`, one-line `summary`, concrete `failure_scenario`, `recommended_fix`, and any "no findings" result.

Otherwise perform the same four passes yourself. Batch reads/searches so you do not run four redundant full scans. Do not imply independent verification when all passes were performed by the same agent.

### Pass 1: Code Reuse Review

Batch reuse discovery by changed file, symbol, or category:

1. **Search for existing utilities and helpers** that could replace newly written code. Look for similar patterns elsewhere in the codebase — common locations are utility directories, shared modules, and files adjacent to the changed ones.
2. **Flag any new function that duplicates existing functionality.** Suggest the existing function to use instead.
3. **Flag any inline logic that could use an existing utility** — hand-rolled string manipulation, manual path handling, custom environment checks, ad-hoc type guards, and similar patterns are common candidates.

### Pass 2: Behavior Preservation Review

Review the diff for accidental behavior changes introduced by the simplification:

1. **Line-by-line hunk scan**: read every changed hunk and the enclosing function. Look for wrong or inverted conditions, off-by-one boundaries, null/undefined dereferences, missing `await`, falsy-zero checks, wrong-variable copy-paste, swallowed errors, and unescaped regex metacharacters.
2. **Removed behavior audit**: for deleted or replaced lines that affect guards, validation, error handling, control flow, data shape, async behavior, public API behavior, or test coverage, name the behavior they provided. Search the new code for where that behavior is re-established. If it is missing, flag it.
3. **Cross-file tracing**: inspect callers and important callees for exported/shared functions, changed signatures, changed return shapes, changed side effects, or functions with non-local callers. Flag new preconditions, new exceptions, timing/ordering changes, or parallel changes in the same diff that make a call unsafe.

### Pass 3: Code Quality Review

Review the same changes for hacky patterns:

1. **Redundant state**: state that duplicates existing state, cached values that could be derived, observers/effects that could be direct calls
2. **Parameter sprawl**: adding new parameters to a function instead of generalizing or restructuring existing ones
3. **Copy-paste with slight variation**: near-duplicate code blocks that should be unified within the changed code and are not already covered by existing helper reuse
4. **Leaky abstractions**: exposing internal details that should be encapsulated, or breaking existing abstraction boundaries
5. **Stringly-typed code**: using raw strings where constants, enums (string unions), or branded types already exist in the codebase
6. **Unnecessary JSX nesting**: wrapper Boxes/elements that add no layout value — check if inner component props (flexShrink, alignItems, etc.) already provide the needed behavior
7. **Nested conditionals**: ternary chains (`a ? x : b ? y : ...`), nested if/else, or nested switch 3+ levels deep — flatten with early returns, guard clauses, a lookup table, or an if/else-if cascade
8. **Unnecessary comments**: comments explaining WHAT the code does (well-named identifiers already do that), narrating the change, or referencing the task/caller — delete; keep only non-obvious WHY (hidden constraints, subtle invariants, workarounds)

### Pass 4: Efficiency Review

Review the same changes for efficiency:

1. **Unnecessary work**: redundant computations, repeated file reads, duplicate network/API calls, N+1 patterns
2. **Missed concurrency**: independent operations run sequentially when they could run in parallel
3. **Hot-path bloat**: new blocking work added to startup or per-request/per-render hot paths
4. **Recurring no-op updates**: state/store updates inside polling loops, intervals, or event handlers that fire unconditionally — add a change-detection guard so downstream consumers aren't notified when nothing changed
5. **Unnecessary existence checks**: pre-checking file/resource existence before operating (TOCTOU anti-pattern) — operate directly and handle the error
6. **Memory**: unbounded data structures, missing cleanup, event listener leaks
7. **Overly broad operations**: reading entire files when only a portion is needed, loading all items when filtering for one

## Phase 3: Fix Issues

Wait for all four review passes to complete, whether they were delegated or done locally. Aggregate their candidate findings before editing:

1. **Deduplicate** candidates that point to the same defect, location, and reason. Keep the clearest failure scenario.
2. **Verify** each remaining candidate as:
   - **CONFIRMED**: the triggering input/state and wrong output, crash, or regression can be named from the code.
   - **PLAUSIBLE**: the mechanism is real but the exact trigger depends on realistic runtime state, configuration, timing, or data shape.
   - **REFUTED**: the candidate is factually wrong, impossible due to a visible invariant, already guarded in the diff, or pure style with no observable effect.
3. **Fix** CONFIRMED findings and justified simplifications within the requested scope. Investigate PLAUSIBLE runtime defects before changing behavior; report unresolved risks rather than treating speculation as a confirmed bug. Skip REFUTED findings. Quality simplifications can be worthwhile without a runtime defect when they preserve behavior and make the requested code clearer.

## Phase 4: Verify Quality Gates

After applying fixes, run the narrowest relevant checks available:

1. **Behavior preserved**: confirm the simplified code keeps the same external behavior, public API, data shape, and user-visible output unless the user asked otherwise.
2. **Tests/types/lint**: run focused tests, typecheck, lint, or build commands that match the touched files. If no suitable command exists, say so.
3. **Diff audit**: review the final diff and remove any changes that are unrelated to simplification.
4. **Dead code from this change**: remove imports, variables, helpers, or tests made unused by the simplification.
5. **Risk note**: mention any behavior that could not be verified.

When done, briefly summarize what was fixed (or confirm the code was already clean).
