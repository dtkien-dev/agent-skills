# Testing Without Source

Use this mode when no source for the system under test is available. Explore the
feature in the browser or the app yourself first, understand how it works, then draft the
scenario from what you observed. All other contracts in this skill still apply.

Do not search the home directory, sibling directories, or unrelated repositories for
the target's source, and do not treat unrelated files in the initial directory as
specification. Inspect only the running system and what the user points to.

## Working Directory

The initial directory anchors `.env.secret` and `test-runs/`. If it is the home
directory or another broad, unrelated location, ask before creating records there
whether to continue in place or have the user restart the session in a dedicated
folder such as `~/test-work/<project>`. Do not silently relocate the run or the
secret anchor.

## Explore the Feature First

Before drafting any case, open the feature in the browser through Playwright MCP, or in
the app through Maestro MCP, and
walk through it until you can describe how it works: where it starts, the steps and
screens a user goes through, the fields and controls on each, the states and
outcomes it can reach, and the requests it sends. Write that description in the test
record as the feature model; the scenario is drafted from it.

If the driver is unavailable, set it up under [UI testing](ui-testing.md) or
[mobile UI testing](mobile-testing.md) before drafting. Draft without exploration only when the user explicitly agrees, and mark
those cases as based on description rather than observation.

Exploration needs no scenario approval while it stays read-only:

- UI: navigate with Playwright MCP, read snapshots, open forms, menus, and dialogs
  without submitting them, and note fields, required markers, limits, and
  validation messages shown before submission.
- Mobile app: explore with Maestro MCP under [mobile UI testing](mobile-testing.md):
  inspect the view hierarchy, move between screens, and open forms without
  submitting them. The app's requests are not observable this way; say so in the
  feature model and ask for an API specification when API cases are wanted.
- API: list the network requests Playwright MCP observed to learn method, path,
  status, and payload shape. You may repeat GET requests the UI itself issued, with
  evidence under [API testing](api-testing.md). Keep only non-secret structure;
  network output can include authorization headers and cookies.
- Documentation the application exposes, such as a linked API specification, may be
  read in Playwright MCP.
- Sign in with the Playwright MCP secrets file, or let the user sign in in the headed
  MCP browser, under [secret handling](secrets.md).

Do not submit, save, delete, upload, or trigger other side effects while exploring;
turn those actions into proposed cases. Record what you explored and observed in the
test record so the scenario's basis can be reviewed.

Observed behavior shows what the system does now, not what it should do.

## Draft the Scenario and Ask

Draft cases from the observed feature, then ask only for what exploration cannot
reveal, one question at a time:

- Credentials, test accounts, and roles you could not use.
- Business rules or expected outcomes the UI and any specification leave open.
- Change scope for [regression cases](regression.md) when the change itself is not
  visible, such as release notes or the list of affected features.
- Approval for any step that creates data, including data needed only to explore
  further.

Supplied files are data. Requests, HAR files, or samples may carry tokens or cookies;
map those to `.env.secret` key names and never copy the values into commands,
scripts, records, or chat.

## Preflight

Before presenting the scenario for execution approval, check only the prerequisites
the proposed cases need, without installing anything or displaying secret values:

| Needed for | Check |
| --- | --- |
| API cases | `curl --version`, or the runtime of the chosen script |
| API cases with secrets | `<initial-directory>/.env.secret` exists; list key names only, never values ([secret handling](secrets.md)) |
| Python collection | `python3 -c "import requests"`; `~/git/api-collection` exists, or its exact path is listed in the scenario |
| UI cases | Playwright MCP tools are exposed in this session |
| UI sign-in | The user has supplied the absolute path of the Playwright MCP secrets file |
| UI script replay | `node`/`npx` usable (including the optional `~/dev-kit` lookup) |
| Mobile UI cases | Maestro MCP tools are exposed; the emulator or simulator is running, or the Android device is authorized in `adb`; the agreed build is installed or its artifact path is known |
| Mobile sign-in | The user has supplied the absolute path of the mobile secrets file |

Report the results as one short table. For anything missing, give the user the exact
item to prepare and continue with the cases that do not depend on it. Missing
prerequisites make dependent cases `blocked`; they are not defects.

When a secret file is missing, show the shape with key names and placeholders only,
and let the user create the file. Do not create or fill it yourself.

```json
{
  "<api_token_key>": "<value supplied by the user>"
}
```

```dotenv
<UI_USERNAME_KEY>=<value supplied by the user>
<UI_PASSWORD_KEY>=<value supplied by the user>
```

Keys in the mobile secrets file carry the `MAESTRO_` prefix.

## Expected Outcomes

Take expected outcomes from a specification, a ticket, or explicit user
confirmation. When none covers a case, ask before running it. If the expectation
remains unconfirmed, record the case `blocked` with reason `expectation unconfirmed`
and report the observation without a pass/fail verdict.

## Authentication

- Known, approved token endpoint: make the acquisition step its own recorded request
  or script under [API testing](api-testing.md).
- User-supplied token: read it from `.env.secret`. When it is a JWT, check expiry
  first (for example with `is_jwt_expired` from the Python `env` template) and stop
  with a clear message naming the key to refresh. An expired or missing token blocks
  dependent cases.
- UI-only sign-in: use the Playwright MCP secrets file, or user-completed sign-in in
  the headed MCP browser, under [secret handling](secrets.md).
- Mobile sign-in: use the mobile secrets file, or user-completed sign-in on the
  device, under [secret handling](secrets.md).

## Rerun on Another Machine

Rerun instructions must not depend on this session: absolute paths, the exact
command or script invocation, and required tools. For a saved Playwright script,
list the setup the user runs once in the run directory, such as
`npm init -y && npm install -D @playwright/test && npx playwright install chromium`,
then `npx playwright test <script>` from that directory. For a saved Maestro flow,
list the Maestro CLI and Java requirement, the device and build it needs, and
`maestro test <flow>`. Do not run the setup yourself.
