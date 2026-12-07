#!/usr/bin/env python3
"""Prepare the installed app's macOS permissions, then exercise its real MCP client."""

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import plistlib
import signal
import subprocess
import sys
import tempfile
import time


SCRIPTS = Path(__file__).resolve().parent
BUNDLE_ID = "com.openai.sky.CUAService"
CLIENT = Path("Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient")


def run(command: list[str], timeout: float = 60) -> subprocess.CompletedProcess:
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        diagnostic = (result.stderr or result.stdout).strip().splitlines()[-10:]
        raise RuntimeError("\n".join(diagnostic) or f"{command[0]} exited {result.returncode}")
    return result


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}


def stop_process(pid: int) -> None:
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass


def build_native(work: Path) -> Path:
    library = work / "permission_runtime.dylib"
    run(["/usr/bin/xcrun", "clang", "-fobjc-arc", "-Werror", "-dynamiclib",
         "-framework", "AppKit", "-framework", "ApplicationServices",
         str(SCRIPTS / "permission_runtime.m"), "-o", str(library)])
    run(["/usr/bin/codesign", "--sign", "-", str(library)])
    return library


def run_mode(app: Path, library: Path, work: Path, mode: str, timeout: float) -> dict:
    report = work / f"{mode}.json"
    report.unlink(missing_ok=True)
    command = ["/usr/bin/open", "-g", "-n", "-W",
               "--env", f"DYLD_INSERT_LIBRARIES={library}",
               "--env", f"CUA_PERMISSION_MODE={mode}",
               "--env", f"CUA_PERMISSION_REPORT={report}",
               "--env", f"CUA_PERMISSION_TIMEOUT={timeout}",
               "--stdout", str(work / f"{mode}.stdout"),
               "--stderr", str(work / f"{mode}.stderr"), str(app)]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    deadline = time.monotonic() + timeout + 5
    status = {}
    try:
        while time.monotonic() < deadline:
            status = read_json(report)
            exited = process.poll() is not None
            if exited:
                status = read_json(report)
            if status.get("state") == "complete":
                if status.get("bundle_identifier") != BUNDLE_ID:
                    raise RuntimeError("permission check ran under the wrong app identity")
                return status
            if exited:
                _, diagnostic = process.communicate()
                raise RuntimeError(diagnostic.decode().strip() or
                                   f"app did not enter the {mode} permission workflow")
            time.sleep(0.1)
        raise RuntimeError(f"{mode} permission workflow timed out")
    finally:
        if status.get("state") != "complete" and status.get("pid"):
            stop_process(status["pid"])
        try:
            process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.communicate(timeout=3)


def permission_status(app: Path, library: Path, work: Path) -> dict:
    return run_mode(app, library, work, "status", 15)["permissions"]


def probe(client: Path, work: Path, name: str, call: str, params: dict,
          then_call: str | None = None, then_params: dict | None = None) -> dict:
    output = work / f"{name}.json"
    command = [sys.executable, str(SCRIPTS / "probe_mcp.py"), str(client),
               "--quiet", "--output", str(output), "--timeout", "25",
               "--accept-elicitation", "--call", call, "--params", json.dumps(params)]
    if then_call:
        command += ["--then-call", then_call, "--then-params", json.dumps(then_params)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=35)
    transcript = read_json(output)
    if result.returncode or not transcript.get("passed"):
        raise RuntimeError(f"MCP readiness check failed: {name}")
    return transcript


