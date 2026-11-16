---
name: mr-review
description: Review a merge request / pull request diff and post structured review comments on the platform, then optionally approve. Enforces a minimum of 5 review comments per review; post additional comments when more issues exist. Use when the user asks Claude Code to review an MR/PR, leave review comments, or approve after reviewing on GitLab, GitHub, or Gitea. Comments are posted as inline comments anchored to the exact changed file and line by default; a top-level MR/PR note is used only for a genuinely cross-cutting remark that does not belong to any single line. Not for local-only git review or for implementation handoff. Claude Code port of the Kiro mr-review skill.
---

# MR / PR Review (Claude Code)

Review the diff of one merge request (GitLab) or pull request (GitHub/Gitea), produce a
structured set of review comments, post them to the platform, and optionally approve.
This skill composes with the `interact-with-git-platform` skill for all platform
mutations: load that skill and follow its routing, identity-verification, and
mutation-gate rules.

## Core Rule: minimum 5 comments per review

- Every review MUST produce **at least 5 review comments**. This is a hard floor.
- If the diff has **more than 5 distinct issues or observations**, post one comment per
  issue — do not compress them to stay at 5. The floor is 5, not a cap. "Distinct" means
  distinct root cause: repeated occurrences of the same pattern count as one issue and are
  grouped (see Grouping and re-review), not five.
- If the change is trivial (e.g. comment-only, config bump) and fewer than 5 real issues
  exist, still produce 5 comments by covering distinct review angles: scope/intent,
  correctness/behavior, maintainability, risk/regression, and verification/docs. Each
  comment must say something specific about the actual diff — never filler like "looks
  good" repeated 5 times.
- Each comment must be self-contained, reference the concrete file/symbol/line it is about,
  and explain the "why", not just the "what".

## Comment voice: write like a human reviewer

Review comments must read as if a senior teammate left them during code review — not as
AI-generated prose. Apply this to every comment body.

- Be direct and concise. Lead with the point. One or two short sentences is usually enough;
  drop throat-clearing like "I noticed that", "It appears that", "This change".
- Talk to the author, not about the code in the abstract. Prefer "you" / "we" / "let's" and
  a question or a concrete suggestion over a formal verdict. e.g. "Any reason this isn't
  wrapped in a transaction? A partial write here would leave the order half-created." rather
  than "This code does not use a transaction, which may cause data inconsistency."
- Ask real questions when intent is unclear instead of asserting. Reviewers probe; they
  don't lecture.
- Match the register of a chat message to a colleague: plain words, contractions are fine,
  no marketing or essay tone. In Vietnamese, write như đang nhắn cho đồng nghiệp — tự nhiên,
  thẳng thắn, xưng hô "bạn/mình", không trịnh trọng.
- Avoid AI tells: no "Great work overall!", no rigid "Issue / Impact / Suggestion" template
  on every comment, no restating the diff line before commenting on it, no numbered
  multi-section mini-essays for a one-line fix, no emoji unless the team uses them, no
  hedging stacks ("it might possibly be a good idea to perhaps consider").
- Vary sentence shape across comments; don't open five comments with the same stem.
- Keep the "why" but say it like a person: tie it to a real consequence (a bug, a pager
  alert, a confused future reader), not a generic "best practice" label.
- Severity still comes through tone: a blocker reads as "this will break X", a nit reads as
  "nit:" or "optional:". Don't dress every remark up as critical.

This is a style constraint only — it does not lower the >= 5 comment floor, the grouping
rules, or the requirement that each comment be specific and anchored to a line.

## Comment placement

- **Default: every review comment MUST be an inline comment anchored to the exact changed
  file and line in the diff.** Review is about the code, so each comment belongs on the
  specific line it refers to — not as a flat, context-free note on the MR/PR.
- Do NOT post top-level MR/PR notes for per-line or per-issue feedback. A flat note that
  only names a file/line in prose is not acceptable; anchor it to the diff instead.
