(lldb) target create --arch arm64 '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService'
Current executable set to '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService' (arm64).
(lldb) image lookup -a 0x100133cc0
      Address: SkyComputerUseService[0x0000000100133cc0] (SkyComputerUseService.__TEXT.__text + 1250832)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100133c80 + 64
(lldb) disassemble --start-address 0x100133cc0 --end-address 0x100133cd0
SkyComputerUseService`___lldb_unnamed_symbol_100133c80:
SkyComputerUseService[0x100133cc0] <+64>: mov    w20, #0x1                 ; =1
SkyComputerUseService[0x100133cc4] <+68>: b      0x100133e00               ; <+384>
SkyComputerUseService[0x100133cc8] <+72>: adrp   x1, 2836
SkyComputerUseService[0x100133ccc] <+76>: add    x1, x1, #0x480
