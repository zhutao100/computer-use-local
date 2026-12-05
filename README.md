# Local Computer Use

This local builder removes obsolete process-signing checks and production app-group storage dependencies from a reviewed arm64 Computer Use layout. It discovers patch sites from validated instruction patterns and semantic anchors, signs the complete nested-code tree, and installs an enabled Codex plugin. The original app stays unchanged.

- [Research and instruction-level evidence](docs/computer_use/analysis.md)
- [Nested code and signing review](docs/computer_use/nested-apps.md)
- [Pattern matching and supported layouts](docs/computer_use/patching.md)
- [Prompt-free startup and storage paths](docs/computer_use/startup-storage.md)
- [Installation and verification](docs/computer_use/installation.md)

```sh
./scripts/install-local.sh
```

The installer requires the original `Codex Computer Use.app` beside this README. App bundles are not committed. Start a new Codex session after installation to load the plugin's tools.
