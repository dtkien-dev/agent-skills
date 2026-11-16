# Mobile UI Testing

Use this file for UI cases on a native Android or iOS app. Web UI cases, including a
mobile-sized browser viewport, stay under [UI testing](ui-testing.md).

## Maestro MCP Driver

Mobile UI cases always run through Maestro MCP, the server built into the Maestro CLI
(`maestro mcp`), on an Android emulator, a physical Android device, or an iOS
simulator. Do not substitute another
mobile automation server, raw `adb shell input` or `xcrun simctl` taps, or a
screenshot-and-coordinates loop, and do not offer a driver switch when Maestro MCP is
unavailable. Record `Maestro MCP` as the run's mobile UI driver.

A physical Android device is supported when `adb devices` lists it as `device`, which
needs USB debugging enabled and this computer authorized on the device. An
`unauthorized` or `offline` entry is a missing prerequisite for the user to fix, not
something to work around. Physical-device runs are less proven than emulator runs:
when a flow cannot attach, check the current Maestro documentation before concluding
the app is at fault.

Physical iOS devices are outside this skill's scope. If the user asks for one, say
so, and mark the affected cases `blocked` unless the user confirms that their Maestro
setup already drives that device.

Discover the exposed Maestro MCP tools and read their current tool documentation
before use; call its cheat-sheet tool before writing the first flow. Inspect the view
hierarchy before targeting an element and again after every UI change, and take
screenshots for visual claims. Target elements by stable identifier first, then by
visible text; use coordinates only when the hierarchy exposes nothing usable, and
record that as a limitation of the case.

Native apps expose stable identifiers only when developers add them: on Android a
view `id`, or a Compose `testTag` when the app enables `testTagsAsResourceId`; on iOS
an `accessibilityIdentifier`. Either one appears in the hierarchy as the resource id
and is targeted with the `id` selector. When a control has none, target it by text, note the
missing identifier as a testability finding with a suggestion for the developers, and
do not add it to the app source yourself.

## Device and App Under Test

Agree with the scenario on, and record in the test record:

- Platform, device model, and OS version of the emulator, simulator, or physical
  device; for a physical device, also the manufacturer.
- The app identifier (Android application ID or iOS bundle ID) and the build under
  test: version name and build number, or the artifact file name and its checksum.
- Who installs the build. Installing, reinstalling, or clearing app data changes
  device state; do it only when the approved scenario includes it.

Builds must match the target: an APK for the Android emulator, and a simulator build
(`.app`) for the iOS simulator. An `.ipa` built for physical devices does not install
on a simulator; treat a missing simulator build as a missing prerequisite.

The iOS simulator needs macOS with Xcode; it does not run on Windows, WSL, or Linux.
On such a host, Android cases can still run on an emulator, and iOS cases are
`blocked` as a missing prerequisite, not failed. Offer the user the ways forward
rather than choosing one:

- Run the session on a Mac (local, remote, or a macOS CI runner), which keeps
  exploration interactive.
- Run saved flows on Maestro Cloud. This uploads the build and flows to an external
  service and cannot explore screens step by step, so the flows must already exist
  and the scenario must name Maestro Cloud as a target.
- Hand the saved flows to someone with a Mac to run.

A flow written against the Android app usually needs its selectors adjusted for iOS;
do not report an Android result as iOS coverage.

A physical Android device carries state an emulator does not: existing app data,
granted permissions, signed-in accounts, and personal content. Do not clear app
data, reinstall, or change device settings unless the approved scenario includes it,
and record the starting state the cases depend on. Omit screenshots that show
notifications or other personal content. System UI and permission dialogs differ
between manufacturers, so do not extend a result to other models.

Use an emulator, simulator, or connected device that is already available, or start
an emulator or simulator only when the scenario includes it. Maestro supports a
limited range of Android API levels and iOS
runtimes; check the current Maestro documentation when the device is not listed or a
flow cannot attach, before concluding the app is at fault.

Two causes seen in practice: Maestro releases before 2.12 do not attach to
simulators on Xcode 27, so compare the Maestro and Xcode versions first; and when
`xcode-select -p` points at the Command Line Tools, `simctl` is unavailable, so set
`DEVELOPER_DIR` to Xcode's `Contents/Developer` for the shell commands and the MCP
server rather than changing the system-wide selection without approval.

Device logs are supporting evidence, not a driver. Read them with `adb logcat` or
`xcrun simctl spawn <device> log stream` filtered to the app, and keep only non-secret
excerpts.

## MCP Setup and Diagnosis

