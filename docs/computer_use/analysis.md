# Caller Checks and Local Runtime

## Build 857 Baseline

The supplied app is version 1.0, build 857, thin arm64. Its app and nested-code identifiers already use `com.openai`; the builder preserves them. All six original executable signatures verify. The original client completes MCP discovery, and the original installer/status tool run successfully.

There is no longer an identifier-rewrite step or a current client-launch failure attributed to the previous bundle metadata. This baseline's input/output hashes are recorded in `evidence/build-857-patches.json`; original signing metadata is in `evidence/source-signatures.json`.

Research used Hopper 6.2.9, its Python snapshots/MCP interface, LLDB, signature parsing, and local process tests. No web research was used.

The newer build `1002056` uses a second reviewed caller family and an additional storage getter; see [both-build analysis](versions.md). The addresses below describe the build `857` baseline.

## Calling Workflow

```text
Codex -> stdio MCP client -> native runtime discovery -> IPC sender context -> operation
```

MCP initialization and tool discovery occur in the client. A successful `tools/list` does not establish that native IPC, app access, screenshots, or input work.

The client expects `com.openai.sky.CUAService` and can resolve the runtime through `~/.codex/computer-use/Codex Computer Use.app`. These expectations match the updated input.

## Shared Service and Guardian Checks

The main service and guardian both contain the ComputerUse module's Apple-event and PID/audit-token sender-context resolvers. They construct requirements for `2DC432GLL2`, `HX7739G8FX`, and the service's own signing team, using PID/audit-token code lookup and signing information.

The earlier local-signing experiments distinguished two failures: own-team construction produced `teamNotFound`; a false downstream classification produced `Sender process is not authenticated`. The unchanged service code section in the updated input still contains those paths. Error-string references in the client and service are formatters, not the decisions.

For each executable the builder finds both resolver signatures, verifies both team literals within their function bounds, and finds the corresponding accepted continuation:

|Component|Discovered site VA|Discovered continuation|Edit|
|-|-|-|-|
|Service, Apple event|`0x100133cc0`|`0x100133e00`|Set `w20 = 1`, then branch after sender PID extraction.|
|Service, PID/audit token|`0x100134460`|`0x100134594`|Branch past requirement construction and its cleanup.|
|Guardian, Apple event|`0x1000f4e9c`|`0x1000f4fdc`|Same accepted-classification change at the guardian's independently discovered address.|
|Guardian, PID/audit token|`0x1000f563c`|`0x1000f5770`|Same accepted continuation, excluding cleanup for skipped objects.|

These are observed addresses, not constants used by the patcher. Request decoding, PID extraction, context construction, version checks, macOS permissions, and operation implementations remain.

The guardian's own XPC listener was also inspected. Its reviewed acceptance path configures interfaces and enforces its single-connection lifecycle; no additional team comparison was found there.

## Authorization Plugin Peer Check

The installer's embedded authorization plugin connects to `/tmp/com.openai.sky.CUAService/LockScreenLoginAuthorization.sock`, reads the peer audit token, creates a `SecTask`, and compares its signing identifier and team against the production service.

This check is inline in the mechanism's socket-request function. Returning success from the entire function would skip response reading and the authorization-engine callback.

Instead, the builder anchors on the peer-identity diagnostic CFString, verifies the team-related references in that function, and discovers its connect-success and response-reading blocks. On the supplied input, a branch at `0xdf8` resumes at `0xf00`, after the skipped signing-object cleanup. Socket connection failure, response parsing, and the engine's `ALLOW`/`DENY` result remain intact.

A callback harness loaded the original and patched plugins without installing a login mechanism. The original rejected `ALLOW` from a local peer without the expected production identity; the patched copy accepted `ALLOW` and still rejected `DENY`.

## Signing and Storage

The builder removes the two external production parent-requirement resources and the client's production provisioning profile from the copy, then signs every audited executable/container inside-out with empty local entitlements. No original signature has active launch-constraint slots; an external `.coderequirement` plist alone was not an active kernel constraint.

The existing [local storage changes](startup-storage.md) keep the service/client off the production app-group filesystem path. Automatic updater checks/installations remain disabled.

See [nested components](nested-apps.md), [pattern-based patching](patching.md), and [installation/validation](installation.md) for scope and reproduction.
