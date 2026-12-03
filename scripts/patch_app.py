#!/usr/bin/env python3
"""Create the local build-857 app with local storage and caller checks removed."""

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile


SERVICE = Path("Contents/MacOS/SkyComputerUseService")
CLIENT_APP = Path("Contents/SharedSupport/SkyComputerUseClient.app")
CLIENT = CLIENT_APP / "Contents/MacOS/SkyComputerUseClient"
SOURCE_HASHES = {
    SERVICE: "38a44a1c265b57632c62b21d852f050f2c613b91e1b582099fffc8643b6aee0d",
    CLIENT: "b7ad461bd5ead8c51b1e5a83e38915f6338872778d35dcb6123b74e9df9dcc47",
}
SUPPORT_BEFORE = b"Library/Application Support/Software".hex()
SUPPORT_AFTER = b"Library/Application Support/CodexCUA".hex()
PATCHES = {
    SERVICE: (
        (0x133CC0, "406c00b000003091", "340080524f000014", "accept Apple-event sender"),
        (0x134460, "406c0090", "4d000014", "accept PID/audit-token sender"),
        (0x15404, "a87400f0019946f9", "c8740090011144f9", "socket root: temporaryDirectory"),
        (0x154C0, "20098a526008a072", "60a88a522008a072", "socket subdirectory: CUA"),
        (0x198E0, "019946f9", "01c946f9", "analytics root: homeDirectoryForCurrentUser"),
        (0xC07540, SUPPORT_BEFORE, SUPPORT_AFTER, "local analytics directory"),
    ),
    CLIENT: (
        (0x23BC, "013944f9", "017d44f9", "analytics root: homeDirectoryForCurrentUser"),
        (0x7E7610, SUPPORT_BEFORE, SUPPORT_AFTER, "local analytics directory"),
    ),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*command: str) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    source = args.source.expanduser().resolve()
    destination = args.destination.expanduser().absolute()
    if destination.exists():
        parser.error("destination must not exist; preserve earlier copies separately")
    for relative, expected in SOURCE_HASHES.items():
        if digest(source / relative) != expected:
            parser.error(f"unsupported source binary: {relative}")
    patched = {}
    for relative, patches in PATCHES.items():
        data = bytearray((source / relative).read_bytes())
        for offset, before, after, _ in patches:
            original, replacement = bytes.fromhex(before), bytes.fromhex(after)
            if len(original) != len(replacement) or data[offset:offset + len(original)] != original:
                parser.error(f"unexpected patch bytes in {relative} at {offset:#x}")
            data[offset:offset + len(original)] = replacement
        patched[relative] = data
    shutil.copytree(source, destination, symlinks=True)
    for relative, data in patched.items():
        (destination / relative).write_bytes(data)
    info_path = destination / "Contents/Info.plist"
    with info_path.open("rb") as handle:
        info = plistlib.load(handle)
    info["CFBundleIdentifier"] = "com.openai.sky.CUAService"
    for key in ("SUAllowsAutomaticUpdates", "SUAutomaticallyUpdate", "SUEnableAutomaticChecks"):
        info[key] = False
    with info_path.open("wb") as handle:
        plistlib.dump(info, handle, sort_keys=False)
    for relative in (
        Path("Contents/embedded.provisionprofile"),
        CLIENT_APP / "Contents/Resources/SkyComputerUseClient_Parent.coderequirement",
    ):
        (destination / relative).unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="computer-use-sign.") as temporary:
        entitlements = Path(temporary) / "entitlements.plist"
        with entitlements.open("wb") as handle:
            plistlib.dump({}, handle)
        for bundle in (destination / CLIENT_APP, destination):
            run("/usr/bin/codesign", "--force", "--sign", "-", "--entitlements",
                str(entitlements), str(bundle))
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", str(destination))
    manifest = {
        "build": "857",
        "architecture": "arm64",
        "patches": [
            {"file": str(relative), "offset": hex(offset),
             "before": before, "after": after, "purpose": purpose}
            for relative, patches in PATCHES.items()
            for offset, before, after, purpose in patches
        ],
        "binaries": {
            str(relative): {"source_sha256": original, "installed_sha256": digest(destination / relative)}
            for relative, original in SOURCE_HASHES.items()
        },
        "bundle_identifier": info["CFBundleIdentifier"],
        "signing": "ad-hoc, empty local entitlements",
        "automatic_updates": False,
        "storage": {
            "socket": "$TMPDIR/CUA/computeruse.sock",
            "analytics_directory": "~/Library/Application Support/CodexCUA",
            "production_app_group_access": False,
        },
    }
    serialized = json.dumps(manifest, indent=2) + "\n"
    if args.manifest:
        args.manifest.expanduser().write_text(serialized)
    print(serialized, end="")


if __name__ == "__main__":
    main()
