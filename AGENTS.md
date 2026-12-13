# Computer Use Local Build

- Treat the supplied `.app` as a read-only input. The patcher requires the consolidated namespace and complete six-executable inventory, then validates unique arm64 instruction patterns and function-local semantic anchors before copying.
- `assets/app-versions.json` pins release archives. Originals/cache live under ignored `apps/`. Keep app ZIPs out of Git history, verify hashes before extraction, and never commit credentials.
- Research and installation instructions live in `docs/computer_use/`; install copies the documents into `${CODEX_HOME:-$HOME/.codex}/docs/computer_use/`.
- `scripts/install-local.sh` builds and registers the local plugin. It preserves an earlier generated source bundle before replacing it.
- After code changes, run Python syntax checks, `python3 -m unittest discover -s tests -q`, `bash -n scripts/install-local.sh`, signature verification, and `scripts/probe_mcp.py --quiet` against the installed client.
- A passing `tools/list` is insufficient: exercise listing, state/screenshot, text, and keyboard effects in one persistent MCP client. Close stdin and drain before signal cleanup; separate short-lived clients can race service termination/relaunch. Never replay input actions to mask launch failures. Elicitation and macOS consent remain separate.
- Keep the final app alive during Accessibility approval, test a real AX call rather than its cached trust preflight, then verify in a fresh process. Validate native path/hash/session; an enabled same-name Settings row can approve another build. Repair by adding the exact copy, not by assuming off/on changes its signing identity.
- Installation runs `scripts/prepare_permissions.py` against the final signed cache app. Preserve its LaunchServices identity checks, fresh preflights, native password-sheet handoff, and independently verified MCP input target; `--skip-permissions` must never claim readiness.
- Test fresh consent by resetting only this service's Accessibility/ScreenCapture grants. The initial Accessibility approval is user-operated; do not substitute inherited terminal grants, TCC writes, or stored credentials. `--check` requests no consent.
- Keep service/client storage off the production group container. Verify cold startup after resetting only this app's `SystemPolicyAppData` approval; do not replace the storage fix with an Allow click or a broader grant.
- Sign every audited nested target inside-out, including the installer tool and authorization plugin. Preserve the socket response decision when removing its inline peer-signing check.
- Keep evidence and generated hashes synchronized with the scripts. Zero or ambiguous pattern matches require analysis, never an offset fallback.
- Preserve both caller families and standalone client discovery. The newer PID continuation needs its stack-buffer setup, and its extra group getter needs the exported configuration anchor. Build `1002408` also needs the symbol-validated peer-user prelude preserved before removing the publisher check.
- Generic Mach-O and MCP helpers are vendored from `hopper-disassembler-analysis/scripts/`; keep those copies identical when updating the skill.
