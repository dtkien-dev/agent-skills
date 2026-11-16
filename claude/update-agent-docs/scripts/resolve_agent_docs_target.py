#!/usr/bin/env python3
"""Resolve the writable source of truth for a repository's Claude Code agent docs.

Claude Code auto-loads a root ``CLAUDE.md`` (and ``CLAUDE.md`` files in parent and
nested directories as it works in them), and expands ``@path`` imports inside them.
This resolver finds the one file that should act as the top-level routing index:

* a root ``CLAUDE.md`` that is only a thin ``@AGENTS.md`` import shim routes edits to
  ``AGENTS.md`` so the cross-tool doc stays the single source of truth;
* a root ``CLAUDE.md`` with real content is refreshed in place;
* a root ``AGENTS.md`` without ``CLAUDE.md`` stays the target, and a ``CLAUDE.md``
  shim containing ``@AGENTS.md`` is proposed so Claude Code loads it;
* otherwise a new root ``CLAUDE.md`` is created.

Symlinked targets are resolved, and any target outside the anchor or inside a Git
repository nested under it requires explicit user confirmation. So does a directory
that is relative, unchecked by ``--session-anchor``, or neither that anchor nor inside
its ``.worktrees/`` parent.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path


IMPORT_RE = re.compile(r"^\s*@(\S+)\s*$")
SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "target", ".venv", "venv", "__pycache__"}


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def imports_in(content: str) -> list[str]:
    return [m.group(1) for line in content.splitlines() if (m := IMPORT_RE.match(line))]


def is_thin_import_shim(content: str) -> bool:
    """True when every non-blank, non-heading line is an ``@path`` import."""
    meaningful = [
        line for line in content.splitlines()
        if line.strip() and not line.lstrip().startswith("#") and not line.strip().startswith("<!--")
    ]
    return bool(meaningful) and all(IMPORT_RE.match(line) for line in meaningful)


def find_nested_claude_docs(repo_root: Path) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        current = Path(dirpath)
        if current == repo_root:
            continue
        for name in ("CLAUDE.md", "AGENTS.md"):
            if name in filenames:
                found.append(str(current / name))
    return sorted(found)


def find_other_agent_docs(repo_root: Path) -> list[str]:
    found = []
    for name in ("CLAUDE.local.md", ".cursorrules", ".windsurfrules", ".clinerules", "GEMINI.md"):
        candidate = repo_root / name
        if candidate.exists():
            found.append(str(candidate))
    for legacy_dir in (".claude/rules", ".kiro/steering", ".cursor/rules", ".github/copilot-instructions.md",
                       ".devin/rules", ".windsurf/rules", ".gemini"):
        candidate = repo_root / legacy_dir
        if candidate.exists():
            found.append(str(candidate))
    return found


def nested_git_repo(path: Path, repo_root: Path) -> Path | None:
    """Return the Git repository below ``repo_root`` that contains ``path``, if any."""
    root = repo_root.resolve()
    for parent in path.resolve().parents:
        if parent == root:
            break
        if (parent / ".git").exists():
            return parent
    return None


def with_repo_boundary(result: dict[str, object], repo_root: Path) -> dict[str, object]:
    target_path = Path(str(result["target_path"]))
    inside_repo = is_relative_to(target_path, repo_root)
    result["target_inside_repo"] = inside_repo
    nested_repo = nested_git_repo(target_path, repo_root) if inside_repo else None
    result["requires_confirmation"] = not inside_repo or nested_repo is not None
    if not inside_repo:
        result["warning"] = "Resolved target is outside the repository; get explicit user confirmation before editing it."
    if nested_repo is not None:
        result["warning"] = f"Resolved target is inside nested Git repository {nested_repo}; get explicit user confirmation before editing it."
    return result


def with_anchor_guard(
    result: dict[str, object], session_anchor: str | None, requested_dir: str | None, repo_root: Path
) -> dict[str, object]:
    """Require confirmation unless the resolved directory is provably the session anchor."""
    problems = []
    if requested_dir is not None and not Path(requested_dir).expanduser().is_absolute():
        problems.append(f"Relative directory {requested_dir!r} depends on the shell's current directory.")
    if session_anchor is None:
        problems.append("No --session-anchor was passed, so the directory cannot be checked against where the session was opened.")
    elif not Path(session_anchor).expanduser().is_absolute():
        problems.append(f"--session-anchor {session_anchor!r} is not an absolute path.")
    else:
        anchor = Path(session_anchor).expanduser().resolve()
        result["session_anchor"] = str(anchor)
        if repo_root != anchor and anchor / ".worktrees" not in repo_root.parents:
            problems.append(f"Directory {repo_root} is not the session anchor {anchor}.")
    if problems:
        result["requires_confirmation"] = True
        existing = [str(result["warning"])] if "warning" in result else []
        result["warning"] = " ".join(existing + problems + ["Use the session anchor unless the user named this path or /execute passed it."])
    return result


def resolve_target(repo_root: Path) -> dict[str, object]:
    claude_md = repo_root / "CLAUDE.md"
    agents_md = repo_root / "AGENTS.md"
    common = {
        "claude_md_path": str(claude_md),
        "nested_agent_docs_found": find_nested_claude_docs(repo_root),
        "other_agent_docs_found": find_other_agent_docs(repo_root),
    }

    if claude_md.exists():
        resolved_claude = claude_md.resolve()
        content = read_text(claude_md)
        imports = imports_in(content)
        common["claude_md_imports"] = imports
        common["claude_md_is_symlink"] = claude_md.is_symlink()
        if is_thin_import_shim(content) and len(imports) == 1:
            imported = (claude_md.parent / imports[0]).expanduser()
            if imported.exists():
                return with_repo_boundary({
                    **common,
                    "mode": "refresh_imported_doc",
                    "target_path": str(imported.resolve()),
                    "target_exists": True,
                    "reason": f"CLAUDE.md only imports @{imports[0]}; refresh the imported file as the single source of truth.",
                }, repo_root)
        return with_repo_boundary({
            **common,
            "mode": "refresh_existing_claude_md",
            "target_path": str(resolved_claude),
            "target_exists": True,
            "reason": "Found a root CLAUDE.md with its own content; refresh it in place.",
        }, repo_root)

    if agents_md.exists():
        return with_repo_boundary({
            **common,
            "mode": "refresh_agents_md_add_claude_import",
            "target_path": str(agents_md.resolve()),
            "target_exists": True,
            "proposed_claude_md_content": "@AGENTS.md\n",
            "reason": (
                "AGENTS.md exists but CLAUDE.md does not; refresh AGENTS.md and create a root "
                "CLAUDE.md containing '@AGENTS.md' so Claude Code loads it."
            ),
        }, repo_root)

    return with_repo_boundary({
        **common,
        "mode": "create_claude_md",
        "target_path": str(claude_md),
        "target_exists": False,
        "reason": "No root CLAUDE.md or AGENTS.md; create CLAUDE.md as the top-level routing index.",
    }, repo_root)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo_root", nargs="?", help="Directory to resolve agent docs for when the user named it or /execute passed it; defaults to the session anchor")
    parser.add_argument("--session-anchor", help="Absolute directory where the user opened the session")
    args = parser.parse_args()

    repo_root = Path(args.repo_root or args.session_anchor or os.getcwd()).expanduser().resolve()
    result = with_anchor_guard(resolve_target(repo_root), args.session_anchor, args.repo_root, repo_root)
    result["repo_root"] = str(repo_root)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
