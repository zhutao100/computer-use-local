# Computer Use Research

- [Caller-check implementation and patch evidence](analysis.md)
- [Nested apps, installer tool, and authorization plugin](nested-apps.md)
- [Pattern-based discovery, scope, and dry-run](patching.md)
- [App Data prompt cause and local storage fix](startup-storage.md)
- [Installation, validation, and remaining scope](installation.md)
- [Automatic permission setup and readiness checks](permissions.md)
- [Version selection, local cache, and private app archives](distribution.md)
- [Reviewed caller/storage families and validation](versions.md)
- [Build 1002408 and standalone delivery](build-1002408.md)
- `patch-manifest.json`: input/output hashes and exact edits for the default reviewed build; installation generates its active build's runtime copy. The legacy manifest is `evidence/build-857-patches.json`.
- `evidence/`: focused Hopper and LLDB evidence, when present.

Reviewed inputs are macOS arm64 builds `857` (`1.0`), `1002056` (`26.1119.1002056`), and `1002408` (`26.1209.1002408`). Per-build verification and its boundaries are linked above. Similar layouts can pass the semantic checks. Unmatched, partial, or ambiguous families require fresh analysis.
