# Delivery Workflow Contract

## Plan template

Add this English section to the approved implementation plan and keep it as the single execution record.

For an existing discuss/plan/execute bundle, use the file ownership and resume binding in [Composition and resume](composition-and-resume.md). Keep one authoritative delivery contract and link evidence instead of duplicating the record. Do not alter the generic workflow's reference allowlist or lifecycle format.

```markdown
## Delivery Workflow Contract

Workflow State: MODE_UNRESOLVED

### Delivery Policy Binding and Resume

- Policy owner: deliver-jira-change
- Applicable skill and policy sources: <resolved skill root, relative policy paths, and source revisions or content fingerprints>
- Domain policy set: <backend, frontend, both for mixed, or unresolved before classification>
- Repository policy/profile sources: <instruction paths and revisions; .delivery/deliver-change.yaml or verified absence>
- Contract location: <exact record path and section>
- Agreed delivery endpoint: <MERGED by default, or an explicitly limited user-requested endpoint with evidence>
- Policy reload checkpoint: <session/context boundary, files read, and material drift or none>
- Authorization reconciliation: <action-specific evidence links, current-session requirements checked, unresolved actions, and applicable expiry/drift conditions>
- Resume instruction: Restore deliver-jira-change and read its applicable policies before dependent work; retain this exact record, revalidate delivery gates, and apply team commit rules even when generic execution defaults differ.

### Delivery Mode

- Mode: <backend, frontend, mixed, or unresolved>
- Evidence source: <current request, plan, profile, repository instructions, paths, or unresolved>
- Backend paths: <paths, not applicable with reason, or unresolved>
- Frontend paths: <paths, not applicable with reason, or unresolved>
- Classification drift: <clear or details>

### Jira and Acceptance Evidence

- Working Jira key: <Subtask key or unresolved; never a Story, Task, Bug, or Epic>
- Username: <value and source or unresolved>
- Site/account status: <verified, ambiguous, unavailable, or unresolved>
- Working issue type and direct parent: <evidence or unresolved>
- Epic evidence: <key/source or unresolved>
- Delivery mode: <new work, post-completion bug fix, or unresolved>
- Completed Story, Task, or Bug and bug-fix Subtask: <evidence, not applicable with reason, or unresolved>
- Jira work start: <`date "+%Y-%m-%d"` stdout, derived tomorrow, pre-read status/date values and metadata, transition/edit operations or skips, and verified status/Start Date/Due Date>
- Jira Done transition: <pre-read status, raw timeoriginalestimate, timetracking.originalEstimate, Time Spent and complete worklog list/count; expanded transition metadata; selected worklog basis; canonical-duration validation or actual-duration commands, stdout, and computed seconds; exact `date '+%Y-%m-%dT%H:%M:%S.000%z'` stdout and strict-regex validation immediately before mutation; exact atomic payload or skip reason; mutation result and mandatory re-read after rejection/uncertainty; resulting status, new-worklog duration, Time Spent, count and count delta; deferred owner; or not applicable>
- Parent issue status sync: <for a Subtask: parent key/type, pre-read status and category, available transitions, selected work-start transition or skip reason, verified parent status; after Subtask Done, children and their status categories, closure question/options/selection or reason not offered, selected Done transition and fields, verified parent status; or not applicable>
- Bug Ready-to-test handoff: <Bug type, pre-read status/Reporter/assignee/Resolution, destination transition and allowed Resolution metadata, selected Resolution, assignment operation, verified Ready to test/Resolution/Reporter-assignee match, or not applicable>
- Epic base branch: <remote branch, SHA, existence and Epic mapping evidence, or unresolved>
- Development base: <Epic base for an independent ticket, or predecessor Jira key, remote branch, recorded SHA, dependency evidence, and ancestry for a stacked ticket>
- Stack order: <ordered predecessor Jira keys/branches/MRs, user-owned review order, merge prerequisites, or not applicable>
- Acceptance/design source: <source, not applicable with reason, or unresolved>
- New-ticket language and structure: <Vietnamese title/body; exact four headings; concise-content evidence; or not applicable>
- New-ticket estimate: <agent estimate at or below 3 hours, rationale, Jira field/unit, split/exception status, or not applicable>
- New-ticket assignee: <verified current Jira account identity and post-create assignment evidence, or not applicable>

### Repository Profile

- Profile: <path/version or bundled defaults>
- Domain roots and generated paths: <paths or unresolved>
- Evidence source: <paths or commands>
- Drift status: <clear or details>

### PR Size and Jira Work Split

- Effective maximum: <155 or stricter repository value and source>
- Measurement method: <LinearB value or additions plus deletions fallback>
- Expected touchpoints: <paths and change types>
- Pre-code estimate: <total, handwritten/non-generated, and deterministic generated changed lines; supporting evidence; confidence>
- Size classification: <agent-authored/materially edited handwritten/non-generated lines; authoritative generator inputs; deterministic generated lines; exact paths>
- Generated-artifact exception: <not required, pending, or exact generated paths, generator/command/version/config, authoritative inputs, split alternatives, separated measurements, clean-regeneration evidence, checks, and review guidance>
- Split required: <yes or no with reason>
- Split meaningfulness: <not applicable, or per slice: observable behavior and proving test, no dead/stub/half state when merged alone, standalone acceptance, independent review, each pass/fail with evidence; rejected split alternatives and why>
- Current Jira slice: <key, acceptance boundary, branch, and intended PR>
- Additional Jira slices: <keys when verified; otherwise recommended types, parent/Epic, scope, dependencies, acceptance, verification, and per-PR estimates>
- Actual incremental PR size: <ticket-owned changed lines and exact development-base ref/SHA, or pending before CODE_READY>
- Cumulative Epic-target diff: <changed lines including unmerged predecessors, exact Epic ref/SHA, and disclosure state, or same as incremental for an independent ticket>
- Post-predecessor-merge size: <final Epic-target measurement, pending until predecessors merge, or not applicable>
- Drift action: <clear, stopped before excess scope, or details>

### Gate Matrix

| Gate | Applicability | Type | Evidence | Owner | State |
| --- | --- | --- | --- | --- | --- |
| Delivery mode and path classification | Required | Hard | <evidence or exact accepted assumption> | User/Developer | Pending |
| Jira identity and hierarchy | Required | Hard | <evidence> | Developer | Pending |
| Jira assignee matches authenticated Developer | Required | Hard, user-overridable | <authenticated account, current assignee, observation time> | Developer/User | Pending |
| Truthful Jira work-start status and dates | Required before implementation | Hard, user-overridable | <today command/result, tomorrow, pre/post status, Start Date, Due Date, metadata, mutations/skips, timestamp> | Developer/User | Pending |
| Parent issue work start | <Required for a Subtask/Not applicable> | Advisory, warning-first | <parent key, pre/post status and category, selected transition or skip reason, user selection when ambiguous> | Developer/User | Pending |
| Intended sprint alignment | <Required when sprint delivery applies/Not applicable> | Hard, user-overridable | <sprint ID/name, dates, membership, or reason not applicable> | Developer/User | Pending |
| New Jira ticket contract | <Required for creation/Not applicable> | Hard | <Vietnamese title/body, four headings, estimate <= 3 hours with field/unit, current-account assignee, authorization, and post-create re-read> | User/Developer | Pending |
| New Subtask for post-completion bug | <Required/Not applicable> | Hard | <evidence or reason> | User/Developer | Pending |
| Domain acceptance source | <Required/Not applicable/Deferred> | <Hard/Advisory> | <evidence> | Product/Developer | Pending |
| Epic base branch before plan | Required | Hard | <remote existence, SHA, Epic mapping, or exact accepted fallback> | User/Developer | Pending |
| Development base and stacked ancestry | Required | Hard | <Epic base, or verified predecessor dependency, branch, SHA, ancestry, and ordered chain> | User/Developer | Pending |
| Working branch naming and MR traceability | Required | Hard | <evidence> | Developer | Pending |
| Commit message prefix | Required for commit | Hard | <evidence> | Developer | Pending |
| LinearB init commit before source mutation | Required | Hard | <working branch, first-ticket-owned-commit position, clean-index check, init commit SHA, and timestamp> | Developer | Pending |
| Working branch and LinearB init commit published | Required before implementation | Hard; not overridable | <verified remote/project, published branch, remote SHA equal to init commit SHA, and observation time> | Developer | Pending |
| Pre-MR empty commit | Required for MR creation | Hard | <clean index, marker SHA, parent SHA, timestamp, identical trees, and pushed source SHA; existing-MR reuse evidence when applicable> | Developer | Pending |
| Pre-code handwritten/non-generated PR size | Required before plan approval or source mutation | Hard; not overridable | <separated estimate, agent-authored classification, and functional Subtask recommendation when needed> | Developer/User | Pending |
| Actual handwritten/non-generated PR size | Required before CODE_READY, post-implementation push, or MR creation | Hard; not overridable | <separated measurement, base, exact paths, and split assessment> | Developer/User | Pending |
| Final activity traceability audit | Required before CODE_READY | Hard, user-overridable | <Jira key, assignee, status, sprint, branch, intended commits, remote/MR visibility, and unobservable legitimate work> | Developer/User | Pending |
| Generated-artifact exception evidence | <Required when deterministic generated lines make total size exceed maximum/Not applicable> | Hard; not overridable | <generated paths, generator/command/version/config, authoritative inputs, alternatives considered, separated measurements, checks, and clean-regeneration evidence> | Developer | Pending |
| Common repository checks | Required | Hard | <evidence> | Developer | Pending |
| Backend verification | <Required/Not applicable> | <Hard/Advisory> | <evidence> | Backend Developer | Pending |
| Frontend/UI verification | <Required/Not applicable> | <Hard/Advisory> | <evidence> | Frontend Developer | Pending |
| AI attribution | Required for every commit and the initial MR body | Hard; not overridable | <`Co-authored-by: Claude <noreply@anthropic.com>` present exactly once as the final line of each created commit, verified by SHA, and of the initial MR description, verified by re-read> | Developer | Pending |
| MR comment footer | Required for every MR comment or reply | Hard; not overridable | <`Co-Reviewer-by: Claude <noreply@anthropic.com>` as the final line after one blank line, verified by note ID re-read> | Developer | Pending |
| Git delivery authorization | Required for listed actions before MR creation | Hard | <standing delivery authorization from the delivery request, covered actions, and any action that still needs explicit authorization> | User | Pending |
| Post-implementation delivery | Required after CODE_READY | Hard | <revalidated diff, checks, commit set/messages, push, MR source/target/title/body, and standing-authorization evidence> | Developer | Pending |
| MR assignee and initial reviewer | Required for MR creation | Hard | <authenticated GitLab account ID, exact authorization, both MR field values on post-create re-read; later user-directed reviewer change if any> | Developer/User | Pending |
| MR squash on merge | Required for MR creation and merge | Hard | <`squash: true` on post-create re-read, and squash used in the merge request> | Developer | Pending |
| Jira-only MR body and Jira MR-link comment | Required for MR creation | Hard, warning-first | <canonical Jira URL, one blank line, and the `Co-authored-by: Claude <noreply@anthropic.com>` trailer as entire initial MR body; canonical MR URL as both displayed text and destination of one explicit clickable hyperlink in one deduplicated Jira comment; comment-ID post-write re-read; no plain-text-only comment, Jira Web Link, remote link, development link, issue link, or field backlink> | Developer/User | Pending |
| Jira Done transition and atomic worklog after MR creation | Required | Hard for the transition only, warning-first | <CODE_READY, MR repository/source/target, verified Jira MR-link comment ID (never `Done` before it), pre-read status/raw and canonical Original Estimate/Time Spent/complete worklogs, expanded metadata, selected worklog basis and its duration evidence, mutation-boundary system timestamp command/stdout and strict-regex result, exact single-add transition payload, post-read Done/new-worklog duration equal to the selected basis/Time Spent/count delta, or rejection/uncertainty re-read with no retry> | Developer/User | Pending |
| Parent issue closure offer | <Required after the last Subtask of a Story or Task reaches Done/Not applicable> | Advisory, warning-first | <children and status categories, closure question/options/selection, selected Done transition and fields or kept-open outcome, post-read parent status> | User/Developer | Pending |
| gitStream AI review round | Required after MR creation | Hard, warning-first | <5-minute wait and optional second wait, AI-review items found, valid/not-valid classification per item, fix commit SHAs or rebuttals, reply note IDs with footer, resolved-thread re-read, trigger empty commit SHA when no fix, or review-not-arrived outcome> | Developer | Pending |
| Bug Ready-to-test Resolution and Reporter assignment | <Required when requested for Bug/Not applicable> | Hard, warning-first | <Bug verification, exact destination, allowed Resolution choices, selected Resolution, Reporter identity, resulting status/Resolution/assignee> | Developer/User | Pending |
| MR approval | Required before merge | Hard; not overridable | <at least one valid non-author approval for current MR SHA, plus current GitLab approval state satisfying repository rules even when the required count is zero> | Reviewer/Developer | Pending |
| Merge readiness | Required before merge | Hard; not overridable | <source, target, SHA, checks, and GitLab mergeability> | Developer | Pending |
| Stacked predecessor merge order | <Required for stacked/Not applicable> | Hard; not overridable | <ordered predecessor merge evidence, refreshed ancestry, final diff, and rerun checks> | Developer | Pending |
| Stacked MR target and retarget | <Required for stacked/Not applicable> | Hard; not overridable | <MR created against the predecessor working branch; after predecessor merge, MR retargeted to the Epic base and target verified by re-read> | Developer | Pending |
| Developer merge | Required after MR approval | Hard | <merge commit/result evidence> | Developer | Pending |

### Gate Overrides

- Override: <gate, warning, action, authorization evidence, scope, reason, residual risk, or none>

### Existing Git Baseline and Diff Boundary

- Repository: <absolute path>
- Initial branch and HEAD: <branch and SHA>
- Initial status: <status>
- Pre-existing paths: <staged, unstaged, and untracked paths>
- Session-owned backend paths/hunks: <scope>
- Session-owned frontend paths/hunks: <scope>

### Delivery Contract

- Epic base branch: <remote ref, SHA, repository, and Epic mapping source>
- Development base: <Epic base, or predecessor Jira key, remote branch, SHA, dependency evidence, and source>
- Working issue and source branch: <key and resolved branch>
- Work-activity context: <authenticated Jira account, current assignee, `date "+%Y-%m-%d"` result, verified In Progress/Start Date/Due Date, intended sprint and dates, and observation time>
- Branch ancestry: <Epic base -> ordered predecessor branches -> working issue evidence>
- Stacked review and merge order: <ordered Jira keys/MRs, user-owned review sequence, and merge prerequisites, or not applicable>
- Remote and GitLab project: <identity>
- MR target and title: <values>
- Initial MR body: <canonical absolute working Jira URL, one blank line, then `Co-authored-by: Claude <noreply@anthropic.com>` only>
- Jira MR-link comment: <canonical absolute MR URL as both hyperlink text and destination, duplicate preflight, comment ID/evidence, or pending>
- Naming username and commit prefix: <source and value>
- AI attribution state: <`Co-authored-by: Claude <noreply@anthropic.com>` trailer and per-commit verification evidence>

### Git Delivery Authorization

- Repository: <absolute path and GitLab project>
- Exact actions: <create branch, init commit, initial push, implementation commit, pre-MR empty commit, later push, create MR, add Jira MR-link comment, gitStream AI review round; list only authorized actions; merge authorization is governed separately>
- Pre-implementation branch/init-commit/initial-push authorization: <standing delivery authorization evidence from the current-session delivery request, or unresolved; required before source mutation>
- LinearB init commit: <working branch, first-ticket-owned-commit position, clean-index evidence, commit SHA and timestamp, or pending before IMPLEMENTING>
- LinearB observability: <published remote branch, remote SHA equal to init commit SHA, and observation time, or unresolved before IMPLEMENTING>
- Post-implementation authorization: <standing delivery authorization evidence covering the revalidated diff, implementation commit set/messages, pre-MR empty commit, push, MR actions/targets, and Jira MR-link comment; or the user's narrowing instruction and explicit authorization when the endpoint was narrowed>
- Pre-MR empty commit: <message, clean-index evidence, SHA, parent SHA, timestamp, identical-tree verification, and pushed source SHA; or existing-MR reuse evidence>
- Epic base branch: <remote ref and SHA>
- Development base: <exact remote ref and recorded SHA>
- Working source branch: <exact branch>
- Remote and MR target: <exact values>
- Diff boundary: <exact paths or reviewed diff identity>
- Authorized: no

### Post-implementation Delivery Checkpoint

- Revalidated uncommitted diff: <repositories, branches, paths/hunks, size, and identity>
- Verification evidence: <checks and results>
- Implementation commits: <exact paths per commit and messages>
- Pre-MR empty commit: <exact message and expected parent, or pending>
- Push and MR: <remote, source, target, title, Jira-only body, Jira MR-link comment, and secondary effects>
- Authorization: <standing delivery authorization, or the user's narrowing instruction and explicit authorization>
- Worklog basis: <automatic selection (Actual time or Estimate), reason, init commit SHA and timestamp, canonical Original Estimate or its absence, warning when applicable, or skip reason such as already Done or existing worklog>

### gitStream AI Review Round

- Waits: <MR creation time, first 5-minute wait end, optional second wait end>
- AI-review items: <discussion/note IDs, author account, summary or thread, point text>
- Classification: <valid or not valid per item, with reasoning>
- Fix commits: <SHAs, messages, pushed remote SHA, rerun checks, remeasured size, or none>
- Replies: <note IDs, footer verification>
- Resolution: <resolved discussion IDs verified by re-read; human threads left unchanged>
- Trigger empty commit: <SHA, identical-tree check, pushed remote SHA, or not needed because a fix commit was pushed>
- Outcome: <round completed, AI already commented LGTM (note ID; round ended with no further action), review not arrived, or paused step with reason>

### Verification

- Common checks: <commands and expected results>
- Backend checks: <commands, contracts, data/security evidence, or applicability>
- Frontend checks: <commands, UI states, viewports/browsers, accessibility, visual and privacy evidence, or applicability>
- Actual results: <update during execution>
- Activity traceability audit: <Jira/branch/intended-commit/MR correlation, sprint and status re-read, unobservable legitimate activity, corrections, or scoped overrides>

### MR Evidence and Final Handoff

- MR URL/IID: <verified value or unavailable>
- Verified source/target/title/description, squash setting, and assignee/reviewer account IDs: <evidence>
- Jira MR-link comment: <exact MR URL as both hyperlink text and destination, duplicate preflight, verified comment evidence, or deferred owner>
- Jira Done evidence: <issue key; pre-read status/raw timeoriginalestimate/timetracking.originalEstimate/Time Spent/complete worklog list and count; expanded transition metadata; selected worklog basis; canonical-duration equivalence or actual-duration commands, stdout, and computed seconds; exact mutation-boundary `date '+%Y-%m-%dT%H:%M:%S.000%z'` stdout and strict-regex result; exact transition and single atomic worklog decision; rejection/uncertainty re-read and no-retry decision when applicable; resulting Done/new-worklog duration in seconds/Time Spent/worklog count and delta/observation time; deferred owner; or not applicable>
- Bug Ready-to-test evidence: <issue key/type, transition, selected Resolution, Reporter, resulting status/Resolution/assignee, observation time, or not applicable>
- Observable pipeline/check state: <state and observation time>
- MR approval: <valid non-author approver, approved MR SHA, current platform-required approval state, applicable repository rule, and observation time>
- Merge evidence: <squashed merge result, resulting SHA, and observation time, or pending>
- Risks and remaining owner: <details>
```

