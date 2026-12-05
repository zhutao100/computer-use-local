# Pattern-Based Builder

## Supported Family

The builder supports the reviewed Computer Use thin-arm64 compiler family, not a single executable hash or fixed file layout. The current input is build 857. Another build can be accepted only if the complete executable inventory, namespace, unique signatures, function-local anchors, and continuations still match.

This does not provide arbitrary-version, changed-register-allocation, arm64e, or x86_64 support. Universal input is rejected rather than silently leaving another architecture unmodified.

## Discovery Rules

1. Audit every executable, including code under nested `Resources`; require the reviewed six-component tree and consolidated namespace.
2. Match aligned instruction words in `__text`, masking relocation-dependent branch/address immediates while retaining opcode/register checks.
3. Require one Apple-event resolver and one PID/audit-token resolver in each of service and guardian. Verify both production-team literal constructions within their `LC_FUNCTION_STARTS` bounds.
4. Find each accepted continuation inside that same function and encode the branch from the discovered addresses.
5. Resolve Objective-C selector references and classify group-container getters by function-local socket/analytics pathname references. Recompute both `ADRP` and `LDR` when switching selector pages.
6. Resolve the authorization plugin's diagnostic CFString, then identify its connect-success and response-reading blocks inside the anchored request function.
7. Reject missing, ambiguous, overlapping, out-of-range, or unreviewed layouts and active launch/library constraints before building. There is no old-offset fallback.

The service and guardian provide two real placements of the same resolver family. Negative checks also reject zero matches, duplicate matches, and overlapping patches.

## Plan and Build

```sh
python3 scripts/patch_app.py "Codex Computer Use.app" --dry-run --manifest /tmp/computer-use-plan.json
python3 scripts/patch_app.py "Codex Computer Use.app" /tmp/computer-use-copy.app --manifest /tmp/computer-use-build.json
```

Dry-run performs discovery without copying/signing. Build refuses an existing destination, applies the same-size plan to a copy, preserves identifiers, disables automatic updates, removes reviewed production resources/profiles, signs inside-out, and verifies the resulting bundle.

Each manifest records discovered VAs, absolute and slice offsets, preimages, replacements, purposes, original/final hashes, and signing order. Hashes identify the artifacts; they are not an allowlist that prevents matching offset-shifted builds.

## Shared Tooling

The generic inventory, Mach-O parser, pattern/patch-plan library, signature auditor, and stdio MCP probe are maintained in the Hopper skill and vendored unchanged into `scripts/`. The target-specific patterns and decisions remain in `patch_app.py`.

The preserved `probe_mcp.py CLIENT ...` interface supplies `["mcp"]` to the shared probe. Updating the shared helper does not require changing existing Computer Use probe commands.
