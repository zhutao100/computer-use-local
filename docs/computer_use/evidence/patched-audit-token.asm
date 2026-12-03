(lldb) target create --arch arm64 '~/.codex/computer-use/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService'
Current executable set to '~/.codex/computer-use/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService' (arm64).
(lldb) image lookup -a 0x100134450
      Address: SkyComputerUseService[0x0000000100134450] (SkyComputerUseService.__TEXT.__text + 1252768)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_10013442c + 36
(lldb) disassemble --start-address 0x100134450 --end-address 0x100134470
SkyComputerUseService`___lldb_unnamed_symbol_10013442c:
SkyComputerUseService[0x100134450] <+36>: mov    x25, x2
SkyComputerUseService[0x100134454] <+40>: mov    x26, x1
SkyComputerUseService[0x100134458] <+44>: mov    x23, x0
SkyComputerUseService[0x10013445c] <+48>: mov    x22, x8
SkyComputerUseService[0x100134460] <+52>: b      0x100134594               ; <+360>
SkyComputerUseService[0x100134464] <+56>: add    x0, x0, #0xc00
SkyComputerUseService[0x100134468] <+60>: adrp   x1, 2835
SkyComputerUseService[0x10013446c] <+64>: add    x1, x1, #0x480