## Gate rules

Apply the entrypoint's mandatory `Question Routing` to every unresolved user-owned decision, exact-value selection, confirmation, approval, authorization, override, risk acceptance, or retry. Record the routed question, its numbered options, and the user's exact selection as decision or authorization evidence; never collect it through a prose question the user must answer by typing.

Use `Required`, `Not applicable`, or `Deferred` for applicability; every non-required entry needs its reason or resume checkpoint and owner. Use only `Pending`, `Passed`, `Failed`, `Overridden`, `Deferred`, or `Not applicable` for state.

Classify skill-defined gates from higher-priority instructions, core policy, applicable domain policies, Jira acceptance, and repository rules. Handwritten/non-generated lines include every line authored or materially edited by the implementing agent and must remain at or below the effective maximum. The pre-code and actual handwritten/non-generated size gates are non-overridable. When verified deterministic generated artifacts make only the total size exceed the maximum, keep the handwritten/non-generated size gate `Passed` and pass the separate generated-artifact exception-evidence gate; never classify agent-authored lines as generated merely because an agent created them. Every other `Hard` failure pauses only the dependent action until it passes or the user validly overrides it after warning. An override records the failed gate, missing evidence, affected action, warning, explicit risk acceptance and authorization, exact repository/state/target/scope, reason, and residual risk, and expires when relevant state changes. Mark an overridden gate `Overridden`, never `Passed`, and never describe missing evidence as verified.

