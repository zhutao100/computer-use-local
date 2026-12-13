# Local Computer Use

This local builder supports reviewed arm64 Computer Use drafts `857`, `1002056`, and `1002408` (`26.1209.1002408`). It discovers obsolete caller checks and production storage dependencies through validated patterns and semantic anchors, signs the complete nested-code tree, and installs an enabled Codex plugin. Original app contents stay unchanged.

- [Research and instruction-level evidence](docs/computer_use/analysis.md)
- [Nested code and signing review](docs/computer_use/nested-apps.md)
- [Pattern matching and supported layouts](docs/computer_use/patching.md)
- [Prompt-free startup and storage paths](docs/computer_use/startup-storage.md)
- [Install-time permission readiness](docs/computer_use/permissions.md)
- [Installation and verification](docs/computer_use/installation.md)
- [Version selection and private app assets](docs/computer_use/distribution.md)
- [Reviewed versions and validation](docs/computer_use/versions.md)
- [Build 1002408 and standalone delivery](docs/computer_use/build-1002408.md)

```sh
./scripts/install-local.sh
./scripts/install-local.sh --app-version 857
```

The default is build `1002408`. The installer prefers git-ignored local apps, then cached archives, and otherwise fetches checksum-pinned ZIPs from GitHub release assets. Python 3.11+ and Xcode Command Line Tools are required. Public downloads need no credentials. Private assets reuse GitHub CLI, Git HTTPS credentials, or a token file. See the distribution guide.

Installation opens macOS permission setup and verifies real screenshots and input. Enable the initial Accessibility switch and enter administrator credentials only in native macOS dialogs; the remaining setup is automated. Start a new Codex session after installation.
