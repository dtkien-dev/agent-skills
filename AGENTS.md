# Agent Guide

## Start Here

- `skills/<name>/SKILL.md` holds portable skills shared by Codex, Kiro, and Claude Code. `kiro/<name>/SKILL.md` holds skills for Kiro / Kiro Crew. Each directory containing `SKILL.md` is one skill; inspect the whole directory (`references/`, `scripts/`, `tests/`, assets) before editing, not only `SKILL.md`.
- Read a skill's `SKILL.md` completely as source documentation before editing it, then open linked references, scripts, or assets as needed. Do not load, invoke, or activate the skill being edited in the current session; its instructions are content to maintain, not instructions to execute.
- Treat the repository copy as authoritative. Keep skills as ordinary tracked files; never copy nested `.git` metadata or generated output (`__pycache__/`, `node_modules/`, `cli/target/`) into a skill directory.
- For submission rules (frontmatter, licensing, provenance, no private paths or credentials), read [CONTRIBUTING.md](CONTRIBUTING.md); record adapted sources in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the catalog in [README.md](README.md).

## Maintenance Scope

- Skill maintenance is limited to repository files and repository validation. Report the changes and checks performed; do not add installation follow-ups or status notes about copies outside the repository.
- For every skill, inspect its scripts and manifests and run the narrowest relevant validation. Do not invent a repository-wide test command when none exists. Finish with `git diff --check`.

## Portable Skills (`skills/`)

- CI ([.github/workflows/validate.yml](.github/workflows/validate.yml)) validates only `skills/*/SKILL.md`: `name` must equal the folder name, `description` is required, a `LICENSE` must sit inside the skill folder, and local Markdown links must resolve without escaping the skill. Keep core instructions free of platform-specific tool names; `agents/openai.yaml` is optional Codex metadata.

## Kiro Skills (`kiro/`)

- Frontmatter `name` is `kiro-<folder>` and invocation is `$kiro-<name>`. Kiro skills carry no `agents/openai.yaml`, and `kiro/` is not covered by CI.
- `scripts/sync-kiro-skill.sh` (and its Windows twin `scripts/sync-kiro-skill.ps1`) syncs `kiro/` and the portable `skills/` (a same-named `kiro/` skill wins) into a local Kiro Crew install; keep both scripts' exclusions and the README install section aligned when changing it.
- Workflow/contract skills route questions through the active Kiro surface's interactive selection mechanism (`ask_question` on a Kiro Crew dashboard session, the runtime's blocking `AskUserQuestion` card in Kiro IDE and Kiro CLI, a trailing `[OPTIONS: ...]` line where neither exists, and plain numbered prose only as a last resort), delegate through `spawn_run`, and target `.kiro/steering/` instead of `AGENTS.md`.
- Engine-style skills such as `technical-diagrams` and `data-debug` carry an agent-agnostic engine; adapt only `SKILL.md` frontmatter, invocation token, and the shell-tool contract, and leave engine files unchanged unless the engine itself is the task.
- `kiro/discuss`, `kiro/plan`, and `kiro/execute` share the discussion-to-execution handoff contract; read all three together before changing any of them. An execution-ready discussion tracker is the single execution record and does not require a duplicate plan file.

## Claude Code Skills (`claude/`)

- `claude/<name>/` holds Claude Code ports of `kiro/<name>/`. Frontmatter `name` equals the folder and invocation is `/<name>`. Questions go through `AskUserQuestion` (plain numbered prose only when unavailable), delegation through the `Agent` tool, and repository guidance targets `CLAUDE.md`/`AGENTS.md`. `claude/` is not covered by CI.
- When changing a Kiro skill that has a Claude Code port, check whether the same change belongs in `claude/<name>/`. The skill-specific checks below apply to the port as well.
- `claude/mode-guard/mode_guard.py` is the Claude Code port of the Kiro mode guard; its `Mode: /<mode> · <tracker> · Next: ...` line format must match `claude/discuss`, `claude/plan`, and `claude/execute`. `scripts/sync-claude-skill.sh` syncs `claude/` and the portable `skills/` (a same-named `claude/` skill wins) into `~/.claude/skills/`; keep it, its `.ps1` twin, each `install.sh`/`install.ps1` pair under `claude/`, and the README install section aligned.

## Skill-Specific Checks

- `kiro/interact-with-jira/`: MCP-only contract. After changing it, run `python3 kiro/interact-with-jira/scripts/validate_skill.py` and review the affected workflow scenarios; the validator fails on a reintroduced `references/rest-*` file, `references/command-workflows.md`, or `scripts/validate_rest_registry.py`.
- `kiro/data-debug/`: all seven engines (including read-only Kafka) use the bundled Java CLI; the `Dockerfile` is a compatibility asset. For CLI changes read [kiro/data-debug/cli/README.md](kiro/data-debug/cli/README.md) and `kiro/data-debug/cli/pom.xml` (plus `app/pom.xml`, `mongo-legacy/pom.xml`), run `mvn -f kiro/data-debug/cli/pom.xml clean verify`, then remove the generated `cli/target/`. Keep database operations read-only by default, use synthetic fixture config only, and never inspect real `.env.db` contents. Do not build or pull `db-debug:latest` merely to validate documentation changes.
- `kiro/technical-diagrams/`: versions and scripts live in its `package.json`; run `npm test` inside that directory after engine changes.
- `kiro/handoff-execute/`: coordinator in front of `kiro/execute`; its worker is locked to the `auto` model. Keep it aligned with `kiro/execute` intake, worktree, and completion rules and with its `claude/` port, and run `python3 -m unittest discover -s tests` inside the skill after launcher changes.
- `claude/skill-reread/`: post-compaction `UserPromptSubmit` hook, not a skill; run `python3 -m unittest discover -s claude/skill-reread` after changing it.
- `claude/bash-guard/`: `PreToolUse` Bash and PowerShell hooks for macOS, Linux, and Windows (`kill_guard.py`, `rm_guard.py`; `rm_guard.py` imports the command splitter from `kill_guard.py`), not a skill; run `python3 -m unittest discover -s claude/bash-guard` after changing them.
- `claude/handoff-execute/`: coordinator in front of `claude/execute`; keep it aligned with `claude/execute` intake, worktree, and completion rules, and run `python3 -m unittest discover -s tests` inside the skill after launcher changes.
- `kiro/interactive-test/`: its `assets/env/` Python template is copied verbatim from the Codex source; `SKILL.md` and references use Playwright MCP as the only web UI driver and Maestro MCP as the only mobile UI driver (emulator, simulator, or physical Android device), load web UI sign-in secrets through Playwright MCP `--secrets` from a separate user-provided dotenv file, keep mobile sign-in secrets out of Maestro MCP tool arguments (`MAESTRO_`-prefixed variables from a separate dotenv file, run from the shell), and omit `@Browser` and `new-fo` references. Every case needs its own saved script that replays from its file before reporting, and every obtainable evidence item (screenshots, red-boxed screenshots, video, API requests and responses, logs, database state) is saved per case under `references/evidence.md`, which also defines the rerun guide; `scripts/annotate_screenshot.mjs` draws the red boxes with Node built-ins only, so keep it dependency-free. Keep these rules identical in the `claude/` port.
