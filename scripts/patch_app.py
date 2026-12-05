#!/usr/bin/env python3
"""Plan or build an arm64 Computer Use app with obsolete process checks removed."""

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import struct
import subprocess
import tempfile

from inspect_macho_targets import redact_tree
from macho_patterns import Image, Pattern, Plan, branch
from macho_signature_audit import audit


SERVICE = Path("Contents/MacOS/SkyComputerUseService")
SUPPORT = Path("Contents/SharedSupport")
CLIENT = SUPPORT / "SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient"
GUARDIAN = SUPPORT / "CUALockScreenGuardian.app/Contents/MacOS/CUALockScreenGuardian"
INSTALLER = SUPPORT / "Codex Computer Use Installer.app"
AUTHORIZATION = (INSTALLER / "Contents/Resources/CodexComputerUseAuthorizationPlugin.bundle"
                 / "Contents/MacOS/CodexComputerUseAuthorizationPlugin")
TOOL = INSTALLER / "Contents/Resources/CodexComputerUseAuthorizationPluginInstallerTool"
INSTALLER_EXE = INSTALLER / "Contents/MacOS/Codex Computer Use Installer"
EXPECTED_EXECUTABLES = {SERVICE, CLIENT, GUARDIAN, AUTHORIZATION, TOOL, INSTALLER_EXE}

EVENT_ENTRY = Pattern.parse(
    "aa0003f4 94000000/fc000000 b7000000/fff8001f aa0003f7 "
    "90000000/9f00001f 91000000/ffc003ff 90000001/9f00001f "
    "91000021/ffc003ff 94000000/fc000000 52800701")
EVENT_ACCEPT = Pattern.parse(
    "aa0003f4 aa1903e0 94000000/fc000000 3600001a/fff8001f "
    "b90003f4/ffc003ff a94c2309 a901a7e8 a94d5319")
PID_ENTRY = Pattern.parse(
    "aa1503f3 aa0203f9 aa0103fa aa0003f7 aa0803f6 "
    "90000000/9f00001f 91000000/ffc003ff 90000001/9f00001f "
    "91000021/ffc003ff 94000000/fc000000")
PID_ACCEPT = Pattern.parse(
    "aa1803e0 94000000/fc000000 a94c669b aa1403fa a94d5288 "
    "aa1703e0 d63f0100 aa0003f8 f9400808")
IPC_COMPONENT = Pattern.parse("528a0920 72a00860 d2fc6001 52800022 94000000/fc000000")
CONNECTED = Pattern.parse(
    "910003e1/ffc003ff aa1403e0 52800d42 94000000/fc000000 34000000/ff00001f")
READ_RESPONSE = Pattern.parse(
    "a9007fbf/ffc07fff d10003a1/ffc003ff aa1403e0 528001e2 "
    "94000000/fc000000 aa0003f5 aa1403e0 94000000/fc000000 "
    "b7f80015/fff8001f b4000015/ff00001f")
PEER_MESSAGE = (
    "Login authorization socket peer identity mismatch identifier=%@ "
    "expectedIdentifier=%@ teamIdentifier=%@ expectedTeamIdentifier=%@")
OLD_ANALYTICS = "Library/Application Support/Software"
NEW_ANALYTICS = "Library/Application Support/CodexCUA"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*command: str) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())


def team_pattern(team: str) -> Pattern:
    raw = team.encode("ascii")
    if len(raw) != 10:
        raise ValueError("expected ten-byte Swift team identifier")
    low, high = int.from_bytes(raw[:8], "little"), int.from_bytes(raw[8:], "little")
    words = [0xD2800000 | ((low & 0xFFFF) << 5)]
    words.extend(0xF2800000 | (shift << 21) | (((low >> (16 * shift)) & 0xFFFF) << 5)
                 for shift in (1, 2, 3))
    words.extend((0xD2800001 | (high << 5), 0xF2E00001 | (0xEA00 << 5)))
    return Pattern.parse(" ".join(f"{word:08x}" for word in words))


