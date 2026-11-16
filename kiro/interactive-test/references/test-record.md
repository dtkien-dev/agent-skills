# Test Records

Record only the context, decisions, cases, and evidence needed to reproduce and
continue the test. Never include credential values or a raw secret-bearing transcript.

## Placement

With an active workflow, declare `test-cases.md` in its manifest, or choose a unique
case-file name if that path already belongs to unrelated work. Store image artifacts
where its bundle contract allows them and link their exact paths. Integrate progress
and outcomes into existing verification/evidence files. Do not replace the index or
create another workflow lifecycle.
Save Playwright UI scripts and Maestro flows under this same bundle after its source-code authorization
gate passes; link them from the case file. Lay out each case's evidence under
[scripts and evidence](evidence.md). The manifest lists bundle-owned Markdown
records, while scripts are linked artifacts rather than another control record.

Without an active workflow, use the initial workspace's
`test-runs/YYYY-MM-DD-no<N>-<slug>/`. Choose the next positive daily number from its
matching sibling directories and reserve the directory without overwriting another
run. Use `index.md`, `test-cases.md`, `scripts/` for case scripts that do not belong in
the API collection, and `evidence/<case-ID>/` laid out under
[scripts and evidence](evidence.md). Reuse
that run during follow-up work; create a new run only for a new testing assignment.
Keep this a test record, not a counterfeit discuss/plan/execute version 4 bundle.

The standalone index should contain the goal, target/environment, initial working
directory, absolute secret-file paths (`.env.secret`, the Playwright MCP secrets file, and the
mobile secrets file when used, never their values), the feature model when testing without source, agreed
scope and approval, impact assessment,
case-file link, artifact/script links, progress totals, the rerun guide, and a
resume checkpoint.
Respect repository ignore conventions when applicable; do not stage generated
records or secrets as part of testing.

## Case Contract

Assign stable IDs such as `T001`. For each case record:

- Target and test type; preconditions and dependencies.
- Steps and input design, with sensitive inputs identified by key name only.
- Expected outcome: status/content/state change, applicable timing criterion,
  and the observation that distinguishes success from failure.
- Authorized side effects, test-created IDs, and retain/cleanup policy.
- Actual outcome and `pending`, `in progress`, `pass`, `fail`, `blocked`, or `skipped`.
- For API cases, the exact command or script path, rerun command, dependencies,
  expected checks, and evidence file links.
- UI driver for the run (`Playwright MCP` for web, `Maestro MCP` for mobile). For UI
  cases, the script or flow path, dependencies, rerun command, expected assertions,
  and replay result.
- For mobile cases, the platform, device model, OS version, app identifier, and
  build under test.
- For `Regression` cases, the covered existing feature, the source of the expected
  behavior, and the build tested for the baseline and post-deployment runs.
- For background-flow cases, the trigger, observation, correlation identifier,
  and wait interval and timeout; for temporary trigger code, the saved diff and the
  revert verification.
- The script path (every executed case has one), its replay result, the evidence
  manifest link (`evidence/<case-ID>/manifest.md`), and any failure reproduction steps.
- When an installed add-on judges cases, its verdict for each case, or why it was not
  obtained.

Suggested layout:

```markdown
## T001 — Accepted input
Type: UI
Depends on: None
Target: agreed test URL
Preconditions: authenticated test account
Steps: open the form, enter a valid sample, submit, inspect persisted result
Expected: one new record with the submitted values and a success confirmation
Effects: create one test record; retain for review
Status: pending
Actual: not run
Script: scripts/T001-accepted-input.spec.ts
Replay: not run
Evidence: evidence/T001/manifest.md
```

For Playwright MCP and Maestro MCP cases, keep the script or flow and Markdown case
aligned by case ID.
Replay the script or flow before reporting, under `Replay` in
[scripts and evidence](evidence.md); do not imply that a successful MCP interaction
also verifies the saved script.

Define concrete expected outcomes before execution. For negative cases, an expected
validation rejection is a pass; for a creation case, a response status alone does not
prove the record exists. Unknown business expectations need clarification rather than
an assertion invented after seeing the response.

## Progress and Findings

After each case, persist its result and evidence before unrelated work. Use `blocked`
for missing prerequisites or a failed dependency; use `skipped` for an intentionally
omitted case and record why. Do not count either as passed.

For a defect, record expected/actual behavior, minimal reproduction, impact in the
tested flow, and a bounded fix suggestion. A finding is not authorization to fix code.
Separate test failure from inability to observe the result, and cleanup failure from
the original case outcome.

Keep every evidence item [scripts and evidence](evidence.md) lists for the case type
whenever it can be captured. If a view contains visible secrets and the runtime
cannot capture a safe view, omit that image or video, record it as `unavailable`
with the reason, and preserve the other evidence.

The checkpoint should name the last completed case, current case, unresolved effects,
dependent cases, next safe action, and pending decision. In an active workflow, also
keep its exact canonical root and tracker ID in that workflow's durable checkpoint.
