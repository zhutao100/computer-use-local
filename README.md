# Local Computer Use

This proof of concept removes obsolete caller-signing gates and the production app-group storage dependency from the provided arm64 build 857. It installs an enabled local Codex plugin that starts without the App Data consent dialog. The original app stays unchanged.

- [Research and instruction-level evidence](docs/computer_use/analysis.md)
- [Prompt-free startup and storage paths](docs/computer_use/startup-storage.md)
- [Installation and verification](docs/computer_use/installation.md)

```sh
./scripts/install-local.sh
```

The installer requires the original `Codex Computer Use.app` beside this README. App bundles are not committed. Start a new Codex session after installation to load the plugin's tools.
