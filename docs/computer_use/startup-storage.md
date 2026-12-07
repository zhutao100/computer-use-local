# Prompt-Free Local Startup

## Cause

The “would like to access data from other apps” dialog is macOS `kTCCServiceSystemPolicyAppData` consent, separate from the removed caller check, Accessibility, and Screen Recording.

The locally signed app still requested the production group `2DC432GLL2.com.openai.sky.CUAService` through `NSFileManager.containerURLForSecurityApplicationGroupIdentifier:`. Its startup socket used:

```text
~/Library/Group Containers/2DC432GLL2.com.openai.sky.CUAService/IPC/computeruse.sock
~/Library/Group Containers/2DC432GLL2.com.openai.sky.CUAService/IPC/computeruse.sock.lock
```

A process sample caught the main thread waiting in `open(2)` on the serial socket-startup queue. Hopper locates the call at `0x1001301e0`: it appends `.lock` to the socket pathname and opens it with `O_CLOEXEC | O_CREAT | O_NOFOLLOW | O_RDWR`, mode `0600`. This was a consent wait, not an exclusive-lock wait.

Filesystem tracing confirmed access to the production group's `IPC` directory, and TCC logged `AUTHREQ_PROMPTING` for this app and `SystemPolicyAppData`. Declining the dialog let startup continue without the socket; another launch prompted again. Earlier 20-second timeouts and an 88.288-second successful startup included waiting for the user's manual Allow click.

There are three production-group URL lookups in the affected executables, including analytics storage. Changing only the socket would leave those other accesses dependent on the same protected container.

## Local Storage Changes

The addresses in this table describe build `857`; each build's manifest records its discovered locations.

|Executable / original lookup|Replacement|Result|
|-|-|-|
|Service `0x100015408`|`NSFileManager.temporaryDirectory`, with `CUA` replacing `IPC`|`$TMPDIR/CUA/computeruse.sock` and its `.lock` file|
|Service `0x1000198e0`|`NSFileManager.homeDirectoryForCurrentUser`|`~/Library/Application Support/CodexCUA/Analytics.db`|
|Client `0x1000023bc`|`NSFileManager.homeDirectoryForCurrentUser`|Local analytics storage under the same ordinary Application Support directory|

Both binaries' existing `Library/Application Support/Software` literals become the equal-length `Library/Application Support/CodexCUA`. The socket selector uses an existing selector reference on a different page; both its `adrp` and `ldr` instructions change. The old group-identifier argument remains in an unused argument register for these zero-argument Objective-C selectors; it is not consulted. The identifier also remains a separate rendezvous namespace elsewhere, not a filesystem lookup.

Build `1002056` adds a third service getter feeding `EventStreamStorageConfiguration.configure(appGroupContainerURL:)`. Its root is changed to `homeDirectoryForCurrentUser`, preserving the configuration's relative paths without accessing the production group. The caller is validated through a unique function-local call to its exported symbol; see [both-build analysis](versions.md).

The patch preserves directory creation, ownership checks, socket framing, stale-socket handling, and lock-file handling. Existing code produces a user-owned `0700` IPC directory and `0600` socket/lock files. No Full Disk Access grant, TCC database write, or automatic Allow-button click is needed. Old group data is not read or migrated.

The Unix-socket location intentionally differs from the production build. External clients hard-coding the production group path would need the local path; the installed MCP client uses the normal application IPC workflow.

## Validation

Revalidated on December 4, 2026, against installed version `1.0.857-local.3`.

1. Reset only `SystemPolicyAppData` for `com.openai.sky.CUAService` before each cold launch.
2. Open the generated source bundle, registered cache bundle, and standard runtime symlink independently.
3. Connect to the new Unix socket and inspect UserNotificationCenter for the dialog.
4. Confirm the user TCC database still contains zero App Data approval rows for this app.
5. Exercise fresh MCP app listing, Finder state/screenshot capture, and TextEdit state plus text input; independently inspect the typed text through Accessibility.

All three current cold launches passed without a dialog, reaching socket readiness in `0.619`, `0.119`, and `0.145` seconds respectively. The earlier focused filesystem trace recorded the relocated lock-file open in `0.000049` seconds and no production group-container access. Its original December 3 evidence remains in `evidence/startup-storage.json`; current cold-launch results are in the verification summary.

See `patch-manifest.json` for exact preimages/replacements, `evidence/startup-storage.json` for the focused path evidence, and `evidence/verification-summary.json` for final checks.

The displayed lookup addresses describe this input. The [current builder](patching.md) discovers selector references and their function-local pathname anchors rather than relying on those offsets.
