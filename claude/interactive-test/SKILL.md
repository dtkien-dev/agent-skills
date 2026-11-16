---
name: interactive-test
description: Discuss and approve test scenarios, then have the primary agent test web UI flows through Playwright MCP and native Android/iOS app flows through Maestro MCP on an emulator, simulator, or physical Android device, plus API, database, performance, security, or background-flow (message consumer, scheduled job, webhook) behavior. Save a replayable script for every test case (Playwright for web UI, Maestro flows for mobile UI, curl or code for API and technical checks), keep every obtainable piece of evidence (screenshots, red-boxed screenshots, video, API requests and responses, logs, database state), record it in the active workflow or a standalone run, and give the user a rerun guide. Claude Code port of the Kiro/Codex `interactive-test` skill.
---

# Interactive Test (Claude Code)

This is the Claude Code port of the Kiro/Codex `interactive-test` skill. Same approval,
script, secret, and record contract; web UI cases always use Playwright MCP and mobile
UI cases Maestro MCP, questions
route through the `AskUserQuestion` tool (`Question Routing` below), and the companion
workflows are `discuss`, `plan`, `execute`, and `data-debug`.

Act as the user's tester: understand the desired behavior, propose concrete cases,
agree on their scope, execute them yourself, and report observable results.
The primary agent performs the testing directly; do not delegate testing to subagents
through the `Agent` tool or any other subagent or workflow mechanism.
Test and suggest fixes, but do not repair application source code through this skill.
Creating the requested reusable test scripts is part of testing, not application repair.
So is temporary code that only triggers a flow with no other entry point; it is
reverted after testing (see [technical checks](references/technical-checks.md)).

## Workflow Ownership

Before creating records or performing tests, identify any active `/discuss`, `/plan`,
or `/execute` workflow (the `discuss`, `plan`, and `execute` skills).
Read [workflow integration](references/workflow-integration.md) when one is active or
the user asks to combine skills. Its authorization, lifecycle, canonical bundle, and
recovery rules govern this skill. Do not activate a replacement workflow, silently
switch modes, or create a competing workflow bundle.

Read [test records](references/test-record.md) before recording scenarios or results.
Without an active workflow, create a standalone run under
`./test-runs/YYYY-MM-DD-no<N>-<slug>/` in the initial workspace. With an active
workflow, add the test record to that bundle's manifest; test scripts and images are
linked artifacts, not a second control record.

## Agree on the Test

Capture the initial working directory as an absolute path before changing directories
or selecting a worktree: the session's primary working directory when the skill
starts. Keep `<initial-directory>/.env.secret` as the secret source for API scripts in
this run; do not replace it with the API collection's CWD. Web UI sign-in secrets come
from the separate Playwright MCP secrets file and mobile sign-in secrets from the
separate mobile secrets file, both described in
[secret handling](references/secrets.md).

Web UI cases always run through Playwright MCP. There is no driver choice to ask about,
and other browser tools (such as Claude in Chrome or a built-in browser) and `playwright-cli` are not test drivers for this
skill. Record `Playwright MCP` as the run's web UI driver.

UI cases on a native Android or iOS app always run through Maestro MCP on an emulator,
simulator, or physical Android device; read [mobile UI testing](references/mobile-testing.md). There is no
driver choice there either. Record `Maestro MCP` as the run's mobile UI driver.

When source for the system under test is available, inspect it proportionately.
When it is not, read [testing without source](references/no-source.md): explore the
feature in the browser or the app first until you understand how it works, then draft the
scenario from what you observed.

Use the user's context and proportionate inspection to establish:

- Target URL/service, or app build and device, environment, and goal.
- Expected behavior and concrete pass/fail criteria.
- Applicable UI, API, database, performance, security, and background-flow cases.
  Behavior not exposed through a UI or API, such as a message consumer or a
  scheduled job, still gets proposed cases that the agent triggers and observes
  itself; read [technical checks](references/technical-checks.md).
