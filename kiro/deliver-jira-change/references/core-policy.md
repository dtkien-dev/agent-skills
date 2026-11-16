# Delivery Core Policy

## Scope and precedence

Apply requirements in this order:

1. Higher-priority instructions and repository rules
2. A valid `.delivery/deliver-change.yaml` repository profile
3. This core policy and the applicable domain policy

Use the entrypoint's mandatory `Question Routing` for every user-owned decision, clarification, selection, approval, authorization, override, risk acceptance, retry, or free-form value. Existing exact authorization that remains valid does not need to be requested again. Never substitute a typed-answer prose question for the active Kiro surface's interactive selection mechanism.

Treat every skill-defined gate as warning-first and user-overridable under the applicable policy unless it is explicitly non-overridable. The pre-code and actual PR-size gates are non-overridable for handwritten/non-generated lines. Only qualifying deterministic generated artifacts may make the total PR exceed the effective maximum through the narrower generated-artifact exception defined below. When a gate fails, pause only its dependent action and present the missing evidence, affected action, risk, and recommended fix. If the user explicitly accepts the residual risk and authorizes the exact action under an applicable policy that permits an override, record the gate as `Overridden` and continue. Never treat an override as proof that missing evidence was verified.

An override is valid only for the recorded repository, state, target, scope, and action and expires when any changes. It cannot violate higher-priority instructions, choose among still-ambiguous targets, expose secrets, authorize unspecified Git mutations, or permit destructive recovery outside the user's exact authorization. When a gate lacks an executable value, such as a base branch or delivery mode, require the user to select or authorize an exact value as part of the override; never guess it.

## Jira traceability and branch topology

### New-ticket content, estimate, and assignee

For every newly created Jira Story, Task, Bug, or Subtask:

- Write the title and body in concise Vietnamese. Keep identifiers, API names, code symbols, and unavoidable product terms unchanged when translating them would reduce precision.
- Use exactly these body headings in this order, with short scope-specific content under every heading and no additional top-level section:

  ```markdown
  ## Hiện trạng

  ## Mục tiêu

  ## Phạm vi

  ## Tiêu chi hoàn thành
  ```

- Derive the estimate from the verified scope, expected touchpoints, complexity, dependencies, testing, and delivery work. Record the rationale in the workflow contract, but keep the Jira body concise. The estimate must be positive and no greater than 3 hours. Refine work above 3 hours into independently deliverable child or sibling Subtasks before creation. If a genuinely indivisible ticket still exceeds 3 hours, stop and ask the user for an exact scoped exception through the entrypoint's `Question Routing`; never silently enter a larger estimate or falsify the estimate.
- Before creation, inspect Jira create metadata to resolve the exact estimate field and its unit. Convert the chosen hour estimate only through verified Jira semantics. Treat omission from create metadata as an evidence gap, not conclusive proof that estimates are unsupported: when the current official Jira tool accepts additional system fields, corroborate the exact field shape and unit from a recent same-project issue returned with both `timetracking` and `timeoriginalestimate`, then supply `timetracking.originalEstimate` and verify both representations after creation. Never infer the field from a neighboring project, prose, or name resemblance. If neither create metadata nor this same-project corroboration establishes a writable compatible estimate field, stop and report the limitation instead of omitting or guessing it.
- Resolve the currently authenticated Jira account through `$kiro-interact-with-jira` identity evidence and assign the new work item to that exact account. Do not infer the assignee from Git identity, email, display-name text, or the requested branch username. If the account cannot be assigned in the target project, stop and report the permission or assignability failure.
- When the new work item's issue type is Task, Story (User Story), or Bug, always add it to the target board's current active sprint. Resolve that sprint from current Jira board evidence (exactly one `active` sprint on the board that owns the project); never use a future, closed, or similarly named sprint. If no active sprint or more than one candidate exists, stop and ask the user through the entrypoint's `Question Routing` instead of guessing or skipping sprint assignment.
- Jira creation remains mutation-gated. Present the proposed project, issue type, parent/Epic, Vietnamese title/body, estimate value and unit, and current-account assignee, and current active sprint for Task, Story, or Bug before requesting exact authorization. After creation, re-read and verify the key, type, hierarchy, title, body headings and content, estimate, assignee, and active-sprint membership for Task, Story, or Bug; an incomplete or normalized-away field is not verified success.

Use these default branch patterns:

- Epic base branch: `feature/{epic_id}_{epic-slug}`. Never include the Developer username in an Epic branch name; Epic branches are shared delivery bases.
- `feature/{jira_id}_{username}_{task-slug}`
- `hotfix/{jira_id}_{username}_{task-slug}`

The branch pattern in this section is authoritative; any shorthand elsewhere (SKILL.md, workflow contract) refers to this full pattern including the `feature/`/`hotfix/` prefix. Commit-message prefixes `{jira_id}_{username}_{task_name}` intentionally have no `feature/` prefix.

