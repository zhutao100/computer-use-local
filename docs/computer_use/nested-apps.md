# Nested Code Review

## Complete Executable Inventory

The original bundle contains six executable components, not just the main app and three nested apps. All original signatures verify; all original signature SuperBlobs lack launch-self, launch-parent, launch-responsible, and library-constraint slots.

|Component|Original signing/runtime facts|Local build|
|-|-|-|
|Main service|Production team/application/group/keychain entitlements; two obsolete caller-team resolvers.|Remove both caller paths, relocate storage, re-sign the outer app.|
|`SkyComputerUseClient.app`|Production restricted entitlements and provisioning profile; external parent-requirement resource. Original MCP discovery passes with the updated metadata.|Relocate analytics, remove production profile/resource, re-sign.|
|`CUALockScreenGuardian.app`|No entitlements; external parent-requirement resource; two copies of the shared caller-team resolvers.|Remove both caller paths and resource, re-sign.|
|`Codex Computer Use Installer.app`|Empty entitlements; no reviewed caller-team comparison. Its install/uninstall commands use the normal administrator-authorization workflow.|Instruction bytes unchanged; re-seal/re-sign after its embedded plugin changes.|
|`CodexComputerUseAuthorizationPluginInstallerTool`|Standalone Mach-O under installer `Resources`; no reviewed caller-signing requirement. Uses Authorization Services for installation/status management.|Instruction bytes unchanged; ad-hoc signing keeps the local code tree consistent.|
|`CodexComputerUseAuthorizationPlugin.bundle`|Loadable Mach-O under installer `Resources`; inline socket-peer signing identifier/team check.|Skip only that inline check and its object cleanup; re-sign the bundle.|

Original designated requirements identify the production publisher. They are not themselves application caller checks. The original unmodified code does not require ad-hoc signing merely to start; changed local code and enclosing resource seals do.

## External Requirements and Profiles

The guardian and client each contain a `*_Parent.coderequirement` plist with `team-identifier = 2DC432GLL2`. No corresponding active parent constraint is present in their original signature slots. Both obsolete resources are removed only from the generated copy.

The client is the only component in this input with an embedded provisioning profile. The generator removes all audited profiles before signing local copies.

Signing order is generated from the complete inventory: embedded plugin/tool before installer, nested apps before outer app. The installed audit confirms six valid ad-hoc signatures, empty local entitlements, and no remaining requirement resources/profiles.

## Verification Boundaries

- Original and patched installer wrapper/tool `status` return `OK: not-installed`.
- Original and patched guardian start and exit normally when no Mach bootstrap rendezvous name is supplied. This exercises its entry path, not a complete guardian XPC session.
- The authorization plugin is loaded through `AuthorizationPluginCreate` in a local engine-callback harness. A local socket server supplies both `ALLOW` and `DENY` responses; the patched plugin preserves both decisions.
- The installer was not used to change the system login authorization database, and an actual locked-screen SecurityAgent/guardian cycle was not exercised.
- The main runtime/client receive separate end-to-end app listing, accessibility/screenshot, text-input, and keyboard-action checks.

See `evidence/source-signatures.json`, `evidence/installed-signatures.json`, and `evidence/verification-summary.json` for machine-readable results.
