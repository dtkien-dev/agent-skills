# Plan Record Bundle Reference

Read this reference completely before creating, updating, approving, or handing off a plan bundle.

## Saving Rules

Use a version 4 Markdown bundle. Never create a single plan file and never ask about storage.

- At entry, before any directory change, capture the `session anchor` as an absolute path: the directory where the user opened Claude Code (the session's primary working directory at session start). For Claude Desktop (`CLAUDE_CODE_ENTRYPOINT` is `claude-desktop`, `claude-desktop-3p`, or `local-agent`), use the project folder selected for the session; when the primary working directory is a session worktree at `<project>/.claude/worktrees/<name>`, the anchor is `<project>`. If that location cannot be determined, ask for it; this is not a storage-choice question. The shell's current directory, a Git root, and a repository nested under the anchor never replace the anchor, even when the anchor is not a Git repository.
- With no destination, create `./plans/YYYY-MM-DD-no<N>-<slug>/` relative to the session anchor. Never place the bundle in a repository found under the anchor.
- Treat a directory or its `index.md` as a bundle destination only when the user explicitly names it. A repository doc or a path you chose yourself is not a destination, even when you passed it to this skill. Reject other file destinations.
- Use lowercase ASCII slugs. Number new bundles independently within `./plans/` for each calendar date: inspect sibling directory names matching that date's `YYYY-MM-DD-no<N>-*` form, take the greatest positive integer `N`, and use `N + 1`; start at `no1` when none match. Ignore legacy names and malformed or non-positive sequence values, and never reuse a missing lower number.
- Reserve the selected directory with an atomic create (`mkdir` without `-p` through Bash against a not-yet-existing path, which fails if it already exists). If it already exists because another writer won the race, recompute from the current siblings and retry with the next sequence number. The sequence belongs only to the containing `plans/` directory and is independent of the sequence under `discussion/`.
- Create missing ancestors automatically, reject Git metadata locations and escaping symlinks, then freeze the canonical bundle root.
- When entered from `/discuss`, create a separate plan bundle and record the source discussion bundle in `context.md` and `evidence.md`.
- Tell the user `Use /plan and continue the draft bundle at <root>`; after approval use `Use /execute and read the plan bundle at <root>`.

Create this base layout:

```text
<bundle>/
├── index.md
├── context.md
├── decisions.md
├── plan.md
├── verification.md
├── evidence.md
└── phases/
    └── P<NN>-<slug>.md
```

`phases/` may be empty only for a genuinely small linear plan. Every phase declared in `plan.md` must have exactly one self-contained phase file, and every phase file must be declared in both the plan table and manifest.

## Index Template

```markdown
# Plan Record: <name>

<!-- workflow-record version:4 kind:plan tracker-id:<stable ID> -->

Tracker ID: <stable non-secret ID>
Created: <timestamp and timezone>
Last updated: <timestamp and timezone>
Status: <Draft planning discussion | Approved plan, not yet implemented | In progress | Implemented | Blocked | Paused>
Plan mode: <Active | Exited>
Execution readiness: <Not ready | Ready>
Execute mode: <Inactive | Ready | Active | Exited>
Resume instruction: <mode-appropriate instruction containing the canonical bundle root and tracker ID>
Workspace: <session anchor>
Repository: <root, branch, commit>
Active action: <ID and status, or None>

<!-- workflow-active-snapshot:start version:2 -->
## Active Snapshot

Profile: <Lightweight | Durable | Audited>
Required references: <references/plan-record.md[, references/planning-workflow.md][, references/phase-planning.md]>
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
- Deferred work (only items the user explicitly excluded or postponed):
- Revalidation required:

<!-- workflow-manifest:start -->
index.md
context.md
decisions.md
plan.md
verification.md
evidence.md
<one phases/P<NN>-<slug>.md entry per phase>
<!-- workflow-manifest:end -->
```

The manifest begins with `index.md`; every entry is a unique relative `.md` path inside the bundle. `index.md` is the sole location for identity, lifecycle markers, Active Snapshot, manifest, and resume checkpoint.

## Content Ownership

- `context.md`: goal, background, current-state inspection, behavioral baseline, preservation requirements, scope, constraints, touchpoints, desired behavior, risks, and rollback.
- `decisions.md`: accepted/rejected decisions, assumptions, unknowns, and option-bearing open questions.
- `plan.md`: overall strategy, authoritative phase dependency table, derived waves, integration gates, and links to phase files. For a simple non-phased plan, it may also contain the one linear checklist.
- `phases/P<NN>-<slug>.md`: one self-contained phase each.
- `verification.md`: phase-local, wave integration, regression, final end-to-end checks, expected results, skipped checks, and residual risks. Always end it with the final-check item `[ ] simplify pass on the complete current-session change scope` for execute's required simplify pass.
- `evidence.md`: discussion source link, planning evidence, approval, amendments, action markers, commit records, execution decisions, handoff notes, re-entry, and exit.

## Phase File Contract

Use stable IDs and filenames such as `phases/P01-add-bundle-model.md`. A phase file contains:

```markdown
# P01: <name>

Status: <Pending | In progress | Completed | Blocked | Superseded>
Depends on: <IDs or None>
Wave: <positive integer>
Subagent: <Eligible | Not eligible — reason>
Owned scope: <exclusive paths/resources>
Produces: <downstream contract>

## Goal
## Context
## Tasks
- [ ] <specific action>
## Intended Logic
## Touchpoints
## Verification
## Acceptance Gate
## Rollback or Recovery
## Execution Notes
```

`Depends on` is authoritative; wave is derived. Links and metadata in `plan.md` and the phase file must agree before completing the record update.

## Persistence Contract

- A snapshot reread covers the Active Snapshot in `index.md`; a complete record reread covers `index.md` and every manifest file.
- Apply the entrypoint's coordinated record update contract. Declare each new phase or optional Markdown file in the manifest and verify all affected files and cross-links before completing the update.
- Finish or repair the update before handoff or a final response. Persist the turn checkpoint after material changes; an unchanged turn needs no artificial rewrite.

## Approval and Execute Handoff

Obtain any missing user choices through the `AskUserQuestion` tool under the entrypoint's `Question and Open-Issue Contract`; the saved Markdown option list is the record format, never a substitute for asking interactively. Request plan approval through that same contract, and reuse explicit approval already given for the current plan instead of asking again.

Approval requires a decision-complete bundle: concrete goal and scope, verified baseline, preservation criteria, accepted decisions, no blocking questions, complete phase dependencies and ownership, implementation logic, verification, integration gates, and rollback.

After explicit approval, update the same bundle:

```markdown
Status: Approved plan, not yet implemented
Plan mode: Exited
Execution readiness: Ready
Execute mode: Ready
Resume instruction: Invoke /execute on <canonical bundle root> (tracker <tracker ID>), read index.md and every manifest file, keep this exact bundle as the execution source of truth, and continue updating it until explicit exit.
```

Set the profile to `Durable` unless already `Audited`, keep the current plan Required references until the handoff is durable, record approval in `evidence.md`, and update and verify the checkpoint. Then follow execute's `Active-Session Handoff` intake on the same bundle before replacing source references in a coordinated update. Approval alone does not authorize implementation. If the user has already requested execution, continue that intake and implementation without asking again; otherwise complete the intake as bookkeeping only and checkpoint without implementation.

## Quality Bar

- Make the plan operational and decision-complete without preserving a raw transcript.
- Record current behavior and evidence before changing an existing mechanism.
- Give each material risk a targeted check and each intentional behavior change explicit acceptance criteria.
- Keep phase IDs, filenames, dependencies, waves, ownership, outputs, verification, and manifest internally consistent.
- Mark subagent eligibility only for bounded, independently verifiable, non-overlapping ownership.
- Label unknowns and state how execution will resolve them; unresolved outcome-changing choices block approval.

## Repository Ignore Rule

When inside a Git worktree, idempotently ignore the containing plans directory with one root-anchored trailing-slash rule, normally `/plans/`. Preserve existing `.gitignore` content and index state. If ignore maintenance fails, retain the bundle and report the limitation. Decide this from the bundle's location only: when the session anchor is outside every Git worktree, make no ignore edit, including in repositories nested under the anchor.