def verify_runtime(app: Path, work: Path) -> dict:
    fixture = work / "Readiness Target.app"
    contents = fixture / "Contents"
    (contents / "MacOS").mkdir(parents=True)
    identifier = f"local.computer-use.readiness-target.{os.getpid()}"
    (contents / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleIdentifier": identifier, "CFBundleExecutable": "ReadinessTarget",
        "CFBundleName": "Computer Use Readiness Test", "CFBundlePackageType": "APPL"
    }))
    run(["/usr/bin/xcrun", "clang", "-fobjc-arc", "-Werror", "-framework", "AppKit",
         str(SCRIPTS / "permission_fixture.m"), "-o",
         str(contents / "MacOS/ReadinessTarget")])
    run(["/usr/bin/codesign", "--sign", "-", str(fixture)])
    target_report = work / "target.json"
    process = subprocess.Popen(
        ["/usr/bin/open", "-n", "-W", str(fixture), "--args", str(target_report)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 10
        while not target_report.exists() and time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("readiness input target did not launch")
            time.sleep(0.1)
        if not target_report.exists():
            raise RuntimeError("readiness input target did not become ready")
        run(["/usr/bin/open", "-g", str(app)])
        client = app / CLIENT
        probe(client, work, "list", "list_apps", {})
        typed = probe(client, work, "capture-and-type", "get_app_state",
                      {"app": identifier}, "type_text",
                      {"app": identifier, "text": "computer-use-ready"})
        state = next((entry["message"] for entry in typed["records"]
                      if entry["direction"] == "stdout" and
                      isinstance(entry["message"], dict) and
                      entry["message"].get("id") == 3), {})
        if not any(item.get("type") == "image" and item.get("data")
                   for item in state.get("result", {}).get("content", [])):
            raise RuntimeError("get_app_state did not return a screenshot")
        if read_json(target_report).get("text") != "computer-use-ready":
            raise RuntimeError("type_text did not reach the readiness input target")
        probe(client, work, "keyboard", "get_app_state", {"app": identifier},
              "press_key", {"app": identifier, "key": "x"})
        if read_json(target_report).get("text") != "computer-use-readyx":
            raise RuntimeError("press_key did not reach the readiness input target")
        return {"list_apps": True, "screenshot": True, "type_text": True, "press_key": True}
    finally:
        target = read_json(target_report)
        if target.get("pid"):
            stop_process(target["pid"])
        try:
            process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.communicate(timeout=3)


def code_hash(app: Path) -> str:
    result = run(["/usr/bin/codesign", "--display", "--verbose=4", str(app)])
    for line in result.stderr.splitlines():
        if line.startswith("CDHash="):
            return line.removeprefix("CDHash=")
    raise RuntimeError("installed app has no code-directory hash")


def prepare(app: Path, work: Path, timeout: float, check_only: bool) -> dict:
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if info.get("CFBundleIdentifier") != BUNDLE_ID or not (app / CLIENT).is_file():
        raise RuntimeError("supply the final installed Computer Use app bundle")
    run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
    identity = code_hash(app)
    library = build_native(work)
    result = {
        "schema_version": 1, "checked_at": datetime.now(timezone.utc).isoformat(),
        "bundle_identifier": BUNDLE_ID, "cdhash": identity,
        "permissions": permission_status(app, library, work),
        "checks": {}, "ready": False, "check_only": check_only
    }
    if check_only:
        result["permissions_granted"] = all(result["permissions"].values())
        return result
    run_mode(app, library, work, "stop", 10)
    for permission, mode, instruction in [
        ("accessibility", "accessibility",
         "Enable Codex Computer Use in Accessibility. Enter credentials only in macOS dialogs."),
        ("post_event", "post",
         "Preparing keyboard and pointer input permission."),
        ("screen_capture", "screen",
         "Preparing Screen Recording. Complete any macOS administrator dialog.")
    ]:
        if not result["permissions"][permission]:
            print(instruction, flush=True)
            phase = run_mode(app, library, work, mode, timeout)
            result["permissions"] = permission_status(app, library, work)
            if mode == "accessibility" and phase["detail"] == "approval_requested":
                deadline = time.monotonic() + timeout
                while not result["permissions"][permission] and time.monotonic() < deadline:
                    time.sleep(0.5)
                    result["permissions"] = permission_status(app, library, work)
            if not result["permissions"][permission]:
                result["detail"] = phase["detail"]
                return result
    result["checks"] = verify_runtime(app, work)
    result["permissions"] = permission_status(app, library, work)
    if identity != code_hash(app):
        raise RuntimeError("app identity changed during setup; rerun against the final installed copy")
    result["ready"] = all(result["permissions"].values()) and all(result["checks"].values())
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    runtime_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    parser.add_argument("--app", type=Path,
                        default=runtime_home / "computer-use/Codex Computer Use.app")
    parser.add_argument("--check", action="store_true", help="check grants without requesting consent")
    parser.add_argument("--timeout", type=float, default=300, help="seconds per consent step")
    parser.add_argument("--output", type=Path, help="write a readiness summary, without app contents")
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be positive and finite")
    started = time.monotonic()
    result = {"ready": False}
    try:
        with tempfile.TemporaryDirectory(prefix="computer-use-permissions.") as temporary:
            result = prepare(args.app.expanduser().resolve(strict=True), Path(temporary),
                             args.timeout, args.check)
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError) as error:
        result["detail"] = str(error).replace(str(Path.home()), "~")
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    if args.output:
        args.output.expanduser().write_text(json.dumps(result, indent=2) + "\n")
    if result.get("ready"):
        print("Computer Use is ready: permissions, screenshot, text input, and keyboard input verified.")
        return 0
    if args.check and result.get("permissions_granted"):
        print("All required permissions are granted; runtime was not exercised (--check).")
        return 0
    print("Computer Use is not ready: " +
          result.get("detail", "required permissions have not been approved"), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
