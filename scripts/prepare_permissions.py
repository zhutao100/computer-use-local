#!/usr/bin/env python3
"""Prepare the installed app's macOS permissions, then exercise its real MCP client."""

import argparse
from collections.abc import Callable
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
         "-framework", "AppKit", "-framework", "ApplicationServices", "-framework", "Security",
         str(SCRIPTS / "permission_runtime.m"), "-o", str(library)])
    run(["/usr/bin/codesign", "--sign", "-", str(library)])
    return library


def validate_session() -> None:
    if os.getuid() == 0 or os.geteuid() != os.getuid() or os.getuid() != os.stat("/dev/console").st_uid:
        raise RuntimeError("Run setup as the logged-in desktop user, without sudo; "
                           "enter administrator credentials only in macOS dialogs.")


def validate_identity(app: Path, status: dict) -> None:
    identity = status.get("identity", {})
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    executable = app / "Contents/MacOS" / info["CFBundleExecutable"]
    expected_hash = code_hash(app)
    if (status.get("bundle_identifier") != BUNDLE_ID or
            identity.get("signing_identifier") != BUNDLE_ID or
            Path(identity.get("bundle_path", "")).resolve() != app.resolve() or
            Path(identity.get("executable_path", "")).resolve() != executable.resolve() or
            identity.get("cdhash") != expected_hash or
            identity.get("signing_error") != 0 or identity.get("validity_error") != 0):
        raise RuntimeError(
            "permission check ran under the wrong app identity: "
            f"observed {identity.get('bundle_path')} ({identity.get('cdhash')}), "
            f"signing/validity errors {identity.get('signing_error')}/{identity.get('validity_error')}; "
            f"expected {app} ({expected_hash}). Rerun against the final installed copy.")
    expected_uid = os.getuid()
    if expected_uid == 0 or any(identity.get(key) != expected_uid for key in
                                ("uid", "effective_uid", "console_uid")):
        raise RuntimeError("permission check ran outside the logged-in desktop user's session")


def run_mode(app: Path, library: Path, work: Path, mode: str, timeout: float,
             on_status: Callable[[dict], None] | None = None) -> dict:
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
    next_progress = time.monotonic() + 10
    status = {}
    previous = {}
    try:
        while time.monotonic() < deadline:
            status = read_json(report)
            exited = process.poll() is not None
            if exited:
                status = read_json(report)
            if status.get("state") == "complete" or (status != previous and status.get("identity")):
                validate_identity(app, status)
            if status != previous and status.get("identity"):
                if on_status:
                    on_status(status)
                previous = status
            if status.get("state") == "complete":
                return status
            if exited:
                _, diagnostic = process.communicate()
                raise RuntimeError(diagnostic.decode().strip() or
                                   f"app did not enter the {mode} permission workflow")
            if mode == "accessibility" and time.monotonic() >= next_progress:
                remaining = max(0, math.ceil(deadline - time.monotonic() - 5))
                print(f"Still waiting for Accessibility ({remaining}s left). "
                      "An enabled row can belong to another build. Use + to add the "
                      "exact app revealed in Finder; unlocking Settings alone is not approval.",
                      flush=True)
                next_progress = time.monotonic() + 10
            time.sleep(0.1)
        raise RuntimeError(f"{mode} permission workflow timed out")
    finally:
        if status.get("state") != "complete" and status.get("pid"):
            stop_process(status["pid"])
        try:
            process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate(timeout=3)


def permission_status(app: Path, library: Path, work: Path) -> dict:
    return run_mode(app, library, work, "status", 15)


def probe(client: Path, work: Path, calls: list[dict]) -> dict:
    output = work / "runtime.json"
    calls_file = work / "runtime-calls.json"
    calls_file.write_text(json.dumps(calls))
    command = [sys.executable, str(SCRIPTS / "probe_mcp.py"), str(client),
               "--quiet", "--output", str(output), "--timeout", "60",
               "--accept-elicitation", "--calls-file", str(calls_file)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=75)
    transcript = read_json(output)
    requests = {entry["message"]["id"]: entry["message"]["params"]["name"]
                for entry in transcript.get("records", []) if entry["direction"] == "in"
                and entry["message"].get("method") == "tools/call"}
    responses = {entry["message"].get("id"): entry["message"]
                 for entry in transcript.get("records", []) if entry["direction"] == "stdout"
                 and isinstance(entry["message"], dict)
                 and ("result" in entry["message"] or "error" in entry["message"])}
    summary = {key: transcript.get(key) for key in ("passed", "pid", "exit_code", "elapsed_seconds")}
    summary["calls"] = [
        {"name": name, "completed": identifier in responses,
         "passed": "result" in responses.get(identifier, {})
                   and not responses[identifier]["result"].get("isError", False)}
        for identifier, name in requests.items()
    ]
    (work / "runtime-summary.json").write_text(json.dumps(summary))
    if result.returncode or not transcript.get("passed"):
        details = []
        failed_tool = "session"
        for identifier, message in responses.items():
            if message.get("result", {}).get("isError"):
                failed_tool = requests.get(identifier, "session")
                details.extend(item["text"] for item in message["result"].get("content", [])
                               if item.get("type") == "text")
            elif "error" in message:
                failed_tool = requests.get(identifier, "session")
                details.append(message["error"].get("message", str(message["error"])))
        detail = "; ".join(details) or f"probe exited {result.returncode}"
        raise RuntimeError(f"MCP readiness check failed: {failed_tool}: {detail}")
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
        client = app / CLIENT
        transcript = probe(client, work, [
            {"name": "list_apps", "arguments": {}},
            {"name": "get_app_state", "arguments": {"app": identifier}},
            {"name": "type_text", "arguments": {"app": identifier, "text": "computer-use-ready"}},
            {"name": "get_app_state", "arguments": {"app": identifier}},
            {"name": "press_key", "arguments": {"app": identifier, "key": "x"}}
        ])
        capture_ids = {entry["message"]["id"] for entry in transcript["records"]
                       if entry["direction"] == "in"
                       and entry["message"].get("method") == "tools/call"
                       and entry["message"]["params"]["name"] == "get_app_state"}
        state = next((entry["message"] for entry in transcript["records"]
                      if entry["direction"] == "stdout" and
                      isinstance(entry["message"], dict) and
                      entry["message"].get("id") in capture_ids), {})
        if not any(item.get("type") == "image" and item.get("data")
                   for item in state.get("result", {}).get("content", [])):
            raise RuntimeError("get_app_state did not return a screenshot")
        deadline = time.monotonic() + 5
        while (read_json(target_report).get("text") != "computer-use-readyx"
               and time.monotonic() < deadline):
            if process.poll() is not None:
                break
            time.sleep(0.05)
        if read_json(target_report).get("text") != "computer-use-readyx":
            raise RuntimeError("type_text/press_key did not reach the readiness input target")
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


