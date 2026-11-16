# Composition and Resume

Read before combining delivery with discuss, plan, or execute, handing off its record, or resuming after compaction or a new session. This reference belongs only to deliver-jira-change; generic workflow skills and hooks need no delivery dependency.

## Responsibility and Precedence

Discuss, plan, and execute manage conversation, record persistence, mutation boundaries, and technical execution. Deliver Jira Change owns the applicable team delivery requirements: Jira traceability, branch topology, Git authorization, commit cadence, PR size, domain verification, evidence, review ownership, and merge readiness.

The entrypoint's `Question Routing` remains mandatory in standalone and composed flows. A host workflow may further restrict question sequencing and persistence; use its compatible question contract when present, but never weaken the requirement to route the question through the active Kiro surface's interactive selection mechanism or duplicate its question and options in chat text. Reuse exact authorization that remains valid under both contracts instead of asking again. Any new, changed, or retry authorization must go through `Question Routing`.

Apply the precedence and permitted override rules in core policy. General workflow defaults cannot silently waive a specific delivery requirement. A discussion action or execute action-open is bookkeeping, not approval of a gate. Passing a gate does not authorize mutation while the surrounding workflow is read-only. Both boundaries must permit the action; resolve a real conflict before the dependent action rather than choosing whichever instruction permits more work.

Execute's `Dedicated Worktree` gate is never relaxed by delivery; branch creation and the init commit happen in that worktree, and post-merge cleanup removes it.

The delivery commit boundary overrides generic incremental-commit cadence. Retain exact pre-source working-branch, LinearB init-commit, and initial-push authorization; create the first-ticket-owned empty init commit before source edits; and satisfy its clean-index, naming, remote publication, and remote-SHA verification requirements. Keep implementation changes uncommitted through verification and until `CODE_READY`, then continue under the standing delivery authorization defined in core policy through the reviewed implementation commit set, required pre-MR empty commit, later push, MR creation, and the gitStream AI review round, without a separate confirmation. Actions outside that standing authorization still need their own exact authorization.

## Bind Delivery Policy to the Existing Record

As soon as a delivery record is established, populate the Delivery Policy Binding and Resume section of the workflow contract. Identify this skill, required policy files, resolved domain, affected repositories/paths, profile sources, agreed endpoint, and their source revisions or content fingerprints. Record exact locators rather than copying whole policies or secrets into the bundle.

For a version 4 bundle, keep ownership clear:

| File | delivery content |
| --- | --- |
| `context.md` | Policy binding and source locators; repository/profile and domain boundaries. Link the authoritative contract. |
| `plan.md` | Complete Delivery Workflow Contract and agreed delivery endpoint. In a discussion bundle without plan.md, keep the contract in context.md until a valid handoff adds plan.md, then move it and retain a link. |
| `decisions.md` | User decisions and override records, linked from the corresponding contract gates. |
| `verification.md` | Applicable common/domain checks and results, linked from the contract. Before this file exists in discuss, retain evidence in its existing manifest files. |
| `evidence.md` | Authorization sources, gate observations, commit/MR evidence, handoffs, policy reloads, and remaining owners. |
| Phase files | Executable tasks and acceptance gates for the agreed delivery scope, with links to delivery gates. |
| `index.md` | A short Active Snapshot reminder that delivery policy applies, the contract locator, and a delivery-aware Resume instruction alongside the host workflow's required instruction. |

Use host write transactions and manifest rules when adding or moving content. Keep exactly one authoritative contract; links in other files are navigation, not competing copies. If discuss transitions to a separate plan bundle, carry the policy binding and contract into the destination and mark the source's handoff to that exact destination. Direct discuss-to-execute retains the same bundle. Do not manufacture execute readiness while delivery planning gates remain unresolved.

Keep the host's `Required references` field and rules-sync arguments within its supported reference set. Put delivery policy locators in the binding and resume instruction instead; do not inject team paths into a generic hook allowlist. The hook can enforce record/action bookkeeping, but cannot prove that delivery policies were read or that Jira, GitLab, and domain gates are satisfied. The executing agent must verify those conditions from evidence.

Without a host workflow, retain the same policy binding and contract in the task's existing approved execution record. An explicitly accepted no-plan exception continues under the entrypoint's existing rules; it does not authorize creating a second lifecycle tracker or dropping delivery gates. If the user explicitly excludes delivery, do not reactivate it merely because an old record mentions it; record the scope change when needed and do not claim team delivery completion.

## Multi-ticket planning

