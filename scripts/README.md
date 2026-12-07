# Script Ownership

- `patch_app.py`: app-specific instruction families, semantic anchors, local storage changes, and copy/sign orchestration.
- `install-local.sh`: local marketplace installation, runtime documentation synchronization, and permission preparation.
- `app_assets.py`: local-first version resolution, pinned private release downloads, metadata-preserving ZIP packaging, and validated extraction.
- `prepare_permissions.py`: final-app permission checks, consent orchestration, and real MCP screenshot/input verification; `--check` only checks grants.
- `permission_runtime.m`: temporary in-service AppKit permission workflow, including exact-app System Settings navigation and native password-sheet handoff.
- `permission_fixture.m`: disposable native text target for independently verifying MCP text and keyboard delivery.
- `probe_mcp.py`: preserves the Computer Use probe CLI while supplying the client's `mcp` argument.
- `inspect_macho_targets.py`, `macho_address_map.py`, `macho_patterns.py`, `macho_signature_audit.py`, `mcp_stdio_probe.py`: vendored unchanged from the Hopper skill's `scripts/` directory at commit `09bd0cb`. Their shared functionality belongs in the skill; keep the project copies synchronized.

The builder accepts both reviewed thin-arm64 caller families without a fixed build hash or file offset. Symbol-backed anchors read both symbol tables and dyld exports. It is not an arbitrary-binary or cross-architecture patcher. Run `patch_app.py SOURCE --dry-run` to inspect the discovered plan without copying or signing.