MR title: `{jira_id} {Jira issue summary}` (e.g. `ABC-123 BE order-service thêm kiểm tra trạng thái đơn hàng`); never reuse the commit-message prefix format as the MR title. The MR description must contain only the canonical absolute URL of the working Jira issue, followed by one blank line and the mandatory `Co-authored-by: Kiro <kiro@amazon.com>` trailer from [Repository-aware AI attribution](#repository-aware-ai-attribution) as its final line, with no label, heading, surrounding Markdown, implementation summary, verification text, or AI-review placeholder. Missing the trailer is a mandatory, non-overridable **Hard** gate for MR creation. Pass the body through a file or stdin so both lines keep real line breaks, then re-read the MR description and verify the Jira URL line, the blank line, and the trailer appearing exactly once with no literal `\n`. An external AI reviewer may append content later; do not anticipate, reproduce, edit, or validate that reviewer-owned content as part of MR creation.

At MR creation, assign both the MR assignee and the initial reviewer to the verified currently authenticated GitLab account of the requesting Developer. Resolve the exact account through `$kiro-interact-with-git-platform`; do not infer it from Jira identity, branch username, Git configuration, email, or display name. Record both assignments in the post-implementation delivery evidence, then re-read the MR and verify both account IDs. If GitLab cannot assign the account to either role, report the exact failure and pause the affected MR action. The Developer may later name another reviewer; update the reviewer only after that explicit instruction and verify the resulting MR. Being listed as reviewer never authorizes self-approval and never satisfies a platform-required approval.

Create every MR with squash-on-merge enabled (GitLab `squash: true`, `glab mr create --squash-before-merge`), then re-read the MR and verify its `squash` field is `true`; when it is not, update only that MR setting and re-read it. Merge with squash enabled, so the target branch receives one squashed commit for the MR. Never disable squash on an MR created under this skill unless the user explicitly asks for that exact MR.

An explicit request to create the MR also authorizes one bounded Jira comment on the uniquely resolved working issue after the MR is successfully created and re-read. This comment is the only permitted Jira backlink mechanism for the MR: never create or update a Jira Web Link, remote link, development link, issue link, or another Jira field to record the MR URL, and never treat one as satisfying this requirement. The rendered comment must contain exactly one clickable hyperlink and no other visible content; its displayed text and link destination must both equal the canonical absolute MR URL. Do not rely on Jira auto-linking plain text. When the route accepts Atlassian Document Format, use one paragraph containing one text node whose text is the MR URL and whose single `link` mark has `attrs.href` equal to the same URL. Before commenting, read enough existing comments to determine whether one already has exactly that visible text and hyperlink destination; skip only when that exact clickable comment exists. Otherwise add exactly one comment, then re-read the created comment by ID and verify both its displayed text and hyperlink destination. If MR creation or its URL remains uncertain, do not comment. If the comment result is uncertain, re-read existing comments before any retry and never duplicate a possibly created comment.

Resolve `username` from the current request, approved/current plan, or authoritative repository profile evidence, in that order. Never infer it from Git identity or email. Require a branch-safe, unambiguous value. Every working branch contains `{jira_id}` and `{username}`; every commit begins `{jira_id}_{username}_{task_name}` followed by descriptive commit content and ends with the mandatory trailer defined in [Repository-aware AI attribution](#repository-aware-ai-attribution). Missing or mismatched naming evidence is a user-overridable **Hard** gate for each affected action.

Verify issue ancestry and Epic topology before planning or mutation:

- Story, Task, and Bug are peer issue types that belong directly to an Epic.
- A Subtask belongs to a direct-parent Story, Task, or Bug, and that parent belongs to the delivery Epic.
- Every working branch and MR represents exactly one Subtask. Never use a Story, Task, Bug, or Epic as the working issue, branch key, or MR key, and never propose or create an MR for one, even when the combined diff is below the size maximum. When the request names a Story, Task, Bug, or Epic, read its child Subtasks (through the Epic's Stories, Tasks, and Bugs for an Epic) and plan one delivery run, working branch, and MR per Subtask. For a Bug, always create (or reuse) a Subtask under that Bug first and deliver the fix through the Subtask; never implement directly on the Bug. When the needed Subtask does not exist, propose creating it under the new-ticket contract and obtain creation authorization before planning delivery. This delivery-unit rule is a non-overridable **Hard** gate.
- A prose key mention is not relationship evidence.
- The Epic base is the exact existing remote Epic branch. It is the MR target of every independent ticket and the final MR target of every stacked ticket. If the user explicitly authorizes creating a missing Epic branch, use `feature/{epic_id}_{epic-slug}` without a Developer username unless a higher-precedence repository profile provides another exact pattern. Missing existence, mapping, or SHA evidence is a **Hard** gate before `$kiro-plan`; after warning, the user may explicitly authorize an exact fallback Epic base or exact branch action and accept the recorded topology risk. Do not require branch-owner role or confirmation evidence for the Epic base.
- Resolve a separate development base for branch creation. Use the Epic base for an independent ticket. When the user chooses to continue with the next ticket or plan phase while the current ticket's MR is not yet merged (for example, P03 while P02's MR is open), the next ticket must be stacked: its development base is the exact remote working branch of the current, immediately preceding ticket in the same Epic, never the Epic base.
- For a stacked development base, verify the predecessor Jira key and dependency, working branch and current SHA, its ancestry from the same Epic base, its MR source and target when an MR exists, and the complete ordered dependency chain. Never infer the relationship from a branch name or prose key mention alone. Branch the new ticket from that verified predecessor SHA and record that SHA so later drift is observable.
- Use each ticket's working branch as its MR source. An independent ticket's MR targets the Epic base. A stacked ticket's MR targets exactly the immediate predecessor's working branch while the predecessor MR is unmerged. After the predecessor MR merges into its own target, retarget the stacked MR to that same branch (the Epic base once the chain reaches it), re-read the MR, and verify the new target before any further delivery step. Retargeting is a bounded MR update covered by the existing MR authorization; never substitute a global integration branch.
- The Developer owns submitting stacked MRs for review in dependency order. An MR for a later ticket may exist while predecessors are open, but the workflow contract and handoff must identify the immediate predecessor branch/MR, the pending retarget to the Epic base, the temporarily cumulative Epic-base diff, and state the required review and merge order. Keep this disclosure out of the Jira-only MR body.
- A stacked ticket's MR must never merge before every predecessor MR in its recorded chain has merged into the Epic branch, and never while it still targets a predecessor branch. After predecessor merge or predecessor-branch drift, revalidate ancestry and scope, update or rebase as repository policy requires, remeasure the Epic-target diff, and rerun affected verification. Predecessor merge order is a non-overridable merge-readiness requirement; changing the dependency topology requires an explicit newly verified development base and updated contract rather than an override.

For a correction discovered after Story, Task, or Bug completion, verify the original issue, its Story, Task, or Bug type, completed state, and Epic. By default, use `$kiro-interact-with-jira` to create exactly one specifically authorized bug-fix Subtask under it, re-read all required fields and ancestry, and use the new key for a new Epic-based working branch and MR. Missing Subtask evidence or reuse of an old branch, commits, or MR is a **Hard** gate: pause and warn, then continue only under an explicit scoped override that identifies the exact issue and Git path and accepts the traceability risk.

## LinearB work-activity integrity

Treat LinearB evidence as traceability, not as a productivity target. Jira estimates and worklogs do not substitute for observable issue or Git activity. Never create fake Jira items, commits, branches, or MRs; keep an issue open after truthful completion; delay a reviewable MR; or alter real workflow timing merely to improve a metric.

### Automatic Jira work start

An explicit request to deliver a uniquely resolved Jira issue with this skill authorizes only the following bounded work-start mutations on that issue: transition it to the exact available `In Progress`-type state when needed, fill an empty Start Date with today, and fill an empty Due Date with tomorrow. For a Subtask it also authorizes the bounded parent work-start transition in [Parent issue status sync](#parent-issue-status-sync). It does not authorize assignment, sprint, estimate, description, hierarchy, or any other Jira change. Before source mutation:

1. Run exactly `date "+%Y-%m-%d"` and use its stdout as today. Derive tomorrow as the next calendar date from that value in the same local timezone; do not infer either date from model context or a Jira timestamp.
2. Through `$kiro-interact-with-jira`, read the exact issue status and current Start Date and Due Date values, list the available transitions, and inspect field schema/edit metadata. Resolve Start Date by exact field metadata because it may be a project-specific custom field; use Jira's exact Due Date field. Never guess a custom-field ID from its display name alone.
3. If the issue is already in an `In Progress`-type state, skip the status transition. Otherwise perform the exact available transition once. If Start Date is already non-empty, leave it unchanged; otherwise set it to today. If Due Date is already non-empty, leave it unchanged; otherwise set it to tomorrow. Combine fields with the transition only when its metadata declares them writable there; otherwise make one minimal issue edit containing only the still-empty date fields.
4. Re-read and verify the resulting status and both date fields. For an ambiguous or failed mutation result, re-read before any retry and never repeat a write whose effect may already have occurred.

Missing transitions, ambiguous field identity, non-writable fields, permission failures, or unverifiable results are warning-first gates before implementation. Pause dependent source mutation, report the observed state and recommended correction, and continue only after the user explicitly accepts the exact residual risk and authorizes the exact issue and implementation scope. An override does not permit guessing a field or retrying an uncertain mutation.

Before source mutation, verify and record:

- The currently authenticated Jira account and the working issue's current assignee match the Developer. Do not infer historical or current assignment from Git identity.
- The issue is in an `In Progress`-type state at the truthful start of implementation, and its Start Date and Due Date satisfy the automatic Jira work-start procedure above. The bounded delivery request supplies authorization only for those exact work-start operations; every operation still follows `$kiro-interact-with-jira` preflight, execute-once, and verifying re-read rules.
- When the team uses sprints for this delivery, the issue belongs to the exact intended sprint and the sprint dates cover the truthful work period. Historical sprint membership, a similarly named sprint, or completion during a date range does not prove intended membership. When sprint delivery is not applicable, record why.

Assignee, work-start status and dates, and applicable sprint alignment are separate user-overridable **Hard** gates before implementation. On failure, pause only source mutation, state the observed value, missing or conflicting evidence, reporting risk, and exact recommended Jira correction. Continue without making the correction when the user explicitly accepts that risk and authorizes the exact issue, repository, path scope, and implementation action; record each failed gate as `Overridden`, never `Passed`. Risk acceptance does not authorize a Jira mutation beyond the bounded automatic work-start operations above.

After the LinearB init commit, publish the exact working branch and push that commit to the verified remote under exact current-session authorization. Verify that the remote branch resolves to the init commit SHA and record the observation. This is a non-overridable **Hard** gate before implementation because local-only commits are not current LinearB evidence. A push failure pauses source mutation until the branch and init commit are remotely observable. Do not create a draft MR merely for observability or manufacture activity.

Before `CODE_READY`, perform a traceability audit across the Jira key, assignee, work status, applicable sprint, working branch, ticket-owned commits, remote source, and MR when one exists. Record legitimate non-code work or local-only periods that are outside remote Git evidence rather than inventing an MR for them. A mismatch or unobservable period is a user-overridable **Hard** gate for dependent delivery: pause, recommend the smallest truthful correction, and continue under an exact scoped override when the user accepts the residual reporting risk. Post-merge LinearB measurement remains outside this skill.

## PR-size boundary and generated-artifact exception

Keep every PR at or below 155 changed code lines by default. Use the LinearB PR-size value as authoritative when it represents the ticket-owned diff. While a stacked predecessor remains unmerged, record LinearB's value for the MR targeting the predecessor branch and use the verified incremental development-base diff for the later ticket's gate; after predecessors merge, LinearB and the final Epic-target measurement must be reconciled before merge. Before a PR exists or when LinearB is unavailable, use the conservative sum of added and deleted non-binary lines across the applicable intended Git diff, including source, tests, configuration, migrations, specifications, documentation, and generated text that will be committed. A valid repository profile may set a stricter positive maximum but never a value above 155. Separately measure handwritten/non-generated lines and deterministic generated lines. Every line authored or materially edited by the implementing agent is handwritten/non-generated, regardless of file type or whether the agent used a template, copied a pattern, or produced it programmatically outside a verified repository-owned generator.

Enforce two **Hard** gates:

- **Pre-code PR size:** before `PLAN_APPROVED`, source mutation, or `IMPLEMENTING`, inspect the expected touchpoints for every intended single-PR slice and record supported estimates for handwritten/non-generated and deterministic generated lines. When the handwritten/non-generated estimate exceeds the effective maximum, recommend the smallest Jira Subtasks that remain independently buildable, testable, reviewable, and traceable. Prefer slices by behavior, endpoint, domain contract, migration step, or other functional boundary; never split mechanically by file, function, class, DTO, or line count. Refine the work until each intended PR's handwritten/non-generated estimate is compliant and every slice passes the split meaningfulness check below. An unresolved estimate or split assessment fails the gate. Deterministic generated output may make the total estimate exceed the maximum only when the generated-artifact exception below is supported. Do not treat commit-sized units or plan phases alone as compliant PR slices.
- **Actual PR size:** before `CODE_READY`, any post-implementation push, or MR creation, measure the ticket-owned incremental diff against its resolved development base and separate handwritten/non-generated lines from deterministic generated lines. The handwritten/non-generated measurement must be at or below the effective maximum and cannot be overridden or excepted. The required pre-implementation init-commit push contains no implementation diff and is governed by the LinearB publication gate instead. For an independent ticket the comparison base is the Epic base. For a stacked ticket it is the verified predecessor branch SHA; also measure and disclose the temporary cumulative diff against the Epic base, which becomes the MR target after retargeting, but do not count predecessor-owned changes toward the later ticket's size gate. Recheck LinearB when it becomes observable and reconcile it with the recorded incremental boundary. After every predecessor merges and the MR is retargeted, remeasure against the updated Epic target before merging; the final Epic-target diff must represent the ticket-owned scope, its handwritten/non-generated portion must pass the size gate, and any total excess must retain a verified generated-artifact exception. If unrelated or predecessor-owned changes remain, stop the merge and repair or reverify the topology rather than treating them as the later ticket's authorized scope.

Deterministic generated artifacts may make the total PR exceed the effective maximum only when all of these conditions are recorded and verified. This exception applies only to the generated-line portion: the handwritten/non-generated size gate must still be `Passed`, never `Overridden` or `Not applicable`. Record the total-size excess as covered by verified generated artifacts and mark the separate exception-evidence gate `Passed`; that gate is non-overridable and remains `Failed` or `Pending` until all evidence is complete:

1. The workflow records the total changed lines and separates exact paths and counts for handwritten/non-generated lines, authoritative input specifications, and deterministic generated lines. Generated output is not hand-edited or materially corrected by the agent; any such edits count as handwritten/non-generated.
2. The generated artifacts come from a repository-owned or repository-declared generator such as OpenAPI Generator, Protobuf, or an equivalent deterministic code-generation tool. Identify the exact generator, command or script, source inputs, and relevant version and configuration.
3. The Developer documents the credible split alternatives considered and why separating the generated artifacts from their authoritative inputs would leave the build or committed output inconsistent, break an atomic API/data contract, or create an intermediate state that cannot be independently built, tested, reviewed, or delivered. Convenience, deadline pressure, output volume alone, or avoiding Jira work is insufficient.
4. A clean regeneration or equivalent focused comparison demonstrates that the committed generated artifacts are reproducible from the recorded inputs, with expected metadata exclusions recorded. Unexpected drift, manual edits, or generated files without reproducible provenance fail the exception.
5. All applicable acceptance, contract, migration, build, test, security, and domain checks remain required. The MR handoff reports the total, handwritten/non-generated, input-specification, and generated-line measurements and provides a review order or path grouping when useful.
6. Revalidate the exception after any source input, generator, configuration, base-ref, target, or diff-boundary change. Any handwritten/non-generated excess, unrelated scope, or unverified generated drift fails the gate and blocks the dependent action.

The exception permits only the verified generated-line portion to take the total PR above the effective maximum. It never exempts code, tests, configuration, migrations, specifications, documentation, or any other content authored or materially edited by the agent. It does not waive the supported split assessment, Jira traceability, Git authorization, verification, security, generated-file ownership rules, or higher-priority instructions. Report total PR size, separated measurements, generation evidence, and residual review risk in the MR handoff.

Split Jira work without violating the verified hierarchy:

- For a Story, Task, or Bug, recommend child Subtasks.
- Existing Subtasks are the delivery units as created. Use the split meaningfulness check below only to shape newly proposed Subtasks. When existing Subtasks would fail it (for example separate code and test Subtasks), keep one MR per Subtask, let each Subtask's MR include the minimal test or spec updates that keep its build green, record the warning, and never combine them into a parent-level MR.
- For a Subtask, narrow it to the first compliant slice and recommend sibling Subtasks under the same parent Story, Task, or Bug. If it cannot be narrowed, recommend new sibling Subtasks and ask the user how to disposition the original through the entrypoint's `Question Routing`, offering the concrete dispositions as options.

Every proposed slice must also pass the split meaningfulness check. Record the result per slice in the contract; a slice fails when any condition is false:

1. It delivers one observable behavior, such as a use case, endpoint, business rule, error path, or migration step, together with a test that proves that behavior.
2. Merged alone into the Epic, it leaves no dead code, unreferenced stub, placeholder branch, or half-implemented state that only a later slice makes correct. A feature flag recorded in the plan may hold a complete behavior that is not yet enabled; it never excuses an incomplete one.
3. Its `Tiêu chi hoàn thành` is understandable on its own. Acceptance worded as "the rest of X", "part 2 of Y", or anything that requires reading a sibling ticket fails.
4. A reviewer can approve it without waiting for, or imagining, the next slice.

When one unit of logic exceeds the effective maximum, split by behavior scope, not by position in the code: for example, deliver the main path end to end first and add further cases, validations, or error branches in later slices, or extract an independently useful, tested helper or contract that the first slice already calls. Never split a function, method, class, or file into first and second halves, and never create a slice whose only purpose is passing the size gate.

If no split passes both the size gate and this check, the split assessment stays unresolved. Do not propose, create, or approve hollow slices. Stop before `PLAN_APPROVED` and ask the user through the entrypoint's `Question Routing`: state the estimate, each split alternative considered and why it failed, and offer concrete options such as reducing scope or changing the design so that a meaningful split exists. The effective maximum remains non-overridable; no user choice or deadline turns a hollow slice or an oversized PR into a compliant one.

Give each slice its own Jira key, acceptance boundary, estimate, working branch, and PR. Record dependencies and verification per slice. Never create or edit Jira work items without exact user authorization; after mutation, re-read their keys, types, parents, and Epic ancestry. Do not begin code for a slice until its Jira evidence, approved scope, and pre-code estimate pass.

## Jira completion timing

After implementation reaches `CODE_READY`, the authorized working MR exists with the expected repository, source, target, assignee, and initial reviewer, and the Jira MR-link comment for that MR is verified on the working issue by comment-ID re-read, transition the uniquely resolved working Jira issue to `Done` in the same delivery sequence. The explicit delivery request and MR-creation authorization cover only this bounded completion transition and the conditional atomic worklog below. Do not defer the attempt until review, approval, or merge. Pipeline results, MR approval, mergeability, and MR merge are not prerequisites. Never transition the working issue, including a Subtask, to `Done` before both the MR and its verified Jira MR-link comment exist; when MR creation, the MR URL, or that comment is missing, uncertain, or unverified, do not attempt `Done` and pause only the Jira transition. This ordering is a mandatory, non-overridable **Hard** gate.

### Worklog duration basis

At the post-implementation delivery checkpoint, before MR creation, read the issue's status, raw Original Estimate, `timetracking.originalEstimate`, and complete worklog list. When the issue is not `Done` and has no worklog, select automatically, without asking the user, which duration the conditional `Done` worklog records:

- **Actual time:** the elapsed time from the LinearB init commit to the mutation boundary, computed as defined below. This is the default.
- **Estimate:** the issue's canonical Original Estimate. Select it instead of Actual time only when the span from the init commit timestamp to the checkpoint crosses a local calendar date or a recorded pause, because that wall-clock span includes non-working time, and the Original Estimate is positive and losslessly canonical.

When the span crosses a local calendar date or a recorded pause but Original Estimate is absent, non-positive, or not losslessly canonical, select Actual time and record the warning that the duration includes non-working time. Skip the selection when the issue is already `Done` or already has a worklog. Record the selected basis, the reason for it, the init commit SHA and timestamp, and the canonical Original Estimate or its absence as the `Worklog basis` in the workflow contract. The selection authorizes nothing beyond the duration of the bounded worklog below.

Before the first `Done` transition attempt, use `$kiro-interact-with-jira` to read the current status, raw Original Estimate (`timeoriginalestimate`), `timetracking.originalEstimate`, current Time Spent, the complete paginated worklog list and count, the exact available `Done` transition ID, and its expanded transition metadata, including the `worklog` field operations:

- If the issue is already `Done`, do not transition it and do not add a worklog. Proceed directly to final verification.
- If the issue is not `Done`, the verified worklog count is zero, and the recorded `Worklog basis` is Estimate, require a positive raw Original Estimate in seconds and a canonical Jira duration string from `timetracking.originalEstimate` or a lossless conversion verified against those raw seconds. Reject a duration string whose parsed seconds do not equal `timeoriginalestimate`.
- Immediately before calling the Jira transition tool, obtain `started` from the system clock by running exactly `date '+%Y-%m-%dT%H:%M:%S.000%z'`. Use that command's stdout unchanged and record the command provenance. The required Jira format is exactly `yyyy-MM-dd'T'HH:mm:ss.SSSZ`, for example `2026-09-14T14:59:33.000+0700`.
- Before the mutation, validate `started` against `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}[+-]\d{4}$`. If it does not match, stop before mutation and regenerate it by running the same required command; do not submit a payload until a freshly generated value matches. Never use an offset containing a colon such as `+07:00`, omit milliseconds, reuse a user-supplied or recorded timestamp, or derive/invent time from model context.
- If the issue is not `Done`, the verified worklog count is zero, and the recorded `Worklog basis` is Actual time, Original Estimate is not required. Immediately before obtaining `started`, run `git show -s --format=%ct <init-commit-sha>` for the recorded LinearB init commit and then `date +%s`, and use their stdout as the start and end epoch seconds. Require the end to be greater than the start, round the difference up to whole minutes, and render it as a canonical Jira duration using only `h` and `m` units with zero parts omitted, for example `2h 5m`, `45m`, or `3h`. Never use `d` or `w`, because Jira converts them through working-time settings. Record both commands, their stdout, the computed seconds, and the duration string. Never estimate, adjust, or reuse an actual duration from model context or an earlier attempt.
- In the **first and only initial transition request**, prefer the UI-compatible atomic shape below. It contains exactly one `worklog` `add` operation with `timeSpent` set to the selected basis duration and `started` together with the exact `Done` transition:

  ```json
  {
    "transition": {"id": "<done-transition-id>"},
    "update": {
      "worklog": [
        {
          "add": {
            "timeSpent": "<selected-basis-duration>",
            "started": "2026-09-14T14:59:33.000+0700"
          }
        }
      ]
    }
  }
  ```

  Never send both `timeSpent` and `timeSpentSeconds`, never write the aggregate/read-only `timespent` field, never create the worklog through a standalone command or endpoint, and never try a worklog-free `Done` transition first. Atlassian's generic Jira Cloud REST v3 Worklog schema still permits either `timeSpent` or `timeSpentSeconds` (not both); this workflow requires `timeSpent` plus `started` as a transition-screen and project-validator compatibility strategy.
- If at least one worklog already exists, transition to `Done` without adding another worklog. Existing Time Spent alone is not a substitute for reading the complete worklog count.
- If the `Worklog basis` is missing, Original Estimate is absent or non-positive when the Estimate basis requires it, the canonical duration is absent or mismatched, the actual duration cannot be computed with valid command provenance, `started` cannot be obtained with valid provenance, or the available transition/tool metadata cannot support the atomic worklog update, pause this Jira completion action and warn the user. Do not invent an estimate, duration, or timestamp, write `timespent`, or fall back to a separate worklog call.
- If a transition response is rejected, unclear, times out, or otherwise leaves the result uncertain, re-read status, Time Spent, and the complete worklog list before doing anything else. Never automatically retry, switch payload variants, or use another tool or route after rejection or uncertainty, even when the re-read shows no side effects. Report the observed state and require a new user decision before any further mutation.

Finally, re-read and record the status, Time Spent, and complete worklog list and count. Require `Done`; when this workflow added the worklog, also require an exact count increase of one, identify the new worklog, verify its duration in seconds equals the selected basis duration (the raw Original Estimate for Estimate, or the computed whole-minute seconds for Actual time), and verify Time Spent reflects that worklog. Any mismatch is a warning-first verification failure: pause dependent claims of Jira completion, report the evidence, and continue only under an explicit scoped override without adding or duplicating a worklog.

Jira `Done` and GitLab merge are independent lifecycle facts. Conversely, Jira `Done` never proves pipeline success, MR approval, merge readiness, or `MERGED`. If permissions, transition metadata, Original Estimate when required, or an applicable Jira transition is unavailable, pause only the Jira transition and continue the MR review-and-merge workflow when its own gates permit.

## Parent issue status sync

Apply this section only when the working issue is a Subtask whose direct parent Story, Task, or Bug is verified under the topology rules above. Use `$kiro-interact-with-jira` for every read and mutation. Classify statuses by their Jira status category (`To Do`, `In Progress`, `Done`) from metadata, never by display-name resemblance alone. Find the parent's workflow transition yourself from the transitions Jira returns for the parent; ask the user only when that evidence does not identify exactly one transition.

### Parent work start

During the automatic Jira work start, after the Subtask's own status and dates are verified:

1. Read the parent's status and status category, then list its available transitions with their destination statuses and transition-screen field metadata.
2. If the parent is already in an `In Progress`- or `Done`-category status, skip it. A parent already started by an earlier Subtask needs no transition.
3. Otherwise, select the single available transition whose destination status category is `In Progress` and perform it once. If no such transition exists, several plausible destinations remain, or the transition screen requires a field that verified evidence cannot fill, ask the user through the entrypoint's `Question Routing`, offering the transitions Jira returned as options. Never guess a transition or a field value.
4. Change only the parent status. Leave the parent's Start Date, Due Date, assignee, sprint, estimate, and every other field unchanged unless the user explicitly asks.
5. Re-read and verify the parent status. If the result is uncertain, re-read before any retry and never repeat a transition that may already have been applied.

A failed or unverifiable parent work start is warning-first and does not block the Subtask. Report the observed parent state and the recommended correction, record it, and continue the Subtask's implementation.

### Parent closure offer

After the working Subtask's `Done` transition is verified under `Jira completion timing`:

1. Read every child Subtask of the parent, with complete pagination, and its status category.
2. If any child is not in a `Done`-category status, do not offer closure. Record that the parent stays open and which children remain.
3. If every child is in a `Done`-category status and the parent is not, the working Subtask was the last one. When the parent is a Story or Task, ask the user through the entrypoint's `Question Routing`, as a question separate from any Git or merge authorization, whether to close the parent. Show the parent key, type, and current status, each child with its status, and any child MR that has not merged yet. Offer at least closing the parent now and keeping it open; recommend keeping it open while a child MR is still unmerged. For a Bug parent, do not offer closure; its `Ready to test` handoff runs only on the user's explicit request.
4. When the user chooses to close it, select the single available transition whose destination is the `Done` status, preferring it over other `Done`-category destinations such as `Canceled`. When the transition screen requires a field such as Resolution, use the value the metadata returns only when exactly one value matches; otherwise ask through `Question Routing` with the returned values as options. If no such transition exists or the choice stays ambiguous, ask the same way. Perform the transition once, without adding a worklog to the parent and without changing any other field.
5. Re-read and verify the parent status. If the result is uncertain, re-read before any retry and never repeat a transition that may already have been applied.

Record the question, its options, and the user's exact selection. Keeping the parent open is a valid outcome. A failure pauses only the parent closure and never affects the Subtask's completion, its MR, or the merge workflow.

## Bug handoff to Ready to test

This handoff applies to the Bug that is the verified direct parent of the delivered Subtask(s), never to a branch or MR keyed by the Bug itself. Before it, read every child Subtask of the Bug and report any that is not in a `Done`-category status or whose MR is not merged. When the user explicitly requests moving that uniquely resolved parent Bug to `Ready to test`, that request authorizes only the exact transition, its required Resolution selection, and reassignment to the issue's verified Reporter. It does not authorize changing any other field.

1. Re-read the issue and verify its issue type is exactly Bug, its current status, Reporter account, current assignee, and current Resolution. List available transitions with expanded field metadata and resolve the exact transition whose destination is `Ready to test`; do not match only by an assumed transition name.
2. Inspect the transition metadata for the Resolution field and its allowed values. Select the value corresponding to the verified fix outcome and workflow context; never guess from display-name resemblance. If more than one allowed Resolution remains plausible and the user has not identified the intended outcome, pause and ask the user to choose the exact value through the entrypoint's `Question Routing`, presenting the allowed values returned by the transition metadata as the options. Never substitute a value the metadata did not return.
3. Prefer one transition request that sets the selected Resolution and assigns the issue to the exact Reporter account when the transition metadata permits both fields. If assignment is not supported on the transition screen, perform the transition with Resolution once, verify it, then use one minimal assignment operation targeting the previously verified Reporter.
4. Re-read and verify issue type Bug, status `Ready to test`, the exact selected Resolution, and assignee equal to Reporter. If any mutation result is uncertain, re-read before another write and never retry a possibly applied transition or assignment blindly.

Missing Reporter, inactive or unassignable Reporter, unavailable transition, absent or ambiguous Resolution choices, permissions, or unverifiable results are warning-first gates for this handoff. Pause the dependent Jira action, state the evidence and recommended correction, and continue only after the user explicitly accepts the scoped risk and supplies any still-missing exact value. An override never permits inventing a Reporter or Resolution.

## Developer and Git boundary

Prepare a complete, reviewable MR with relevant evidence.

### Standing delivery authorization

An explicit current-session request to deliver a uniquely resolved Jira issue with this skill is the exact current-session authorization for the following Git, GitLab, and Jira actions on that issue's resolved repositories, working branch, remote, and MR target. Perform them without asking the user again, but only while every applicable gate for the action has `Passed` or is truthfully `Not applicable`:

1. Before source mutation: create or verify the working branch, create the LinearB init commit, publish the branch, and push the init commit.
2. After `CODE_READY`: create the reviewed implementation commits, create the required pre-MR empty commit, push, create the MR with the verified assignee and initial reviewer, add the Jira MR-link comment, and run the Jira completion procedure.
3. After MR creation: run the single gitStream AI review round defined below, including its fix commits, pushes, MR replies, thread resolution, and trigger empty commit.

Record the delivery request as the authorization evidence for each action. The standing authorization never covers: creating or editing Jira work items beyond the bounded start and completion operations, the parent closure offer, a Bug `Ready to test` handoff, reviewer changes, amending or rewriting a commit, force-pushing, retargeting outside the stacked-MR rule, merging, or any action on another issue, repository, branch, or target. Those keep their own authorization rules. A failed or ambiguous gate still pauses the dependent action and goes to the user under its override rules; the standing authorization never acts as a gate override. When the user narrows the endpoint, pauses, or asks to review before delivery, honor that instruction and fall back to explicit authorization for the affected actions.

Resolve the working branch, LinearB init commit, and initial push before the first source mutation in every affected repository. Keep the implementation diff uncommitted while coding and running checks; do not stage unrelated or pre-existing work.

Immediately after the working branch is created and before any source edit, create one LinearB init commit as its first ticket-owned commit. When the working branch already exists, verify that the init commit is already the first ticket-owned commit; never create one retroactively after implementation commits and treat it as valid start evidence. Prefer `git commit --allow-empty` with the required `{jira_id}_{username}_{task_name} chore: initialize LinearB work tracking` message so the timestamp is established without changing delivery files. Verify the index is clean first: never commit, unstage, rewrite, or otherwise incorporate pre-existing or unrelated staged changes. If the index is not clean or an existing branch already contains ticket-owned implementation commits without the init commit, pause before implementation and require the user to resolve the boundary. Record the init commit SHA and timestamp, publish the branch to the exact verified remote, push the init commit, and verify the remote branch SHA matches. The remotely visible init commit is mandatory before `IMPLEMENTING`; it does not authorize or replace the later implementation commit set and does not waive verification.

### Required empty commit before MR creation

When delivery proceeds to MR creation after `CODE_READY`, first create only the reviewed implementation commits. Then, before pushing the final source SHA and creating the MR, create one additional empty commit on the exact working source branch using `git commit --allow-empty` with `{jira_id}_{username}_{task_name} chore: prepare merge request`. This post-implementation marker is separate from the LinearB init commit and must also be created when implementation already has no remaining diff. Verify the index is clean first; if it is not, pause this step without staging, unstaging, or incorporating unrelated work. Verify that the new commit tree equals its parent's tree, and record its SHA, parent SHA, and timestamp. Push that SHA under the standing delivery authorization, verify the remote source matches, then create and re-read the MR.

Before creating the marker, check whether the exact MR already exists. Reuse an existing matching MR without adding a marker retroactively. On a retry after marker creation, reuse the recorded marker only when it remains HEAD with the expected parent, message, and unchanged tree; never create duplicate markers for the same attempt. Stop on conflicting state and revalidate before continuing.

### Post-implementation delivery

After implementation and required checks are complete, enter `CODE_READY` with the implementation diff uncommitted. Record the exact diff boundary, verification evidence, commit set and messages, remote, source and target branches, MR title/body, the verified GitLab account for both MR assignee and initial reviewer, and the automatic worklog basis from `Jira completion timing`. Then continue immediately, without asking the user, under the standing delivery authorization: create the implementation commits and pre-MR empty commit, push, create the MR, add the Jira MR-link comment, and run the Jira completion procedure. Report the recorded delivery summary to the user in the final handoff instead of as a confirmation request. Revalidate the diff, targets, and GitLab account immediately before committing; on drift or any failed gate, pause the dependent action and report it.

### gitStream AI review round

The team runs an automatic AI review through LinearB gitStream on every MR. After the MR is created and re-read, and after the Jira completion procedure has finished or been deferred, run exactly one AI review round under the standing delivery authorization:

1. Wait 5 minutes from MR creation with the active surface's wait mechanism. Then list every MR discussion and note with complete pagination and identify the AI-review items: those authored by the gitStream/LinearB bot account or another automated AI-review account, including summary or overview notes. Never treat a human reviewer's thread as an AI-review item.
2. If no AI-review item has appeared, wait 5 more minutes once and list again. If there is still none, record that the review did not arrive, report it in the handoff, and end the round without a trigger commit. If the AI review has already concluded LGTM (an AI-review note that approves the MR, such as `LGTM`, with no actionable point), record that note ID, report it in the handoff, and end the round: do not reply, resolve threads, commit fixes, or push a trigger commit.
3. Evaluate each AI-review point against the actual code, ticket scope, and repository conventions. Classify it as valid or not valid, and record the reasoning.
4. For each valid point inside the ticket scope, fix it on the working branch, rerun the affected checks, and remeasure the actual handwritten/non-generated PR size. Commit the fixes as one or more `{jira_id}_{username}_{task_name} fix(<scope>): <description>` commits with the mandatory trailer, then push and verify the remote SHA. When a valid point would need changes outside the ticket scope or would break the PR-size gate, do not change code; treat it as not fixed and explain why in the reply.
5. Reply on every AI-review thread and note, including summary notes, because a thread must be replied to before it can be resolved. For a fixed point, describe the change briefly and cite the fix commit SHA. For a point not fixed, give a concise rebuttal or the scope reason. Write every reply concisely in Vietnamese, without any plan, discussion, or execution bundle references, using the MR comment footer format below, and re-read each note by ID.
6. Always resolve every AI-review thread after its reply, then re-read the MR discussions and verify that each one is resolved; retry the resolve for any thread still open. Leave human reviewer threads the agent did not reply to unchanged.
7. LinearB triggers only when a commit is pushed. If the round produced no fix commit, verify the index is clean, create one empty commit with `git commit --allow-empty` and `{jira_id}_{username}_{task_name} chore: trigger gitStream review` plus the mandatory trailer, verify its tree equals its parent's tree, push it, and verify the remote SHA.

Run only this one round. Do not wait for or handle a review triggered by the round's own commit; report any later AI comments as the user's next action. Every fix or trigger commit changes the MR head SHA, so any earlier approval no longer satisfies the merge approval gate. Record each AI-review item, its classification, fix commit or rebuttal, reply note ID, and resolution state in the workflow contract. A failure in this round pauses only the remaining round steps and never undoes the MR or the Jira completion.

Never self-approve or modify GitLab administration. Before merge, require at least one valid approval from someone other than the MR author for the current MR SHA, even when GitLab requires zero approvals. This is a non-overridable **Hard** gate in addition to platform-enforced approval rules, required checks, and GitLab mergeability. The Developer may proactively merge under explicit merge authorization once these conditions pass. Do not require a separate approver-role confirmation. Never bypass applicable approval, protected-branch, pipeline, or mergeability controls. Deployment, release, Mobile delivery, and post-merge metrics remain out of scope.

Before `glab`, verify installed version, leaf help, authentication, repository, and identity. Use explicit source and target. Never use interactive defaults or auto-merge. Before a merge command, also verify the current non-author approval for the MR SHA, platform-required approval state, current source and target, pipeline/check state, mergeability, the MR `squash` setting equal to `true`, and current MR SHA, and pass `squash=true` in the merge request.

## Repository-aware AI attribution

Every commit the agent creates under this skill — the LinearB init commit, each implementation commit, the pre-MR empty commit, and each AI-review fix or trigger commit — must end with exactly this trailer as its final line, separated from the subject or body by one blank line:

```text
Co-authored-by: Kiro <kiro@amazon.com>
```

This is a mandatory, non-overridable **Hard** gate. Pass the full message through `git commit -F <file>` or repeated `-m` arguments so the trailer stays on its own line; never rely on a literal `\n` inside one argument. Before pushing, verify each new commit with `git log -1 --format=%B <sha>` (or `git interpret-trailers --parse`) and confirm the trailer appears exactly once with that exact name and address. A commit missing the trailer must not be pushed; when it is still unpushed, fix it only with the user's authorization to amend. Never vary the trailer, add a model identity, or add other AI attribution unless higher-priority policy or repository instructions require it; record the trailer as the `AI attribution` mechanism in the workflow contract.

### MR comment footer

Every comment the agent posts on a GitLab MR — a new note, a discussion thread, or a reply to an existing thread — must use exactly this format, with the footer as the final line, separated from the content by one blank line:

```text
<comment content>

Co-Reviewer-by: Kiro <kiro@amazon.com>
```

This is a mandatory, non-overridable **Hard** gate. Pass multiline bodies through a file or stdin option so the blank line and footer stay on real line breaks; never encode them as a literal `\n`. After posting, re-read the note by ID and verify the footer appears exactly once as the final line; when it is missing or malformed, edit that same note instead of posting a duplicate. Never vary the footer text. This footer applies only to MR comments; it does not apply to the Jira MR-link comment, which must remain only the clickable MR URL.

Keep every MR comment self-contained for a reviewer who has no access to the agent's workflow records. Never bring plan, discussion, or execution bundle context into the comment: no bundle or tracker IDs, decision or phase IDs, action or evidence references, or bundle file paths (for example, never write "per decision A-1 in the plan" or "see phases/02"). Explain the reasoning directly from the code, the ticket scope, repository conventions, and commit SHAs instead. This rule is part of the same **Hard** gate; when a posted note violates it, edit that same note. After every reply or new discussion thread the agent posts, always resolve that thread and re-read the discussion to verify it is resolved; when it is not resolved, resolve it again before continuing. Never leave a thread the agent commented on unresolved.

## Evidence rules

- Label assumptions and never promote them to verified facts.
- Record sources for mode, path classification, Jira identity and ancestry, repository profile, Git baseline, branch/remote/target, authorization, MR fields, and checks.
- Revalidate evidence after relevant changes.
- Treat profile conflicts as configuration drift requiring warning and an allowed scoped override before dependent mutation.
- Preserve unrelated changes; never stage, rewrite, discard, or include them in the delivery boundary.

## Out-of-scope ownership

Developer ownership continues through verified `MERGED`: a reviewer provides at least one valid non-author approval, reviewers satisfy any additional platform-required approvals, and the Developer owns the explicitly authorized merge after approval and readiness gates pass. GitLab administration, deployment, release, DevSecOps, Service Operations, Mobile delivery, and post-merge reporting belong to other roles or workflows.
