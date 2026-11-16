# Agent Skills

Reusable skills for Codex, Kiro, and Claude Code. Each skill contains portable
Agent Skills instructions; optional platform metadata stays separate.

## Layout

| Folder | Holds | Invoke as | Validated by CI |
| --- | --- | --- | --- |
| [`skills/`](skills/) | Portable skills shared by Codex, Kiro, and Claude Code | `$<name>` (Codex), `/<name>` (Kiro, Claude Code) | Yes |
| [`kiro/`](kiro/) | Skills for Kiro / Kiro Crew, using Kiro tool names | `$kiro-<name>` | No |
| [`claude/`](claude/) | Claude Code ports of the Kiro skills, using Claude Code tool names | `/<name>` | No |

See [AGENTS.md](AGENTS.md) for maintenance rules.

## Catalog

### Portable skills (`skills/`)

| Skill | Use it for |
| --- | --- |
| [code-review](skills/code-review/SKILL.md) | Finding actionable correctness defects with selectable review effort |
| [handoff](skills/handoff/SKILL.md) | Handing a task to another harness (`handoff crew <instruction>` runs it in a visible Kiro Crew dashboard session) and verifying the result |
| [security-audit](skills/security-audit/SKILL.md) | Attacker-minded security audit with reachability-verified findings and parallel reviewer lenses for broad scopes |
| [simplify](skills/simplify/SKILL.md) | Simplifying changed code through four focused review passes |
| [surgical-coding](skills/surgical-coding/SKILL.md) | Keeping implementation scoped, simple, and verified |
| [test-audit](skills/test-audit/SKILL.md) | Writing valuable tests and auditing redundant coverage without losing contracts |
| [chart-visualize](skills/chart-visualize/SKILL.md) | Mermaid diagrams and charts rendered to PNG, SVG, or PDF with Mermaid CLI |

All six share the Agent Skills format. Codex installation is verified; Kiro and
Claude Code runtime behavior has not been tested. `handoff` additionally needs
Python 3 and a local Kiro Crew install with `kirocrew` on `PATH`.

### Kiro skills (`kiro/`)

| Skill | Use it for |
| --- | --- |
| [codex-review](kiro/codex-review/SKILL.md) | An independent Codex CLI review tracked inside a discuss, plan, or execute bundle |
| [data-debug](kiro/data-debug/SKILL.md) | Read-only inspection of Oracle, PostgreSQL, MySQL, MongoDB, Redis, SQL Server, or Kafka through the bundled Java CLI |
| [deliver-jira-change](kiro/deliver-jira-change/SKILL.md) | Taking one Jira Subtask from verification through plan, implementation, GitLab MR, and developer-performed merge |
| [discuss](kiro/discuss/SKILL.md) | **Deprecated, will be removed; use `plan`.** Persistent discussion workflow backed by a Markdown record bundle |
| [plan](kiro/plan/SKILL.md) | Plan-first workflow producing an approvable Markdown plan bundle |
| [execute](kiro/execute/SKILL.md) | Executing and tracking evidence for an approved plan or discussion bundle |
| [handoff-execute](kiro/handoff-execute/SKILL.md) | Handing an accepted bundle to a separate `kiro-cli` worker that always runs on the Auto model and runs `$kiro-execute`, then reconciling and re-simplifying it |
| [interact-with-git-platform](kiro/interact-with-git-platform/SKILL.md) | GitHub, GitLab, and Gitea work through `gh`, `glab`, and `gt` (legacy `tea` fallback) |
| [interact-with-jira](kiro/interact-with-jira/SKILL.md) | Jira Cloud work through Atlassian Rovo MCP |
| [interactive-test](kiro/interactive-test/SKILL.md) | Approved test scenarios run through Playwright MCP (web), Maestro MCP (mobile), API, database, performance, or security checks |
| [simplify](kiro/simplify/SKILL.md) | Simplifying recently changed code while preserving behavior |
| [technical-diagrams](kiro/technical-diagrams/SKILL.md) | **Deprecated, use `chart-visualize`.** Validated architecture, workflow, sequence, and state diagrams as standalone HTML |
| [update-agent-docs](kiro/update-agent-docs/SKILL.md) | Refreshing `.kiro/steering/` routing docs for a repository |

`kiro/mode-guard/` is not a skill: it holds optional kiro-cli hooks that enforce
the discuss, plan, and execute mode rules. See its
[README](kiro/mode-guard/README.md) for installation.

### Claude Code skills (`claude/`)

