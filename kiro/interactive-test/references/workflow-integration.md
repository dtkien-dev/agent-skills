# Workflow Integration

Interactive Test supplies testing behavior. `$discuss`, `$plan`, and `$execute`
(the `kiro-discuss`, `kiro-plan`, and `kiro-execute` skills) own their persistent
modes and version 4 Markdown bundles. Read the active skill's
complete entrypoint and its currently required references before applying this
combination. Treat the skill names as companion capabilities, not permission to
activate all three modes at once.

## Active Discuss

- Keep the exact discussion root and tracker ID. Capture the desired behavior,
  evidence from permitted inspection, and proposed test cases there.
- Follow discuss's immediate decision gate and question rules.
- Read-only exploration and baseline observation can fit its scoped non-source
  action boundary with bounded authorization and recorded effects. Executing test
  cases does not, because every case needs its saved script.
- Saved test scripts of every kind (API scripts in any language, `curl` scripts,
  Playwright UI scripts, Maestro flows, query and trigger scripts) and temporary
  trigger code are source code. Do not create, edit, generate, or copy them in
  discuss, including copying the Python `env` assets.
- When scripts are needed, prepare the concrete collection paths, cases,
  preservation criteria, and checks. Follow discuss's explicit execute-and-implement
  approval and Direct Execute Handoff. Execute adopts the same execution-ready
  discussion bundle; do not create a duplicate plan bundle.

## Active Plan

- Keep the established plan bundle and plan status. Put proposed cases and
  acceptance criteria in its verification strategy and link detailed case files
  through its manifest.
- Plan script paths, prerequisites, allowed side effects, cleanup, and checks;
  do not write test scripts or run mutating tests during planning.
- Safe read-only baseline checks are limited by plan's own contract.
- Plan approval does not by itself authorize implementation. Follow its handoff
  and execution authorization before creating scripts or running approved actions.
- Do not open a separate discussion tracker for plan's discuss fallback.

## Active Execute

- Reuse the exact adopted bundle. Add the tests to its existing phase/checklist
  and verification files, or record an amendment before new executable work.
- Reuse already-approved tests and effects without requesting the same approval
  again. Apply execute's direction-change gate when a proposed test changes scope.
- Record a bounded action before writing API or Playwright UI scripts, copying
  `env`, or performing test effects; record its terminal result and case evidence
  afterward.
- Retain execute's worktree/repository rules. Capture the secret anchor before
  any directory changes. If approved API artifacts must live in the user's
  `~/git/api-collection` collection rather than the normal execute worktree,
  record that explicitly authorized path exception and preserve unrelated files.
  Do not silently relocate the required reusable scripts or infer a path exception
  when it conflicts with another explicit restriction.
- Put approved Playwright UI scripts under this exact bundle as linked artifacts.
  Record the bundle path as an authorized exception to the worktree location rule
  before writing source there; keep repository implementation edits in the dedicated
  worktree. Do not create scripts while the source workflow is still discuss or plan.
- Test execution and verification remain with the primary agent even if other
  implementation phases use `spawn_run` delegation.
- Record each case result in the bundle's verification file, replacing any stale
  `Not run` entry; evidence entries or messages to another session are not enough.
  If this session is an observer under execute's `Writer and Observer Roles`, have
  the writer record the results and check them, or take the writer role back under
  that rule before finishing.
- Completion or test failure does not exit execute, return to discuss, or grant
  application repair, commits, pushes, or deployments beyond the active authorization.

## Records and Recovery

Add test-case Markdown to the active bundle's manifest through a coordinated update.
Its index/decisions/verification/evidence files remain authoritative. Record links to
scripts in `api-collection`, Playwright UI scripts, Maestro flows, and other case
scripts in this bundle, and each case's evidence folder as artifacts; do not create a standalone test control record when an active workflow
exists.

On resume or compaction, recover the exact mode, canonical bundle root, tracker ID,
test-case record, script paths, and original secret anchor. Read and validate the
bundle under its own recovery contract before substantive work. Reconcile completed
but unrecorded cases and uncertain side effects. Do not guess a bundle by recency,
restart a mutating case blindly, or treat historical authorization as fresh permission
where the active workflow requires current-session authorization.

If the companion skill is unavailable, preserve the known workflow boundary and
record the limitation; do not fabricate a handoff or bypass its constraints.
