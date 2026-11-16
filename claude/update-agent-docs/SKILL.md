---
name: update-agent-docs
description: Create, refresh, or repair repository agent documentation centered on `CLAUDE.md` (root and nested, with `@path` imports) while keeping `AGENTS.md` compatibility. Use when the user asks Claude Code to update CLAUDE.md or AGENTS.md, create agent-facing project docs, document a codebase for future Claude Code sessions, migrate useful guidance from Kiro steering/Cursor/Copilot/Devin/Windsurf/Cline/Gemini configs, generate a docs/agent routing map, run multi-agent project discovery, or prepare a commit/push prompt for agent-doc changes. Claude Code port of the Kiro/Codex `update-agent-docs` skill.
---

# Update Agent Docs (Claude Code)

Codex centers its agent-facing docs on a single `AGENTS.md` at the repo root. Claude Code
auto-loads a root `CLAUDE.md`, loads nested `CLAUDE.md` files when it works inside their
directories, and expands `@path` imports inside them (for example a one-line `@AGENTS.md`
shim). This port keeps the same discovery, writing-style, and verification workflow as
the Codex skill, retargets the *edit* step at the root `CLAUDE.md` or the `AGENTS.md` it
imports, and still reads (never blindly copies) other AI-tool config already in the repo
as migration input.

## Purpose

Refresh the project's agent documentation so future Claude Code sessions can find the right modules, packages, files, workflows, and tests without rediscovering the project from scratch.

Keep the root routing doc as the token-efficient routing index. Put longer detail under `docs/agent/` and make the routing index point sessions to those files on demand. Do not `@`-import `docs/agent/` files from the routing doc; imports are loaded eagerly and defeat on-demand reading.

## Required Workflow

