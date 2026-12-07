# Computer Use Research

- [Caller-check implementation and patch evidence](analysis.md)
- [Nested apps, installer tool, and authorization plugin](nested-apps.md)
- [Pattern-based discovery, scope, and dry-run](patching.md)
- [App Data prompt cause and local storage fix](startup-storage.md)
- [Installation, validation, and remaining scope](installation.md)
- [Automatic permission setup and readiness checks](permissions.md)
- [Version selection, local cache, and private app archives](distribution.md)
- [Both-build caller/storage analysis and validation](versions.md)
- `patch-manifest.json`: input/output hashes and exact edits for the default reviewed build; installation generates its active build's runtime copy. The legacy manifest is `evidence/build-857-patches.json`.
- `evidence/`: focused Hopper and LLDB evidence, when present.

Validated inputs: macOS arm64 build `857` (`1.0`) and build `1002056` (`26.1119.1002056`). Similar layouts can pass the semantic checks; unmatched, partial, or ambiguous families require fresh analysis.
