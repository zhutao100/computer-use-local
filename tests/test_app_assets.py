import hashlib
import io
import json
from pathlib import Path
import plistlib
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import app_assets as assets


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "assets").mkdir()
        self.info = {"CFBundleIdentifier": assets.BUNDLE_ID,
                     "CFBundleVersion": "857", "CFBundleShortVersionString": "1.0"}
        self.archive = self.root / "input.zip"
        with zipfile.ZipFile(self.archive, "w") as package:
            package.writestr(f"{assets.APP_NAME}/Contents/Info.plist", plistlib.dumps(self.info))
        self.entry = {"build": "857", "version": "1.0", "archive": "source.zip",
                      "sha256": assets.digest(self.archive)}
        (self.root / "assets/app-versions.json").write_text(json.dumps({
            "default": "857", "versions": {"857": self.entry}
        }))

    def test_local_app_is_used_without_authentication_or_download(self):
        app = self.root / "apps/857" / assets.APP_NAME
        (app / "Contents").mkdir(parents=True)
        (app / "Contents/Info.plist").write_bytes(plistlib.dumps(self.info))
        with patch.object(assets, "command"), patch.object(assets, "download") as download:
            self.assertEqual(assets.resolve(self.root), app)
        download.assert_not_called()

    def test_local_metadata_mismatch_is_not_silently_replaced(self):
        app = self.root / "apps/857" / assets.APP_NAME
        (app / "Contents").mkdir(parents=True)
        (app / "Contents/Info.plist").write_bytes(plistlib.dumps({
            **self.info, "CFBundleVersion": "1002056"
        }))
        with patch.object(assets, "command"), patch.object(assets, "download") as download:
            with self.assertRaisesRegex(ValueError, "metadata"):
                assets.resolve(self.root)
        download.assert_not_called()

    def test_cached_archive_is_usable_offline(self):
        cache = self.root / "apps/archives"
        cache.mkdir(parents=True)
        (cache / "source.zip").write_bytes(self.archive.read_bytes())

        def command(argv):
            if argv[0] == "/usr/bin/ditto":
                with zipfile.ZipFile(argv[3]) as package:
                    package.extractall(argv[4])

        with patch.object(assets, "command", side_effect=command), \
             patch.object(assets, "download") as download:
            app = assets.resolve(self.root, local_only=True)
        self.assertTrue((app / "Contents/Info.plist").exists())
        download.assert_not_called()

    def test_unknown_version_does_not_start_a_download(self):
        with patch.object(assets, "download") as download:
            with self.assertRaisesRegex(ValueError, "catalog"):
                assets.resolve(self.root, "../invalid")
        download.assert_not_called()

    def test_bad_download_is_not_installed_or_cached(self):
        def corrupt(catalog, entry, destination):
            destination.write_bytes(b"corrupt")

        with patch.object(assets, "download", side_effect=corrupt):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                assets.resolve(self.root)
        self.assertFalse((self.root / "apps/archives/source.zip").exists())
        self.assertFalse((self.root / "apps/857" / assets.APP_NAME).exists())

    def test_archive_paths_and_symlinks_are_checked_before_extraction(self):
        for name, mode in [("../escape", 0), (f"{assets.APP_NAME}/link", stat.S_IFLNK | 0o777)]:
            with self.subTest(name=name):
                with zipfile.ZipFile(self.archive, "w") as package:
                    member = zipfile.ZipInfo(name)
                    member.external_attr = mode << 16
                    package.writestr(member, "/tmp/escape")
                with self.assertRaisesRegex(ValueError, "unsupported"):
                    assets.validate_archive(self.archive, assets.digest(self.archive))

    def test_checksum_precedes_archive_parsing(self):
        self.archive.write_bytes(b"not a zip")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            assets.validate_archive(self.archive, hashlib.sha256(b"other").hexdigest())

    def test_git_credential_lookup_uses_the_repository_path(self):
        response = subprocess.CompletedProcess([], 0, "username=test\npassword=test-token\n", "")
        with patch.dict(assets.os.environ, {}, clear=True), \
             patch.object(assets.Path, "home", return_value=self.root), \
             patch.object(assets.shutil, "which", return_value=None), \
             patch.object(assets.subprocess, "run", return_value=response) as run:
            self.assertEqual(assets.credential("owner/repository"), "test-token")
        self.assertIn("path=owner/repository.git\n", run.call_args.kwargs["input"])

    def test_public_download_uses_entry_release_without_credentials(self):
        catalog = {"repository": "owner/repository", "release": "old-assets"}
        entry = {**self.entry, "release": "new-assets"}
        metadata = json.dumps({"assets": [{"name": entry["archive"], "id": 12}]}).encode()
        output = self.root / "download.zip"
        with patch.object(assets.urllib.request, "build_opener") as build_opener, \
             patch.object(assets, "credential") as credential:
            opener = build_opener.return_value
            opener.open.side_effect = [io.BytesIO(metadata), io.BytesIO(b"archive")]
            assets.download(catalog, entry, output)
        requests = [call.args[0] for call in opener.open.call_args_list]
        self.assertTrue(requests[0].full_url.endswith("/releases/tags/new-assets"))
        self.assertTrue(requests[1].full_url.endswith("/releases/assets/12"))
        self.assertTrue(all(not request.has_header("Authorization") for request in requests))
        self.assertEqual(output.read_bytes(), b"archive")
        credential.assert_not_called()

    def test_private_download_retries_with_process_local_credentials(self):
        catalog = {"repository": "owner/repository", "release": "private-assets"}
        metadata = json.dumps({"assets": [{"name": self.entry["archive"], "id": 12}]}).encode()
        output = self.root / "download.zip"
        with patch.object(assets.urllib.request, "build_opener") as build_opener, \
             patch.object(assets, "credential", return_value="test-token") as credential:
            opener = build_opener.return_value
            opener.open.side_effect = [
                urllib.error.HTTPError("https://api.github.com", 404, "Not Found", {}, None),
                io.BytesIO(metadata), io.BytesIO(b"archive")
            ]
            assets.download(catalog, self.entry, output)
        requests = [call.args[0] for call in opener.open.call_args_list]
        self.assertFalse(requests[0].has_header("Authorization"))
        self.assertTrue(all(request.get_header("Authorization") == "Bearer test-token"
                            for request in requests[1:]))
        credential.assert_called_once_with("owner/repository")
        self.assertEqual(output.read_bytes(), b"archive")


if __name__ == "__main__":
    unittest.main()