- A top-level MR/PR note is allowed ONLY for a genuinely cross-cutting remark that does not
  belong to any single line (e.g. "this MR is in conflict state", "the MR description is
  missing"). Prefer inline whenever a concrete line exists.
- To anchor an inline comment, resolve the diff refs (`base_sha`, `head_sha`, `start_sha`)
  and the correct `new_line` (and `old_line` for context/removed lines), then create a
  diff-positioned discussion. For a new file set `position[new_path]` and omit `old_path`.
- After posting, re-read each comment and verify its `new_path` and `new_line`. If the API
  represents it as a top-level note or attaches it to the wrong line, report the mismatch
  and fix it; never leave a line-specific comment as a flat note.
- Post an inline comment as a resolvable thread only when threaded review is wanted or when
  answering an existing thread; otherwise a plain inline comment is fine. Follow the
  inline-comment and thread rules in `interact-with-git-platform`.

## Grouping and re-review

- **Group by type/pattern.** When several findings share the same root cause or follow the
  same pattern (e.g. the same `{0}`→`%v` change repeated across five locale files, the same
  missing null-check repeated in several methods), do not post one near-identical comment per
  occurrence. Write ONE primary comment that states the issue in full on the most
  representative line, then for the other occurrences either reference the primary comment in
  one line ("same pattern as <file:line>") or list the occurrences inside the primary comment.
  Grouping keeps the >= 5 floor meaningful: five copies of the same remark count as one issue,
  not five. Distinct issues still get their own comments.
- Prefer organizing comments by category (correctness, security, maintainability, style,
  verification) so the author can triage; never pad the count with duplicates.

## Re-review after author updates

- When the author pushes new commits, **review only the new diff since your last review** —
  do not re-report issues you already commented on, and do not re-flag bugs that are
  unchanged or already resolved.
- Establish the new baseline from the diff refs: your previous review was against some
  `head_sha`; compare the current `head_sha` against that previous head (not against the
  target branch base) to isolate exactly what changed since you last looked. Use the commit
  the author added, or the MR/PR "changes since" view, to scope the new diff.
- For each existing thread, check whether the new diff addresses it before saying anything.
  Only comment on genuinely new or newly-changed lines; if a prior issue is now fixed, you
  may note it is resolved, but do not repeat the original finding.
- Keep the >= 5 floor per review cycle only when there is enough NEW material to justify it.
  A small follow-up push that introduces fewer than 5 new issues should get only the comments
  its new diff warrants — do not invent comments or re-raise old ones to reach five.

## Workflow

1. **Resolve target.** Parse the MR/PR URL or ID into host, project/namespace, and MR/PR
   number. Verify the host matches an account you are authorized to use. Do not infer the
   write target from a directory name.
2. **Verify identity.** Confirm the active token/account is the correct one (match the
   username the user expects). For GitLab via API, `GET /api/v4/user` and confirm the
   username; confirm the token has a write scope (`api`) before attempting to post.
3. **Read the diff.** Fetch MR/PR metadata (title, state, author, source/target branch,
   merge status) and the full changes/diff **including the diff refs** (`base_sha`,
   `head_sha`, `start_sha`) and, per hunk, the exact `new_line` numbers you intend to
   comment on. Read enough of the surrounding code when a hunk's correctness is not clear
   from the diff alone.
4. **Review independently** across these angles so one pass does not suppress another:
   - scope & intent (does the change match its stated purpose / ticket?)
   - correctness & behavior (logic, edge cases, data handling, concurrency/transactions)
   - maintainability (naming, readability, loss of valuable context such as deleted
     "why" comments, documentation drift)
   - risk & regression (blast radius, backward compatibility, migration/index/query impact)
   - verification & docs (tests, references to external docs still valid, merge readiness)
5. **Compose comments.** Produce >= 5 comments per the Core Rule, **each tied to a specific
   changed file and line** (see Comment placement — inline is the default). Write comment
   bodies to files (one per comment) to avoid shell-quoting corruption, especially for
   non-ASCII (e.g. Vietnamese) text. Never put non-trivial bodies in inline shell arguments.
6. **Confirm before writing.** Posting comments and approving are platform mutations.
   Before posting, show the user the comment set (or a summary) and confirm via
   `AskUserQuestion` (plain numbered prose only when unavailable). Approval is a separate,
   explicit confirmation — never approve just because comments were posted.
7. **Post comments as inline diff comments.** Post each comment anchored to its file+line,
   check the native HTTP status / exit code per comment, and re-read it to verify
   `new_path`/`new_line`. If any post fails or lands as a flat note, stop and report; do
   not blindly retry (first re-read the MR to check whether it was actually created).
8. **Approve (only if authorized).** Approve only when the user explicitly asks. Re-read
   the MR/PR state afterward to confirm the approval is recorded under the correct account.
9. **Report.** List each posted comment ID, the approval state, the verified account, and
   the MR/PR URL as an explicit markdown link.

## GitLab API quick reference (via `interact-with-git-platform` fallback)

When `glab` is unavailable, use the authenticated REST API with the token from the
configured credential store. Read the token without printing it; never echo token values.

- Verify account: `GET /api/v4/user`
- Verify scopes: `GET /api/v4/personal_access_tokens/self` (expect `api` for writes)
- MR info: `GET /api/v4/projects/{id}/merge_requests/{iid}`
- MR diff + refs: `GET /api/v4/projects/{id}/merge_requests/{iid}` (read `diff_refs`:
  `base_sha`, `head_sha`, `start_sha`) and `GET .../changes` (read each hunk's `new_line`)
- **Post an inline diff comment (default):**
  `POST /api/v4/projects/{id}/merge_requests/{iid}/discussions` with `body=...` and the
  `position[...]` fields: `position[position_type]=text`, `position[base_sha]`,
  `position[head_sha]`, `position[start_sha]`, `position[new_path]`, `position[new_line]`
  (add `position[old_path]`/`position[old_line]` for existing files; for a new file set
  only `position[new_path]`). Use `--data-urlencode "body@file"` to post from a file safely.
- Post a top-level note (cross-cutting only, no line):
  `POST /api/v4/projects/{id}/merge_requests/{iid}/notes` with `body=...`
- Approve: `POST /api/v4/projects/{id}/merge_requests/{iid}/approve`
- `{id}` is the URL-encoded `namespace/path` of the project.

Notes:
- Inline comments are the default; a bare `notes` POST is a flat comment and is reserved
  for genuinely cross-cutting remarks, never for per-line feedback.
- Treat a non-2xx HTTP code as failure. A `403 insufficient_scope` means the token lacks a
  write scope — stop and ask the user to provide a token with `api` scope rather than
  retrying.

## Safety

- Follow all mutation gates in `interact-with-git-platform`: verify host/account/target,
  make values explicit, execute once, re-read the result.
- Never post a comment or approve without the user's explicit authorization for that MR/PR.
- Never store, log, or echo token values. Reference credentials by location, not value.
- On Linux/macOS, non-ASCII bodies are safe via UTF-8 files; on Windows, follow the
  Windows-unicode rules in `interact-with-git-platform`.
