#!/bin/bash
set -euo pipefail

plugin_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
runtime_home="${CODEX_HOME:-$HOME/.codex}"
local_root="$runtime_home/plugins/local"
source_bundle="$local_root/computer-use"
mkdir -p "$local_root/.agents/plugins" "$runtime_home/docs/computer_use"
staging="$(mktemp -d "$local_root/.computer-use-build.XXXXXX")"
trap 'rm -rf "$staging"' EXIT

mkdir "$staging/computer-use"
for resource in .codex-plugin .mcp.json assets skills scripts; do
    cp -R "$plugin_root/$resource" "$staging/computer-use/"
done
python3 "$plugin_root/scripts/patch_app.py" \
    "$plugin_root/Codex Computer Use.app" \
    "$staging/computer-use/Codex Computer Use.app" \
    --manifest "$runtime_home/docs/computer_use/patch-manifest.json" >"$staging/patch.log" 2>&1 || {
    tail -n 10 "$staging/patch.log" >&2
    exit 1
}
python3 - "$staging/computer-use/.codex-plugin/plugin.json" <<'PY'
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
manifest = json.loads(path.read_text())
manifest["version"] = "1.0.857-local.2"
path.write_text(json.dumps(manifest, indent=2) + "\n")
PY
if [[ -e "$source_bundle" ]]; then
    backup="$(mktemp -d "$local_root/.computer-use-previous.XXXXXX")"
    mv "$source_bundle" "$backup/computer-use"
fi
mv "$staging/computer-use" "$source_bundle"
cp "$plugin_root/assets/local-marketplace.json" "$local_root/.agents/plugins/marketplace.json"
codex plugin marketplace add "$local_root"
codex plugin add computer-use@computer-use-local --json >"$staging/installed.json"
installed="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["installed_path"])' "$staging/installed.json")"
mkdir -p "$runtime_home/computer-use"
ln -sfn "$installed/Codex Computer Use.app" "$runtime_home/computer-use/Codex Computer Use.app"
/usr/bin/codesign --verify --deep --strict "$installed/Codex Computer Use.app"
cp "$plugin_root"/docs/computer_use/*.md "$runtime_home/docs/computer_use/"
if [[ -d "$plugin_root/docs/computer_use/evidence" ]]; then
    cp -R "$plugin_root/docs/computer_use/evidence" "$runtime_home/docs/computer_use/"
fi
printf 'Installed computer-use@computer-use-local; start a new Codex session to register its tools.\n'
