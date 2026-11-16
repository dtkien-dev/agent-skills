# Whole-subsystem audit

Use only for a requested broad audit. Apply the value and retention bars in
[SKILL.md](../SKILL.md); this reference adds coverage accounting and preservation.

## Baseline and ownership

Record the actual starting commit or workspace state, in-scope suites, validation
commands, and baseline results. Preserve pre-existing user changes. Separate
baseline failures from regressions caused by the audit. If a full baseline is
blocked, record the gap rather than implying complete coverage.

Group tests by production ownership and contracts, including cases in shared
packages, integration harnesses, and relevant QA scenarios. Ensure every in-scope
suite has an owner. Work sequentially by default; use independent agents only
when delegation is authorized and available. Serialize shared fixture and
harness edits through one owner.

## Evidence ledger and keeper plan

Inspect each declaration, including parameter rows whose contracts differ.
Mark it retain, repair, consolidate, or delete, with an evidence line. Judge
assertions rather than test names. Consolidation names the keeper that absorbs
the assertions; deletion identifies remaining proof or explains the absent
contract. Missing evidence leaves the candidate unresolved.

Review the ledger by contract to identify redundant layers. Define keeper suites,
assertions to carry, files to retire, and unused seams that can be removed. Do
not use deletion targets or net-negative LOC as acceptance criteria.

## Cutover and preservation

Apply coherent batches and validate keepers before proceeding. Update test
discovery, CI routing, and inventories where the repository requires them.
Avoid adding global rules based on campaign-specific findings.

Compare removed assertions with keeper coverage before declaring completion.
An independent preservation review is useful when authorized and available;
otherwise perform a separate evidence pass and disclose the lack of independent
review. Look for contracts losing their only proof and assertions that cannot
fail for the claimed reason.

For uncertain or restored coverage, a targeted mutation or pre-fix control can
show whether the keeper detects the intended fault. Perform it in an isolated
or safely reversible environment. Preserve concurrent/user edits and verify
restoration before validating the final state. Exhaustive mutation testing is
not required for every retained test.

## Defects and reconciliation

Treat meaningful baseline failures as possible defects. Repair them only within
the authorized scope; otherwise report them as follow-ups. Keep defect fixes
distinguishable from coverage cleanup and demonstrate a failing control when
feasible.

If the base changes during the audit, inspect new contracts and ensure each still
has proof. Resolve modify/delete conflicts from current behavior and evidence;
do not automatically preserve either deletion or the old test. Follow the
repository's merge/rebase policy and rerun affected proof on the reconciled state.

Hand off with baseline/final results, ownership groups and keepers, repaired
preservation gaps, defects and controls, and any unresolved scope or validation
limits. Include test/support versus production size changes only when useful.