If a failed gate leaves no executable value, the user must supply or explicitly select an exact value as part of the override. Risk acceptance alone does not authorize an unspecified Git mutation or let the agent guess a repository, issue, mode, path boundary, branch, remote, or MR target. Higher-priority instructions and safety constraints remain controlling and are not workflow gates.

Mode and path classification should be evidence-backed before `/plan` or mutation. If evidence is incomplete, pause and recommend the classification; continue only when the user explicitly authorizes an exact mode and path scope under a recorded override. In `mixed` mode, both domain policies apply to their classified paths and the union of applicable gates must pass or be individually overridden. Never downgrade `mixed` merely because one side has fewer changed lines.

Before source mutation, execute the bounded automatic Jira work-start procedure from [core-policy.md](core-policy.md), then require current Jira evidence for authenticated-Developer assignment, a truthful `In Progress`-type state, verified Start Date and Due Date, and exact intended sprint membership when sprint delivery applies. Each is warning-first and user-overridable: pause dependent implementation, state the observed mismatch and reporting risk, recommend the exact Jira correction, and continue only under an exact scoped override. A gate override never authorizes assignment, sprint, or any Jira mutation beyond the bounded automatic operations. After the init commit, publish the working branch and push the init commit to the verified remote, then verify the remote SHA. Local-only evidence cannot satisfy or override this pre-implementation gate. Never delay truthful completion or create artificial delivery objects to improve a metric.