1. **Resolve the writable routing target.**
   - Capture the `session anchor` as an absolute path before any directory change: the directory where the user opened Claude Code (the session's primary working directory at session start). For Claude Desktop (`CLAUDE_CODE_ENTRYPOINT` is `claude-desktop`, `claude-desktop-3p`, or `local-agent`), use the project folder selected for the session; when the primary working directory is a session worktree at `<project>/.claude/worktrees/<name>`, the anchor is `<project>`. If that location cannot be determined, ask for it. When `/execute` invokes this skill, use the target path it passes.
   - Run the bundled resolver next to this `SKILL.md`: `python3 <skill-dir>/scripts/resolve_agent_docs_target.py --session-anchor <session-anchor>`, always with the absolute anchor. Add a directory as the positional argument only when the user named it or `/execute` passed it.
   - Stay at the session anchor. A bare "root" or "root directory" in the request means the anchor. Do not rerun the resolver from, change into, or write to a Git root or nested repository, including when the anchor is not a Git repository or a nested repository already has its own docs; read those docs as input only. Create `CLAUDE.md`, `AGENTS.md`, and `docs/agent/` at the anchor and write paths in them relative to the anchor. Only a target path the user explicitly names, or the path `/execute` passes, overrides this. Apply this to one-line rule additions as well as full refreshes. An existing doc does not move the target: if a doc at the anchor says guidance belongs elsewhere, keep the anchor target, update that instruction in the same change, and mention it once. The same applies to a target you chose before loading this skill.
   - `refresh_existing_claude_md`: the root `CLAUDE.md` has its own content; refresh it in place.
   - `refresh_imported_doc`: the root `CLAUDE.md` is a thin shim that only imports one file (usually `@AGENTS.md`); refresh the imported file so it stays the single cross-tool source of truth, and leave the shim unchanged.
   - `refresh_agents_md_add_claude_import`: `AGENTS.md` exists without `CLAUDE.md`; refresh `AGENTS.md` and create a root `CLAUDE.md` containing `@AGENTS.md` (the resolver's `proposed_claude_md_content`) so Claude Code loads it. Mention the new shim to the user.
   - `create_claude_md`: neither exists; create a root `CLAUDE.md` as the routing index.
   - If both `CLAUDE.md` and `AGENTS.md` carry substantial, diverging routing content, do not silently leave two competing routing docs: mention it once and ask whether to consolidate into `AGENTS.md` behind an `@AGENTS.md` import or keep them separate.
   - `nested_agent_docs_found` lists subdirectory `CLAUDE.md`/`AGENTS.md` files. Refresh a nested file only when the discovered guidance is specific to that subtree and the file is not in a separate nested Git repository; keep repo-wide routing in the root doc.
   - `result.requires_confirmation` means the resolved target (for example through a symlink or an import) is outside the anchor or inside a nested Git repository, or that the resolved directory is not provably the anchor (relative path, missing `--session-anchor`, or a different directory outside `<anchor>/.worktrees/`); get explicit user confirmation before editing in that case. A path the user named or `/execute` passed already has that confirmation for its directory check. Otherwise rerun with the anchor instead of confirming your own choice.

2. **Read existing instructions before changing them.**
   - Read the root and nested `CLAUDE.md`/`AGENTS.md`, every file they `@`-import, `.claude/rules/`, and other AI-tool configs (see `discovery-checklist.md`).
   - Preserve durable user preferences, repo-specific rules, and tool-routing rules.
   - Treat any recorded library, dependency, framework, runtime, or toolchain version as stale-prone guidance to replace with source-of-truth file routing.
   - Treat existing docs as input, not as complete coverage.
   - If the target already has substantial content, use a refresh stance: identify missing, stale, bloated, and duplicated guidance before rewriting.
   - Do not replace user-authored guidance wholesale unless it is demonstrably stale or the user asked to start fresh.

3. **Use repository-aware retrieval.**
   - Prefer symbol-aware or indexed search tools when available for source-code structure instead of ad hoc scanning.
   - Use `Grep`/`Glob` scoped to the project directory (never the whole home directory) when direct output will stay small.

4. **Launch multiple agents in parallel when the discovery fans out.**
   - When the repository is large enough that architecture/workflow/frontend/backend/infra discovery is genuinely independent work, delegate with the `Agent` tool (`subagent_type` `Explore` or `general-purpose`), issuing every discovery call in one message so they run in parallel (see [subagent-prompts.md](references/subagent-prompts.md) for the exact assignments). Wait for their results instead of polling or duplicating the discovery, then synthesize; their reports reach only you, so relay what matters.
   - For a small or already-well-documented repo, do this discovery directly in-session instead — a lone discovery subagent adds a round-trip with no parallelism gain.
   - If subagent tooling is unavailable or session policy forbids delegation, continue with careful single-session discovery and say so.

5. **Explore beyond current docs.**
   - Use [discovery-checklist.md](references/discovery-checklist.md) to cover manifests, source roots, entrypoints, scripts, tests, config, CI, deploy, generated assets, migrations, docs, and package boundaries.
   - Compare findings against the existing routing doc; add missing categories even if the previous docs did not mention them.
   - Read other AI-agent configuration files when present (`.kiro/steering/`, `.cursor/rules/`, `.github/copilot-instructions.md`, etc.) and migrate only durable, repo-relevant guidance that is not already covered by the routing doc, a nested `CLAUDE.md`, or the user's own `~/.claude/CLAUDE.md`.
   - Ask the user only for practices the repo cannot reveal: non-obvious team conventions, required local services, branch/PR etiquette, test quirks, or changed workflows.

6. **Write token-efficient docs.**
   - Use [doc-structure.md](references/doc-structure.md).
   - Before keeping a line in the root routing doc, test it: would removing this cause a future Claude Code session to make a likely mistake? If not, cut it or move it to `docs/agent/`.
   - Keep the routing doc concise but specific: mention exact folders/files to read for each common task.
   - Put detailed maps, workflow notes, and inventories in `docs/agent/`.
   - Prefer "When working on X, read Y first" guidance over prose summaries.
   - Do not write specific library, dependency, framework, runtime, or toolchain versions in `CLAUDE.md`, `AGENTS.md`, or `docs/agent/`, including versions copied from existing docs.
   - Instead, tell sessions to check the project-managed source of truth for current versions, such as manifests, lockfiles, toolchain files, Dockerfiles, or CI config (`package.json`, lockfiles, `pyproject.toml`, `requirements*.txt`, `go.mod`, `Cargo.toml`, `Gemfile`, `composer.json`, `.nvmrc`, `.python-version`, `.tool-versions`, `mise.toml`, and similar files when present).
   - Keep personal preferences, private paths, secrets, and user-specific local setup out of shared docs unless the repository already intentionally documents them. A personal per-repo note belongs in `CLAUDE.local.md` (gitignored); a durable cross-repo preference belongs in `~/.claude/CLAUDE.md`, not in a repo's shared doc.

7. **Verify.**
   - Re-read changed docs for broken links, broken `@path` imports, stale paths, duplicated sections, and unclear routing.
   - Run the narrowest useful check, usually link/path existence checks plus a Markdown lint if the project already has one configured.
   - If scripts or generated docs were changed, run the relevant validation or smoke check.

8. **Ask about commit and push.**
   - If the session anchor is outside every Git worktree, skip this step and report that the docs are unversioned.
   - After verification, ask whether the user wants to commit and push to `origin` with the `AskUserQuestion` tool (options: `Commit and push`, `Just leave the changes`); fall back to plain numbered prose only if that tool is unavailable.
   - If the user agrees, follow [commit-push-policy.md](references/commit-push-policy.md).
   - Do not add `Co-Worker`, `Co-Authored-By`, or similar attribution trailers to the commit message unless the user's own instructions say otherwise.

## Output Expectations

- The resolved routing doc (`CLAUDE.md`, or the `AGENTS.md` it imports) is updated or created, plus any `@AGENTS.md` shim the resolver proposed.
- `docs/agent/` contains detailed supporting docs when detail would make the routing doc too large.
- The final response summarizes changed files, verification performed, and asks about commit/push when changes are complete.

## Resource Map

- `scripts/resolve_agent_docs_target.py`: determine whether to refresh `CLAUDE.md`, refresh the `AGENTS.md` it imports, add an `@AGENTS.md` shim, create a new `CLAUDE.md`, or (with explicit confirmation) edit an out-of-repo target.
- [references/discovery-checklist.md](references/discovery-checklist.md): complete project discovery checklist.
- [references/doc-structure.md](references/doc-structure.md): recommended routing-doc and `docs/agent/` structure.
- [references/subagent-prompts.md](references/subagent-prompts.md): parallel `Agent` assignments and synthesis rules.
- [references/commit-push-policy.md](references/commit-push-policy.md): exact commit/push behavior.
