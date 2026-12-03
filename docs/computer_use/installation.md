# Installation and Validation

## Installed Runtime

- Plugin identifier: `computer-use@computer-use-local`.
- Local version: `1.0.857-local.2`.
- Marketplace/source root: `${CODEX_HOME:-$HOME/.codex}/plugins/local`.
- Registered bundle: `${CODEX_HOME:-$HOME/.codex}/plugins/cache/computer-use-local/computer-use/local`.
- Runtime lookup symlink: `~/.codex/computer-use/Codex Computer Use.app`.
- MCP entry point: `Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient mcp`, relative to the registered bundle.

The local marketplace is registered through `codex plugin marketplace add`; `codex plugin add` enables the plugin for new sessions. The service maintains Codex's `notify` command for its `turn-ended` notification, so the installed runtime must be launched once after a move or replacement.

## Reinstall

Run from the source workspace with the unchanged original app present:

```sh
./scripts/install-local.sh
codex plugin list
```

The installer stages a fresh build, preserves an existing generated local source bundle, registers/enables the plugin, updates the runtime symlink, verifies signatures, and copies this documentation into the runtime home.

Start a new Codex session after installation. Installation cannot add tool definitions to a session that has already initialized its tool registry. Replacing the cache can also leave an already-running client mapped from a deleted previous directory; that stale process can time out or return Apple-event error `-1743`. Fresh clients use the installed replacement.

## Direct MCP Verification

```sh
client="$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient"
python3 scripts/probe_mcp.py "$client" --quiet --output /tmp/computer-use-list.json --call list_apps
python3 scripts/probe_mcp.py "$client" --quiet --output /tmp/computer-use-state.json --call get_app_state --params '{"app":"com.apple.finder"}' --accept-elicitation --timeout 20
```

The probe initializes MCP, lists tools, optionally calls one, and fails if the operation errors or does not respond. `--accept-elicitation` explicitly accepts app-use requests for the supplied test; omit it when approval should be handled elsewhere. The probe terminates its child after the response, so child exit `-15` following a passing operation is expected.

Use `--then-call TOOL --then-params JSON` to perform an action in the same client session after `get_app_state`.

## Verified Results

Measured on the final installed bundle on December 3, 2026. Times include client initialization and tool discovery, not permission-setup time.

|Check|Result|
|-|-|
|Bundle signature|`codesign --verify --deep --strict` passed.|
|Source preservation|Both original executable SHA-256 values remain unchanged.|
|Instruction scope|Service `__text` differs in exactly eight intended instructions; client `__text` differs in exactly one. Each also has the intended equal-length storage-path literal replacement.|
|Real `list_apps` call|Passed, returning running apps in 1.387 seconds.|
|Finder `get_app_state`|Passed in 1.224 seconds; returned accessibility text and a PNG screenshot.|
|TextEdit state followed by `type_text`|Passed in 2.511 seconds; an independent Accessibility read confirmed the exact marker `computer-use-local2-verified` in the temporary document.|
|Fresh Codex process|`codex app-server` discovered the `computer-use` MCP server and all ten tools through `mcpServerStatus/list`.|
|Permission identity|Accessibility and screen-recording grants match final code-directory hash `228575af274437c8c0f19e30ece1b0a19057320a`.|
|Prompt-free cold launches|Generated source, registered cache, and runtime symlink reached socket readiness in 0.147 to 0.167 seconds with App Data approval reset before each launch. No dialog or new approval row appeared.|
|Reinstall|Preserved the final code-directory hash and grants; a subsequent native `list_apps` call passed in 1.265 seconds.|

The tools are `list_apps`, `get_app_state`, `click`, `perform_secondary_action`, `set_value`, `select_text`, `scroll`, `drag`, `press_key`, and `type_text`. Discovery covers all ten; end-to-end operation tests cover listing, state capture, and text input, not every action variant. Machine-readable evidence is in `evidence/verification-summary.json`.

### Startup Storage

The prior startup delay was waiting for macOS App Data consent while opening a lock file inside the old production app-group container. It was not ordinary lock contention.

The local build uses `$TMPDIR/CUA` for the socket/lock and `~/Library/Application Support/CodexCUA` for analytics, preserving normal ownership and file-mode checks. It no longer requires App Data consent or Full Disk Access. See [Prompt-Free Local Startup](startup-storage.md) for the traced paths, patch decisions, and cold-launch evidence.

## macOS Permissions

Accessibility and screen recording are independent of the caller gate. Grants for ad-hoc builds can bind to the executable's code-directory hash. A checked switch for an earlier copy is insufficient after an instruction or signing change.

If an earlier copy has a stale grant, reset only this app's grant with `tccutil reset Accessibility com.openai.sky.CUAService`, then add the exact final installed app in System Settings. Grant screen recording to that same app and relaunch when macOS requests it. Do not grant a temporary baseline and assume the installed copy inherits it.

## Scope

- Only the supplied arm64 build 857 is supported and checked by hash.
- No x86_64 executable was supplied or tested.
- The normal interactive desktop workflow is the validation target; lock-screen integration, guardian/installer helpers, and updater distribution are outside this proof of concept.
- Future sessions still use normal per-app approval, Accessibility, and Screen Recording. The obsolete caller-signing paths and production app-group filesystem dependency are removed.