The post-completion bug Subtask and Epic-base prerequisites use the warning-and-override procedure in [core-policy.md](core-policy.md). Resolve the development base independently: default to the Epic base, or use the verified predecessor working branch when the user elects to continue with the next ticket or phase before the predecessor MR merges, in which case stacking is mandatory and the MR targets the predecessor branch until it is retargeted to the Epic base. A stacked contract must record the complete ordered dependency chain, fixed predecessor SHA used for branch creation, user-owned review order, and non-overridable predecessor-merge prerequisites. Before plan approval or source mutation, require the PR-size section to identify expected touchpoints, measurement method, effective maximum, supported total and separated estimates, exact line classifications, functional Jira Subtask recommendations for any handwritten/non-generated excess, and complete generated-artifact evidence when generated output is expected to make the total exceed the maximum. For a stacked ticket, apply the assessment to its incremental diff from the development base, disclose the cumulative Epic-target diff, and require a final Epic-target measurement after predecessors merge. If the estimate, split assessment, or required generated-artifact evidence is unresolved, keep the workflow before `PLAN_APPROVED` and do not mutate source. Plan phases do not replace the requirement for a separately traceable Jira slice, branch, and PR. Except for the exact bounded automatic start and completion operations authorized by a delivery request under [core-policy.md](core-policy.md), Jira creation, editing, or status transition requires exact authorization through `/interact-with-jira`, followed by relationship or resulting-status verification as applicable. Git authorization is valid only when every operational field is exact and the standing delivery authorization from the current-session delivery request, or an explicit user authorization, covers the action; plan approval or generic risk acceptance alone is insufficient. Set `Authorized: yes` once the operational fields are exact and that authorization is recorded. Working-branch creation, init-commit, and initial-push authorization must be resolved before entering `IMPLEMENTING`. After creating or verifying the working branch, require a clean index, create the LinearB init commit, publish the branch, push the commit, and verify the remote SHA before any source mutation; record the SHA, timestamp, remote, and observation. Keep implementation changes uncommitted through verification. Implementation commits, later pushes, and MR creation happen only after `CODE_READY`.

