# Caller Check and Local Patch

## Target and Evidence

Analysis performed on December 3, 2026, using Hopper 6.2.9, macOS 26.7.2, and the Xcode LLDB/disassembly tools. No web research was used.

|Executable|Original SHA-256|
|-|-|
|`Contents/MacOS/SkyComputerUseService`|`38a44a1c265b57632c62b21d852f050f2c613b91e1b582099fffc8643b6aee0d`|
|`Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient`|`b7ad461bd5ead8c51b1e5a83e38915f6338872778d35dcb6123b74e9df9dcc47`|

Both executables are thin arm64 Mach-O files. The supplied main app was already ad-hoc signed under `com.devteam.sky.CUAService`; the embedded client retained its production signature and entitlements. No source or pre-existing Git history accompanied this artifact, so an introducing source change cannot be identified.

Hopper completed background analysis for both executables. The client snapshot contained 45,803 procedures and all 10,320 detected strings; the service contained 68,030 procedures and all 17,140 detected strings. Initial name-based filtering found no relevant Swift function names because the relevant functions are stripped. String xrefs and Security.framework import xrefs located the actual code. The client name export was capped at 20,000; service names were queried selectively rather than exported.

The Hopper skill's initial app inventory missed the embedded client because it did not scan `Contents/SharedSupport`. Skill commit `2867c4e` adds that directory and documents the selection rule; validation then found the main executable and all three support apps. The fix was committed, pushed, and installed into the local skill copy.

## Expected Workflow

1. Codex launches `SkyComputerUseClient mcp` over standard input/output.
2. The client implements MCP initialization and tool discovery locally, then forwards tool operations to the native service.
3. The client resolves the runtime app, including a fallback at `~/.codex/computer-use/Codex Computer Use.app`, and expects bundle identifier `com.openai.sky.CUAService`.
4. The service derives sender context from the IPC sender, applies the caller gate, then runs request/version checks, macOS permission handling, and per-app policy handling.

This explains why successfully listing tools does not prove the service is callable.

## Three Distinct Failure Layers

### Client Launch

Direct execution of the supplied client terminated with `SIGKILL` before MCP initialization. AMFI logs reported invalid signature validation with restricted entitlements. The client carried application/team identifiers, an application group, and a keychain group tied to production signing.

Re-signing a copy of the client with an empty entitlement dictionary allowed initialization and discovery of all ten tools.

The resource `SkyComputerUseClient_Parent.coderequirement` contains `team-identifier = 2DC432GLL2`. It is not evidence of an active parent launch constraint: inspection of the original signature superblob found slots `0`, `2`, `5`, `7`, and `0x10000`, with no launch-constraint slots. The resource is removed from the local copy, but the service-side check below is the operative application gate.

### Runtime Discovery

The supplied app's `com.devteam.sky.CUAService` identifier did not match the embedded client's expected `com.openai.sky.CUAService` identifier. Merely launching the client from inside the plugin directory did not satisfy its runtime lookup.

The local copy restores the expected identifier and the installation creates the standard runtime-app symlink. Without both, a real tool operation reported that its runtime app was missing.

### Service Caller Gate

The service constructs signing-team requirements for `2DC432GLL2`, `HX7739G8FX`, and the service's own signing team. Dynamic code objects are resolved using PID or audit-token attributes, and signing information supplies `kSecCodeInfoTeamIdentifier`.

Relevant functions and evidence:

|Hopper VA|Role and corroboration|
|-|-|
|`0x100132880`|Objective-C `ComputerUseIPCServer.handleEvent:withReplyEvent:` wrapper.|
|`0x100132a58`|Apple-event dispatch; calls sender-context resolver `0x100133c80`.|
|`0x100133c80`|Apple-event sender-context resolver; resolves sender PID before building team requirements.|
|`0x10013442c`|PID/audit-token sender-context resolver; constructs the same team requirements.|
|`0x10013b6d4`|Checks audit-token and PID variants against the requirement sets.|
|`0x10013b35c`|Additional sender/application classification, including process identity comparisons.|
|`0x100b5f168`|PID-based requirement evaluation using `kSecGuestAttributePid`.|
|`0x100b5fc48`|Audit-token code lookup using `kSecGuestAttributeAudit`.|
|`0x100b5f734`|`SecCodeCopyStaticCode`, `SecCodeCopySigningInformation`, and team-identifier extraction.|
|`0x100b5f5a8`|Builds the service's own-team requirement using `SecCodeCopySelf`; throws `teamNotFound` when its team is absent.|
|`0x100ab679c`|Service error formatter; error-string reference at `0x100ab6974` points to `0x100c2f1d0`.|
|`0x1000199f4` in the client|Matching error formatter; reference at `0x100019bcc` points to `0x1007e8730`.|

The literal `Sender process is not authenticated` is shared by both binaries. Its formatter is not the decision point. The reflected enum case is `senderProcessNotAuthenticated`. An ordinary locally signed caller can fail these checks despite having a valid MCP connection.

The locally signed baseline produced `Computer Use server error -10005: teamNotFound` while constructing the own-team requirement. A context with its caller-classification flag left false produced `Computer Use server error -10000: Sender process is not authenticated`. The final edit skips requirement construction and supplies the accepted flag.

## Caller Instruction Changes

The main executable has `__TEXT` virtual base `0x100000000` and file offset zero. These thin-file offsets therefore equal `VA - 0x100000000`; there is no universal-container offset.

|File offset|Original bytes|Replacement bytes|Meaning|
|-|-|-|-|
|`0x133cc0`|`406c00b000003091`|`340080524f000014`|`mov w20, #1; b 0x100133e00`|
|`0x134460`|`406c0090`|`4d000014`|`b 0x100134594`|

The first edit occurs after sender PID extraction. It skips team-set construction and evaluation, marks the downstream caller classification as accepted, and continues with normal context construction. The second edit enters the accepted PID/audit-token continuation after the skipped requirement-set release, avoiding a release of an uninitialized object.

These are twelve instruction bytes, not twelve total changed file bytes: new signatures, entitlement data, and bundle resource seals also change. Request decoding, sender PID extraction, version checks, macOS permission checks, per-app approval, and operation implementations remain in place.

The copied app also restores the runtime identifier, removes the unused parent-requirement resource and outer provisioning profile, signs the client and main app with empty local entitlements, and disables automatic updater checks/installations so they cannot replace the local edit.

The final local build additionally replaces the production app-group storage lookups, eliminating a separate startup App Data dialog. [Prompt-free startup](startup-storage.md) documents those five service instructions, one client instruction, and two equal-length pathname-literal replacements. The original caller changes above remain intact.

## Reproduction

`scripts/patch_app.py SOURCE_APP DESTINATION_APP --manifest MANIFEST.json` verifies both complete original hashes and every patch preimage before copying and editing. It refuses an existing destination or any other input build. It then verifies the copied bundle with `codesign --verify --deep --strict`.

Use Hopper's `macho_address_map.py --queries-only` for the four patch/continuation addresses and `macho_lldb_disassemble.py` for bounded before/after checks. Reanalyze any different executable rather than transplanting these offsets.