If Maestro MCP is unavailable, inspect the active client's MCP tool exposure, whether
`maestro` is installed, Java 17 or newer (including the `~/dev-kit` lookup in
`SKILL.md`), and the existing MCP configuration without displaying secrets. Also
check the platform tooling the approved cases need: `adb` and a running emulator or
an authorized device for Android; full Xcode selected with `xcode-select` and a booted simulator for iOS.

Claude Code registers MCP servers with `claude mcp add` (scoped `local`, `project`,
or `user`) or a project `.mcp.json`; `claude mcp list` and `/mcp` show the current
state, and the tools appear as `mcp__maestro__<tool>`. A typical registration is
`claude mcp add maestro -- maestro mcp`, or the equivalent `.mcp.json` entry:

```json
{
  "mcpServers": {
    "maestro": {
      "command": "maestro",
      "args": ["mcp"]
    }
  }
}
```

When the client starts servers with a minimal environment, use the absolute path of
`maestro` and set `JAVA_HOME` for that server only. Check the current official Claude
Code and Maestro setup instructions rather than assuming a fixed command, file shape,
or precedence. Explain the exact local change needed and obtain approval before
installing Maestro, platform tooling, or changing client configuration. Keep the
change limited to the Maestro MCP server; preserve other servers and settings. Never
put a credential in the server's registration or its `env` block.

After configuration, verify that the client exposes the Maestro MCP tools and that
listing devices and inspecting the current screen work. If the client needs a restart
or new session, save the current run and workflow checkpoint, tell the user what to
restart, then verify after reconnection. Do not claim that a successful config
command alone proves tool availability. If setup still fails, investigate the actual
error, report what was checked and what remains unknown, and mark affected mobile
cases `blocked`.

Do not use the Maestro Cloud tools unless the approved scenario names Maestro Cloud
as a target: they upload the app and flows to an external service.

Copy every screenshot and recording into the case's evidence folder and link them;
do not leave the only copy in a temporary directory.

## Reusable Maestro Flow

For each approved mobile scenario, save a Maestro flow (`.yaml`) as a test-run
artifact, one flow per platform when the steps or identifiers differ. With an active
`/discuss`, `/plan`, or `/execute` workflow, the artifact belongs under that exact
bundle; otherwise place it under the standalone `test-runs/` directory. Link its
relative path from the test-case Markdown and record the device and build it was
written against, a rerun command (`maestro test <flow>`), and expected assertions.
Match the approved steps and effects. Use stable selectors and meaningful assertions
on visible state, not only taps. Design the flow to be rerunnable: unique test data
per run, the approved cleanup, and the replay's effects listed in the scenario. Keep the app identifier and non-secret sample data
configurable where needed for rerun; never embed credentials. Follow
[secret handling](secrets.md) for authentication.

The flow is source code. In an active `/discuss` or `/plan`, record the intended
artifact path and scenario, then follow that workflow's execute handoff before
creating it. During `/execute`, record the bounded action before writing the flow,
including any bundle-path exception to the dedicated-worktree rule. Do not use this
skill to bypass an active workflow's source-code boundary.

Running a flow, inline or from a file, performs its steps on the device, so the same
approval covers both. The flow must replay: after the MCP run, run the saved flow
end-to-end from the shell (`maestro test <flow>`, or the secrets launcher for
secret-bearing flows) under `Replay` in [evidence](evidence.md). The MCP case result
and the replay result are separate claims.

The flow captures the case's evidence on every run: `startRecording` after sign-in
and `stopRecording` at the end, and `takeScreenshot` at the start, at each
assertion, and at the result. Check the current Maestro documentation for where these
files land, then copy them into the case folder. Red-box each assertion screenshot
with the annotation helper in [evidence](evidence.md), using the element's bounds
from the view hierarchy (Android bounds are screenshot pixels; iOS frames are points,
so pass the screen scale as `--scale`). Save the device log excerpt for the case
window under `logs/`.

## Limits

- A native app gives no view of the requests it sends. Do not claim API behavior from
  mobile UI observation; test the API under [API testing](api-testing.md) from a
  specification or user-supplied requests.
- System dialogs (permissions, biometric prompts, share sheets), push notifications,
  camera input, and one-time codes may not be drivable. Propose how each is handled
  in the scenario, or mark the dependent case `blocked`; do not report it as passed
  from a partial run.
- A result on an emulator or simulator does not prove behavior on a physical device.
  A result on one physical device does not prove behavior on other models. State the
  device the result was observed on.
