# Permission Readiness

`scripts/install-local.sh` prepares permissions after signing and registering the final cache bundle. Setup succeeds only after the real MCP client lists apps, captures a screenshot, types into a disposable native window, and delivers a separately verified keystroke.

## User Approval

1. Run installation as the logged-in desktop user, **without sudo**. Setup requests Accessibility, reveals the exact installed app in Finder, and opens its System Settings pane. Enable **Codex Computer Use**. Enter credentials in the native administrator sheet when required, then ensure the app's switch is enabled.
2. Setup checks event-posting access independently, opens Screen Recording, selects the exact installed app, and enables its screen-recording entry. Complete any additional native authorization sheet.
3. Setup rechecks grants in fresh processes and exercises the normal runtime. The test window closes automatically; its contents and screenshots are not retained in the readiness report.

The initial Accessibility switch is the bootstrap approval: an untrusted application cannot operate that switch itself. Unlocking Settings is not approval, and administrator execution does not make an independent process an Accessibility client. No separate setup helper needs an Accessibility or Automation grant. All subsequent navigation and input checks are automated; setup never reads or fills password fields.

## Accessibility Still Waiting

An enabled row can approve another copy or build with the same app name and bundle ID. These ad-hoc-signed builds have different code-directory hashes. Off/on can preserve the old signature, so it is not a reliable repair.

In **Privacy & Security > Accessibility**, click **+**, press **Command-Shift-G**, and paste the exact installed path printed by setup. Alternatively, drag the app revealed in Finder into the list. Enable its switch and complete any native authorization sheet. If the row still refers to an older copy, remove only that Codex Computer Use row with **-**, then add the final installed copy again. Do not approve the original input or the generated source plugin instead of the installed cache app.

The requester stays alive during approval and tests an actual Accessibility call, because its trust preflight can remain cached false after a successful grant. Setup then rechecks in a fresh process before proceeding. Progress appears every ten seconds; the configured timeout ends the wait with exact-copy recovery instructions. Cancelling or timing out never marks the app ready.

## Commands

Resume setup without rebuilding:

```sh
python3 scripts/prepare_permissions.py
```

The default app is `${CODEX_HOME:-$HOME/.codex}/computer-use/Codex Computer Use.app`. Use `--app "/path/to/final/Codex Computer Use.app"` for an explicit installed copy.

```sh
python3 scripts/prepare_permissions.py --check
python3 scripts/prepare_permissions.py --timeout 300 --output /tmp/computer-use-readiness.json
./scripts/install-local.sh --skip-permissions
```

`--check` does not request consent or claim runtime readiness; its exit status indicates whether all three preflights pass. Normal setup returns nonzero for missing approval, cancellation, timeout, identity changes, or a failed runtime/input check. It is safe to rerun after finishing an approval.

The installer writes `${CODEX_HOME:-$HOME/.codex}/computer-use/readiness.json`, including the initial and final permissions, last setup phase, resolved app/executable paths, running code-directory hash, signing validity, login-user IDs, real Accessibility-call error, operation checks, and the MCP session's PID/exit/call summary. Failures preserve available diagnostics; persisted home paths are redacted, while console errors retain the original native URL. Skipping setup removes an earlier report and does not mark the installation ready. Start a new Codex session after installation.

## Identity and Mechanism

- Setup compiles a temporary ad-hoc native library with Xcode Command Line Tools, then uses LaunchServices to load it into the final signed service. Running a probe directly from a terminal can inherit the terminal's grants and produce a false positive.
- Temporary AppKit entry-point interposition runs a bounded setup loop with the service's application delegate detached. The app executable, resources, entitlements, and code-directory hash remain unchanged. Normal MCP launches load no setup library.
- Every native response is checked against the exact bundle path, executable path, code-directory hash, valid signature, and desktop user. A matching bundle ID alone is insufficient. Setup refuses root, sudo, or a different console user before requesting approval.
- Runtime checks launch the bundled native CLI directly, without pre-opening its service, and use one persistent MCP client with graceful EOF shutdown. A late `procNotFound` launch error is distinct from missing consent. See [runtime readiness](runtime-readiness.md) for diagnosis, recovery, and verification.
- A restart-required Screen Recording result triggers bounded fresh-process rechecks before setup reports an outstanding grant. This handles permission propagation without replaying input or treating the requester result as readiness.
- The screen-recording list is scoped separately from the audio-only list. When a fresh preflight fails, setup uses the pane's Add dialog with the final bundle path even if a same-name row exists. This refreshes its signing identity before enabling and checking the exact copy. Off/on alone can retain an old build's identity.
- Accessibility, Screen Recording, and event posting belong to the main service for the current ten MCP tools. The client, guardian, installer, and authorization plugin do not need separate grants for that workflow. Setup does not install a login authorization mechanism.
- App Data consent remains unnecessary because of the [storage relocation](startup-storage.md). Setup does not grant Full Disk Access, reset existing approvals, edit TCC databases, or install a privileged helper.

## Boundaries

The automated Settings controls are verified on macOS 26 with English dialog labels and standard U.S. keyboard shortcuts. Changed or localized controls can require completing the selected pane manually and rerunning setup; an unrecognized layout cannot produce a successful readiness result. Each permission step has a configurable timeout.

Use one installed version at a time: both builds share the local service namespace. If runtime verification reports a client/server version mismatch, quit other copies and rerun against the installed bundle.

Readiness applies to the tested signed build and current login session. Re-signing, user revocation, macOS screen-recording reconfirmation, and per-app MCP elicitation remain separate. Future operations that introduce a new protected resource must extend setup and its verification. The optional locked-screen workflow is not covered.

The original grants were reconstructed from the prior local experiments: System Settings Add/toggle actions, native authorization sheets, an in-service `CGRequestScreenCaptureAccess()` request, and independent event-posting/input checks. The new workflow retains that final-app identity and consent model without the temporary helper's inherited VM approvals.

## Validation

The [readiness evidence](evidence/permission-readiness.json) records a macOS 26 fresh installation after resetting only this service's Accessibility, Screen Recording, and App Data approvals. All three initial preflights failed; enabling Accessibility and completing the native administrator sheet were the only simulated operator actions. Screen Recording setup and real MCP listing, screenshots, text input, and keyboard delivery then passed automatically.

A second run completed in 5.622 seconds with no approval UI. All six original executable hashes remained unchanged, all six installed signatures verified, and no App Data approval row or dialog appeared.

The [Accessibility recovery evidence](evidence/accessibility-recovery.json) records the same-name stale-build reproduction, the live requester's cached-false preflight despite a successful AX operation, exact-copy recovery, and current regression/runtime verification. The original readiness evidence above remains historical.
