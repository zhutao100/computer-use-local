# Script Ownership

- `patch_app.py`: app-specific instruction families, semantic anchors, local storage changes, and copy/sign orchestration.
- `install-local.sh`: local marketplace installation and runtime documentation synchronization.
- `probe_mcp.py`: preserves the Computer Use probe CLI while supplying the client's `mcp` argument.
- `inspect_macho_targets.py`, `macho_address_map.py`, `macho_patterns.py`, `macho_signature_audit.py`, `mcp_stdio_probe.py`: vendored unchanged from the Hopper skill's `scripts/` directory at commit `c386222`. Their shared functionality belongs in the skill; keep the project copies synchronized.

The builder accepts matching thin-arm64 compiler layouts without a fixed build hash or file offset. It is not an arbitrary-binary or cross-architecture patcher. Run `patch_app.py SOURCE --dry-run` to inspect the discovered plan without copying or signing.
