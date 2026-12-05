(lldb) target create --arch arm64 '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/Codex Computer Use Installer.app/Contents/Resources/CodexComputerUseAuthorizationPlugin.bundle/Contents/MacOS/CodexComputerUseAuthorizationPlugin'
Current executable set to '$HOME/.codex/plugins/cache/computer-use-local/computer-use/local/Codex Computer Use.app/Contents/SharedSupport/Codex Computer Use Installer.app/Contents/Resources/CodexComputerUseAuthorizationPlugin.bundle/Contents/MacOS/CodexComputerUseAuthorizationPlugin' (arm64).
(lldb) image lookup -a 0xdf8
      Address: CodexComputerUseAuthorizationPlugin[0x0000000000000df8] (CodexComputerUseAuthorizationPlugin.__TEXT.__text + 800)
      Summary: CodexComputerUseAuthorizationPlugin`___lldb_unnamed_symbol_d04 + 244
(lldb) disassemble --start-address 0xdf8 --end-address 0xe0c
CodexComputerUseAuthorizationPlugin`___lldb_unnamed_symbol_d04:
CodexComputerUseAuthorizationPlugin[0xdf8] <+244>: b      0xf00                     ; <+508>
CodexComputerUseAuthorizationPlugin[0xdfc] <+248>: stp    q0, q0, [x29, #-0x80]
CodexComputerUseAuthorizationPlugin[0xe00] <+252>: mov    w8, #0x20                 ; =32
CodexComputerUseAuthorizationPlugin[0xe04] <+256>: str    w8, [sp, #0x4c]
CodexComputerUseAuthorizationPlugin[0xe08] <+260>: sub    x3, x29, #0x80
(lldb) image lookup -a 0xf00
      Address: CodexComputerUseAuthorizationPlugin[0x0000000000000f00] (CodexComputerUseAuthorizationPlugin.__TEXT.__text + 1064)
      Summary: CodexComputerUseAuthorizationPlugin`___lldb_unnamed_symbol_d04 + 508
(lldb) disassemble --start-address 0xf00 --end-address 0xf14
CodexComputerUseAuthorizationPlugin`___lldb_unnamed_symbol_d04:
CodexComputerUseAuthorizationPlugin[0xf00] <+508>: stp    xzr, xzr, [x29, #-0x80]
CodexComputerUseAuthorizationPlugin[0xf04] <+512>: sub    x1, x29, #0x80
CodexComputerUseAuthorizationPlugin[0xf08] <+516>: mov    x0, x20
CodexComputerUseAuthorizationPlugin[0xf0c] <+520>: mov    w2, #0xf                  ; =15
CodexComputerUseAuthorizationPlugin[0xf10] <+524>: bl     0x12e4                    ; symbol stub for: read
