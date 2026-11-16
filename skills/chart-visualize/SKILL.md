---
name: chart-visualize
description: Draw diagrams and charts as Mermaid source and render them to static PNG, SVG, or PDF with Mermaid CLI (mmdc). Use when the user asks to visualize, diagram, or chart something - flowcharts, architecture or infrastructure views, sequence/API call flows, state machines, ER/data models, class diagrams, Gantt timelines, pie or xy charts, mindmaps, git graphs - or to render or fix existing Mermaid. Output is a committed .mmd file plus an image for READMEs, docs, Jira, Confluence, or merge requests. Replaces the deprecated technical-diagrams skill.
license: MIT
metadata:
  short-description: Mermaid source rendered to images with Mermaid CLI
---

# Chart Visualize

Write the smallest correct Mermaid source, render it with the bundled script, and prove the image exists. Keep token use low: do not generate HTML, SVG by hand, or styling engines.

## Workflow

1. **Scope.** Identify the diagram purpose, audience, and output format (default `png`). When the diagram must reflect real code or infrastructure, read the relevant files first and draw only what the evidence shows; mark assumptions in the reply, not in the diagram.
2. **Pick the type.** Use [references/syntax.md](references/syntax.md) to choose the Mermaid diagram type and copy its minimal pattern. Prefer one focused diagram over one giant diagram; split when a diagram exceeds about 30 nodes.
3. **Write the source** to `<name>.mmd` next to where the image will live (default `docs/diagrams/` if the repo has `docs/`, otherwise the current directory). Follow the safety rules below.
4. **Render.**
   - POSIX: `sh <skill-dir>/scripts/render.sh <name>.mmd [out.png|out.svg|out.pdf]`
   - Windows PowerShell: `<skill-dir>/scripts/render.ps1 <name>.mmd [out.png]`
   The script uses `mmdc` when installed, otherwise `npx -y @mermaid-js/mermaid-cli`, and passes a fixed theme, white background, and 2x scale for PNG.
5. **Fix loop.** On a non-zero exit, read the parse error, fix the reported line, and re-render. Stop after 3 failed attempts and show the user the error and the source.
6. **Verify.** Confirm the script printed `OK <path> <bytes>`. When an image viewer or file-reading tool is available, look at the PNG once to check that labels are readable and the layout is sensible.
7. **Report** the `.mmd` path, the image path, and a one-line summary of what the diagram shows.

## Syntax Safety Rules

- Quote every label that contains spaces, punctuation, parentheses, colons, slashes, or non-ASCII text: `A["Gửi yêu cầu (POST /orders)"]`.
- Use short ASCII node IDs (`api`, `db1`); put human text in labels only.
- Never use the bare word `end` as a node ID or lowercase label; write `End` or quote it.
- Escape `#` and `;` in labels with `#35;` and `#59;`; avoid `"` inside labels (use `'`).
- Do not add `%%{init}%%` theme blocks unless the user asks for custom styling; the render script sets the theme.

## Environment

- Requires Node.js 18+. The first run downloads Mermaid CLI and, when missing, the matching `chrome-headless-shell` into the Puppeteer cache; this can take a minute.
- In containers, WSL, or as root, Chromium may need `--no-sandbox`; the script sets this automatically through a temporary Puppeteer config.
- If Chromium fails to launch on Linux because of missing shared libraries, report the missing library from the error and ask the user to install it; do not try to install system packages.
- Set `MMDC_THEME` (`default`, `neutral`, `dark`, `forest`) or `MMDC_BG` (for example `transparent`) to override the defaults.

## Out of Scope

Interactive HTML, animated traces, and video export are not supported. If the user needs them, say so instead of hand-building HTML.
