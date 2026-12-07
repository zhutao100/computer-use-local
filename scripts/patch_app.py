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
EVENT_ENTRY_26 = Pattern.parse(
    "aa0003f4 94000000/fc000000 b7000000/fff8001f aa0003f3 "
    "d2888657 f2a68877 f2c64677 f2e988f7")
EVENT_ACCEPT_26 = Pattern.parse(
    "aa0003f6 aa1403e0 94000000/fc000000 36000017/fff8001f "
    "910003f7/ffc003ff a94aa369 a90827e8 a94bd378")
PID_ENTRY_26 = Pattern.parse(
    "aa1503f6 aa1403f3 aa0203f9 aa0103fa aa0003f8 aa0803f7 "
    "90000000/9f00001f 91000000/ffc003ff 90000001/9f00001f "
    "91000021/ffc003ff 94000000/fc000000")
PID_ACCEPT_26 = Pattern.parse(
    "910743fc 9103c3fb aa1403e0 94000000/fc000000 "
    "a94aea68 f81b83a8 a94bd268 aa1803e0 d63f0100")
CALLER_FAMILIES = (
    ("legacy", EVENT_ENTRY, EVENT_ACCEPT, PID_ENTRY, PID_ACCEPT, 20),
    ("swift-26", EVENT_ENTRY_26, EVENT_ACCEPT_26, PID_ENTRY_26, PID_ACCEPT_26, 22),
)
IPC_COMPONENT = Pattern.parse("528a0920 72a00860 d2fc6001 52800022")
EVENT_STREAM_CONFIG = (
    "_$s11ComputerUse31EventStreamStorageConfigurationO9configure"
    "20appGroupContainerURLy10Foundation0K0VSg_tFZ")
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


def caller_family(image: Image) -> tuple:
    populations = [(family, len(image.find(family[1])), len(image.find(family[3])))
                   for family in CALLER_FAMILIES]
    present = [(family, event, pid) for family, event, pid in populations if event or pid]
    if len(present) != 1 or present[0][1:] != (1, 1):
        counts = ", ".join(f"{family[0]}={event}/{pid}" for family, event, pid in populations)
        raise ValueError(f"expected one complete caller-pattern family: {counts}")
    return present[0][0]


def caller_checks(plan: Plan) -> str:
    image = plan.image
    name, event_entry, event_accept, pid_entry, pid_accept, flag = caller_family(image)
    event = image.unique(event_entry)
    event_bounds = image.function_bounds(event)
    pid = image.unique(pid_entry)
    pid_bounds = image.function_bounds(pid)
    if event_bounds == pid_bounds:
        raise ValueError("caller resolvers unexpectedly share a function")
    for bounds in (event_bounds, pid_bounds):
        for team in ("2DC432GLL2", "HX7739G8FX"):
            image.unique(team_pattern(team), bounds)
    accepted = image.unique(event_accept, event_bounds) + 16
    site = event + 16
    plan.edit(site, struct.pack("<I", 0x52800020 | flag) + branch(site + 4, accepted),
              "accept Apple-event sender after PID extraction")
    accepted = image.unique(pid_accept, pid_bounds)
    site = pid + (20 if name == "legacy" else 24)
    # The newer continuation needs two stack-buffer bases, but not the skipped release.
    prefix = b"" if name == "legacy" else image.read(accepted, 8)
    accepted += 8 if name == "legacy" else 16
    plan.edit(site, prefix + branch(site + len(prefix), accepted),
              "accept PID/audit-token sender after skipped object release")
    return name


def storage(plan: Plan, *, service: bool) -> list[str]:
    image = plan.image
    selector = image.selector("containerURLForSecurityApplicationGroupIdentifier:")
    references = image.references(selector)
    expected = (2, 3) if service else (1,)
    if len(references) not in expected:
        raise ValueError(f"expected {expected} production-group lookups, found {len(references)}")
    analytics = image.string(OLD_ANALYTICS, "__cstring")
    analytics_references = image.references(analytics)
    socket_references = []
    if service:
        socket_references = image.references(image.string("computeruse.sock", "__cstring"))
    kinds = []
    for site in references:
        if image.address_pair(site)[1] != "ldr" or image.word(site + 4) & 31 != 1:
            raise ValueError("group selector is not loaded into Objective-C selector register")
        start, end = image.function_bounds(site)
        is_socket = any(start <= address < end for address in socket_references)
        is_analytics = any(start <= address < end for address in analytics_references)
        if is_socket and is_analytics:
            raise ValueError("cannot classify group lookup from function-local pathname references")
        kind = "socket" if is_socket else "analytics"
        if not is_socket and not is_analytics:
            if not service or len(references) != 3:
                raise ValueError("unreviewed group-container getter")
            target = image.symbol(EVENT_STREAM_CONFIG)
            calls = [
                address for address in range(start, end, 4)
                if image.word(address) & 0xFC000000 == 0x94000000
                and image.branch_target(address) == target
            ]
            if len(calls) != 1 or calls[0] <= site:
                raise ValueError("group getter lacks its function-local event-stream configuration anchor")
            kind = "event_stream"
        name = "temporaryDirectory" if is_socket else "homeDirectoryForCurrentUser"
        plan.address_pair(site, image.selector(name), f"local {kind} storage root: {name}")
        kinds.append(kind)
        if is_socket:
            component = image.unique(IPC_COMPONENT, (start, end))
            plan.edit(component, bytes.fromhex("60a88a522008a072"), "socket subdirectory: CUA")
    population = ["analytics", "socket"] if service else ["analytics"]
    if service and len(references) == 3:
        population.append("event_stream")
    if sorted(kinds) != sorted(population):
        raise ValueError("unexpected storage getter population")
    plan.edit(analytics, NEW_ANALYTICS.encode(), "local analytics directory")
    return kinds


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
    report["caller_families"] = {}
    report["storage_getters"] = {}
    for relative in sorted(executables):
        image = Image(source / relative)
        if image.fat:
            raise ValueError("this app patch family supports thin arm64 inputs, not mixed architectures")
        plan = Plan(image)
        if relative in (SERVICE, GUARDIAN):
            report["caller_families"][str(relative)] = caller_checks(plan)
        if relative in (SERVICE, CLIENT):
            report["storage_getters"][str(relative)] = storage(plan, service=relative == SERVICE)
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
            "patch_family": "computer-use-arm64-v4", "mode": "planned" if args.dry_run else "built",
            "caller_families": report["caller_families"],
            "storage_getters": report["storage_getters"],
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
                        **({"event_stream_root": "~"}
                           if "event_stream" in report["storage_getters"].get(str(SERVICE), []) else {}),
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