def caller_checks(plan: Plan) -> None:
    image = plan.image
    event = image.unique(EVENT_ENTRY)
    event_bounds = image.function_bounds(event)
    pid = image.unique(PID_ENTRY)
    pid_bounds = image.function_bounds(pid)
    if event_bounds == pid_bounds:
        raise ValueError("caller resolvers unexpectedly share a function")
    for bounds in (event_bounds, pid_bounds):
        for team in ("2DC432GLL2", "HX7739G8FX"):
            image.unique(team_pattern(team), bounds)
    accepted = image.unique(EVENT_ACCEPT, event_bounds) + 16
    site = event + 16
    plan.edit(site, struct.pack("<I", 0x52800034) + branch(site + 4, accepted),
              "accept Apple-event sender after PID extraction")
    accepted = image.unique(PID_ACCEPT, pid_bounds) + 8
    site = pid + 20
    plan.edit(site, branch(site, accepted),
              "accept PID/audit-token sender after skipped object release")


def storage(plan: Plan, expected: int) -> None:
    image = plan.image
    selector = image.selector("containerURLForSecurityApplicationGroupIdentifier:")
    references = image.references(selector)
    if len(references) != expected:
        raise ValueError(f"expected {expected} production-group lookups, found {len(references)}")
    analytics = image.string(OLD_ANALYTICS, "__cstring")
    analytics_references = image.references(analytics)
    socket_references = []
    if expected == 2:
        socket_references = image.references(image.string("computeruse.sock", "__cstring"))
    kinds = []
    for site in references:
        if image.address_pair(site)[1] != "ldr" or image.word(site + 4) & 31 != 1:
            raise ValueError("group selector is not loaded into Objective-C selector register")
        start, end = image.function_bounds(site)
        is_socket = any(start <= address < end for address in socket_references)
        is_analytics = any(start <= address < end for address in analytics_references)
        if is_socket == is_analytics:
            raise ValueError("cannot classify group lookup from function-local pathname references")
        name = "temporaryDirectory" if is_socket else "homeDirectoryForCurrentUser"
        plan.address_pair(site, image.selector(name), f"local storage root: {name}")
        kinds.append("socket" if is_socket else "analytics")
        if is_socket:
            component = image.unique(IPC_COMPONENT, (start, end))
            plan.edit(component, bytes.fromhex("60a88a522008a072"), "socket subdirectory: CUA")
    if sorted(kinds) != (["analytics", "socket"] if expected == 2 else ["analytics"]):
        raise ValueError("unexpected storage getter population")
    plan.edit(analytics, NEW_ANALYTICS.encode(), "local analytics directory")


def authorization_peer(plan: Plan) -> None:
    image = plan.image
    references = image.references(image.cfstring(PEER_MESSAGE))
    if len(references) != 1:
        raise ValueError("expected one socket-peer identity diagnostic reference")
    bounds = image.function_bounds(references[0])
    for text in ("2DC432GLL2",
                 "Unable to copy login authorization socket peer team identifier error=%@"):
        if not any(bounds[0] <= a < bounds[1] for a in image.references(image.cfstring(text))):
            raise ValueError("socket peer team check is outside the expected request function")
    connected = image.unique(CONNECTED, bounds)
    site = image.branch_target(connected + 16)
    accepted = image.unique(READ_RESPONSE, bounds)
    if not bounds[0] <= site < accepted < bounds[1]:
        raise ValueError("socket request control-flow ordering changed")
    if image.word(site) != 0x6F00E400:
        raise ValueError("socket peer validation entry changed")
    plan.edit(site, branch(site, accepted),
              "skip obsolete socket-peer signing check; retain connect, response, and engine result")