| Skill | Use it for |
| --- | --- |
| [data-debug](claude/data-debug/SKILL.md) | Read-only inspection of Oracle, PostgreSQL, MySQL, MongoDB, Redis, SQL Server, or Kafka through the bundled Java CLI |
| [deliver-jira-change](claude/deliver-jira-change/SKILL.md) | Taking one Jira Subtask from verification through plan, implementation, GitLab MR, and developer-performed merge |
| [discuss](claude/discuss/SKILL.md) | **Deprecated, will be removed; use `plan`.** Persistent discussion workflow backed by a Markdown record bundle |
| [plan](claude/plan/SKILL.md) | Plan-first workflow producing an approvable Markdown plan bundle |
| [execute](claude/execute/SKILL.md) | Executing and tracking evidence for an approved plan or discussion bundle |
| [handoff-execute](claude/handoff-execute/SKILL.md) | Handing an accepted bundle to a separate `claude -p` worker (Sonnet by default) running `/execute`, then reconciling and re-simplifying it |
| [interact-with-git-platform](claude/interact-with-git-platform/SKILL.md) | GitHub, GitLab, and Gitea work through `gh`, `glab`, and `gt` (legacy `tea` fallback) |
| [interact-with-jira](claude/interact-with-jira/SKILL.md) | Jira Cloud work through Atlassian Rovo MCP |
| [interactive-test](claude/interactive-test/SKILL.md) | Approved test scenarios run through Playwright MCP (web), Maestro MCP (mobile), API, database, performance, or security checks |
| [technical-diagrams](claude/technical-diagrams/SKILL.md) | **Deprecated, use `chart-visualize`.** Validated architecture, workflow, sequence, and state diagrams as standalone HTML |
| [update-agent-docs](claude/update-agent-docs/SKILL.md) | Refreshing `CLAUDE.md` / `AGENTS.md` agent docs for a repository |

`simplify` is not ported; use [skills/simplify](skills/simplify/SKILL.md).
`claude/mode-guard/` is the Claude Code port of the Kiro mode guard hooks for
`discuss`, `plan`, and `execute`, and `claude/statusline/` is a shareable status
line, `claude/skill-reread/` is a hook reminding the agent to re-read its skills
after compaction, `claude/bash-guard/` holds hooks denying broad `pkill`/`taskkill`/`Stop-Process`
and `rm -f`/`Remove-Item -Force` commands, `claude/desktop-session-id/` is a mod showing the desktop session ID,
`claude/copy-session-name/` is a mod adding `/copy-name` to copy the session name, and
`claude/jev-mods/` holds five mods that call TypeSafe's Jev model (file search,
skill picking, log triage, next-prompt suggestions, an `interactive-test` add-on); none is a skill.

## Install

Install individual skills rather than the entire catalog. Read the instructions
before enabling them. Installation copies files; updates require installing a
new copy or updating your local checkout. Preserve local edits before replacing
an existing skill.

Clone this repository, then copy the skill folder you want. The examples use `<name>` for the folder
name and assume the destination does not already exist.

| Platform | Source folder | Destination | Invoke |
| --- | --- | --- | --- |
| Codex | `skills/<name>` | `${CODEX_HOME:-$HOME/.codex}/skills/<name>` | `$<name>` |
| Kiro | `skills/<name>` or `kiro/<name>` | `~/.kiro/skills/<name>` (global) or `.kiro/skills/<name>` (workspace) | `/<name>`, or `$kiro-<name>` for `kiro/` skills |
| Claude Code | `skills/<name>` or `claude/<name>` | `~/.claude/skills/<name>` (personal) or `.claude/skills/<name>` (project) | `/<name>` |

```sh
# Codex, for example test-audit
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R <repo>/skills/test-audit "${CODEX_HOME:-$HOME/.codex}/skills/test-audit"

# Claude Code, for example discuss
mkdir -p ~/.claude/skills
cp -R <repo>/claude/discuss ~/.claude/skills/discuss
```

Notes:

- Codex: the optional `agents/openai.yaml` supplies Codex UI metadata.
- Kiro: custom agents may need their `resources` to include the corresponding
  `skill://` path.
- Claude Code: these instructions target Claude Code, not the Claude web
  application's upload workflow.

### Bulk sync scripts

Both scripts are one-way and require `rsync`: repository files overwrite their
destination copies, destination-only files are kept, and `.git`, `.serena`,
`.DS_Store`, `__pycache__`, and `*.pyc` are excluded. A generated `cli/target/`
in a destination skill (the bundled `data-debug` CLI build) is removed so the
next use rebuilds it from the synced sources. All names are validated
before copying starts, so an invalid name does not leave a partial sync.
Afterwards the script re-diffs source against destination and exits with code
`2` on drift. On Windows, use the PowerShell counterparts
`scripts/sync-kiro-skill.ps1` and `scripts/sync-claude-skill.ps1`, which take the
same arguments and environment variables, need no `rsync`, and copy with the
same exclusions. Each script also syncs the portable skills under `skills/`; when
a platform folder and `skills/` hold a skill of the same name (for example
`kiro/simplify` and `skills/simplify`), the platform copy wins.

