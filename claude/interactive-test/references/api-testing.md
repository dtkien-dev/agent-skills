# API Testing

## Choose the Tool

Use `curl`, a script in any language, or the reusable Python collection below.
Prefer the simplest tool that makes the case's request and checks explicit, and
always save it as a script file named by case ID. A single `curl` request goes into a
`.sh` file (for example `scripts/T011-create-order.sh`) that loads secrets as shown
below, makes the request, writes the evidence files, and runs the checks. When the
case changes data or triggers server processing, also save the database state and
service logs under [scripts and evidence](evidence.md). Do not use `web_fetch` or a
browser fetch as API test evidence.

## Evidence

Whatever the tool, record complete evidence for every request in the run's evidence
location (for example `evidence/T011-api.md`), linked from the case. Each request's
entry must carry all of the following itself; do not replace any item with a pointer
to a shared header or another entry:

- Case ID, the request's timestamp with time zone, and target build when known.
- The exact command, or the script path and invocation, with secrets shown only as
  variable or key-name references. This is also the rerun instruction.
- Request: method, full URL with query, non-secret headers, and body.
- Response: status, relevant headers, and body. Save a large body to its own file and
  link it, quoting the part the check relied on. Include elapsed time when relevant.
- Each check and its result; for a mutation, the follow-up read that proves the state.

Before recording a case's status, confirm that every entry for it has each item
above; add any missing item first. A status code alone is not evidence of behavior. Replace secret values (authorization
headers, cookies, `Set-Cookie`, tokens or passwords in bodies) with
`<redacted:key-name>` before writing evidence. Do not write verbose or trace output
such as `curl -v` into evidence without that redaction.

Before finishing a case, check its evidence without displaying any value. This
prints only the names of `.env.secret` keys whose values appear in the evidence:

```bash
python3 -c 'import json,sys,pathlib as p;s=json.loads(p.Path(sys.argv[1]).read_text(encoding="utf-8"));t="".join(f.read_text(encoding="utf-8",errors="ignore") for f in p.Path(sys.argv[2]).rglob("*") if f.is_file());print([k for k,v in s.items() if isinstance(v,str) and len(v)>=8 and v in t])' /absolute/initial-directory/.env.secret /absolute/run/evidence
```

Also review header and token fields you wrote for unredacted values that came from
responses rather than from `.env.secret`. If anything leaked, regenerate that
evidence file with the value redacted; never print the matched content.

## curl and Ad-Hoc Commands

- Load a secret and use it in the same command invocation; shell state may not
  persist between calls. Read it as data from `.env.secret` into a variable without
  printing it, then pass secret headers through `-H @file` or process substitution,
  for example `-H @<(printf 'Authorization: Bearer %s' "$token")`, so the value is
  not written into the command text.
- Capture evidence with options such as `-sS`, `-o <body-file>`, `-D <headers-file>`,
  and `-w '%{http_code} %{time_total}'`, and check the command's exit status.
- Write any assertion explicitly (for example with `jq` or a short script) and record
  its result; reading the output by eye is an observation, not a check.

## Reusable Python Collection

When a saved Python script fits the case, keep the style simple: direct `requests`
calls, simple imports/functions/variables, and the print output defined under
`Script Shape`. Do not turn it into a framework, introduce a generic HTTP client,
parameterize all values, or refactor it for optimization.

### Collection and Immutable env

Resolve `~/git/api-collection` for the current user; do not hardcode the skill author's
home directory. Choose the collection from the agreed target and existing repository
conventions. Inspect its instructions and existing scripts before adding files. Do not
overwrite unrelated scripts or run them merely to discover their behavior.
Create `~/git/api-collection` or a new collection folder only when its exact path
was listed in the approved scenario; otherwise ask before creating it. Without
existing conventions, name the collection after the agreed target service.

Each folder containing independently runnable API test scripts must have a sibling
`env/` package. Put scripts directly in a collection folder rather than creating
unnecessary nested folders. If nested runnable collections are requested, each gets
its own `env/`; documentation and artifact folders do not need recursive copies.

For a new collection, copy the skill's entire [env template](../assets/env/) verbatim
to `<collection>/env/`. Resolve the source relative to this skill's actual location.
Preserve filenames, bytes, and newline style. Do not generate replacements, update
constants, remove duplicate imports, fix helpers, or format its Python code.

For an existing collection with `env`, preserve it exactly. If `env` is absent, copying
the supplied template is part of approved script setup. If an incomplete/conflicting
existing package cannot support the scenario, report the mismatch and ask for the
intended source rather than overwriting it. Compare the template/source file bytes
after copying. Do not bundle `.env.secret`, credentials, caches, or Git metadata.

