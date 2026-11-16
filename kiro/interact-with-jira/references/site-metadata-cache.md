# Local site metadata cache

Site-specific Jira metadata (project keys/IDs, issue types, statuses, boards, link types, observed workflow quirks) never belongs in this repository. Keep it in a per-machine cache outside every repository and fetch it through Atlassian Rovo MCP.

## Location

The cache root is `$JIRA_METADATA_DIR` when set, otherwise `~/.jira-metadata`. Each site has its own directory named by its host, for example `~/.jira-metadata/example.atlassian.net/`:

- `metadata.json`: catalog snapshot fetched through MCP.
- `observations.md`: the agent's own operating notes for this site (see [Keep operating notes](#keep-operating-notes)). Read it before every write on the site and keep it current.

Resolve paths and validate the snapshot with the bundled helper instead of guessing:

```sh
python3 scripts/metadata_cache.py path <site-host>       # print the site directory
python3 scripts/metadata_cache.py validate <site-host>   # check metadata.json structure and references
```

## Read the cache

1. Verify the authenticated MCP account and the accessible resource URL first; the site host comes from that verified URL, never from the cache.
2. If `metadata.json` exists and validates, use it to resolve project keys/IDs, issue types, statuses by work type, board IDs, and issue link types. Read `observations.md` before a write it covers.
3. Find a project by exact `projects[].key` or `id`; use its `workTypes` map for that project's issue type IDs and allowed status IDs, and resolve names through top-level `issueTypes` and `statuses`. A board's `projectKey` is its location, not proof every board issue belongs to that project. For issue links, use the exact `name` and verify direction through `inward` and `outward`.
4. The cache is not a substitute for issue-specific current state, live transitions, required create/edit fields, permissions, or assignee/sprint eligibility. A status listed for a work type is not proof it is reachable; read the issue's live transitions.

## Fetch or refresh

Fetch when the site directory or `metadata.json` is missing or invalid, a needed project/type/status/board/link is absent, a live response disagrees with it, Jira rejects a cache-derived value, or the user asks. A normal write does not require a site-wide refresh.

1. Verify the MCP account and resource URL; retain the returned `cloudId` only in the active call context.
2. Fetch the smallest affected scope with bounded Tier A reads, paging until the operation reports completion: `listJiraProjects` for project keys/IDs, `listJiraProjectIssueTypesMetadata` for one project's types, `listJiraStatuses` with `mode: project` for one project's statuses, `listJiraBoards` with a project filter for boards, and `listJiraIssueLinkTypes` for link types. Discover exact operation names and schemas from the live server. Do not infer catalogs from JQL issue rows.
3. Write the result to `metadata.json` in this shape, creating the directory with owner-only permissions (`0700`) when absent:

   ```json
   {
     "site": "https://<site-host>",
     "retrievedAt": "YYYY-MM-DD",
     "scope": "Visible to authenticated account at retrieval time",
     "source": "Atlassian Rovo MCP",
     "issueTypes": {"<id>": {"name": "...", "subtask": false}},
     "statuses": {"<id>": {"name": "...", "category": "..."}},
     "projects": [{"key": "...", "id": "...", "name": "...", "workTypes": {"<issueTypeId>": ["<statusId>"]}}],
     "boards": [{"id": 1, "name": "...", "type": "scrum", "projectKey": "...", "projectId": 1}],
     "issueLinkTypes": [{"id": "...", "name": "...", "inward": "...", "outward": "..."}]
   }
   ```

   For a partial refresh, replace only the affected entries, add `refreshedAt` to each, and keep other entries and the original `retrievedAt`.
4. Run `validate` and fix any reported error before relying on the cache.

Writing this cache is local bookkeeping, not a Jira mutation, and needs no Jira authorization. Never copy the cache or its contents into a repository, skill, commit, or pull request.

## Keep operating notes

`observations.md` is the agent's self-maintained runbook for the company site: this skill ships no site-specific procedure, so the agent learns it from live work and writes it down so later sessions reuse it instead of rediscovering it.

Before any write on a site, read its `observations.md` completely and apply the notes that match the target project, issue type, and operation. Live schema and read-back still win when they disagree with a note; update the note in that case.

### Discover a procedure without a note

When no note covers the target project, issue type, and operation, learn the procedure before the first authorized write:

1. Read the live MCP tool schema for the operation.
2. Read the exact target's metadata: create fields for the project and issue type, the issue's edit metadata, or its available transitions with their screen fields. List required fields, allowed values, custom-field IDs, and whether time tracking, assignee, parent, dates, or worklog are exposed.
3. Check [Common pitfalls](#common-pitfalls) against that metadata and build the payload.
4. Perform the authorized write once, then read back every intended field. If a field did not take effect, apply the matching pitfall within the existing authorization.
5. Record the procedure that worked in `observations.md` before ending the task.

### What to record

Record every completed create, edit, or transition procedure the first time it works for a project, issue type, and operation, even when it succeeded on the first attempt, plus anything a later session would otherwise rediscover:

- The tool, argument shape, and call order that worked, including which fields went into create versus a follow-up edit.
- A rejected payload and the argument shape that succeeded.
- A transition validator requiring a field that metadata marks optional, or a create call that silently ignored a field.
- Required fields, custom-field IDs, transitions, or worklog forms the project's workflow needs.
- A project or board convention that changes how an authorized request is carried out.

Write each note under a heading for its project and operation, with the date, what failed, what worked, and the read-back that verified it. Keep notes short and procedural, merge duplicates, and remove notes that a live read shows are obsolete. Record only facts confirmed by a read-back; never credentials, tokens, account emails, customer data, or issue content. A note is an observed route, not a stable contract and not authorization; check the current MCP schema and read back after every write.

### Common pitfalls

These Jira Cloud behaviors through Rovo MCP have been observed on real sites. Verify each against the live schema and read-back rather than assuming it:

- **Original Estimate on create:** when the issue type's create metadata omits `timetracking`, a create call carrying it is rejected. Create without it, then `editJiraIssue` with `additional_fields: {"timetracking":{"originalEstimate":"<duration>"}}` and verify `timeoriginalestimate` seconds with a full read.
- **Parent of a Sub-task:** the create tool may reject `parentIssueKey` or an object; check whether the live schema expects `parent` as a plain issue-key string.
- **Assignee on create:** the create call may leave `assignee` null. Confirm eligibility with `listJiraIssueAssignableUsers`, then set `additional_fields: {"assignee":{"accountId":"<verified id>"}}` through an edit and read back.
- **Transition screen fields:** a transition validator can require fields (such as start or due dates) that transition metadata marks optional, and may accept them only through the transition tool's `fields` argument rather than `additional_fields`. Read transitions with `expand: "transitions.fields"` first; after a rejection, re-read status and fields before a corrected attempt.
- **Worklog on a transition:** when the transition screen exposes `worklog` with operation `add`, log time atomically in the same request through `update: {"worklog":[{"add":{"timeSpent":"<duration>","started":"<yyyy-MM-ddTHH:mm:ss.SSS+hhmm>"}}]}`. Read the worklog list first to avoid duplicates, and verify the new worklog, Time Spent, and Remaining Estimate afterward.
- **Estimation fields:** a board's Story Points estimation is not the issue's Original Estimate.

Never send deliberately invalid writes to discover argument types, create a replacement issue after an uncertain result, or retry an uncertain write without reading the target first.
