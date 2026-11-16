# Regression and Integrity

When the change under test can affect existing behavior that worked before, the
scenario must also prove that behavior still works after the change is deployed.
Testing only the new behavior is not enough for such a change.

## Impact Assessment

Before presenting the scenario, list the existing features the change can affect:

- With source: inspect the change read-only (diff, merge request, changed files) and
  its immediate dependents: callers, shared components, shared endpoints, database
  tables, configuration, permissions, and integrations.
- Without source: during exploration, also visit the existing screens and
  requests that share the changed feature's data, fields, or calls. Ask for release
  notes or the list of affected features only for what exploration cannot show, then
  have the user confirm the list.

For each impacted feature, record why it is at risk and where that assessment came
from. If no impact is found, state that conclusion and its basis in the scenario so
the user can challenge it. Do not claim zero impact without a basis.

## Regression Cases

- Give each impacted feature at least one case covering its main flow, plus cases
  for edges the change touches, such as shared validation, fields, or permissions.
- Use test type `Regression` and a `Covers:` field naming the existing feature and
  the risk.
- Take expected outcomes from the existing behavior: earlier specifications, earlier
  test-run records, assertions in existing scripts, or a pre-deploy baseline. Never
  derive them from what the new build happens to return.
- Reuse first. Read existing Playwright scripts and Maestro flows from earlier test runs and API
  scripts in the collection that cover the feature. Rerunning them is a case like any
  other and needs scenario approval. Do not edit an existing script silently; write a
  new one or record the change in the scenario.
- Regression cases belong to the same scenario and approval as the new cases. If the
  user declines them, mark them `skipped` with reason `regression waived by user`
  and name the uncovered features in the report.

## Baseline and Deployment Evidence

- When the environment still runs the old build and the user approves, run the
  regression cases before deployment to capture a baseline. A case that already
  fails before deployment is a pre-existing defect, not a regression; report it
  separately.
- The post-deployment run is the proof. Before it, establish which build is
  deployed: a visible build or version string, a version or health endpoint, a
  release tag, or the user's confirmation with its time. Record that identifier with
  every run. Results not tied to a deployed build do not prove post-deployment
  behavior.
- If another deployment happens before testing finishes, earlier results do not
  carry over to the new build; rerun the affected cases.

## Verdict

- Report regression results in a table separate from new-behavior results, per
  impacted feature, with the status icon and word from the skill's report format and
  the build tested.
- Call a failure a regression only when the case passed on the baseline, or matched
  documented prior behavior, and fails after deployment. Mark it high impact by
  default and explain why.
- Do not call the change safe while any regression case is blocked or skipped; list
  the features that remain unverified.
- Keep regression scripts rerunnable and link them in the record as that feature's
  regression set, so later deployments can reuse them.