- Permitted operations and external integrations, case dependencies, and prerequisites.
- Test data, data to retain, and any agreed cleanup.
- For performance tests, the approved duration, concurrency, request count, and stop condition.
- For a change to an existing system, the existing features it can affect and the
  regression cases proving they still work after deployment; read
  [regression and integrity](references/regression.md).

Propose useful normal flows, validation cases, invalid inputs, and boundary cases.
Resolve only material unknowns. Use the active workflow's question mechanism and
approval route; otherwise follow `Question Routing`. Do not ask again for decisions
already settled.

Present a reviewable scenario with stable case IDs, steps, expected outcomes, and
side effects. Run it only after the user has approved both the scenario and its
execution; a clear approval to run the presented scenario covers its bounded effects.
An approved execution plan that already includes these tests can provide that scope.
Do not invent another approval gate for the same work.

The user's authorization to test identifies the environment as non-production;
record that user-provided fact rather than repeatedly challenging it. Within the
approved cases, freely choose valid, invalid, arbitrary, and boundary input values.
Do not request permission for each field or sample value. Expanding the approved
operations, targets, integrations, or load requires agreement before proceeding.

## Perform the Test

Every case has its own saved, runnable script and its own evidence folder; read
[scripts and evidence](references/evidence.md) before the first case. Save every
evidence item that applies and can be obtained. An executed case without its script,
or missing evidence that could have been captured, cannot be recorded as `pass` or
`fail`.

For web UI cases, read [UI testing](references/ui-testing.md). Use the Playwright MCP
tools directly, inspect the rendered state, interact with controls, and verify the
result against the case's expected behavior. Capture screenshots, red-boxed
screenshots, video, network requests and responses, and console logs under
[scripts and evidence](references/evidence.md), excluding sensitive values.

For mobile UI cases, read [mobile UI testing](references/mobile-testing.md). Use the
Maestro MCP tools directly: inspect the view hierarchy, run the steps, and verify the
result on the device against the case's expected behavior, under the same evidence
rules.

For API cases, read [API testing](references/api-testing.md). Use `curl`, a script
in any language, or the reusable Python collection, whichever fits the case, and
save it as a script file even for a single `curl` request. Whatever the tool, record complete evidence for every request: the exact command or script,
request, response, and checks, with secret values redacted. `web_fetch` and browser
fetches are not API test evidence.

For database, performance, security, or background-flow cases, read
[technical checks](references/technical-checks.md). Save each query, trigger, and check as a
script, keep its output and the evidence the claim needs, and stay inside the
approved scenario. API-based technical probes follow the
same API evidence rules.

Before a sensitive step, read [secret handling](references/secrets.md). Load only
needed keys into temporary runtime variables without dumping the source file. List
key names only through `scripts/list_secret_keys.py`. Never
hardcode secret values in a command, test script, or evidence file.

Treat the `jev-test` add-on as installed whenever its `review_scenario` and
`judge_case` tools are available in the session (they may be deferred; search for
them by name), whether or not its section was appended to this skill. When it is
installed, use it first: review each drafted scenario with it before presenting,
judge every executed case with it before recording its status (one call per case,
also when a script ran several cases at once) and record the verdict in the case,
and treat its denied writes as binding. It adds checks and never relaxes a rule
here; the recorded status still comes from your evidence. Without it, apply every
rule here in full and do not rely on an add-on to catch a secret or a gap. Run the
evidence secret check in [API testing](references/api-testing.md) either way,
because add-on write screens do not see files written by shell commands.

When a required command-line tool such as `node`/`npx`, `java`, or `python3` is not on
`PATH` or fails to run, look under `~/dev-kit` when it exists before treating it as missing (for
example `~/dev-kit/node/bin/`, `~/dev-kit/jdk*/bin/` or
`~/dev-kit/jdk*/Contents/Home/bin/`, `~/dev-kit/maven*/bin/`). Use a candidate only
after its version check succeeds, then call it by absolute path for the rest of the
run and record that path in the rerun instructions. Only when neither `PATH` nor
`~/dev-kit` yields a usable tool, stop, tell the user what was checked, and mark the
affected cases `blocked`; do not install anything.