The fixed template provides helpers without service-specific URL constants. Write
the agreed endpoint directly in each test script; do not add URL configuration to
`env` or import `LOGIN_URL`, `INTERNAL_TOKEN_CONVERTER_URL`, or `API_GATEWAY_URL` from it.

### Script Shape

Create descriptive per-endpoint or per-scenario `.py` files. Keep the request's
method, URL/path, query, headers, and body easy to edit in ordinary variables/literals.
Use direct non-secret values in the script; do not use `os.getenv`, environment-variable
lookups, CLI configurators, or an invented config layer for those API values.
Values derived from a previous response or generated test identifiers may remain
ordinary runtime variables.

Read credentials from the absolute `.env.secret` path captured at test intake.
Load only the needed keys into runtime variables; never paste their values into source.
The sample uses JSON parsing. Follow the actual agreed file format and key mapping;
do not dump the file to discover them or shell-source it. See
[secret handling](secrets.md) for browser/runtime handling and missing-key behavior.

Use this local logging in every request script:

- `print(response_to_curl(resp, pretty=False, binary_strategy="text"))`.
- Separator, URL and response status output.
- JSON response pretty-printing with `indent=4, ensure_ascii=False`, or text fallback.
- Token diagnostic output when the approved authentication flow needs it.

`response_to_curl` formats a diagnostic string only. Never execute the emitted string;
it may carry credentials.
Preserve the requested local log behavior rather than introducing automatic masking
or a new logger. Do not copy secret-bearing log content into durable test evidence,
chat, or screenshots; retain non-secret observations and reproduction steps instead.

Keep scripts usable independently: document required Python version/packages,
credential key names and source path, any prerequisite script, working directory,
and an exact command such as `python3 /absolute/collection/customer_detail.py`.
Do not hide required state in the agent's memory or a browser-only session.

### Example Shape

This is an illustrative script shape, not a real endpoint or a mandatory wrapper.
Replace the non-secret inputs and expected checks with the approved case's values.
Keep the template untouched; assertions belong in the test script.

```python
from env.env import response_to_curl
import requests
import json
from pathlib import Path

secret_file = Path("/absolute/initial-directory/.env.secret")
env_var = json.loads(secret_file.read_text(encoding="utf-8"))
token = env_var["keycloak_access_token"]
if not isinstance(token, str) or not token.strip():
    raise ValueError("Missing usable keycloak_access_token")

api_url = "https://test.example.invalid/api/customer/detail"
params = {"customerId": "approved-test-customer"}
resp = requests.get(
    api_url,
    params=params,
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
    timeout=30,
)

print(response_to_curl(resp, pretty=False, binary_strategy="text"))
print("-" * 80)
print(f"URL: {api_url}\nStatus: {resp.status_code}")
try:
    parsed = json.loads(resp.text)
    print(json.dumps(parsed, indent=4, ensure_ascii=False))
except json.JSONDecodeError:
    print(resp.text)
    raise

if resp.status_code != 200:
    raise AssertionError(f"Expected HTTP 200, got {resp.status_code}")
if parsed.get("customerId") != params["customerId"]:
    raise AssertionError("Returned customer does not match the requested case")
print("PASS: customer detail matches")
```

For a case that expects a non-JSON response, use the corresponding content check
instead of forcing JSON parsing. Never invent an endpoint's schema based on this
example. Read only the required secret keys; do not print the loaded object.

## Run, Check, and Retry

Writing and syntax-checking a script does not establish that the API test passed.
Inspect the request and checks, then run the command or script against the agreed
target. Record the evidence above, the exit outcome, and any service-state evidence
needed by the case.

Check the expected status and meaningful business fields or state changes. A negative
case passes when its expected rejection is observed. Report `fail` for a confirmed
behavior mismatch and `blocked` when credentials, dependencies, tooling, or the target
prevent evaluating behavior. Treat unexpected script errors as test-tool errors to
diagnose, not automatically as application defects.

Do not blindly retry mutating requests. Reconcile created IDs or server state first.
Do not automatically install packages, refresh credentials, write back `.env.secret`,
or execute login/setup scripts beyond the agreed scenario. Preserve existing sample
code, but copy only the behavior authorized for this test; logging style does not
authorize credential-file persistence or hardcoded login credentials.

For authenticated dependent cases, write the approved acquisition/refresh step as
its own rerunnable script when needed. Pass its output through the agreed runtime
or credential-file mechanism; if file writeback is needed, include it explicitly in
the scenario rather than silently copying `login_api.py` side effects.
