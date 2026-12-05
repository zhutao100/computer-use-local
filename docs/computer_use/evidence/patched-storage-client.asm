(lldb) target create --arch arm64 '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient'
Current executable set to '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient' (arm64).
(lldb) image lookup -a 0x1000023b8
      Address: SkyComputerUseClient[0x00000001000023b8] (SkyComputerUseClient.__TEXT.__text + 624)
      Summary: SkyComputerUseClient`___lldb_unnamed_symbol_100002374 + 68
(lldb) disassemble --start-address 0x1000023b8 --end-address 0x1000023c4
SkyComputerUseClient`___lldb_unnamed_symbol_100002374:
SkyComputerUseClient[0x1000023b8] <+68>: adrp   x8, 2459
SkyComputerUseClient[0x1000023bc] <+72>: ldr    x1, [x8, #0x8f8]
SkyComputerUseClient[0x1000023c0] <+76>: adrp   x2, 2446