Before creating any Jira work item, require the complete new-ticket contract from [core-policy.md](core-policy.md). The agent must produce and justify an estimate no greater than 3 hours, verify the Jira field and unit, and propose further functional Subtasks for work above that limit. The current authenticated Jira identity must be verified and used as assignee. A new Task, Story, or Bug must be added to the board's current active sprint. Creation authorization must cover the exact Vietnamese title/body, issue type and hierarchy, estimate, assignee, and current active sprint for Task, Story, or Bug; after creation, re-read every field and keep the gate failed if Jira omitted, normalized, or rejected any required value.

At `CODE_READY`, record the revalidated implementation diff, commit set, push, and MR details. The initial MR body must use only the canonical Jira URL followed by one blank line and the `Co-authored-by: Claude <noreply@anthropic.com>` trailer and the delivery must include the one-comment Jira backlink operation. Select the worklog basis automatically under [core-policy.md](core-policy.md) and record it. Then continue without asking the user, under the standing delivery authorization, through commits, push, MR creation, the Jira MR-link comment, Jira completion, and the single gitStream AI review round. Pause only a dependent action whose gate fails or whose state drifted, or when the user narrowed the endpoint.

## State updates

Use and evidence these transitions:

`MODE_UNRESOLVED` -> `MODE_RESOLVED` -> `JIRA_RESOLVED` -> `EPIC_BASE_RESOLVED` -> `PLAN_APPROVED` -> `IMPLEMENTING` -> `CODE_READY` -> `MR_PREPARED` -> `MR_READY` -> `MERGED`

