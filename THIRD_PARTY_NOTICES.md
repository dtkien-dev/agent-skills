# Third-party notices

## test-audit

Adapted from OpenClaw's `.agents/skills/test-audit/SKILL.md` and `CAMPAIGN.md`:
https://github.com/openclaw/openclaw/tree/main/.agents/skills/test-audit

Source snapshot inspected: `4c88390c72d79ff11e1b450c697d473e8a2ebf5a`.

Copyright (c) 2026 OpenClaw Foundation. MIT licensed; the copyright and
permission notice is retained in the repository [LICENSE](LICENSE) and the
distributable skill's [LICENSE](skills/test-audit/LICENSE).

Adaptation removes OpenClaw-specific test runners, companion skills, PR flows,
and repository assumptions. Instructions support portable execution, scoped
authorization, optional delegation, and explicit validation limitations.

## Local skill adaptations

`surgical-coding`, `code-review`, and `simplify` were imported from the owner's
local skill collection and adapted for this repository. The local packages
contained no separate license or upstream source URL. `code-review` described
its workflow as Claude-Code-inspired; this is a description of inspiration,
not a claim of Anthropic authorship or endorsement. These entries do not have a
verified upstream commit history.

Changes make tool selection optional, remove Codex-only wording, and require
authorized delegation rather than assuming invocation grants permission for
subagents. The original locally installed versions remain unchanged.
