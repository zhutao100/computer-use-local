(lldb) target create --arch arm64 '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient'
Current executable set to '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/SkyComputerUseClient.app/Contents/MacOS/SkyComputerUseClient' (arm64).
(lldb) image lookup -a 0x1000023b8
      Address: SkyComputerUseClient[0x00000001000023b8] (SkyComputerUseClient.__TEXT.__text + 624)
      Summary: SkyComputerUseClient`___lldb_unnamed_symbol_100002374 + 68
(lldb) disassemble --start-address 0x1000023b8 --end-address 0x1000023d4
SkyComputerUseClient`___lldb_unnamed_symbol_100002374:
SkyComputerUseClient[0x1000023b8] <+68>: adrp   x8, 2459
SkyComputerUseClient[0x1000023bc] <+72>: ldr    x1, [x8, #0x8f8]
SkyComputerUseClient[0x1000023c0] <+76>: adrp   x2, 2446
SkyComputerUseClient[0x1000023c4] <+80>: add    x2, x2, #0x6b0            ; @0x00200000007e75c0
SkyComputerUseClient[0x1000023c8] <+84>: bl     0x1007e5854               ; symbol stub for: objc_msgSend
SkyComputerUseClient[0x1000023cc] <+88>: mov    x29, x29
SkyComputerUseClient[0x1000023d0] <+92>: bl     0x1007e58d8               ; symbol stub for: objc_retainAutoreleasedReturnValue
