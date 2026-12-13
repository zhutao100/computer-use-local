#!/usr/bin/env python3
"""Resolve original local app bundles or fetch their pinned release archives."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import plistlib
import shutil
import stat
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "Codex Computer Use.app"
BUNDLE_ID = "com.openai.sky.CUAService"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def command(argv: list[str]) -> None:
    result = subprocess.run(argv, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip())


def bundle_info(app: Path) -> dict:
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if info.get("CFBundleIdentifier") != BUNDLE_ID:
        raise ValueError("unexpected app bundle identifier")
    command(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
    return info


def validate_bundle(app: Path, entry: dict) -> None:
    info = bundle_info(app)
    if (str(info["CFBundleVersion"]), info["CFBundleShortVersionString"]) != (
            entry["build"], entry["version"]):
        raise ValueError("local app metadata does not match the selected catalog version")


def credential(repository: str) -> str:
    selected = os.environ.get("GITHUB_AGENTS_TOKEN_FILE") or os.environ.get("GITHUB_TOKEN_FILE")
    conventional = Path.home() / ".config/github-access/GITHUB_AGENTS_TOKEN"
    if selected or conventional.is_file():
        token = Path(selected).expanduser().read_text().strip() if selected else conventional.read_text().strip()
        if not token or not token.isascii() or any(character.isspace() for character in token):
            raise ValueError("credential file must contain one token")
        return token
    if shutil.which("gh"):
        result = subprocess.run(["gh", "auth", "token", "--hostname", "github.com"],
                                capture_output=True, text=True, timeout=15)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    result = subprocess.run(
        ["git", "-c", "credential.interactive=false", "credential", "fill"],
        input=f"protocol=https\nhost=github.com\npath={repository}.git\n\n", capture_output=True, text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, timeout=15)
    fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    if result.returncode == 0 and fields.get("password"):
        return fields["password"]
    raise RuntimeError("Authenticated downloads require gh/Git HTTPS credentials or GITHUB_AGENTS_TOKEN_FILE")


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        redirected = super().redirect_request(request, fp, code, message, headers, new_url)
        if redirected and urllib.parse.urlsplit(request.full_url).netloc != urllib.parse.urlsplit(new_url).netloc:
            redirected.remove_header("Authorization")
        return redirected


def download(catalog: dict, entry: dict, destination: Path) -> None:
    headers = {"User-Agent": "computer-use-local", "Accept": "application/vnd.github+json"}
    repository = catalog["repository"]
    base = f"https://api.github.com/repos/{repository}"
    tag = urllib.parse.quote(entry.get("release", catalog["release"]), safe="")
    opener = urllib.request.build_opener(Redirect())
    try:
        url = f"{base}/releases/tags/{tag}"
        try:
            response = opener.open(urllib.request.Request(url, headers=headers), timeout=60)
        except urllib.error.HTTPError as error:
            if error.code not in (401, 403, 404):
                raise
            error.close()
            headers["Authorization"] = f"Bearer {credential(repository)}"
            response = opener.open(urllib.request.Request(url, headers=headers), timeout=60)
        with response:
            release = json.load(response)
        matches = [asset for asset in release["assets"] if asset["name"] == entry["archive"]]
        if len(matches) != 1:
            raise RuntimeError("release must contain exactly one matching app archive")
        asset = int(matches[0]["id"])
        headers["Accept"] = "application/octet-stream"
        request = urllib.request.Request(f"{base}/releases/assets/{asset}", headers=headers)
        with opener.open(request, timeout=180) as response, destination.open("wb") as output:
            shutil.copyfileobj(response, output)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"GitHub asset request failed: HTTP {error.code}") from None


def validate_archive(archive: Path, expected_sha256: str) -> None:
    if digest(archive) != expected_sha256:
        raise ValueError("app archive SHA-256 does not match the pinned catalog")
    with zipfile.ZipFile(archive) as package:
        names = set()
        for member in package.infolist():
            path = PurePosixPath(member.filename)
            if (path.is_absolute() or ".." in path.parts or "\\" in member.filename
                    or not path.parts or path.parts[0] not in (APP_NAME, "__MACOSX")
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("archive contains an unsupported path or symlink")
            names.add(member.filename)
        if f"{APP_NAME}/Contents/Info.plist" not in names:
            raise ValueError("archive lacks the expected app bundle")


def resolve(root: Path, version: str | None = None, local_only: bool = False) -> Path:
    catalog = json.loads((root / "assets/app-versions.json").read_text())
    version = version or catalog["default"]
    if version not in catalog["versions"] or not version.isdecimal():
        raise ValueError("select a catalog app version: " + ", ".join(catalog["versions"]))
    entry = catalog["versions"][version]
    app = root / "apps" / version / APP_NAME
    if app.exists():
        validate_bundle(app, entry)
        return app
    archives = root / "apps/archives"
    archives.mkdir(parents=True, exist_ok=True)
    name = entry["archive"]
    if Path(name).name != name or not name.endswith(".zip"):
        raise ValueError("invalid catalog archive name")
    archive = archives / name
    if not archive.exists():
        if local_only:
            raise FileNotFoundError("no local app or archive for version " + version)
        with tempfile.TemporaryDirectory(prefix=".download-", dir=archives) as temporary:
            downloaded = Path(temporary) / name
            download(catalog, entry, downloaded)
            validate_archive(downloaded, entry["sha256"])
            downloaded.replace(archive)
    validate_archive(archive, entry["sha256"])
    parent = app.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".extract-", dir=parent) as temporary:
        command(["/usr/bin/ditto", "-x", "-k", str(archive), temporary])
        extracted = Path(temporary) / APP_NAME
        validate_bundle(extracted, entry)
        extracted.replace(app)
    return app


def pack(source: Path, output: Path | None) -> dict:
    if source.name != APP_NAME:
        raise ValueError(f"archive input must be named {APP_NAME}")
    info = bundle_info(source)
    build = str(info["CFBundleVersion"])
    output = output or ROOT / f"apps/archives/computer-use-{build}-arm64.zip"
    if output.exists():
        raise FileExistsError("archive already exists; published inputs are immutable")
    output.parent.mkdir(parents=True, exist_ok=True)
    command(["/usr/bin/ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(source), str(output)])
    checksum = digest(output)
    validate_archive(output, checksum)
    return {"version": info["CFBundleShortVersionString"], "build": build,
            "archive": output.name, "sha256": checksum, "bytes": output.stat().st_size}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="operation", required=True)
    resolver = subcommands.add_parser("resolve")
    resolver.add_argument("--app-version")
    resolver.add_argument("--local-only", action="store_true")
    packer = subcommands.add_parser("pack")
    packer.add_argument("source", type=Path)
    packer.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "resolve":
            print(resolve(ROOT, args.app_version, args.local_only))
        else:
            print(json.dumps(pack(args.source.expanduser().resolve(), args.output), indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
