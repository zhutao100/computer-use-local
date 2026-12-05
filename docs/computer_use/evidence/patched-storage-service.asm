(lldb) target create --arch arm64 '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService'
Current executable set to '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService' (arm64).
(lldb) image lookup -a 0x100015404
      Address: SkyComputerUseService[0x0000000100015404] (SkyComputerUseService.__TEXT.__text + 77140)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100015330 + 212
(lldb) disassemble --start-address 0x100015404 --end-address 0x100015410
SkyComputerUseService`___lldb_unnamed_symbol_100015330:
SkyComputerUseService[0x100015404] <+212>: adrp   x8, 3736
SkyComputerUseService[0x100015408] <+216>: ldr    x1, [x8, #0x820]
SkyComputerUseService[0x10001540c] <+220>: adrp   x2, 3710
(lldb) image lookup -a 0x1000154c0
      Address: SkyComputerUseService[0x00000001000154c0] (SkyComputerUseService.__TEXT.__text + 77328)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100015330 + 400
(lldb) disassemble --start-address 0x1000154c0 --end-address 0x1000154cc
SkyComputerUseService`___lldb_unnamed_symbol_100015330:
SkyComputerUseService[0x1000154c0] <+400>: mov    w0, #0x5543               ; =21827
SkyComputerUseService[0x1000154c4] <+404>: movk   w0, #0x41, lsl #16
SkyComputerUseService[0x1000154c8] <+408>: mov    x1, #-0x1d00000000000000  ; =-2089670227099910144
(lldb) image lookup -a 0x1000198dc
      Address: SkyComputerUseService[0x00000001000198dc] (SkyComputerUseService.__TEXT.__text + 94764)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100019794 + 328
(lldb) disassemble --start-address 0x1000198dc --end-address 0x1000198e8
SkyComputerUseService`___lldb_unnamed_symbol_100019794:
SkyComputerUseService[0x1000198dc] <+328>: adrp   x8, 3731
SkyComputerUseService[0x1000198e0] <+332>: ldr    x1, [x8, #0xd90]
SkyComputerUseService[0x1000198e4] <+336>: adrp   x2, 3706
