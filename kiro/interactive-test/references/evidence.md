# Scripts and Evidence

Every executed case has its own saved, runnable script and its own evidence folder.
Capture and save every evidence item that applies to the case and can be obtained.
Omit an item only when it cannot be obtained or does not apply, and record why.

## One Script per Case

Save a script for every case, named by case ID, before recording its status:

| Case type | Script |
|---|---|
| Web UI | Playwright Test script, `scripts/T001-<slug>.spec.ts` |
| Mobile UI | Maestro flow, `scripts/T001-<slug>.yaml` (one per platform when they differ) |
| API | Python collection script, or a `.sh` file even for a single `curl` request |
| Database | the query file (`scripts/T001-<slug>.sql`) or a script holding the exact `kiro-data-debug` command |
| Background flow | the trigger script and the observation script |
| Performance, security | the measuring or probing script |

A case may reuse a script that already covers it, such as an earlier regression
script; link that path. One script may cover several cases when it labels each case
ID in its output and assertions. API scripts live where [API testing](api-testing.md)
puts them; the others follow [test records](test-record.md) placement. A case without
its script cannot be recorded as `pass` or `fail`.

## Evidence by Case Type

`●` required whenever obtainable · `◐` required when the case touches it · `–` record
`n/a`.

| Evidence | Web UI | Mobile UI | API | DB | Background | Perf / security |
|---|---|---|---|---|---|---|
| Screenshots | ● | ● | – | – | ◐ | ◐ |
| Red-boxed screenshots | ● | ● | – | – | ◐ | ◐ |
| Video | ● | ● | – | – | – | – |
| API requests and responses | ● | ◐ | ● | – | ◐ | ● |
| Client logs (browser console, device log) | ● | ● | – | – | – | – |
| Service logs | ◐ | ◐ | ◐ | – | ● | ◐ |
| Database state (query and result) | ◐ | ◐ | ◐ | ● | ● | ◐ |
| Script output (stdout, exit code, timing) | ● | ● | ● | ● | ● | ● |

`◐` rows apply when the case creates, changes, or deletes data, or its expected
outcome depends on that layer; for example a UI or API case that saves a record
needs the database row, and a case that triggers server processing needs the service
log lines for this run's identifier.

- **Screenshots**: the start state, each assertion point, the final result, and the
  failure state on failure. Viewport screenshots unless the assertion needs the full page.
- **Red-boxed screenshots**: for each assertion screenshot, a copy with a red box
  around the asserted element or region. Keep the raw screenshot as well. Web scripts
  draw the box in the page (see [UI testing](ui-testing.md)); for any other PNG, run
  `node <skill-dir>/scripts/annotate_screenshot.mjs <raw.png> <annotated.png> <box>...`
  with boxes as `x,y,width,height` or Android bounds `[x1,y1][x2,y2]`, and `--scale`
  when the coordinates are not image pixels (iOS points: the screen scale; CSS
  pixels: `devicePixelRatio`). It uses only Node built-ins. Open each annotated image
  to confirm the box sits on the intended element.
- **Video**: one recording per case from the script replay: Playwright `video: 'on'`,
  or Maestro `startRecording`/`stopRecording`.
- **API requests and responses**: for API cases, the full entry in
  [API testing](api-testing.md). For web UI cases, the `fetch`, `xhr`, and document
  requests the case sent, captured by the script with secret values redacted. A
  native app's requests are not observable: record `unavailable` unless the scenario
  provides a proxy or the app logs them.
- **Client logs**: browser console messages and page errors; `adb logcat` or
  `xcrun simctl spawn <device> log stream` filtered to the app.
- **Service logs**: read-only lines from logs the agent can reach (container or pod
  logs, log files, an observability query), filtered by this run's identifier or
  time window. Save the command beside the excerpt.
- **Database state**: the query, its result, and the time, scoped by this run's
  identifiers, before and after the action when the case changes data; read-only
  under [technical checks](technical-checks.md).

