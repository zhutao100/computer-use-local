# App Distribution

## Install and Select

```sh
./scripts/install-local.sh
./scripts/install-local.sh --app-version 857
./scripts/install-local.sh --app-version 1002056
./scripts/install-local.sh --app-version 1002408
```

`assets/app-versions.json` selects build `1002408` by default and pins each original ZIP's SHA-256, app version, build, repository, and release tag. An entry can override the catalog's release tag. Installation uses the following order.

1. An existing original at `apps/BUILD/Codex Computer Use.app`.
2. A verified archive in `apps/archives/`.
3. An automatic download from the selected GitHub release. Builds `857` and `1002056` use `app-bundles-v1`. Build `1002408` uses `app-bundles-v2`.

The entire `apps/` cache is git-ignored. Original bundles live under `apps/BUILD/`, original archives under `apps/archives/`, and standalone local builds under `apps/patched/BUILD/`. App archives live in GitHub release assets, not source history. Only one version is installed into the local plugin slot at a time.

Use `--source-app "/path/to/Codex Computer Use.app"` for an explicitly supplied draft instead of a catalog entry. It still must satisfy the patcher's complete inventory and semantic checks; an unsupported binary does not receive an offset fallback.

## Download Authentication

Public release downloads need no credentials. If GitHub requires authentication, the resolver retries with the first available credential from the following sources.

- `GITHUB_AGENTS_TOKEN_FILE` or `GITHUB_TOKEN_FILE`, pointing to a credential file.
- `~/.config/github-access/GITHUB_AGENTS_TOKEN`, when present.
- An existing GitHub CLI credential.
- The existing Git HTTPS credential helper, without interactive terminal prompting.

Credential values stay inside the requesting processes and are never stored in the catalog, remote URL, app archives, or logs. GitHub CLI is optional. An SSH key alone cannot authenticate the release-assets API; configure HTTPS access or a token file in that case.

Missing access, a checksum mismatch, invalid archive paths/symlinks, mismatched bundle metadata, or failed signature verification stops installation before patching. Native `ditto` extraction preserves executable modes and macOS bundle metadata.

## Offline and Maintenance

```sh
python3 scripts/app_assets.py resolve --app-version 857 --local-only
python3 scripts/app_assets.py pack "/path/to/Codex Computer Use.app"
```

`--local-only` permits an existing app or cached archive but performs no download. `pack` verifies the supplied signature, creates a metadata-preserving ZIP with the original app as its top-level directory, and prints catalog metadata including the archive hash. Existing archives are not overwritten.

For a new asset set, first validate the new draft and its patch plan, package the unmodified input, publish it under a new immutable asset-set tag, and update the catalog hash and default deliberately. Asset-set tags are not plugin code releases; clone the current default branch for the installer.

Release `app-bundles-v2` also provides `computer-use-1002408-arm64-local.zip`, a standalone patched bundle, plus its patch manifest and archive checksums. The original archive remains the catalog input. See [standalone CLI use and verification](build-1002408.md).

After selecting another build, run normal permission preparation. macOS grants for these ad-hoc copies can bind to the code-directory hash, so a version switch may require approving the newly signed copy again. `--skip-permissions` remains an explicit installation-only option and never establishes readiness.