def create_plan(source: Path):
    report = audit(source, verify=True)
    if report["bundle_identifier"] != "com.openai.sky.CUAService":
        raise ValueError("expected the consolidated com.openai app identifier")
    executables = {Path(e["executable"]) for e in report["executables"]}
    if executables != EXPECTED_EXECUTABLES:
        raise ValueError("nested executable inventory changed; review the complete code tree")
    if any(int(slot["slot"], 0) in (8, 9, 10, 11)
           for entry in report["executables"] for image in entry["slices"]
           for slot in image["slots"]):
        raise ValueError("active launch/library constraints require separate analysis")
    if any(r["content"] != {"team-identifier": "2DC432GLL2"}
           for r in report["requirement_resources"]):
        raise ValueError("unreviewed external signing-requirement resource")
    for entry in report["executables"]:
        bundle = source / entry["signing_target"]
        if bundle.is_dir():
            info = plistlib.loads((bundle / "Contents/Info.plist").read_bytes())
            if not info["CFBundleIdentifier"].startswith("com.openai.sky.CUAService"):
                raise ValueError("nested app identifier is outside the consolidated namespace")
    plans = {}
    for relative in sorted(executables):
        image = Image(source / relative)
        if image.fat:
            raise ValueError("this app patch family supports thin arm64 inputs, not mixed architectures")
        plan = Plan(image)
        if relative in (SERVICE, GUARDIAN):
            caller_checks(plan)
        if relative in (SERVICE, CLIENT):
            storage(plan, 2 if relative == SERVICE else 1)
        if relative == AUTHORIZATION:
            authorization_peer(plan)
        plans[relative] = plan
    return report, plans


def build(source: Path, destination: Path, report: dict, plans: dict) -> None:
    shutil.copytree(source, destination, symlinks=True)
    for relative, plan in plans.items():
        if plan.edits:
            (destination / relative).write_bytes(plan.apply())
    info_path = destination / "Contents/Info.plist"
    info = plistlib.loads(info_path.read_bytes())
    for key in ("SUAllowsAutomaticUpdates", "SUAutomaticallyUpdate", "SUEnableAutomaticChecks"):
        info[key] = False
    info_path.write_bytes(plistlib.dumps(info, sort_keys=False))
    for resource in report["requirement_resources"]:
        (destination / resource["path"]).unlink()
    for relative in report["provisioning_profiles"]:
        (destination / relative).unlink()
    with tempfile.TemporaryDirectory(prefix="computer-use-sign.") as temporary:
        entitlements = Path(temporary) / "entitlements.plist"
        entitlements.write_bytes(plistlib.dumps({}))
        for relative in report["inside_out_signing_order"]:
            run("/usr/bin/codesign", "--force", "--sign", "-", "--entitlements",
                str(entitlements), str(destination / relative))
            run("/usr/bin/codesign", "--verify", "--strict", str(destination / relative))
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", str(destination))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", nargs="?", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    source = args.source.expanduser().resolve()
    destination = args.destination.expanduser().absolute() if args.destination else None
    if not args.dry_run and (destination is None or destination.exists()):
        parser.error("supply a new destination; existing bundles are never overwritten")
    try:
        report, plans = create_plan(source)
        if not args.dry_run:
            build(source, destination, report, plans)
        manifest = {
            "build": report["bundle_build"], "version": report["bundle_version"],
            "architecture": "arm64",
            "patch_family": "computer-use-arm64-v3", "mode": "planned" if args.dry_run else "built",
            "bundle_identifier": report["bundle_identifier"],
            "patches": [
                {"file": str(relative), **edit, "offset": hex(edit["offset"]),
                 "slice_offset": hex(edit["slice_offset"])}
                for relative, plan in plans.items() for edit in plan.edits
            ],
            "binaries": {
                str(relative): {"source_sha256": digest(source / relative),
                                **({"installed_sha256": digest(destination / relative)}
                                   if not args.dry_run else {})}
                for relative in plans
            },
            "signing_order": report["inside_out_signing_order"],
            "signing": "ad-hoc, empty local entitlements, entire nested-code tree",
            "removed_requirement_resources": report["requirement_resources"],
            "removed_provisioning_profiles": report["provisioning_profiles"],
            "automatic_updates": False,
            "storage": {"socket": "$TMPDIR/CUA/computeruse.sock",
                        "analytics_directory": "~/Library/Application Support/CodexCUA",
                        "production_app_group_access": False},
        }
        serialized = json.dumps(redact_tree(manifest), indent=2) + "\n"
        if args.manifest:
            args.manifest.expanduser().write_text(serialized)
        print(serialized, end="")
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
