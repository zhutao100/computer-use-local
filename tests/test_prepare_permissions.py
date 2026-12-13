import contextlib
import io
import json
import os
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_permissions as setup


GRANTED = {"accessibility": True, "post_event": True, "screen_capture": True}
MISSING = dict.fromkeys(GRANTED, False)


def create_app(work):
    app = work / "Final App.app"
    (app / setup.CLIENT).parent.mkdir(parents=True)
    (app / setup.CLIENT).touch()
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps({
        "CFBundleIdentifier": setup.BUNDLE_ID, "CFBundleExecutable": "Service"
    }))
    return app


def snapshot(app, permissions=GRANTED, detail="checked"):
    return {
        "state": "complete", "bundle_identifier": setup.BUNDLE_ID,
        "permissions": permissions, "detail": detail,
        "accessibility_probe": {"preflight": permissions["accessibility"],
                                "operational": permissions["accessibility"], "api_error": 0},
        "identity": {
            "bundle_path": str(app.resolve()),
            "executable_path": str((app / "Contents/MacOS/Service").resolve()),
            "cdhash": "final-hash", "signing_identifier": setup.BUNDLE_ID,
            "signing_error": 0, "validity_error": 0,
            **dict.fromkeys(("uid", "effective_uid", "console_uid"), os.getuid())
        }
    }


class PermissionPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.app = create_app(self.work)
        for name, value in [
            ("run", Mock()), ("code_hash", Mock(return_value="final-hash")),
            ("validate_session", Mock()),
            ("build_native", Mock(return_value=self.work / "runtime.dylib")),
            ("run_mode", Mock(return_value={"detail": "approval_pending"})),
            ("verify_runtime", Mock(return_value={"screenshot": True, "press_key": True}))
        ]:
            patcher = patch.object(setup, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def prepare(self, check=False):
        with contextlib.redirect_stdout(io.StringIO()):
            return setup.prepare(self.app, self.work, 30, check)

    def test_check_is_not_full_readiness_and_never_requests_consent(self):
        with patch.object(setup, "permission_status", return_value=snapshot(self.app)):
            result = self.prepare(check=True)
        self.assertTrue(result["permissions_granted"])
        self.assertFalse(result["ready"])
        setup.run_mode.assert_not_called()
        setup.verify_runtime.assert_not_called()

    def test_declined_accessibility_does_not_continue_or_claim_ready(self):
        with patch.object(setup, "permission_status", return_value=snapshot(self.app, MISSING)):
            result = self.prepare()
        self.assertFalse(result["ready"])
        self.assertEqual([c.args[3] for c in setup.run_mode.call_args_list],
                         ["stop", "accessibility"])
        self.assertIn("Command-Shift-G", result["detail"])
        self.assertIn(str(self.app), result["detail"])
        self.assertIn("off/on alone", result["detail"])
        self.assertEqual(result["identity"]["cdhash"], "final-hash")
        setup.verify_runtime.assert_not_called()

    def test_fresh_grants_are_rechecked_before_real_runtime_verification(self):
        after_ax = {**GRANTED, "screen_capture": False}
        with patch.object(setup, "permission_status",
                          side_effect=[snapshot(self.app, value) for value in
                                       (MISSING, after_ax, GRANTED, GRANTED)]):
            result = self.prepare()
        self.assertTrue(result["ready"])
        self.assertEqual([c.args[3] for c in setup.run_mode.call_args_list],
                         ["stop", "accessibility", "screen"])
        setup.verify_runtime.assert_called_once_with(self.app, self.work)

    def test_live_requester_cached_preflight_cannot_override_fresh_verifier(self):
        stale = snapshot(self.app, MISSING, "granted")
        stale["accessibility_probe"]["operational"] = True
        setup.run_mode.return_value = stale
        with patch.object(setup, "permission_status",
                          side_effect=[snapshot(self.app, value) for value in
                                       (MISSING, MISSING, GRANTED, GRANTED)]), \
             patch.object(setup.time, "sleep") as sleep:
            result = self.prepare()
        self.assertTrue(result["ready"])
        sleep.assert_called_once_with(0.5)
        self.assertEqual([c.args[3] for c in setup.run_mode.call_args_list],
                         ["stop", "accessibility"])
        self.assertIn("on_status", setup.run_mode.call_args.kwargs)

    def test_requester_success_with_still_denied_fresh_status_is_not_ready(self):
        setup.run_mode.return_value = {"detail": "granted"}
        with patch.object(setup, "permission_status", return_value=snapshot(self.app, MISSING)), \
             patch.object(setup.time, "monotonic", side_effect=[0, 6]):
            result = self.prepare()
        self.assertFalse(result["ready"])
        setup.verify_runtime.assert_not_called()

    def test_screen_restart_waits_for_fresh_permission_propagation(self):
        pending = {**GRANTED, "screen_capture": False}
        setup.run_mode.return_value = {"detail": "restart_required"}
        with patch.object(setup, "permission_status",
                          side_effect=[snapshot(self.app, value) for value in
                                       (pending, pending, GRANTED, GRANTED)]), \
             patch.object(setup.time, "sleep") as sleep:
            result = self.prepare()
        self.assertTrue(result["ready"])
        sleep.assert_called_once_with(0.5)
        self.assertEqual([c.args[3] for c in setup.run_mode.call_args_list],
                         ["stop", "screen"])
        setup.verify_runtime.assert_called_once_with(self.app, self.work)

    def test_identity_change_invalidates_readiness(self):
        setup.code_hash.side_effect = ["before", "after"]
        with patch.object(setup, "permission_status", return_value=snapshot(self.app)):
            with self.assertRaisesRegex(RuntimeError, "identity changed"):
                self.prepare()

    def test_timeout_retains_phase_identity_and_redacted_diagnostics(self):
        output = self.work / "readiness.json"
        setup.run_mode.side_effect = [Mock(), RuntimeError("accessibility workflow timed out")]
        with patch.object(setup, "permission_status", return_value=snapshot(self.app, MISSING)), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = setup.main(["--app", str(self.app), "--output", str(output)])
        result = json.loads(output.read_text())
        self.assertEqual(code, 1)
        self.assertFalse(result["ready"])
        self.assertEqual(result["phase"], "accessibility")
        self.assertEqual(result["identity"]["cdhash"], "final-hash")
        self.assertFalse(result["permissions"]["accessibility"])
        self.assertIn("Command-Shift-G", result["recovery"])
        self.assertEqual(setup.redact({"path": str(Path.home() / "secret")}), {"path": "~/secret"})

    def test_runtime_failure_retains_the_service_error(self):
        transcript = {"passed": False, "records": [
            {"direction": "in", "message": {
                "id": 3, "method": "tools/call", "params": {"name": "get_app_state"}}},
            {"direction": "stdout", "message": {"id": 3, "result": {
                "isError": True, "content": [
                    {"type": "text", "text": "client/server version mismatch"}]
            }}}
        ]}
        with patch.object(setup.subprocess, "run", return_value=Mock(returncode=1)), \
             patch.object(setup, "read_json", return_value=transcript), \
             self.assertRaisesRegex(RuntimeError, "get_app_state: client/server version mismatch"):
            setup.probe(self.app / setup.CLIENT, self.work,
                        [{"name": "get_app_state", "arguments": {}}])
        summary = json.loads((self.work / "runtime-summary.json").read_text())
        self.assertEqual(summary["calls"],
                         [{"name": "get_app_state", "completed": True, "passed": False}])

    def test_runtime_failure_preserves_session_diagnostics(self):
        summary = {"passed": False, "exit_code": 0, "calls": [{"name": "get_app_state"}]}

        def fail_runtime(app, work):
            (work / "runtime-summary.json").write_text(json.dumps(summary))
            raise RuntimeError("NSOSStatusErrorDomain Code=-600 procNotFound")

        setup.verify_runtime.side_effect = fail_runtime
        output = self.work / "readiness.json"
        with patch.object(setup, "permission_status", return_value=snapshot(self.app)), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = setup.main(["--app", str(self.app), "--output", str(output)])
        result = json.loads(output.read_text())
        self.assertEqual(code, 1)
        self.assertFalse(result["ready"])
        self.assertEqual(result["phase"], "runtime")
        self.assertEqual(result["runtime"], summary)

    def test_console_keeps_native_file_url_and_only_report_redacts_it(self):
        url = Path.home().as_uri() + "/.codex/computer-use/Codex%20Computer%20Use.app/"
        error = f"NSURL={url} NSOSStatusErrorDomain Code=-600 procNotFound"
        output = self.work / "readiness.json"
        stderr = io.StringIO()
        with patch.object(setup, "prepare", side_effect=RuntimeError(error)), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
            code = setup.main(["--app", str(self.app), "--output", str(output)])
        self.assertEqual(code, 1)
        self.assertIn(url, stderr.getvalue())
        result = json.loads(output.read_text())
        self.assertIn("file:///<HOME>/.codex/", result["detail"])
        self.assertNotIn("file://~", result["detail"])

    def test_default_app_uses_current_home_under_either_shell(self):
        home = self.work / "Different Home"
        expected = home / ".codex/computer-use/Codex Computer Use.app"
        for shell in ("/bin/bash", "/bin/zsh"):
            with self.subTest(shell=shell), \
                 patch.dict(os.environ, {"HOME": str(home), "CODEX_HOME": "", "SHELL": shell}), \
                 patch.object(setup, "prepare", return_value={"ready": False}) as prepare, \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                setup.main(["--check"])
                self.assertEqual(prepare.call_args.args[0], expected.resolve())


class RuntimeWorkflowTests(unittest.TestCase):
    def test_one_client_runs_all_tools_and_observes_asynchronous_input(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            app = create_app(work)
            (work / "target.json").write_text("{}")
            final = {"pid": 123, "text": "computer-use-readyx"}
            transcript = {"records": [
                {"direction": "in", "message": {"id": 41, "method": "tools/call",
                    "params": {"name": "get_app_state"}}},
                {"direction": "stdout", "message": {"id": 41,
                    "result": {"content": [{"type": "image", "data": "screenshot"}]}}}
            ]}
            process = Mock()
            process.poll.return_value = None
            with patch.object(setup, "run") as run, \
                 patch.object(setup.subprocess, "Popen", return_value=process), \
                 patch.object(setup, "probe", return_value=transcript) as probe, \
                 patch.object(setup, "stop_process") as stop, \
                 patch.object(setup, "read_json", side_effect=[{}, final, final, final]), \
                 patch.object(setup.time, "sleep") as sleep:
                checks = setup.verify_runtime(app, work)
            probe.assert_called_once()
            self.assertNotIn(["/usr/bin/open", "-g", str(app)],
                             [call.args[0] for call in run.call_args_list])
            self.assertEqual([call["name"] for call in probe.call_args.args[2]],
                             ["list_apps", "get_app_state", "type_text", "get_app_state", "press_key"])
            self.assertTrue(all(checks.values()))
            sleep.assert_called_once_with(0.05)
            stop.assert_called_once_with(123)


class LaunchTests(unittest.TestCase):
    def test_launch_services_checks_exact_bundle_identity(self):
        process = Mock()
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(setup.subprocess, "Popen", return_value=process) as popen, \
             patch.object(setup, "code_hash", return_value="final-hash"):
            work = Path(directory)
            app = create_app(work)
            complete = snapshot(app)
            with patch.object(setup, "read_json", return_value=complete):
                result = setup.run_mode(app, work / "runtime.dylib", work, "status", 15)
        self.assertEqual(result, complete)
        command = popen.call_args.args[0]
        self.assertEqual(command[0], "/usr/bin/open")
        self.assertIn("-n", command)
        self.assertIn("CUA_PERMISSION_MODE=status", command)
        self.assertIn(f"DYLD_INSERT_LIBRARIES={work / 'runtime.dylib'}", command)

    def test_exited_incomplete_mode_is_failure_and_cleans_up_app(self):
        process = Mock()
        process.poll.return_value = 1
        process.communicate.return_value = (b"", b"")
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(setup.subprocess, "Popen", return_value=process), \
             patch.object(setup, "read_json", return_value={"state": "starting", "pid": 123}), \
             patch.object(setup, "stop_process") as stop:
            work = Path(directory)
            with self.assertRaisesRegex(RuntimeError, "did not enter"):
                setup.run_mode(work / "App.app", work / "runtime.dylib", work, "status", 15)
        stop.assert_called_once_with(123)

    def test_check_rejects_another_app_identity(self):
        process = Mock()
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(setup.subprocess, "Popen", return_value=process), \
             patch.object(setup, "code_hash", return_value="final-hash"):
            work = Path(directory)
            app = create_app(work)
            for key, value in [
                ("bundle_path", "/another/Final App.app"), ("cdhash", "other-build"),
                ("validity_error", -67050), ("signing_identifier", "another.app")
            ]:
                with self.subTest(key=key):
                    complete = snapshot(app)
                    complete["identity"][key] = value
                    with patch.object(setup, "read_json", return_value=complete), \
                         self.assertRaisesRegex(RuntimeError, "wrong app identity"):
                        setup.run_mode(app, work / "runtime.dylib", work, "status", 15)

    def test_native_report_cannot_claim_another_login_session(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(setup, "code_hash", return_value="final-hash"):
            app = create_app(Path(directory))
            complete = snapshot(app)
            complete["identity"]["console_uid"] = os.getuid() + 1
            with self.assertRaisesRegex(RuntimeError, "desktop user's session"):
                setup.validate_identity(app, complete)

    def test_filesystem_alias_is_the_same_bundle_identity(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(setup, "code_hash", return_value="final-hash"):
            work = Path(directory)
            app = create_app(work)
            alias = work / "Alias.app"
            alias.symlink_to(app, target_is_directory=True)
            complete = snapshot(app)
            complete["identity"]["bundle_path"] = str(alias)
            complete["identity"]["executable_path"] = str(alias / "Contents/MacOS/Service")
            setup.validate_identity(app, complete)

    def test_root_and_nonconsole_invocations_fail_before_launch(self):
        for uid, euid, console in [(0, 0, 501), (501, 0, 501), (501, 501, 502)]:
            with self.subTest(uid=uid, euid=euid, console=console), \
                 patch.object(setup.os, "getuid", return_value=uid), \
                 patch.object(setup.os, "geteuid", return_value=euid), \
                 patch.object(setup.os, "stat", return_value=Mock(st_uid=console)), \
                 self.assertRaisesRegex(RuntimeError, "without sudo"):
                setup.validate_session()


if __name__ == "__main__":
    unittest.main()
