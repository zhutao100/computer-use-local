# Permission Readiness

`scripts/install-local.sh` prepares permissions after signing and registering the final cache bundle. Setup succeeds only after the real MCP client lists apps, captures a screenshot, types into a disposable native window, and delivers a separately verified keystroke.

## User Approval

1. On a fresh host, setup requests Accessibility and opens its System Settings pane. Enable **Codex Computer Use**. macOS presents its administrator authorization sheet when required; enter credentials there.
2. Setup checks event-posting access independently, opens Screen Recording, selects the exact installed app, and enables its screen-recording entry. Complete any additional native authorization sheet.
3. Setup rechecks grants in fresh processes and exercises the normal runtime. The test window closes automatically; its contents and screenshots are not retained in the readiness report.

The initial Accessibility switch is the bootstrap approval: an untrusted application cannot operate that switch itself. Administrator execution alone does not make an independent process an Accessibility client. If an older local build's switch is already on but setup still waits, turn it off and on for the newly installed copy. No separate setup helper needs an Accessibility or Automation grant. All subsequent navigation and input checks are automated; setup never reads or fills password fields.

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

The installer writes `${CODEX_HOME:-$HOME/.codex}/computer-use/readiness.json`, including the final code-directory hash, permission results, and operation checks. Skipping setup removes an earlier report and does not mark the installation ready. Start a new Codex session after installation.

## Identity and Mechanism

- Setup compiles a temporary ad-hoc native library with Xcode Command Line Tools, then uses LaunchServices to load it into the final signed service. Running a probe directly from a terminal can inherit the terminal's grants and produce a false positive.
- Temporary AppKit entry-point interposition runs a bounded setup loop with the service's application delegate detached. The app executable, resources, entitlements, and code-directory hash remain unchanged. Normal MCP launches load no setup library.
- The screen-recording list is scoped separately from the audio-only list. If the service is absent, setup uses the pane's Add dialog and the final bundle path. If a stale enabled entry fails a fresh preflight, setup refreshes that entry before checking again.
- Accessibility, Screen Recording, and event posting belong to the main service for the current ten MCP tools. The client, guardian, installer, and authorization plugin do not need separate grants for that workflow. Setup does not install a login authorization mechanism.
- App Data consent remains unnecessary because of the [storage relocation](startup-storage.md). Setup does not grant Full Disk Access, edit TCC databases, or install a privileged helper.

## Boundaries

The automated Settings controls are verified on macOS 26 with English dialog labels and standard U.S. keyboard shortcuts. Changed or localized controls can require completing the selected pane manually and rerunning setup; an unrecognized layout cannot produce a successful readiness result. Each permission step has a configurable timeout.

Readiness applies to the tested signed build and current login session. Re-signing, user revocation, macOS screen-recording reconfirmation, and per-app MCP elicitation remain separate. Future operations that introduce a new protected resource must extend setup and its verification. The optional locked-screen workflow is not covered.

The original grants were reconstructed from the prior local experiments: System Settings Add/toggle actions, native authorization sheets, an in-service `CGRequestScreenCaptureAccess()` request, and independent event-posting/input checks. The new workflow retains that final-app identity and consent model without the temporary helper's inherited VM approvals.

## Validation

The [readiness evidence](evidence/permission-readiness.json) records a macOS 26 fresh installation after resetting only this service's Accessibility, Screen Recording, and App Data approvals. All three initial preflights failed; enabling Accessibility and completing the native administrator sheet were the only simulated operator actions. Screen Recording setup and real MCP listing, screenshots, text input, and keyboard delivery then passed automatically.

A second run completed in 5.622 seconds with no approval UI. Eight focused tests cover missing consent, fresh-process polling, identity changes, and launch cleanup. All six original executable hashes remained unchanged, all six installed signatures verified, and no App Data approval row or dialog appeared.
