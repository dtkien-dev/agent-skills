# UI Testing

This file covers web UI in a browser. For a native Android or iOS app, read
[mobile UI testing](mobile-testing.md).

## Playwright MCP Driver

Web UI cases always run through Playwright MCP. Do not substitute Claude in Chrome, a
built-in browser tool, `playwright-cli`, or another browser surface, and do not offer a driver switch when
Playwright MCP is unavailable.

Discover the exposed Playwright MCP browser tools and read their current tool
documentation before use. Navigate and act using fresh page snapshots or other
supported observations; use screenshots for visual claims. The MCP browser profile
may not share the user's own browser sign-in or state.

## MCP Setup and Diagnosis

If Playwright MCP is unavailable, inspect the active client's MCP tool exposure,
Node.js prerequisites (including the `~/dev-kit` lookup in `SKILL.md`), and existing MCP configuration without displaying secrets.
Claude Code registers MCP servers with `claude mcp add` (scoped `local`, `project`,
or `user`) or a project `.mcp.json`; `claude mcp list` and `/mcp` show the current
state, and the tools appear as `mcp__playwright__<tool>`. A typical registration that
loads the separate sign-in dotenv file is
`claude mcp add playwright -- npx @playwright/mcp@latest --secrets <absolute-secrets-file>`,
or the equivalent `.mcp.json` entry:

```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest", "--secrets", "<absolute-secrets-file>"]
    }
  }
}
```

Check the current official Claude Code and Playwright MCP setup instructions rather than assuming a fixed command, file shape, or
precedence. Explain the exact local change needed and obtain approval before
installing packages or changing client configuration. Keep the change limited to
the Playwright MCP server; preserve other servers and settings.

If HTTPS navigation fails because the browser does not trust the certificate (for
example, `ERR_CERT_AUTHORITY_INVALID` in WSL without the Windows CA), configure
Playwright MCP with `--ignore-https-errors` and retry the same navigation. Apply
the bypass only to that MCP server and the authorized test environment; do not
disable TLS verification globally. Follow the configuration approval rule above,
and record the bypass and the result of the retry in the test evidence.

After configuration, verify that the client exposes Playwright MCP browser tools and
that a harmless navigation or snapshot works. If the client needs a restart or new
session, save the current run and workflow checkpoint, tell the user what to restart,
then verify after reconnection. Do not claim that a successful config command alone
proves tool availability. If setup still fails, investigate the actual error, report
what was checked and what remains unknown, and mark affected UI cases `blocked`.

Screenshots and other files the MCP server writes land in its own output location.
Copy them into the case's evidence folder and link them; do not leave the only copy
in a temporary directory.

## Reusable Playwright Script

For each approved UI scenario, save an executable Playwright Test script as a
test-run artifact. With an active `/discuss`, `/plan`, or `/execute` workflow, the
artifact belongs under that exact bundle; otherwise place it under the standalone
`test-runs/` directory. Link its relative path from the test-case Markdown and record
dependencies, setup, a rerun command, and expected assertions. Match the approved
steps and effects. Design the script to be rerunnable: generate unique test data per
run, include the approved cleanup, and list the replay's effects in the scenario. Use stable locators and meaningful assertions, not only navigation
or click commands. Keep URLs and non-secret sample data configurable where needed for
rerun; never embed credentials, session files, or captured browser profiles. Follow
[secret handling](secrets.md) for authentication.

The script is source code. In an active `/discuss` or `/plan`, record the intended
artifact path and scenario, then follow that workflow's execute handoff before
creating it. During `/execute`, record the bounded action before writing the script,
including any bundle-path exception to the dedicated-worktree rule. Do not use this
skill to bypass an active workflow's source-code boundary.

The script must replay. After the MCP run, replay it end-to-end with
`npx playwright test <script>` under `Replay` in [evidence](evidence.md), and record
the result; the MCP case result and the replay result are separate claims.

### Evidence in the Script

The script captures the case's script-side evidence under [evidence](evidence.md) on
every run. Set `use: { video: 'on', trace: 'off' }` and an `outputDir` in the
Playwright config, and copy the video into the case folder after the replay. A
minimal pattern; adapt the case ID, steps, and assertions:

```ts
import { test, expect, type Page, type Locator } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';

const dir = process.env.EVIDENCE_DIR ?? 'evidence/T001';
const SECRET = /^(authorization|cookie|set-cookie|x-api-key)$/i;
const redact = (h: Record<string, string>) =>
  Object.fromEntries(Object.entries(h).map(([k, v]) => [k, SECRET.test(k) ? `<redacted:${k}>` : v]));

// Raw screenshot, plus a red-boxed copy around `target` when given.
async function shot(page: Page, name: string, target?: Locator) {
  for (const sub of ['screenshots', 'annotated']) mkdirSync(`${dir}/${sub}`, { recursive: true });
  await page.screenshot({ path: `${dir}/screenshots/${name}.png` });
  if (!target) return;
  const box = await target.boundingBox();
  if (!box) throw new Error(`${name}: target is not visible`);
  await page.evaluate((b) => {
    const d = document.createElement('div');
    d.id = '__evidence_box';
    Object.assign(d.style, {
      position: 'fixed', left: `${b.x - 4}px`, top: `${b.y - 4}px`,
      width: `${b.width + 8}px`, height: `${b.height + 8}px`,
      border: '3px solid red', zIndex: '2147483647', pointerEvents: 'none',
    });
    document.body.appendChild(d);
  }, box);
  await page.screenshot({ path: `${dir}/annotated/${name}.png` });
  await page.evaluate(() => document.getElementById('__evidence_box')?.remove());
}

test('T001 accepted input', async ({ page }) => {
  const network: object[] = [];
  const consoleLines: string[] = [];
  page.on('console', (m) => consoleLines.push(`[${m.type()}] ${m.text()}`));
  page.on('pageerror', (e) => consoleLines.push(`[pageerror] ${e.message}`));
  page.on('response', async (r) => {
    const req = r.request();
    if (!['fetch', 'xhr', 'document'].includes(req.resourceType())) return;
    network.push({
      method: req.method(), url: req.url(), requestHeaders: redact(await req.allHeaders()),
      requestBody: req.postData(), status: r.status(), responseHeaders: redact(await r.allHeaders()),
      responseBody: req.resourceType() === 'document'
        ? '<html omitted>' : await r.text().catch(() => '<unavailable>'),
    });
  });
  try {
    // Approved steps and assertions; at each assertion call, for example,
    // await shot(page, '02-result', page.getByRole('status'));
  } finally {
    for (const sub of ['network', 'logs']) mkdirSync(`${dir}/${sub}`, { recursive: true });
    writeFileSync(`${dir}/network/T001-network.json`, JSON.stringify(network, null, 2));
    writeFileSync(`${dir}/logs/console.txt`, consoleLines.join('\n'));
  }
});
```

Wait for the last assertion's requests to settle before the `finally` block writes
the files. Before writing, also replace the bodies of sign-in responses and any token
or password fields with `<redacted:name>`; the header filter alone does not cover
them. The red box is drawn after the assertion and removed before the next step.

During the interactive Playwright MCP run, also save the MCP screenshots, the
network requests and console messages it reports (redacted), into the case folder,
and red-box the assertion screenshots with the annotation helper in
[evidence](evidence.md).