## Folder Layout

```
scripts/T001-<slug>.spec.ts
evidence/T001/
  manifest.md
  screenshots/   annotated/   video/
  network/       logs/        db/        output/
```

Create only the subfolders the case uses. With an active workflow, use the same
layout under that bundle as linked artifacts. Copy files a tool wrote elsewhere (MCP
output folders, `test-results/`, Maestro output) into the case folder; never leave
the only copy in a temporary directory.

`manifest.md` lists every evidence row of the table above for the case:

```markdown
# T001 evidence
Script: ../../scripts/T001-accepted-input.spec.ts · Replay: pass (2026-11-11 10:42 +07:00)

| Evidence | Status | Files | Note |
|---|---|---|---|
| Screenshots | saved | screenshots/01-form.png, screenshots/02-result.png | |
| Red-boxed screenshots | saved | annotated/02-result.png | success toast |
| Video | saved | video/T001.webm | |
| API requests and responses | saved | network/T001-network.json | POST /api/orders 201 |
| Client logs | saved | logs/console.txt | no errors |
| Service logs | unavailable | | no log access in this environment |
| Database state | saved | db/T001-after.md | order row for run ID r-20261111-01 |
| Script output | saved | output/T001-replay.txt | exit 0 |
```

Status is `saved`, `unavailable` (applies but could not be obtained; name the
reason: missing access or tool, not observable on the platform, or a secret visible
with no safe view), or `n/a` (does not apply; name why). Before recording the case
status, confirm every row is filled and every `saved` file exists. Capture any
obtainable item still missing first. `unavailable` does not block the status, but the
report lists it.

## Secrets in Evidence

Apply [secret handling](secrets.md) to every file. Screenshots, video, and network
captures are not redacted by any tool:

- Record video and take screenshots only while secret fields are masked. A password
  field showing dots is safe; a visible token, one-time code, or unmasked password is
  not. Run a step that shows a secret in clear text outside the recording, or record
  that item `unavailable`.
- Capture network data through the redacting pattern in [UI testing](ui-testing.md),
  not raw HAR or traces. Replace `Authorization`, `Cookie`, `Set-Cookie`, and token or
  password fields with `<redacted:name>`.
- Run the evidence secret check in [API testing](api-testing.md) on the whole
  evidence folder. It cannot read images or video: open each image before keeping it,
  and keep secret-bearing steps out of recordings.

## Replay

Before reporting, run every saved script again from its file, as the user would:

- Playwright scripts and Maestro flows replay end-to-end; the replay produces the
  script-side evidence (video, red-boxed screenshots, network, console).
- Design scripts to be rerunnable: generate unique test data per run and include the
  approved cleanup. List the replay's effects in the scenario so its approval covers
  them.
- A script that fails to replay is a test-tool defect: fix it and replay again. A
  replay result that contradicts the interactive result makes the case `fail` or
  needs a new run; do not keep the more favorable result.
- Only when an effect cannot be repeated by nature (a one-time code, a once-per-account
  action) record `not replay-verified: <reason>` and list it in the report.

Record each replay's command, time, exit status, and output file in the manifest.

## Rerun Guide

Write a rerun guide in the record (standalone: an `## Rerun guide` section in
`index.md`) and repeat it at the end of the final report, so the user can rerun every
script alone on another machine:

1. Prerequisites: tool versions and install commands (for example `node` 18+,
   `npm i -D @playwright/test`, `npx playwright install chromium`, `maestro`, Python
   packages), and the absolute tool paths used when found under `~/dev-kit`.
2. Secrets: each secrets file path, its required key names (never values), and the
   format.
3. Device, app build, or target URL and environment the scripts expect.
4. For each case in ID order: working directory, the exact command, the expected
   result, and where its output and evidence land.
5. Cleanup commands, and any case marked `not replay-verified` with its reason.
