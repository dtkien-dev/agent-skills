# Technical Checks

Select checks that establish the approved behavior. This skill supports technical
testing but does not claim universal coverage or require every test category for
every task. Record the tools and observations behind each conclusion.

## API and Cross-Layer Checks

All API requests, including authentication, setup, verification, cleanup, performance
loops, and security probes, follow the evidence rules in [API testing](api-testing.md),
whatever the tool. Do not exempt a quick check from recording evidence.
Correlate UI, response, and persisted state using this run's identifiers when the
case requires cross-layer evidence. Do not call all layers tested when only one was observed.

## Database

Use the available database capability and applicable project instructions. When
`kiro-data-debug` is available, read and follow its engine/runtime contract for inspection;
do not improvise a replacement client or expose `.env.db` contents. Default to read-only
queries, scoped by test-generated identifiers, to verify persistence and invariants.
Save each query as the case's script (a `.sql` file, or the exact `kiro-data-debug`
command in a script) and its result in `evidence/<case-ID>/db/`, before and after the
action when the case changes data.

Database writes, fixtures, destructive queries, or cleanup must be explicitly part
of the approved scenario and allowed by the database tool's own contract. An approved
UI write is not authorization for an unrelated database write. If the database is
unavailable, record the dependent check as blocked and continue independent cases.

## Performance

Agree on the measured operation, warmup if relevant, duration, concurrency, request
budget, timeout, stop condition, and expected threshold before creating load.
For API measurements, save a script (any language) so the measurement can be
repeated. Keep straightforward request/timing/loop code; do not introduce a load-test
framework merely for optimization.

Report observed timing, errors, sample count, and measurement conditions. Distinguish
browser-perceived delay from server/API response time. A single request's latency is
not a load test; an unconstrained loop is not an approved performance scenario.

## Security Behavior

Translate the agreed security requirement into observable cases, such as role-based
access, ownership checks, input validation, and session behavior. Use only the approved
targets, accounts, payload classes, request budget, and effects. Never turn a functional
case into an unsolicited scanner or expand to another system.

Use synthetic/test identities when available and record the observed denial or allowed
action. UI hiding alone does not prove API authorization; if the API case is required,
run the corresponding API request and record its evidence. Confirmed failures are findings;
absence of failure in the tested cases is not proof of overall security.

## Background Flows

Behavior with no direct UI or API, such as a message consumer, scheduled or batch
job, inbound webhook, file import, or CLI, still gets proposed cases. Do not drop
it from the scenario because no UI or API exposes it. The agent performs every step
itself: never ask the user to trigger the flow, run a command, or report what they saw.

For each such case, record:

- Trigger: how the agent starts the flow, such as an upstream UI or API action that
  emits the input, an entry point the system exposes, the next scheduled run within
  the agreed wait, or input the agent places through an available tool (a file or a
  message). Placing input directly is a write: it must be part of the approved
  scenario and allowed by that tool's own contract.
- Observation: where the effect becomes visible, such as persisted state, a
  downstream UI or API, message or consumer-group state, service logs or metrics the
  agent can read, or a downstream side effect.
- Correlation: an identifier created by this run that links trigger and observation.
- Scripts: save the trigger and the observation as scripts, and keep their output,
  the service log lines, and the database state as evidence.
- Wait: poll at a bounded interval up to a timeout agreed in the scenario. A timeout
  after a confirmed trigger is a failure; an unconfirmed trigger is blocked.

Cover the risks such flows carry, as applicable: normal processing, invalid or
malformed input, duplicate or redelivered input, retry and error handling (including
dead-letter or error records), ordering, and input produced by the previous version.
A pass needs the observed effect for this run's identifier; the absence of an error
is not a pass.

### Temporary Trigger Code

When no existing entry point can start the flow and the source is available, the
agent adds temporary trigger code itself instead of marking the case blocked, such
as a test entry point, a temporary endpoint, or a shortened schedule that calls the
existing function.

- Put the files, the planned change, and how the modified build runs in the
  scenario; its approval covers adding, running, and reverting that code.
- Only call the code under test. Never change its logic, inputs, or configuration
  beyond what starting it requires; a pass that depends on altered logic is not a pass.
- Before editing, record `git status` and `git diff` of the affected files. Prefer new
  files; do not edit a file that already holds uncommitted changes from someone else.
- Run the modified build locally or in a process the agent starts. Deploying it to a
  shared environment is outside this skill.
- Save the trigger diff with the test record so the run can be repeated, then revert
  it after the cases that use it finish, whatever their outcome. Confirm with
  `git status` and `git diff` that the affected files match the recorded state, and
  report any revert failure separately. Never commit or push trigger code.
- Report that such a case proves the function's behavior, not the production
  trigger (scheduler, listener registration, or routing) it bypassed; cover that
  wiring with a separate case when it changed.

## Unsupported Checks

Use only tools that actually exist and documented runtime APIs. If a capability is
missing, report which claim remains unverified rather than fabricating a check or
substituting a tool that violates the approved workflow. Continue independent cases
and retain precise prerequisites for the blocked ones. When the agent cannot
trigger (including through temporary trigger code) or observe a background flow, keep its cases in
the scenario, mark them blocked, and name the missing trigger or observation
capability; do not hand the step to the user.
