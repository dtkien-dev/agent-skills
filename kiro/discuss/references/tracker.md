# Discuss Record Bundle Reference

Read this reference completely before creating, explicitly continuing, persisting, or handing off a discussion record bundle.

## Bundle Requirement

Use a version 4 Markdown bundle, never a single tracker file. At entry, before any directory change, capture the `session anchor` as an absolute path: the directory where the user opened the session: Kiro's `[PROJECT]` active project directory for a dashboard session, the opened workspace folder in Kiro IDE, or the launch directory in Kiro CLI. If that location cannot be determined, ask for it; this is not a storage-choice question. The shell's current directory, a Git root, and a repository nested under the anchor never replace the anchor, even when the anchor is not a Git repository. Resolve every relative destination against the session anchor, never place a new bundle in a repository found under the anchor, and never ask a storage-choice question. A repository doc or a path you chose yourself does not change the destination, even when you passed it to this skill.

- On every new `$discuss` invocation, create `./discussion/YYYY-MM-DD-no<N>-<slug>/` by default, including when the request supplies, links, or mentions an existing bundle.
- Adopt and update an existing directory or its `index.md` only when the user explicitly asks to continue, resume, or update that specific bundle. A supplied bundle without that continuation instruction is read-only source context for the newly created bundle and must not be modified. Other file paths are invalid record destinations.
- Use lowercase ASCII slugs. Number new bundles independently within `./discussion/` for each calendar date: inspect sibling directory names matching that date's `YYYY-MM-DD-no<N>-*` form, take the greatest positive integer `N`, and use `N + 1`; start at `no1` when none match. Ignore legacy names and malformed or non-positive sequence values, and never reuse a missing lower number.
- Reserve the selected directory with an atomic create (`write` tool's `create` command against a path that does not yet exist). If it already exists because another writer won the race, recompute from the current siblings and retry with the next sequence number. The sequence belongs only to the containing `discussion/` directory and is independent of the sequence under `plans/`.
- Create missing ancestors automatically. Reject Git metadata locations, path traversal, and symlinks that escape the bundle.
- Freeze the canonical bundle root for the mode lifetime. Tell the user that root and the resume prompt `Use $discuss and continue the record bundle at <root>`.

Create these files initially:

```text
<bundle>/
├── index.md
├── context.md
├── decisions.md
├── actions.md
└── evidence.md
```

`index.md` is the control plane. Its manifest lists every bundle-owned Markdown path, beginning with `index.md`. `context.md` holds goal, scope, current state, source-of-truth evidence, baseline, preservation requirements, risks, and constraints. `decisions.md` holds assumptions, decisions, requirements, and open questions. `actions.md` holds scoped-action authorization and results. `evidence.md` holds the log, handoff evidence, amendments, commit records, and execute action markers.

A Direct Execute Handoff may add `plan.md`, `verification.md`, and `phases/P<NN>-<slug>.md`. Add new paths to the manifest in the same coordinated update.

## Index Contract

Use this shape in `index.md`:

```markdown
# Discussion Record

<!-- workflow-record version:4 kind:discuss tracker-id:<stable ID> -->

Tracker ID: <stable non-secret ID>
Created: <timestamp and timezone>
Last updated: <timestamp and timezone>
Mode: $discuss
Mode status: <Active | Awaiting decision | Paused | Exited>
Execution readiness: <Not ready | Ready>
Execute mode: <Inactive | Ready | Active | Exited>
Resume instruction: Invoke $discuss on <canonical bundle root> (tracker <tracker ID>), read index.md and the manifest files required by the current state, and continue this exact bundle before substantive work.
Workspace: <session anchor>
Repository: <root, branch, commit>
Mutation boundary: <current boundary>
Active action: <ID and status, or None>

<!-- workflow-active-snapshot:start version:2 -->
## Active Snapshot

Profile: <Lightweight | Durable | Audited>
Required references: <references/tracker.md[, references/response-workflow.md][, references/actions.md]>
Goal: <current goal>
Current state: <current state>
Accepted decisions: <IDs or None>
Open items: <IDs or None>
Next safe action: <one exact action>
<!-- workflow-active-snapshot:end -->

## Resume Checkpoint

- Last completed:
- Current work:
- Blocking decision or dependency:
- Next safe action:
- Deferred work:
- Authorization record:
- Revalidation required:

<!-- workflow-manifest:start -->
index.md
context.md
decisions.md
actions.md
evidence.md
<!-- workflow-manifest:end -->
```

Every declared path must be a relative `.md` path inside the bundle, unique, non-symlinked, and readable. Do not keep record content in undeclared files.

## Persistence and Rereading

- A snapshot reread covers the delimited Active Snapshot in `index.md`; a complete record reread covers `index.md` and every manifest file.
- Apply the entrypoint's coordinated record update contract. Include new Markdown paths in the manifest and verify tracker identity, state, phase links, and evidence markers before completing the update.
- Persist the current checkpoint after material changes. An unchanged turn needs no artificial rewrite.
- Optionally mirror the canonical bundle root and tracker ID into this session's `session_ledger_record` (`goal`, `next`, `artifacts.bundle_root`) so a mid-compaction wake has a fast pointer back to the bundle before it is reread in full. The ledger is a pointer, never a substitute for reading the bundle.

If persistence fails, do not present unsaved conclusions as durable state. Report the failed files and stop before further substantive work.

## Cross-Session Handoff

Cross-session continuation requires an explicit instruction to continue, resume, or update the supplied bundle. When that intent is explicit, canonicalize the supplied directory or `index.md`, read the complete bundle, validate its identity and manifest, restore the Active Snapshot and Resume Checkpoint, then compare recorded repository/external revisions with live state when they matter. If the user only supplies or mentions the bundle, create a new bundle and use the old one read-only when relevant. Earlier-session mutation authorization is historical context, never current permission.

If two bundles claim the same tracker ID or the lineage is ambiguous, preserve both, record the conflict, and apply the Immediate Decision Gate.

## Transition Gate

When discussion is settled and the user has not already chosen a transition, persist the state and ask the user to choose through the surface's interactive mechanism under `Question Style` — `ask_question` on a Kiro Crew dashboard session (ending the turn in the same step), the blocking `AskUserQuestion` card in Kiro IDE or Kiro CLI, or a trailing `[OPTIONS: ...]` line where neither exists. The following numbered choices are record content, not a chat substitute for the interactive question:

1. `$plan` — close this bundle and create a separate plan bundle linked back to it.
2. `$execute` — make this same bundle execution-ready and let execute adopt it.

For `$plan`, set `Mode status: Exited`, record the transition in `evidence.md`, verify the complete saved update, and hand off to `$plan`. `$plan` creates a distinct bundle under its own saving rules.

For a source-code implementation handoff, first complete `Source-Code Approval and Execute Handoff` in `references/actions.md`. Record the presented proposal and the user's affirmative response to the explicit execute-and-implement permission question in `decisions.md` and `evidence.md`. Initial implementation wording or architecture selections alone never satisfy this gate. A declined, dismissed, or unanswered question leaves discuss active; no source mutation is allowed. A read-only execute adoption does not grant implementation permission.

For direct `$execute`, require concrete goal/scope/requirements/constraints, no blocking question, verified baseline and preservation criteria, an executable plan, verification, and initialized evidence/handoff state. Add:

- `plan.md` with the execution strategy, dependency graph, waves, and links to phase files.
- One self-contained `phases/P<NN>-<slug>.md` for each declared phase.
- `verification.md` with phase, integration, regression, and final checks. Always end it with the final-check item `[ ] kiro-simplify pass on the complete current-session change scope` for execute's required simplify pass.

Then atomically persist in the bundle:

```markdown
Mode status: Exited
Status: Approved for execution
Execution readiness: Ready
Execute mode: Ready
Resume instruction: Invoke $execute on <canonical bundle root> (tracker <tracker ID>), read index.md and every manifest file, keep this exact bundle as the execution source of truth, and continue updating it until explicit exit.
```

Set the profile to `Durable` unless already `Audited`, keep the current discuss Required references until the handoff is durable, and update and verify the checkpoint and evidence log. Then follow execute's `Active-Session Handoff` intake on the same bundle, replacing Required references in a coordinated execute update. Do not ask for execution confirmation again after the user affirmatively answered the combined execute-and-implement permission question. Preserve that bounded authorization and any explicit Git/external restrictions in execute intake. A transition requested only for read-only adoption does not authorize implementation.

## Authority and Evidence

The bundle is authoritative for recorded discussion state, not for live repository, ticket, API, database, or external-system behavior. In `context.md`, classify material claims as verified, user-reported, inferred, proposed, or unknown and include exact locators, revisions or observation times, conflicts, and revalidation conditions. Higher-priority instructions (this agent's own system prompt, safety guardrails, git-push protections) and current live state override stale bundle content.

Use stable decision and question IDs. Preserve superseded history without leaving contradictory entries active. Do not store transcripts, hidden reasoning, secrets, unrelated chat, or raw implementation output. Never store credential values (API keys, tokens, passwords) in any bundle file even when the user pastes them into chat — reference them by name only.

## Repository Ignore Rule

Decide this from the bundle's location only: when the session anchor is outside every Git worktree, make no ignore edit, including in repositories nested under the anchor. When the bundle is inside a Git worktree, idempotently add one root-anchored trailing-slash rule for the bundle's containing tracker directory, normally `/discussion/`. Preserve existing `.gitignore` content and ordering, never alter the index, and verify the bundle is ignored. If the directory contains unrelated untracked files, warn that they are also ignored. If ignore maintenance fails, retain the selected bundle and report the limitation.
