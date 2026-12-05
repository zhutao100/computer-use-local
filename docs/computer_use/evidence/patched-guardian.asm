(lldb) target create --arch arm64 '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/CUALockScreenGuardian.app/Contents/MacOS/CUALockScreenGuardian'
Current executable set to '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/CUALockScreenGuardian.app/Contents/MacOS/CUALockScreenGuardian' (arm64).
(lldb) image lookup -a 0x1000f4e9c
      Address: CUALockScreenGuardian[0x00000001000f4e9c] (CUALockScreenGuardian.__TEXT.__text + 993180)
      Summary: CUALockScreenGuardian`___lldb_unnamed_symbol_1000f4e5c + 64
(lldb) disassemble --start-address 0x1000f4e9c --end-address 0x1000f4eac
CUALockScreenGuardian`___lldb_unnamed_symbol_1000f4e5c:
CUALockScreenGuardian[0x1000f4e9c] <+64>: mov    w20, #0x1                 ; =1
CUALockScreenGuardian[0x1000f4ea0] <+68>: b      0x1000f4fdc               ; <+384>
CUALockScreenGuardian[0x1000f4ea4] <+72>: adrp   x1, 2828
CUALockScreenGuardian[0x1000f4ea8] <+76>: add    x1, x1, #0xe80
(lldb) image lookup -a 0x1000f563c
      Address: CUALockScreenGuardian[0x00000001000f563c] (CUALockScreenGuardian.__TEXT.__text + 995132)
      Summary: CUALockScreenGuardian`___lldb_unnamed_symbol_1000f5608 + 52
(lldb) disassemble --start-address 0x1000f563c --end-address 0x1000f564c
CUALockScreenGuardian`___lldb_unnamed_symbol_1000f5608:
CUALockScreenGuardian[0x1000f563c] <+52>: b      0x1000f5770               ; <+360>
CUALockScreenGuardian[0x1000f5640] <+56>: add    x0, x0, #0x900
CUALockScreenGuardian[0x1000f5644] <+60>: adrp   x1, 2827
CUALockScreenGuardian[0x1000f5648] <+64>: add    x1, x1, #0xe80
