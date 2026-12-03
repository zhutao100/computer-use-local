(lldb) target create --arch arm64 '~/.codex/computer-use/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService'
Current executable set to '~/.codex/computer-use/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService' (arm64).
(lldb) image lookup -a 0x100133cb8
      Address: SkyComputerUseService[0x0000000100133cb8] (SkyComputerUseService.__TEXT.__text + 1250824)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100133c80 + 56
(lldb) disassemble --start-address 0x100133cb8 --end-address 0x100133cd8
SkyComputerUseService`___lldb_unnamed_symbol_100133c80:
SkyComputerUseService[0x100133cb8] <+56>: tbnz   x0, #0x20, 0x100133d68    ; <+232>
SkyComputerUseService[0x100133cbc] <+60>: mov    x23, x0
SkyComputerUseService[0x100133cc0] <+64>: mov    w20, #0x1                 ; =1
SkyComputerUseService[0x100133cc4] <+68>: b      0x100133e00               ; <+384>
SkyComputerUseService[0x100133cc8] <+72>: adrp   x1, 2836
SkyComputerUseService[0x100133ccc] <+76>: add    x1, x1, #0x480
SkyComputerUseService[0x100133cd0] <+80>: bl     0x1000091e0               ; ___lldb_unnamed_symbol_1000091e0
SkyComputerUseService[0x100133cd4] <+84>: mov    w1, #0x38                 ; =56