- Enter `MODE_RESOLVED` after mode and path classification pass or receive an exact scoped override.
- Enter `JIRA_RESOLVED` after Jira identity, ancestry, applicable acceptance status, and any post-completion Subtask gate each pass or receive a scoped override.
- Enter `EPIC_BASE_RESOLVED` after the Epic-base gate passes or the user authorizes an exact fallback under a scoped override, and the separate development base plus any stacked ancestry are resolved.
- Enter `PLAN_APPROVED` only with an approved plan, complete contract, a compliant non-overridable handwritten/non-generated pre-code estimate for every planned Jira slice, and either total-size compliance or a supported generated-artifact exception.
- Enter `IMPLEMENTING` after the current Jira slice's handwritten/non-generated pre-code size assessment passes and any required generated-artifact evidence is supported, authenticated-Developer assignment, truthful work-start status, applicable sprint alignment, and other source-mutation gates pass or receive scoped overrides, and, for Git-backed implementation, exact working-branch creation, init-commit, and initial-push authorization are recorded; the required LinearB init commit exists on each affected working branch with its SHA and timestamp captured; and the published remote branch is verified at that exact SHA.
- Enter `CODE_READY` after the uncommitted ticket-owned implementation diff from the resolved development base is measured, its handwritten/non-generated size gate passes, any total excess is covered solely by a revalidated generated-artifact exception, the cumulative Epic-target diff is recorded for a stacked ticket, the final activity traceability audit passes or receives an allowed scoped override, and applicable acceptance criteria and common plus domain checks pass or receive allowed scoped overrides. Continue directly into post-implementation delivery under the standing delivery authorization.
- After `CODE_READY`, once the authorized MR exists with the expected repository, source, target, assignee, and initial reviewer, immediately execute the bounded Jira completion procedure from [core-policy.md](core-policy.md). Pre-read status, raw `timeoriginalestimate`, `timetracking.originalEstimate`, Time Spent, the complete worklog list/count, and expanded transition metadata. When the issue is not `Done` and has no worklog, apply the recorded worklog basis: for Estimate verify a canonical duration against the positive raw seconds, and for Actual time compute the whole-minute duration from the init commit as core policy defines; immediately before the transition tool call run exactly `date '+%Y-%m-%dT%H:%M:%S.000%z'` and validate its stdout against `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}[+-]\d{4}$`. If validation fails, stop before mutation and regenerate with that command. Send exactly one `worklog` `add` using `timeSpent` plus the validated `started` within the first `Done` transition request. A colonized offset such as `+07:00`, missing milliseconds, or a context-derived/model-created timestamp is forbidden. Never send both duration forms, write aggregate `timespent`, use a standalone worklog call, or first try without the worklog. After rejection or uncertainty, re-read status, Time Spent, and complete worklogs before anything else; never automatically retry or switch variants without new user authorization. Verify final `Done`, a count increase of exactly one, new-worklog duration equal to the selected basis duration in seconds, and Time Spent reflecting it. This does not require pipeline results, approval, mergeability, `MR_READY`, or merge evidence. If unavailable or unverifiable, defer only the Jira completion action with an owner and resume condition; do not duplicate a possibly applied worklog or block the independent review-and-merge path.
- After the MR is created and the Jira completion procedure has finished or been deferred, run the single gitStream AI review round from [core-policy.md](core-policy.md). It does not change the delivery state. A fix or trigger commit changes the MR head SHA, so revalidate approval, checks, and mergeability against the new SHA before merge.
- Enter `MERGED` only after verifying at least one valid non-author approval for the exact current MR SHA and satisfaction of current platform-required approval rules, even when GitLab requires zero approvals; do not add an approver-role, branch-owner, or separate confirmation gate. In every case verify the unchanged expected source and target, current MR SHA, required pipeline/check results, GitLab mergeability, explicit merge authorization, and successful Developer-performed merge. For a stacked ticket, first verify every predecessor merged into the Epic branch in order, refresh ancestry, update or rebase when repository policy requires, confirm the final Epic-target diff contains only the ticket-owned scope, passes the handwritten/non-generated size gate, and has a revalidated generated-artifact exception for any total excess, then rerun affected checks.
- Use `WAITING_EXTERNAL` when external credentials, permissions, approval, required evidence, tools, or systems prevent the next step. Record prior state, operation, owner, resume condition, and next check.
- Resume only after revalidating stale evidence, mode/path classification, overrides, and authorization.

