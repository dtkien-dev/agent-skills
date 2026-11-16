---
name: kiro-interact-with-jira
description: Read and change Jira Cloud through official Atlassian Rovo MCP - issues, JQL search, comments, transitions, assignments, field edits, attachment upload/download/deletion via MCP-issued Media transfers, boards, sprints, releases, configuration, authentication. Use when a request names a Jira issue, board, sprint or JQL query, or another workflow delegates its Jira step here. Applies risk-tier safety gates (bounded reads, one authorized target per write with re-read, preflight plus exact confirmation for delete, bulk and admin). No Jira REST API, ACLI, or browser automation fallback. Not for Jira Data Center or Confluence authoring. Kiro port of the Codex interact-with-jira skill.
triggers: jira issue, jira ticket, jira sprint, jira comment, jira transition, jql, !confluence page
---

# Interact with Jira (Kiro / Kiro Crew)

This skill is agent-agnostic: the capability-resolution, identity, risk-tier, mutation, and
reporting rules below apply unchanged to Kiro. Call Atlassian Rovo MCP capabilities as
native MCP tools in this session — never shell out to them, and never rewrite an MCP call as
an HTTP request. When a tool name appears absent, treat it as deferred rather than missing:
load it through this runtime's own tool-search mechanism and through the MCP server's
`discover`, then repeat the call. Run only the MCP-delegated Media transfer command with the
`shell` tool, stage transfer files under `$KIROCREW_SCRATCH`, and follow this agent's own
safety guardrails: never read credential files directly, and keep credentials out of chat and
records beyond the [transfer authorization](references/mcp-workflows.md#media-transfer-authorization)
rules below. Route every user decision — a site/account selection, a Tier C confirmation, an
exact value this skill must not invent — through the interactive selection mechanism of the
active Kiro surface: `ask_question` with 2-4 options on a Kiro Crew dashboard session, ending
the turn in the same step; the runtime's blocking `AskUserQuestion` card in Kiro IDE and Kiro
CLI, continuing in the waiting turn; otherwise one trailing `[OPTIONS: …]` line as the last
line of the message; plain numbered prose only when no interactive call is available. For a
wide read-only investigation that would flood this session's context, delegate the bounded
sweep to `spawn_run` and fold the distilled result back in; delegation grants no mutation
authority and does not widen an authorized target.

## Site metadata cache

Site-specific Jira metadata lives only in a local per-machine cache outside every repository (`$JIRA_METADATA_DIR`, default `~/.jira-metadata/<site-host>/`). After verifying the MCP account and site, read [Local site metadata cache](references/site-metadata-cache.md) and use the cached `metadata.json` to resolve project keys/IDs, issue types, statuses by work type, board IDs, and issue link types; read the site's `observations.md` operating notes before any write. When no note covers the project, issue type, and operation, discover the procedure from live metadata and the common pitfalls, then record the procedure that worked, including first-attempt successes, so later sessions reuse it (see [Keep operating notes](references/site-metadata-cache.md#keep-operating-notes)). When the cache is missing, invalid, or disagrees with Jira, fetch the smallest affected scope through MCP and save it there as that reference describes. Never add site metadata to this skill or any repository.

The cache is not a substitute for issue-specific current state, transitions, required create/edit fields, permissions, or assignee/sprint eligibility. Fetch only the necessary live metadata for the exact target when an operation needs it, as required by the risk-tier rules below.

## Boundary

- Jira Cloud operations use official Atlassian Rovo MCP only. Do not use or offer Jira REST API, ACLI, browser automation (including this runtime's `browser` tool, `playwright-cli`, and any browser skill), unofficial clients, Forge CLI, or TWG CLI as fallbacks. Data Center is outside this skill.
- Local HTTP file transfers are allowed only for the exact Atlassian Media upload or download delegated by the live MCP response. Bind the URL, temporary authorization, file, and destination to that operation as described in [MCP file transfers](references/mcp-workflows.md#media-transfer-authorization). Do not construct independent Jira API requests or inspect local REST credentials.
- Capability discovery and transport access do not authorize mutations. Preserve the user's exact target, payload, outcome, and any limits on attempts or secret visibility.

## Resolve an MCP capability

1. Name the capability, product family, read/write class, and target provenance.
2. Inspect live official Rovo MCP tools and schemas. On v2, use `discover` when the exact capability is deferred, then invoke it through the matching `executeRead`, `executeWrite`, or `executeDestructive` route. Use MCP when it exposes the exact capability; documentation snapshots do not prove runtime presence or absence. A deferred-tool error from this runtime's own tool search is also not absence: load the tool by its exact id and retry.
   For file transfers, discover `uploadAttachmentToJiraIssue` or `downloadJiraIssueAttachment` as needed; absence from the initial tool list is not evidence that MCP lacks the capability.
   For attachment deletion, discover `deleteJiraIssueAttachment` and inspect its live schema and execution mapping. This v2 capability belongs to `delete_jira`, which is disabled by default and must be enabled by an admin; its required scope is `delete:jira:agent-interface`. Follow [Delete attachments](references/mcp-workflows.md#delete-attachments). Never switch to a browser tool to delete a file when MCP discovery or execution fails.
3. If the exact capability is unavailable, perform bounded read-only diagnosis of the current connection, schema, permissions, and execution constraints. Consider a supported sequence of MCP operations only within the already authorized outcome.
4. If no permitted MCP sequence can complete the task, report the observed blocker, completed steps, unresolved state, and the specific capability, permission, or user constraint that prevents progress. Do not enter a fallback or repeated approval loop.

On a definite Jira validation rejection, inspect the rejected field, exact issue-type metadata, available MCP create/edit capabilities, and a comparable same-project issue where useful. A definitive rejection that establishes no write permits a corrected attempt within the existing authorization. A timeout or ambiguous result requires reconciliation first; absence from one read alone does not establish non-write. Do not repeat an unchanged failing request or a request whose outcome remains uncertain.

For attachments, reconcile the Media upload and Jira attach/embed steps separately using the [upload workflow](references/mcp-workflows.md#upload-and-attach-files). Keep a verified `fileId` when only completion failed. Continue a corrected attempt only when the prior outcome is established, the live contract supports it, and the user's attempt limit allows it. Stop when diagnosis supplies no supported correction, the result remains uncertain, or a required permission or execution facility is unavailable.

Read [MCP workflow](references/mcp-workflows.md) before operating on Jira. For attachment content or checksum verification, also follow its [download workflow](references/mcp-workflows.md#download-and-verify-attachments). Consult [official sources](references/official-sources.md) when a schema or capability needs clarification.

## Risk tiers

### Tier A — bounded reads

Tier A covers bounded MCP reads, including issue details, metadata, comments, worklogs, links, watchers, attachment downloads, boards, sprints, and versions/releases. Verify identity/site and target provenance, request minimum fields, narrow JQL/filter/state, set finite page ceilings, and respect visibility permissions. Report incomplete pagination when a ceiling is reached.

### Tier B — one authorized target

Tier B covers bounded MCP writes that do not fall under Tier C: create one issue, add/edit a comment or worklog, create an issue link, add a watcher, assign an issue, transition its status, edit selected fields, or upload/attach one file. The current request or authoritative workflow must authorize the exact target and bounded payload. For a new issue, bind the project, issue type, parent when applicable, and approved content before creation; verify the returned key afterward. For links, bind both issues. Never infer mutation authority from a branch, recent activity, search results, or conversational proximity.

Before writing:

1. Verify identity/site, live MCP schema, relevant permissions, and target provenance; classify the actual effect even when one tool supports several risk tiers.
2. Re-read current state and required metadata; show target/payload when not already explicit.
3. Execute the validated attempt once and inspect the tool's success or error result.
4. Re-read the affected state. Resolve an uncertain result before another mutation; use the phase-specific reconciliation rules for attachments.

### Tier C — sensitive, broad, or destructive

Tier C covers delete, unlink/removal, bulk, destructive, administrative, broad-selector/JQL-selected writes, permission/configuration changes, and Agile mutations. Perform a read-only preflight, enumerate or count affected targets, explain impact and reversibility, then request exact confirmation immediately before execution through the surface's interactive selection mechanism. Confirmation must include site/account, MCP capability, selector, count/IDs, and payload; it is invalid if any of those change. Execute once, stop on partial or uncertain results, and verify with an available MCP read. A tool labeled `executeWrite` does not lower a Tier C action's confirmation requirements, and an auto-approving tool-approval mode is not the user's confirmation.

## Identity, credentials, and configuration

- Verify identity and accessible resources through MCP; do not infer the Jira account from Git identity or another client's credentials.
- MCP authentication belongs to the configured client. Never extract or repurpose its login credentials, expose tokens/cookies/headers, or configure independent Jira API credentials for this workflow.
- The agent may read the full MCP file-operation response, including temporary Media tokens, signed URLs, and transfer commands, and use them for the authorized file transfer. Their presence in agent context or required `shell` input is permitted and needs no separate approval or protected executor. Do not unnecessarily copy them into chat, diagnostic logs, files, task records, or a durable session ledger. Follow [Media transfer authorization](references/mcp-workflows.md#media-transfer-authorization) and any explicit user visibility restriction that still applies.
- Do not install, upgrade, log out, switch identities, or modify configuration unless requested when a suitable route remains operational.

## Execute and report

- Match the live MCP schema and bound arguments/payloads. MCP file-operation responses and their scoped `shell` inputs may carry transfer authorization; do not duplicate it in chat, diagnostic logs, or local records.
- Check the `shell` exit status, MCP result, or HTTP status before parsing. Respect `Retry-After` for reads; never automatically retry uncertain mutations.
- Report MCP capability, verified site, target, result, post-operation verification, and limitations. For attachments distinguish Media uploaded, Jira attached, and downloaded content verified; include filename, byte count, media type, attachment ID, and any verification gap. Attachment IDs needed for follow-up are not credentials. Do not repeat private file content, tokens, or signed URLs.

Stop dependent writes when identity/site/target/payload is ambiguous, required permissions or Tier C confirmation are absent, no supported MCP capability can complete the operation, user visibility constraints cannot be met, or a mutation remains uncertain after bounded reconciliation. Report the exact blocker and preserve completed work.
