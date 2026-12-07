#!/bin/bash
set -euo pipefail

prepare_permissions=true
app_version=""
source_app=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --skip-permissions)
            prepare_permissions=false; shift
            ;;
        --app-version | --source-app)
            if [[ $# -lt 2 || -z "$2" ]]; then
                printf 'Missing value for %s\n' "$1" >&2
                exit 2
            fi
            if [[ "$1" == --app-version ]]; then app_version="$2"; else source_app="$2"; fi
            shift 2
            ;;
        --help | -h)
            printf 'Usage: %s [--app-version BUILD | --source-app APP] [--skip-permissions]\nUse the catalog default unless an input is selected. Missing catalog apps download automatically.\n' "$0"
            exit 0
            ;;
        *)
            printf 'Unknown argument: %s\n' "$1" >&2; exit 2
            ;;
    esac
done
if [[ -n "$app_version" && -n "$source_app" ]]; then
    printf 'Choose --app-version or --source-app, not both.\n' >&2
    exit 2
fi

plugin_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
if [[ "$EUID" -eq 0 || "$EUID" -ne "$UID" || "$UID" -ne "$(stat -f %u /dev/console)" ]]; then
    printf 'Run installation as the logged-in desktop user, without sudo. Enter administrator credentials only in macOS dialogs.\n' >&2
    exit 1
fi
if [[ -z "$source_app" ]]; then
    resolve_args=(resolve)
    if [[ -n "$app_version" ]]; then resolve_args+=(--app-version "$app_version"); fi
    source_app="$(python3 "$plugin_root/scripts/app_assets.py" "${resolve_args[@]}")"
fi
runtime_home="${CODEX_HOME:-$HOME/.codex}"
local_root="$runtime_home/plugins/local"
source_bundle="$local_root/computer-use"
runtime_docs="$runtime_home/docs/computer_use"
mkdir -p "$local_root/.agents/plugins" "$runtime_home/docs"
staging="$(mktemp -d "$local_root/.computer-use-build.XXXXXX")"
trap 'rm -rf "$staging"' EXIT

mkdir "$staging/computer-use"
for resource in .codex-plugin .mcp.json assets skills scripts; do
    cp -R "$plugin_root/$resource" "$staging/computer-use/"
done
rm -rf "$staging/computer-use/scripts/__pycache__"
rm -f "$staging/computer-use/scripts/.DS_Store"
python3 "$plugin_root/scripts/patch_app.py" \
    "$source_app" \
    "$staging/computer-use/Codex Computer Use.app" \
    --manifest "$staging/patch-manifest.json" >"$staging/patch.log" 2>&1 || {
        tail -n 10 "$staging/patch.log" >&2
        exit 1
    }
python3 - "$staging/computer-use/.codex-plugin/plugin.json" \
    "$staging/patch-manifest.json" <<'PY'
import json
from pathlib import Path
import sys

path = Path(sys.argv[1])
manifest = json.loads(path.read_text())
app = json.loads(Path(sys.argv[2]).read_text())
version, build = app["version"], app["build"]
version = version if version.endswith("." + build) else f"{version}.{build}"
manifest["version"] = f"{version}-local.7"
path.write_text(json.dumps(manifest, indent=2) + "\n")
PY
if [[ -e "$source_bundle" || -d "$runtime_docs" ]]; then
    backup="$(mktemp -d "$local_root/.computer-use-previous.XXXXXX")"
    if [[ -e "$source_bundle" ]]; then
        mv "$source_bundle" "$backup/computer-use"
    fi
    if [[ -d "$runtime_docs" ]]; then
        cp -R "$runtime_docs" "$backup/docs"
    fi
fi
mv "$staging/computer-use" "$source_bundle"
cp "$plugin_root/assets/local-marketplace.json" "$local_root/.agents/plugins/marketplace.json"
codex plugin marketplace add "$local_root"
codex plugin add computer-use@computer-use-local --json >"$staging/installed.json"
installed="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["installed_path"])' "$staging/installed.json")"
mkdir -p "$runtime_home/computer-use"
ln -sfn "$installed/Codex Computer Use.app" "$runtime_home/computer-use/Codex Computer Use.app"
/usr/bin/codesign --verify --deep --strict "$installed/Codex Computer Use.app"
mkdir -p "$runtime_docs"
/usr/bin/rsync -a --delete --exclude=patch-manifest.json \
    "$plugin_root/docs/computer_use/" "$runtime_docs/"
cp "$staging/patch-manifest.json" "$runtime_docs/patch-manifest.json"
readiness="$runtime_home/computer-use/readiness.json"
rm -f "$readiness"
if "$prepare_permissions"; then
    if ! python3 "$installed/scripts/prepare_permissions.py" \
        --app "$installed/Codex Computer Use.app" --output "$readiness"; then
        printf 'Plugin installed, but not ready. Resume with: python3 "%s/scripts/prepare_permissions.py"\n' "$installed" >&2
        exit 1
    fi
else
    printf 'Permission setup skipped; plugin readiness has not been verified.\n'
fi
printf 'Installed computer-use@computer-use-local; start a new Codex session to register its tools.\n'