When `/execute` owns execution, use its technical `Status: Blocked` only when the same condition meets that skill's blocker definition. Otherwise retain the truthful delivery state and resume checkpoint.

Apply the outcome mapping in [Composition and resume](composition-and-resume.md): technical implementation completion, Jira Done, or a workflow-mode exit is never evidence of delivery merge completion. Preserve the actual delivery state, remaining gate owner, and resume condition at a pause or external wait.

## Readiness definitions

`MR_PREPARED` requires every applicable gate to be `Passed`, `Overridden`, or truthfully `Not applicable`; both handwritten/non-generated size gates must be `Passed`, and any total excess must have its separate generated-artifact exception-evidence gate passed with separated measurements and review guidance; exact intended working source and MR target; completed implementation; reviewed session diff; and an English proposed handoff. Every override must remain visible with its missing evidence and residual risk. Use this state when an external condition prevents authorized branch creation, push, or MR creation.

`MR_READY` additionally requires an authorized push; an existing MR in the exact GitLab repository with the exact source and expected target (the Epic base, or the immediate predecessor branch for a stacked ticket whose predecessor is unmerged); an initial MR body consisting only of the canonical Jira URL, one blank line, and the `Co-authored-by: Claude <noreply@anthropic.com>` trailer; a verified authenticated GitLab account assigned as MR assignee and initial reviewer at creation, with any later user-directed reviewer replacement verified; squash-on-merge enabled and verified on re-read; and exactly one verified Jira comment rendered as one clickable hyperlink with no other visible content, unless an identical pre-existing clickable comment was reused. The hyperlink's displayed text and destination must both equal the canonical MR URL; a plain-text-only URL that merely depends on Jira auto-linking does not satisfy this requirement. A Jira Web Link, remote link, development link, issue link, or field containing the MR URL also does not satisfy this requirement and must not be created or updated for the backlink. Ignore later AI-review additions when validating the initial body contract. Ancestry, title, and observable checks must pass or have recorded overrides. A stacked MR may be `MR_READY` while predecessors remain open when its dependency chain, incremental and cumulative diffs, disclosure, and review order are recorded outside the Jira-only MR body; it is not merge-ready until the non-overridable predecessor merge-order gate passes. Missing evidence is never verified by override; an unauthorized, uncreated, or repository/target-ambiguous MR is never `MR_READY` because the required action itself is not exactly defined or authorized. An exactly authorized Jira `Done` or `Ready to test` transition may already have occurred after `CODE_READY` and verified MR creation; its outcome is recorded separately and does not depend on this readiness state or merge.

`MERGED` additionally requires at least one valid non-author approval for the exact current MR SHA and satisfaction of current platform-required approval rules, even when GitLab requires zero approvals. It does not require proving an approver role or target-branch ownership. It always requires current required checks, a mergeable GitLab state, an unchanged expected source and target, explicit merge authorization, and evidence that the Developer's merge completed successfully. A stacked ticket additionally requires ordered predecessor merge evidence, a verified retarget of its MR to the Epic base, refreshed ancestry, a clean ticket-owned final Epic-target diff and size result, and rerun affected checks. MR approval, predecessor merge order, and merge-readiness gates are not overridable. Never self-approve, enable auto-merge, bypass controls, or merge ahead of a predecessor.

## Handoff format

Report in English:

1. Final workflow state and truthful reason
2. Delivery mode, per-domain paths, and classification evidence
3. Jira, acceptance/design, profile, Git baseline, authorization, and MR evidence
4. Implementation summary and exact session diff boundary
5. Common, backend, and frontend checks with results, exceptions, and residual risks
6. Preserved unrelated changes
7. MR approval and Developer merge evidence, or the exact owner and resume condition when waiting
8. Next owner and actions, stopping before deployment or release
