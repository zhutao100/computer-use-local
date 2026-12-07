# Reviewed App Versions

|Build|App Version|Caller Family|Service Group Getters|
|-|-|-|-|
|857|1.0|`legacy`|Socket and analytics|
|1002056|26.1119.1002056|`swift-26`|Socket, analytics, and event-stream configuration|

Both retain the same six executable targets and consolidated identifiers. Original signatures verify, and each generated copy receives complete inside-out ad-hoc signing. Both include main-app and client provisioning profiles; profile removal follows the audited inventory rather than a client-only list.

## Why the Original Mechanism Rejected the New Draft

The initial builder correctly rejected build `1002056`: its resolver register allocation and continuation layout changed, the socket's small-string construction gained a receiver setup instruction before its call, and the service gained a third group-container getter.

The shared builder now selects exactly one complete caller family per executable. Missing, duplicate, partially mixed, or ambiguous families are rejected before copying. Team literals, function bounds, accepted continuations, and semantic storage anchors remain mandatory; app versions and hashes do not select patch offsets.

- **Apple events:** Both families retain sender PID extraction. The legacy accepted-classification register is `w20`; the newer family uses `w22`. Branches resume after the skipped requirement allocation/release work.
- **PID/audit token:** The newer accepted path needs stack-buffer bases in `x28` and `x27`. The patch copies those two validated setup instructions before branching past the skipped requirement release. Jumping directly to the later block without this setup would leave invalid context pointers.
- **Socket path:** The `IPC` literal remains uniquely anchored inside the socket-path function; the matcher no longer requires the call to immediately follow that literal construction.
- **Event-stream storage:** The additional getter is identified by its function-local call to `EventStreamStorageConfiguration.configure(appGroupContainerURL:)`. Defined-symbol lookup includes dyld exports because this function is absent from the newer input's ordinary symbol table. Its root becomes the current user's home directory, leaving relative event-stream storage behavior intact.
- **Authorization plugin:** The same anchored inline peer check is removed in both builds. Socket connection, response reading, and the final response decision remain.

## Verification

The [two-build evidence](evidence/version-compatibility.json) records successful installed MCP listing, screenshots, text input, and independently checked keyboard delivery for both builds. The newer build was tested after resetting only this service's Accessibility, Screen Recording, and App Data approvals; normal native approval completed readiness without an App Data grant.

Both private ZIPs were downloaded into an empty cache, verified against the catalog, extracted with `ditto`, and checked against all six original executable hashes and executable modes. Unit checks cover archive boundaries, local/offline resolution, checksum failures, export-trie parsing, and caller-family ambiguity.

This is support for two reviewed thin-arm64 compiler families, not arbitrary binaries or every architecture. Existing [permission UI boundaries](permissions.md) and the untested optional locked-screen cycle still apply.