**Kiro skills to Kiro Crew.** `scripts/sync-kiro-skill.sh` syncs `kiro/` and
`skills/` into a local Kiro Crew install at `~/.kiro/crew/skills/kiro-skill/<name>/`
and never touches `~/.kiro/crew/skills/imported/codex/`. Set `KIRO_SKILLS_DEST`
to sync to a different skills root.

```sh
./scripts/sync-kiro-skill.sh                 # every skill under kiro/ and skills/
./scripts/sync-kiro-skill.sh discuss execute # only the named skills
```

**Claude Code skills and hooks.** `scripts/sync-claude-skill.sh` syncs `claude/`
and `skills/` into `~/.claude/skills/<name>/`. Set `CLAUDE_SKILLS_DEST` to sync elsewhere, for
example `.claude/skills` for project use. Syncing `interactive-test` also adds an
allow rule for its key-listing script to `~/.claude/settings.json` (backup in
`settings.json.bak`). The two install scripts add the mode
guard hooks and the status line to `~/.claude/settings.json`; see
[claude/mode-guard/README.md](claude/mode-guard/README.md) and
[claude/statusline/README.md](claude/statusline/README.md). For the post-compaction
skill re-read hook, see [claude/skill-reread/README.md](claude/skill-reread/README.md); for the
Bash guard hooks, [claude/bash-guard/README.md](claude/bash-guard/README.md). For the desktop
session ID mod, see
[claude/desktop-session-id/README.md](claude/desktop-session-id/README.md); for the
copy session name mod, [claude/copy-session-name/README.md](claude/copy-session-name/README.md); for
the Jev mods, [claude/jev-mods/README.md](claude/jev-mods/README.md).

```sh
./scripts/sync-claude-skill.sh                 # every skill under claude/ and skills/
./scripts/sync-claude-skill.sh discuss execute # only the named skills
claude/mode-guard/install.sh                   # mode guard hooks
claude/statusline/install.sh                   # status line
claude/skill-reread/install.sh                 # post-compaction skill re-read hook
claude/bash-guard/install.sh                   # deny broad kill and rm -f commands
claude/desktop-session-id/install.sh           # desktop session ID mod
claude/copy-session-name/install.sh            # /copy-name mod
claude/jev-mods/install.sh                     # Jev mods (asks for TYPESAFE_API_KEY)
```

Each `install.sh` under `claude/` has an `install.ps1` next to it for Windows
PowerShell 5.1 or later; it needs `python3`, `python`, or `py` on `PATH`:

```powershell
.\scripts\sync-claude-skill.ps1                 # every skill under claude/ and skills/
.\scripts\sync-claude-skill.ps1 discuss execute # only the named skills
.\claude\mode-guard\install.ps1                  # mode guard hooks (-Project for .\.claude\settings.json)
.\claude\statusline\install.ps1                  # status line
.\claude\skill-reread\install.ps1                # post-compaction skill re-read hook
.\claude\bash-guard\install.ps1                  # deny broad kill and rm -f commands
.\claude\desktop-session-id\install.ps1          # desktop session ID mod
.\claude\copy-session-name\install.ps1           # /copy-name mod
.\claude\jev-mods\install.ps1                    # Jev mods (-Only, -Settings, -Uninstall)
```

If script execution is blocked, run a script with
`powershell -ExecutionPolicy Bypass -File <script>`.

## Compatibility and versions

The common entrypoint uses YAML `name` and `description`, Markdown instructions,
and relative references. It does not require platform-specific tool names or
prompt substitutions. `agents/openai.yaml` is Codex-specific metadata, not a
shared permission policy.

`main` contains current work. Use a commit SHA when you need a reproducible version. Format compatibility does not imply identical activation
or results across agents. CI checks package structure, metadata, and local
reference links for `skills/` only; behavioral claims require an actual run on
the named platform.

## Sources and contribution

See [CONTRIBUTING.md](CONTRIBUTING.md) for submission guidance and
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for provenance.
Licensed under [MIT](LICENSE).

Official documentation: [Codex skills](https://developers.openai.com/codex/skills/),
[Kiro skills](https://kiro.dev/docs/skills/),
[Claude Code skills](https://code.claude.com/docs/en/skills).