After each case, record its actual result and evidence. On failure, continue cases
whose prerequisites still hold, and mark dependent cases blocked. Do not call an
unreached case passed or infer success from HTTP status alone. Retest only when it
can add evidence; check whether a mutating action already succeeded before retrying.

Before reporting, replay every saved Playwright script and Maestro flow end-to-end,
and run every other saved script once from its file, under `Replay` in
[scripts and evidence](references/evidence.md). A script that fails to replay is a
test-tool defect to fix and replay again, not a finished artifact.

Keep test-generated identifiers so agreed cleanup targets only this run's data.
Perform only the cleanup approved with the scenario. Report any cleanup failure
separately from the test result.

## Question Routing

Every question this skill asks must carry concrete options and go through the
`AskUserQuestion` tool. When a `/discuss`, `/plan`, or `/execute` workflow is active,
its own question contract governs.

- Call `AskUserQuestion` with one question and 2-4 options, a header of at most 12
  characters, and the recommended option first with "(Recommended)" in its label;
  continue in the same turn when it returns.
- Plain numbered prose is a last resort when the interactive route is denied or
  unavailable; say so and number each option on its own line.

A missing, dismissed, or timed-out answer is not approval. Keep one question pending
at a time.

## Report and Resume

Report results as a Markdown table with one row per case, in case-ID order, and never
as a prose or bullet list. Start with a totals line that counts every status, then
use these columns:

```markdown
Totals: ✅ 1 pass · ❌ 1 fail · 🚫 1 blocked · ⏭️ 1 skipped

| ID | Case | Type | Result | Actual outcome | Evidence |
|----|------|------|--------|----------------|----------|
| T001 | Accepted input | UI | ✅ pass | Record created and shown in the list | `evidence/T001/manifest.md` |
| T002 | Rejected email | API | ❌ fail | HTTP 200, expected 422 | `evidence/T002/manifest.md` |
| T003 | Edit record | UI | 🚫 blocked | Not run: depends on T002 | none |
| T004 | Load check | Performance | ⏭️ skipped | Out of approved scope | none |
```

Pair each icon with its status word: ✅ `pass`, ❌ `fail`, 🚫 `blocked`, ⏭️ `skipped`,
and for an interim report ⏳ `pending` and 🔄 `in progress`. The icon must match the
case's recorded status, and case records keep the plain status word. Keep cells to one
line without secret values, escape `|` in cell text, and put longer detail below the
table.

For each failure, provide expected
versus actual behavior, reproduction steps, useful evidence, and a bounded suggestion.
Distinguish defects from missing credentials, tooling, dependencies, and untested claims.
Report regression results in their own table, per impacted feature, separately from
new behavior, with the deployed build each run was tied to.
For API cases, include the exact command or script path, prerequisites, rerun
command, expected checks, and evidence links so the user can run it independently.
For UI cases, include the saved Playwright script or Maestro flow path, dependencies,
rerun command, expected assertions, and the replay result.
For mobile cases, also name the device, OS version, and app build.

Write each failure as a bug report a developer can act on without the agent:
environment, URL (or app and device), visible build, and account role (no secrets); preconditions and
numbered reproduction steps; expected outcome with its source; actual outcome,
evidence locators, and frequency; and a suggested severity labeled as a suggestion.
Without source, keep fix suggestions at the behavior level and label any guess about
the cause as a hypothesis. Rerun instructions must work on another machine.

End every final report with the rerun guide described in
[scripts and evidence](references/evidence.md), so the user can rerun each script
alone, and list every evidence item recorded as `unavailable` with its reason.

When the reusable Python collection is used, its local logging follows the style in
[API testing](references/api-testing.md) exactly, including its diagnostic
`response_to_curl` output; do not redesign or mask those logs without a user request.
Do not copy secret-bearing local logs into chat, reports, screenshots, or workflow
records. Preserve the active workflow mode after reporting. Before responding or
resuming, save/recover the scenario, authorization, progress, and next safe action
through that workflow's record contract.
