# Computer Use Local Build

- Treat the supplied `.app` as a read-only input. `scripts/patch_app.py` copies it, validates both executable hashes, and supports only arm64 build 857.
- Research and installation instructions live in `docs/computer_use/`; install copies the documents into `${CODEX_HOME:-$HOME/.codex}/docs/computer_use/`.
- `scripts/install-local.sh` builds and registers the local plugin. It preserves an earlier generated source bundle before replacing it.
- After code changes, run Python syntax checks, `bash -n scripts/install-local.sh`, signature verification, and `scripts/probe_mcp.py --quiet` against the installed client.
- A passing `tools/list` is insufficient: exercise `list_apps`, `get_app_state`, and an input action. Elicitation and macOS permission grants are separate from the removed caller check.
- Keep both binaries off the production group container. Verify cold startup after resetting only this app's `SystemPolicyAppData` approval; do not replace the storage fix with an Allow click or a broader grant.
- Keep the offset evidence, binary hashes, and installation behavior synchronized with the scripts. Never apply these offsets to another build.
