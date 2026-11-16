# Secret Handling

## Source and Lifetime

Capture the initial working directory before changing directories or choosing
worktrees (the session's primary working directory). Bind this run to its absolute secret paths:

- `<initial-directory>/.env.secret` — the JSON source that API scripts read.
- The Playwright MCP secrets file — a separate dotenv file (`KEY=value`) holding only
  the keys web UI sign-in needs. The user creates it and supplies its absolute path.
- The mobile secrets file — a separate dotenv file whose keys carry the `MAESTRO_`
  prefix, holding only the keys mobile sign-in needs. The user creates it and
  supplies its absolute path. Needed only when the run has mobile cases with secrets.

Store these paths and the required key names in the test record; never store their
values there. Do not search unrelated directories, infer a different file from a later
CWD, or copy any secret file beside generated scripts. Do not generate the dotenv
file, convert `.env.secret` into it, or rewrite `.env.secret` to suit a parser.

Load the needed values into temporary runtime variables when a sensitive step needs
them. Parse the agreed format as data; do not shell-source/eval the file. Do not use
`cat`, `printenv`, `echo`, verbose shell tracing, or a tool result that dumps credential
values into conversation merely to inspect them. Format/key discovery must omit values.
Validate presence and usable types without including their values in errors.

To discover key names, run only the bundled
`python3 <skill-dir>/scripts/list_secret_keys.py <absolute-secrets-file>`, which prints
key names (dotenv or JSON) and never values. Do not Read, `cat`, `grep`, or parse a
secrets file any other way. Choose the keys the approved scenario needs from that list
yourself and ask the user only when the choice is ambiguous. Never open the Playwright
MCP secrets file beyond this listing; the MCP server loads its values.

Do not invent credentials, hardcode them in scripts, place them in command arguments,
or persist them to reports, screenshots, workflow records, or skill assets. File
writeback or token persistence needs explicit scenario authorization. Missing files,
keys, unusable values, or a required authentication step outside scope block affected
cases; they do not justify guessing or silently changing the source.

## Browser Steps

Pass UI credentials through Playwright MCP's `--secrets <dotenv path>` option. The
server loads the file; the model types the secret's key name as a placeholder, the
server substitutes the real value on the page, and matching plain text in tool
responses is redacted. Read the current Playwright MCP documentation for the exact
placeholder form before first use. Configuring `--secrets` changes client MCP
configuration and follows the setup approval rule in [UI testing](ui-testing.md).

This redaction is a convenience, not a security boundary: it matches plain text only,
so transformed values (for example base64) can still appear, and traces, HAR files,
and storage state are not redacted. Do not enable those outputs for secret-bearing
steps, and do not claim that tool arguments or the runtime's own telemetry are free
of credentials. Screenshots and video are not redacted either: capture them only
while secret fields are masked, and capture network evidence through the redacting
pattern in [UI testing](ui-testing.md).

Use only the declared destination field on the approved target. Do not record its
value in steps or screenshots. If the secrets file or a required key is missing, or
Playwright MCP cannot be configured with it, mark the step blocked and offer
user-completed sign-in in the headed MCP browser as the fallback. Never type a literal
secret value into a Playwright MCP tool argument.

Omit screenshots containing sensitive values if a safe view cannot be captured through
supported tools. Do not promise secure memory erasure.

## Mobile Steps

Maestro MCP has no secret substitution or redaction, so a credential must never
appear in a Maestro MCP tool argument: not in inline flow YAML and not in the `run`
tool's `env` argument. Flows refer to a secret only by variable, such as
`inputText: ${MAESTRO_APP_PASSWORD}`; Maestro reads shell environment variables that
carry the `MAESTRO_` prefix.

Run the secret-bearing steps as their own saved flow (for example `sign-in.yaml`)
from the shell, not through the MCP server, with the bundled launcher:

```bash
python3 <skill-dir>/scripts/run_maestro_flow.py <absolute-mobile-secrets-file> \
  <KEY[,KEY...]> <flow.yaml> [maestro test options]
```

It parses the file as data, passes only the named keys in the child process
environment, replaces any loaded value in Maestro's output with `<redacted:KEY>`,
and sends Maestro's debug output to a temporary directory that it deletes. Do not
run such a flow with `maestro test` directly, and never put a value in the command
text (so no `-e KEY=value`). Observed with Maestro 2.12.1: the console shows only
the variable name, but the debug output (`commands.json`, `maestro.log`, and device
logs, by default under `~/.maestro/tests/`) records the typed value and every
`MAESTRO_` variable in clear text. Treat any Maestro debug directory from a
secret-bearing run as secret-bearing: do not read it into the conversation or copy
it into the record. Continue the remaining steps through Maestro MCP once the app is
signed in.

Take no screenshot, no recording, and no hierarchy inspection while a secret is
visible in a field;
a masked password field is safe, a visible one-time code or token is not. Saved
flows keep only variable references, and rerun instructions name the secrets file
path, key names, and launcher command. If the mobile secrets file or a required key
is missing, or the launcher route is unavailable, mark the step blocked and offer
user-completed sign-in on the device as the fallback.

## Playwright UI Scripts

Do not embed credential values, exported browser storage, cookies, or session files
in saved Playwright scripts or bundle artifacts. At rerun time, read only approved
key names from the recorded secrets file path using a parser for its actual format,
or require a user-completed sign-in when private transfer is unavailable. Keep the
path and key names in the test record, never the values. Avoid logging sensitive
inputs, page state, or traces containing them. If the script cannot authenticate
without an unsafe transfer, document that prerequisite and mark dependent checks
blocked rather than inventing a credential route.

## API Steps

Every API tool reads the captured `.env.secret` at execution time; keep its absolute
path and key names in commands and code, and secret values only in runtime variables.
For `curl`, load the value and use it in the same invocation, passing secret headers
through `-H @file` or process substitution as shown in [API testing](api-testing.md),
so the value never appears in the command text. Evidence files always carry
`<redacted:key-name>` in place of secret values.

For the reusable Python collection, the script reads the file itself. For the JSON format, `json.loads` and explicit key lookup are sufficient;
do not replace it with `os.getenv` or a new configuration abstraction. Match the actual
approved source format rather than rewriting `.env.secret` to suit a parser.

For the Python collection, keep the local logging behavior defined in
[API testing](api-testing.md), even when the
diagnostic request or response contains authentication data. This is the user's
explicit local API-log preference and does not apply to browser screenshots, chat, or
durable reports. Do not automatically redirect complete logs into the bundle or copy
their credential content into tool summaries. If the execution surface can keep raw
logs local, use it and summarize non-secret results; if it cannot satisfy the
environment's runtime rules, record that limitation instead of silently rewriting the
logs or exposing credentials.

Report status, expected/actual behavior, and key names rather than secret values.
Keep manual rerun instructions complete: secret-file location, required keys and format,
prerequisite authentication step, dependencies, and the exact command or script path.