def accessibility_guidance(app: Path) -> str:
    return ("Accessibility is not effective for the installed app. Completing the password "
            "dialog only unlocks Settings. In Accessibility, use + and Command-Shift-G to "
            f"add this exact copy: {app}. Enable its switch. If an enabled stale row remains, "
            "remove that Codex Computer Use row and add this copy again; off/on alone may "
            "keep the old build's signature. Setup continues automatically while running; "
            "otherwise rerun after approving it.")


def prepare(app: Path, work: Path, timeout: float, check_only: bool,
            result: dict | None = None) -> dict:
    if result is None:
        result = {}
    result.update({
        "schema_version": 2, "checked_at": datetime.now(timezone.utc).isoformat(),
        "bundle_identifier": BUNDLE_ID, "app_path": str(app),
        "checks": {}, "request_details": {}, "ready": False, "check_only": check_only
    })
    validate_session()
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if (info.get("CFBundleIdentifier") != BUNDLE_ID or not info.get("CFBundleExecutable") or
            not (app / CLIENT).is_file()):
        raise RuntimeError("supply the final installed Computer Use app bundle")
    run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
    identity = code_hash(app)
    result["cdhash"] = identity
    library = build_native(work)

    def record(status: dict) -> None:
        result["permissions"] = status["permissions"]
        result["identity"] = status["identity"]
        result["accessibility_probe"] = status["accessibility_probe"]
        result["native_detail"] = status["detail"]

    record(permission_status(app, library, work))
    result["initial_permissions"] = result["permissions"].copy()
    if check_only:
        result["permissions_granted"] = all(result["permissions"].values())
        return result
    run_mode(app, library, work, "stop", 10)
    for permission, mode, instruction in [
        ("accessibility", "accessibility",
         "Enable the exact installed Codex Computer Use copy in Accessibility. "
         "Enter credentials only in macOS dialogs."),
        ("post_event", "post",
         "Preparing keyboard and pointer input permission."),
        ("screen_capture", "screen",
         "Preparing Screen Recording. Complete any macOS administrator dialog.")
    ]:
        if not result["permissions"][permission]:
            result["phase"] = permission
            print(instruction, flush=True)
            if mode == "accessibility":
                print(accessibility_guidance(app), flush=True)
            phase = run_mode(app, library, work, mode, timeout, on_status=record)
            result["request_details"][permission] = phase["detail"]
            # Consent updates can lag the process that requested them.
            record(permission_status(app, library, work))
            refresh_pending = (
                mode == "accessibility" and phase["detail"] in ("granted", "already_granted")
                or mode == "screen" and phase["detail"] == "restart_required"
            )
            if refresh_pending:
                deadline = time.monotonic() + min(timeout, 5)
                while not result["permissions"][permission] and time.monotonic() < deadline:
                    time.sleep(0.5)
                    record(permission_status(app, library, work))
            if not result["permissions"][permission]:
                result["detail"] = (accessibility_guidance(app) if mode == "accessibility"
                                    else phase["detail"])
                return result
    result["phase"] = "runtime"
    try:
        result["checks"] = verify_runtime(app, work)
    finally:
        result["runtime"] = read_json(work / "runtime-summary.json")
    record(permission_status(app, library, work))
    if identity != code_hash(app):
        raise RuntimeError("app identity changed during setup; rerun against the final installed copy")
    result["ready"] = all(result["permissions"].values()) and all(result["checks"].values())
    result["phase"] = "complete"
    return result


def redact(value):
    if isinstance(value, str):
        return value.replace(Path.home().as_uri(), "file:///<HOME>").replace(str(Path.home()), "~")
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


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
            result = prepare(args.app.expanduser().resolve(), Path(temporary),
                             args.timeout, args.check, result)
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError) as error:
        result.update(ready=False, detail=str(error))
        if result.get("phase") == "accessibility":
            result["recovery"] = accessibility_guidance(args.app.expanduser().resolve())
    except KeyboardInterrupt:
        result.update(ready=False, detail="Setup cancelled; rerun after completing approval.")
    result["elapsed_seconds"] = round(time.monotonic() - started, 3)
    if args.output:
        args.output.expanduser().write_text(json.dumps(redact(result), indent=2) + "\n")
    if result.get("ready"):
        print("Computer Use is ready: permissions, screenshot, text input, and keyboard input verified.")
        return 0
    if args.check and result.get("permissions_granted"):
        print("All required permissions are granted; runtime was not exercised (--check).")
        return 0
    print("Computer Use is not ready: " +
          result.get("detail", "required permissions have not been approved"), file=sys.stderr)
    if result.get("recovery"):
        print(result["recovery"], file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
