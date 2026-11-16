---
name: test-audit
description: Evaluate test value when writing, changing, reviewing, or auditing tests. Protect observable contracts, avoid redundant or implementation-coupled coverage, and preserve evidence before removing tests or test-only production seams.
---

# Test Audit

Optimize for confidence and maintenance cost, not test count or deletion count.
Apply the authoring gate to tests in the current task. Run a focused audit when
requested; do not expand ordinary test work into a repository-wide cleanup.
For an explicitly requested whole-subsystem audit, read
[references/campaign.md](references/campaign.md).

## Repository context

Read applicable root and scoped `AGENTS.md` instructions. Discover the actual
test runner, package scripts, CI routing, and required checks from the repository.
Use available retrieval tools; this skill requires no particular MCP, language,
runner, companion skill, or remote environment.

Inspect the affected tests, production owner, entry points, callers, and existing
coverage before deciding. Follow relevant history or dependency source/types
when the decision depends on why a test exists or on dependency behavior.

## Authoring gate

Before adding or materially changing a test, establish:

1. The observable behavior, invariant, or independent contract it protects.
2. A credible regression that would make its assertions fail.
3. Why existing coverage does not already catch that regression.
4. Whether it requires production interfaces solely for testing.

Prefer extending an existing case or table over a near-duplicate. Give each
contract a primary test owner at an effective boundary. Additional layers are
justified by distinct risks, such as transport, lifecycle, or integration
behavior the primary owner cannot exercise. A real boundary with controlled
external dependencies is often stronger than a mock implementing the behavior.

Avoid exports, flags, wrappers, or globals whose only purpose is making private
implementation testable. Test the actual boundary instead. Dependency injection
that is also a useful production design is not automatically a test-only seam.

For bug fixes, demonstrate that the regression test fails on the pre-fix code
for the intended reason and passes after the fix, when feasible. Use an isolated
checkout or another reversible method that preserves user changes. If the
control run is blocked, report the limitation and supporting evidence; do not
claim the regression was demonstrated.

Small reversible changes need no new test unless they put meaningful behavior
at risk. Do not introduce a test merely to satisfy a test-count convention.

## Low-value signals

These are candidates for inspection, not automatic deletion rules:

- No meaningful assertion, self-comparisons, or expectations computed by the
  same helper or renderer being tested.
- Copied manifests, export lists, fixtures, or source text without an independent
  contract; private call shapes duplicated at a behavioral boundary.
- Repeated scenarios with no distinct risk, or package-local replays of a shared
  owner's tests.
- Mocks implementing the asserted behavior, or fixtures supplying results,
  ordering, receipts, or persistence that production should produce.
- Declared capability flags tested without exercising the behavior they promise.
- Negative assertions passing because of an unrelated guard, unreachable path,
  or incomplete input; names promising behavior the assertions never exercise.
- Tests keeping otherwise unused production exports, wrappers, or paths alive.

For new tests, resolve these signals before adding them, or identify the
independent contract that justifies the test. Existing implementation coupling
may call for repair or consolidation rather than deletion.

## Retention bar

Keep independent proof of public API, protocol, storage, migration, security,
configuration, platform, packaging, release, or other meaningful contracts.
Observable ordering, exact bytes, and source inspection can be valid contracts.
For example, a source check may protect a shipped key or architecture restriction
while surviving an identifier-only refactor. Static, slow, or failing tests are
not inherently low value. A baseline failure may reveal a product defect.

## Focused audit

Start with read-only discovery within the requested scope. For each proposed
deletion or consolidation, record enough evidence to establish:

- Exact test name and location, and the failure it actually detects.
- Remaining proof and its owning test, or why there is no meaningful contract.
- Relevant history and non-test consumers of any seam proposed for removal.
- Assertions that must move before removal, affected support/production code,
  risk, and focused validation commands.

When evidence is incomplete, retain the candidate or report uncertainty. For
review-only requests, provide findings without edits. When cleanup is authorized,
apply one coherent owner-boundary batch. Carry valuable assertions into keepers
before deleting duplicates. Remove genuinely unused test-only seams only after
checking consumers, public interfaces, and build/CI references. Do not replace
them with compatibility aliases solely for tests or refactor adjacent code.

## Validation and handoff

Run the smallest affected owner and integration/sibling suites first, then
repository-required checks. For removed static checks, exercise the executable
contract or dry-run when available. Include impacted test discovery, fixtures,
and CI routing. Keep files stable during test runs that read them; do not confuse
results from a changing checkout with proof of the final state.

Check the final diff for lost contracts, unrelated edits, and whitespace errors
(`git diff --check` in Git repositories). Broaden testing when changed behavior,
failures, or repository policy warrants it. Report checks actually run, baseline
failures, skipped proof, and uncertainty. For audits, identify keepers, retained
false positives, removed seams, and follow-ups; report test/support and production
changes separately when size is relevant.

Follow the repository's Git and review workflow within existing user
authorization. Using this skill does not authorize publishing, merging, or
starting follow-up work outside the requested scope.

Adapted from [OpenClaw test-audit](https://github.com/openclaw/openclaw/tree/main/.agents/skills/test-audit).
