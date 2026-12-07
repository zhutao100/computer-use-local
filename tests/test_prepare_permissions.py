import contextlib
import io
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


class PermissionPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.app = self.work / "Final App.app"
        (self.app / setup.CLIENT).parent.mkdir(parents=True)
        (self.app / setup.CLIENT).touch()
        (self.app / "Contents/Info.plist").write_bytes(plistlib.dumps({
            "CFBundleIdentifier": setup.BUNDLE_ID
        }))
        for name, value in [
            ("run", Mock()), ("code_hash", Mock(return_value="final-hash")),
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
        with patch.object(setup, "permission_status", return_value=GRANTED):
            result = self.prepare(check=True)
        self.assertTrue(result["permissions_granted"])
        self.assertFalse(result["ready"])
        setup.run_mode.assert_not_called()
        setup.verify_runtime.assert_not_called()

    def test_declined_accessibility_does_not_continue_or_claim_ready(self):
        with patch.object(setup, "permission_status", return_value=MISSING):
            result = self.prepare()
        self.assertFalse(result["ready"])
        self.assertEqual([c.args[3] for c in setup.run_mode.call_args_list],
                         ["stop", "accessibility"])
        setup.verify_runtime.assert_not_called()

    def test_fresh_grants_are_rechecked_before_real_runtime_verification(self):
        after_ax = {**GRANTED, "screen_capture": False}
        with patch.object(setup, "permission_status",
                          side_effect=[MISSING, after_ax, GRANTED, GRANTED]):
            result = self.prepare()
        self.assertTrue(result["ready"])
        self.assertEqual([c.args[3] for c in setup.run_mode.call_args_list],
                         ["stop", "accessibility", "screen"])
        setup.verify_runtime.assert_called_once_with(self.app, self.work)

    def test_accessibility_approval_is_polled_in_fresh_processes(self):
        setup.run_mode.return_value = {"detail": "approval_requested"}
        after_ax = {**GRANTED, "screen_capture": False}
        with patch.object(setup, "permission_status",
                          side_effect=[MISSING, MISSING, after_ax, GRANTED, GRANTED]), \
             patch.object(setup.time, "sleep") as sleep:
            result = self.prepare()
        self.assertTrue(result["ready"])
        sleep.assert_called_once_with(0.5)

    def test_identity_change_invalidates_readiness(self):
        setup.code_hash.side_effect = ["before", "after"]
        with patch.object(setup, "permission_status", return_value=GRANTED):
            with self.assertRaisesRegex(RuntimeError, "identity changed"):
                self.prepare()


class LaunchTests(unittest.TestCase):
    def test_launch_services_checks_exact_bundle_identity(self):
        process = Mock()
        complete = {"state": "complete", "bundle_identifier": setup.BUNDLE_ID,
                    "permissions": GRANTED}
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(setup.subprocess, "Popen", return_value=process) as popen, \
             patch.object(setup, "read_json", return_value=complete):
            work = Path(directory)
            result = setup.run_mode(work / "Final App.app", work / "runtime.dylib",
                                    work, "status", 15)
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
             patch.object(setup, "read_json", return_value={
                 "state": "complete", "bundle_identifier": "another.app"
             }):
            work = Path(directory)
            with self.assertRaisesRegex(RuntimeError, "wrong app identity"):
                setup.run_mode(work / "App.app", work / "runtime.dylib", work, "status", 15)


if __name__ == "__main__":
    unittest.main()
