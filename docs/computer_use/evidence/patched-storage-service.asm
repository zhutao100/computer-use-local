(lldb) target create --arch arm64 '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService'
Current executable set to '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/MacOS/SkyComputerUseService' (arm64).
(lldb) image lookup -a 0x100015404
      Address: SkyComputerUseService[0x0000000100015404] (SkyComputerUseService.__TEXT.__text + 77140)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100015330 + 212
(lldb) disassemble --start-address 0x100015404 --end-address 0x100015420
SkyComputerUseService`___lldb_unnamed_symbol_100015330:
SkyComputerUseService[0x100015404] <+212>: adrp   x8, 3736
SkyComputerUseService[0x100015408] <+216>: ldr    x1, [x8, #0x820]
SkyComputerUseService[0x10001540c] <+220>: adrp   x2, 3710
SkyComputerUseService[0x100015410] <+224>: add    x2, x2, #0x368            ; @0x0020000000c07510
SkyComputerUseService[0x100015414] <+228>: bl     0x100bfed3c               ; symbol stub for: objc_msgSend
SkyComputerUseService[0x100015418] <+232>: mov    x29, x29
SkyComputerUseService[0x10001541c] <+236>: bl     0x100bfedc0               ; symbol stub for: objc_retainAutoreleasedReturnValue
(lldb) image lookup -a 0x1000154bc
      Address: SkyComputerUseService[0x00000001000154bc] (SkyComputerUseService.__TEXT.__text + 77324)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100015330 + 396
(lldb) disassemble --start-address 0x1000154bc --end-address 0x1000154d8
SkyComputerUseService`___lldb_unnamed_symbol_100015330:
SkyComputerUseService[0x1000154bc] <+396>: mov    x8, x22
SkyComputerUseService[0x1000154c0] <+400>: mov    w0, #0x5543               ; =21827
SkyComputerUseService[0x1000154c4] <+404>: movk   w0, #0x41, lsl #16
SkyComputerUseService[0x1000154c8] <+408>: mov    x1, #-0x1d00000000000000  ; =-2089670227099910144
SkyComputerUseService[0x1000154cc] <+412>: mov    w2, #0x1                  ; =1
SkyComputerUseService[0x1000154d0] <+416>: bl     0x100bf90e4               ; symbol stub for: Foundation.URL.appendingPathComponent(_: Swift.String, isDirectory: Swift.Bool) -> Foundation.URL
SkyComputerUseService[0x1000154d4] <+420>: ldr    x23, [x26, #0x8]
(lldb) image lookup -a 0x1000198dc
      Address: SkyComputerUseService[0x00000001000198dc] (SkyComputerUseService.__TEXT.__text + 94764)
      Summary: SkyComputerUseService`___lldb_unnamed_symbol_100019794 + 328
(lldb) disassemble --start-address 0x1000198dc --end-address 0x1000198f8
SkyComputerUseService`___lldb_unnamed_symbol_100019794:
SkyComputerUseService[0x1000198dc] <+328>: adrp   x8, 3731
SkyComputerUseService[0x1000198e0] <+332>: ldr    x1, [x8, #0xd90]
SkyComputerUseService[0x1000198e4] <+336>: adrp   x2, 3706
SkyComputerUseService[0x1000198e8] <+340>: add    x2, x2, #0x368            ; @0x0020000000c07510
SkyComputerUseService[0x1000198ec] <+344>: bl     0x100bfed3c               ; symbol stub for: objc_msgSend
SkyComputerUseService[0x1000198f0] <+348>: mov    x29, x29
SkyComputerUseService[0x1000198f4] <+352>: bl     0x100bfedc0               ; symbol stub for: objc_retainAutoreleasedReturnValue
