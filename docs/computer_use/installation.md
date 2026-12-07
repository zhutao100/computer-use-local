# Installation and Validation

## Installed Runtime

- Plugin: `computer-use@computer-use-local`; the local version follows the input version/build.
- Generated source: `${CODEX_HOME:-$HOME/.codex}/plugins/local/computer-use`.
- Registered cache: `${CODEX_HOME:-$HOME/.codex}/plugins/cache/computer-use-local/computer-use/local`.
- Runtime symlink: `~/.codex/computer-use/Codex Computer Use.app`.
- MCP command: `Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient mcp`.

The current input already uses the expected `com.openai` identifiers; installation does not rewrite them. The service maintains Codex's `notify` command for its `turn-ended` notification.

## Rebuild

Choose a reviewed input from the catalog, using a local app/archive when available and an authenticated private download otherwise:

```sh
source_app="$(python3 scripts/app_assets.py resolve)"
python3 scripts/patch_app.py "$source_app" --dry-run --manifest /tmp/computer-use-plan.json
./scripts/install-local.sh
./scripts/install-local.sh --app-version 857
codex plugin list
```

The installer builds a staged copy, preserves the earlier generated source and reports, registers/enables the plugin, updates the symlink, verifies signatures, and synchronizes the reports into the runtime home. It then runs [permission preparation](permissions.md) against the final installed copy and verifies real MCP screenshots and input. Complete the initial Accessibility approval and any native macOS administrator sheets. Cancellation or a failed readiness check returns nonzero even though the plugin files have been installed.

Prior reports are retained with the source backup before stale generated files are removed. The newly generated manifest is installed last, rather than overwritten by checked-in evidence. The local version incorporates the input version/build rather than fixing build 857 in the script. `--skip-permissions` supports unattended installation but does not establish readiness.

Start a new Codex session after replacement. An existing client can remain mapped from a deleted previous cache directory and return a timeout or Apple-event error `-1743`; a fresh process is required to load the replacement.

## Direct MCP Checks

```sh
client="$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient"
python3 scripts/probe_mcp.py "$client" --quiet --output /tmp/computer-use-list.json --call list_apps
python3 scripts/probe_mcp.py "$client" --quiet --output /tmp/computer-use-state.json --call get_app_state --params '{"app":"com.apple.finder"}' --accept-elicitation --timeout 20
```

`--then-call`/`--then-params` perform a dependent action after state capture in the same session. `--accept-elicitation` explicitly accepts app-use requests for the supplied test. The probe terminates its child after receiving the result, so child exit `-15` after a passing operation is expected.

## Verified on December 4, 2026

|Check|Result|
|-|-|
|Source preservation|All six original executable hashes remain unchanged.|
|Original signatures|All six verify; original client discovery and installer/status commands run.|
|Installed signatures|All six are valid ad-hoc signatures with empty local entitlements; the outer deep/strict verification passes.|
|Instruction scope|Exactly eight service, three guardian, one authorization-plugin, and one client instructions change. Installer wrapper/tool instructions are unchanged.|
|Other binary edits|Only the two intended equal-length analytics pathname literals, plus signing metadata, differ outside those instruction edits.|
|Pattern validation|Zero, duplicate, wrong-team-anchor, overlapping, unaligned/out-of-range, existing-destination, and already-patched cases are rejected. Signature-audit failures return nonzero with a saved report.|
|Installer and guardian|Both installer status paths remain `OK: not-installed`; guardian starts and exits normally without a rendezvous argument.|
|Authorization-plugin protocol|Original non-production-peer `ALLOW` is declined; patched `ALLOW` is accepted; patched `DENY` is still declined.|
|Native `list_apps`|Passed in 1.020 seconds.|
|Finder state/screenshot|Passed in 1.221 seconds.|
|TextEdit state + `type_text`|Passed in 1.805 seconds.|
|TextEdit state + keyboard save|Passed in 1.911 seconds. An independent file read confirms `computer-use-v3-verified`.|
|Fresh Codex registry|A fresh app-server discovers all ten tools.|
|Cold launches|Generated source, cache, and symlink reach readiness in 0.619, 0.119, and 0.145 seconds. App Data approval was reset before each; no dialog or new approval row appeared.|
|Permission identity|Accessibility and Screen Recording grants match final code-directory hash `efe714d26204a9d6c2ff4297c34b6af0536bfe3b`.|

Results are summarized in `evidence/verification-summary.json`. Tool discovery covers all ten schemas; operation checks cover listing, capture, text input, and a keyboard action, not every action variant.

## Permissions and Scope

Accessibility and Screen Recording are independent of the removed caller checks. Their ad-hoc grants may bind to a code-directory hash; refresh the exact installed copy after a code/signature change. The final grants above were completed through macOS permission handling, not TCC database writes.

The automatic [readiness workflow](permissions.md) also checks event posting, restarts permission probes to avoid cached results, and records the tested code-directory hash. Its installer report lives at `${CODEX_HOME:-$HOME/.codex}/computer-use/readiness.json`. The earlier verification table remains the binary patch/signing baseline, not evidence that a fresh host already has permission grants.

Fresh-consent and repeat-run results for the current setup workflow are recorded in [readiness evidence](evidence/permission-readiness.json).

The [storage fix](startup-storage.md) does not require App Data consent or Full Disk Access. Per-app MCP approval remains part of the normal workflow.

Only the two reviewed thin-arm64 pattern families are supported; see [both-build validation](versions.md) and [private asset distribution](distribution.md). The installer was not used to modify system login authorization, and an actual locked-screen SecurityAgent/guardian session was not tested; see [nested component scope](nested-apps.md).
