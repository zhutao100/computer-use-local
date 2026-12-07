# MCP Runtime Readiness

## Failure Classification

An installation that reaches `MCP readiness check failed: keyboard` has already passed permission preparation, app listing, and the preceding screenshot/text check. In the old verifier, `keyboard` named a separate client session containing both `get_app_state` and `press_key`; it did not identify which tool failed.

`NSCocoaErrorDomain 256` wrapping `NSOSStatusErrorDomain -600` (`procNotFound`) means LaunchServices could not open/activate an eligible app process. It is not evidence that keyboard access was denied. Completing permission setup does not make an app immune to a termination/relaunch race.

## Confirmed Defects

- The old verifier started three independent MCP clients. The shared probe closed stdin and immediately sent SIGTERM, without allowing normal shutdown. Native testing recorded exit status `-15` for all three clients and the service disappearing between checks. The next session consequently needed another service launch.
- A LaunchServices open can then encounter a process that is terminating or no longer eligible. This explains the reported failure class and the timing dependence between hosts, but the reporting host's exact native process history was not captured. The deterministic regression models a relaunch returning `-600`; it is not a recording of that host.
- The old formatter replaced the home directory in completed errors: an absolute `file:///.../.codex/...` URL would therefore be displayed as `file://~/.codex/...`. That printed fragment cannot establish what LaunchServices actually received. The installer uses a bash shebang regardless of the parent terminal shell; MCP processes receive argument arrays from Python, not shell-expanded command strings. Neither the supplied log nor local reproduction establishes a bash-specific or username-specific defect.

## Correct Workflow

Readiness now runs `list_apps`, `get_app_state`, `type_text`, `get_app_state`, and `press_key` in one persistent MCP client, matching an agent's normal session. A failed RPC stops the sequence; input actions are never automatically replayed. The probe closes stdin, drains both output streams, and allows three seconds for normal exit before bounded terminate/kill cleanup.

The disposable text target must independently report the exact typed prefix plus the separate keystroke. Setup waits up to five seconds for asynchronous event delivery instead of assuming that a successful RPC synchronously updated the target. A screenshot must also be present in the state response.

The readiness report's `runtime` field retains the client PID, exit status, elapsed time, and each sent tool's completion/success state, including failures. It contains no screenshots or app contents. Console errors retain their original native URL; persisted reports redact home paths as `~` and home file-URI prefixes as `file:///<HOME>`.

## Recovery and Scope

Update and rerun `./scripts/install-local.sh`, or resume `prepare_permissions.py` from the installed plugin. Already-granted permissions need not be reset to repair this runtime-lifecycle failure. Use the final installed copy and only one active app version.

If a launch failure remains, the actual failed tool and original native error are now visible rather than being hidden behind a two-tool session label. No readiness result is successful without the real screenshot, text, and keyboard effects.

See [session evidence](evidence/mcp-session-readiness.json) for native measurements, the deterministic relaunch-failure regression, shell invocation checks, and validation boundaries.
