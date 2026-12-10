"""Pico Serial MCP Server: gives Claude tools to find, read, command and flash a Pico.

The tool code lives in pico_tools.py, so the command-line tool (pico_check.py)
can reuse exactly the same functions. This file only exposes them over MCP.

Test with MCP Inspector:
    npx @modelcontextprotocol/inspector .venv/bin/python server.py
"""

from mcp.server.mcpserver import MCPServer

import pico_tools

# The name Claude (or any MCP client) sees for this server.
mcp = MCPServer("pico-serial", version="0.2.0")

# Register each function as an MCP tool. Its name, type hints and docstring
# become the tool's name, inputs and description that Claude reads.
for tool in (
    pico_tools.list_ports,
    pico_tools.read_serial,
    pico_tools.send_command,
    pico_tools.list_sketches,
    pico_tools.compile_sketch,
    pico_tools.flash_firmware,
):
    mcp.tool()(tool)


if __name__ == "__main__":
    # stdio transport: the client talks to us over stdin/stdout.
    # That's why this server never uses print() - it would corrupt the messages.
    mcp.run(transport="stdio")
