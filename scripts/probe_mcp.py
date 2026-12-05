#!/usr/bin/env python3
"""Exercise the installed Computer Use client through the shared MCP probe."""

import sys

from mcp_stdio_probe import main


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if arguments and not arguments[0].startswith("-"):
        arguments[1:1] = ["--args", '["mcp"]']
    raise SystemExit(main(arguments))