When delivery is combined with `$plan` (or an execution-ready discuss record) whose scope holds several Jira tickets, plan every ticket in that scope in the same bundle before approval. Give each ticket its own phase with its own Delivery Workflow Contract entries: mode and affected paths, Epic base and development base (stacked on the predecessor's working branch when it depends on an unmerged ticket), PR-size estimate, Jira gates, verification, and MR target. A ticket blocked on an external answer still gets a complete phase with an explicit blocking gate. Ask the user only for execution order or genuinely unresolved decisions; never ask which single ticket to plan, and never approve or hand off a plan that covers only part of the ticket scope unless the user explicitly excluded the remaining tickets. Each `$execute` delivery run then takes exactly one ticket's phase through the one-ticket workflow.

## Resume and Policy Drift

On a handoff, new session, compaction, or material policy/scope change:

1. Read the host record's required scope and locate the delivery binding before dependent planning, implementation, or delivery actions. Treat the recorded delivery scope as an instruction to restore the delivery policies for that task; the user need not repeat the skill name every turn.
2. Resolve the installed deliver-jira-change directory on the current machine. Read its complete entrypoint, this reference, core policy, repository-profile reference, workflow contract, and the applicable domain policy or both for mixed. Follow the entrypoint's other mandatory reads. A path recorded on another machine is a locator to reconcile, not permission to skip a missing policy.
3. Compare live policy/profile sources with the recorded revisions or fingerprints. Inspect material differences, update source locators and affected gates, and resolve outcome/authority conflicts before dependent work. Do not require identical absolute paths across machines or silently replace a team policy with generic defaults. If the required policy cannot be obtained, report the missing source and pause dependent delivery work.
4. Revalidate relevant repository identity, branch/HEAD/diff, Jira relationships, domain classification, overrides, and MR evidence. Never treat recorded observations as fresh approval, pipeline, or merge evidence.
5. Reconcile authorization action by action under the unchanged core policy. An existing exact authorization covering the action in this session needs no duplicate confirmation after compaction or a mode handoff. Compaction does not itself start a new session. In a genuinely new session, the standing delivery authorization comes only from a delivery request made in that session; older evidence alone does not satisfy it. Do not extend authorization to new repositories, paths, actions, or targets. Post-implementation commits, later pushes, and MR creation must still match the revalidated `CODE_READY` record.
6. Record the reload checkpoint, drift findings, surviving authority, unresolved gates, and next safe action. Continue independent authorized read-only work where useful; do not perform the dependent mutation until both delivery and host boundaries allow it.

For an in-progress Jira completion checkpoint, restore the exact pre-read and mutation evidence before selecting the next action. If the recorded transition result was rejected or uncertain, first re-read status, Time Spent, and the complete worklog list, then stop automatic mutation: do not retry or switch from the recorded `timeSpent` plus `started` payload, even when the re-read shows no side effects; require new user authorization for any retry. A recorded `started` is evidence only and must never be reused for a new attempt. For every newly authorized attempt, obtain a fresh timestamp immediately before mutation with exactly `date '+%Y-%m-%dT%H:%M:%S.000%z'`, validate the strict Jira format required by core policy, and never reconstruct it from model context during resume. Restore the recorded `Worklog basis`; for Actual time, recompute the duration from the init commit for every newly authorized attempt and never reuse a recorded duration.

After an ordinary prompt within unchanged context, reuse the loaded policies and revalidate only evidence affected by drift. Do not reread the whole policy set or repeat authorization questions on every tool call. After a policy reload, check the actual delivery contract rather than relying solely on a generic mode-restoration message.

## Delivery Outcome and Pause

Keep Delivery Workflow State separate from the host's implementation Status and active/paused mode. The default delivery endpoint remains MERGED, unless the user explicitly narrows it; available authorization limits actions but does not silently redefine the endpoint as completed.

| Situation | Record and report |
| --- | --- |
| Code accepted, remaining delivery actions can proceed | CODE_READY with technical checks; continue authorized delivery work. Do not claim the full delivery task is complete. |
| Push/MR/platform approval or another external prerequisite is unavailable | Record WAITING_EXTERNAL, last achieved state, exact operation, owner, and resume condition. Use the host's Blocked status only when its blocker definition is met. |
| MR exists but non-author approval, platform-required approval, or merge prerequisites are pending | Retain verified MR_READY evidence and record the external wait. Do not add a separate approver-role gate. Jira Done and MR_READY are not MERGED. |
| User explicitly requested only preparation or another limited endpoint | Complete only that agreed scope and report its actual delivery state plus remaining delivery owner; do not label it MERGED. |
| User pauses, cancels, or exits | Honor the stop immediately, preserve the last achieved delivery state and unfinished gates, and apply the host's pause/exit procedure. Do not commit, push, create an MR, or merge to satisfy a completion gate. |
| Merge succeeded and current evidence verifies it | Record MERGED with valid non-author approval and platform-required approval evidence, source/target, checks, merge result, and remaining non-delivery ownership. Stop before deployment or release. |

On completion or handoff, include the exact record path, delivery state, agreed endpoint, evidence limitations, remaining gate owner, and resume condition. Resume prompts must restore delivery policies as well as the host workflow; they must not direct execute to treat technical completion as team delivery completion.
