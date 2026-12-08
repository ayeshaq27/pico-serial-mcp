"""Pico Serial MCP Server - step 1: list_ports and read_serial.

Run with MCP Inspector:  mcp dev server.py
"""

import time

import serial
from serial.tools import list_ports as serial_list_ports
from mcp.server.mcpserver import MCPServer

# The name Claude (or any MCP client) sees for this server.
mcp = MCPServer("pico-serial", version="0.1.0")


@mcp.tool()
def list_ports() -> list[dict]:
    """List the serial ports on this computer, so you can find which one is the Pico.

    The Pico usually shows up on a Mac as /dev/cu.usbmodemXXXX.
    """
    ports = []
    for p in serial_list_ports.comports():
        ports.append({
            "device": p.device,            # e.g. /dev/cu.usbmodem1101
            "description": p.description,  # e.g. "Pico" or "Board CDC"
            "vid": p.vid,                  # USB vendor id (Raspberry Pi = 0x2E8A = 11914)
            "pid": p.pid,
        })
    return ports


@mcp.tool()
def read_serial(port: str, seconds: float = 3.0, baud: int = 115200) -> str:
    """Read whatever the board prints on its serial console for a few seconds.

    Args:
        port: the serial port, from list_ports (e.g. /dev/cu.usbmodem1101)
        seconds: how long to listen, between 0.5 and 30
        baud: must match Serial.begin(...) in the Arduino sketch
    """
    seconds = max(0.5, min(seconds, 30.0))  # never let the AI hang us forever

    try:
        with serial.Serial(port, baud, timeout=0.2) as ser:
            ser.reset_input_buffer()  # drop old data, only show fresh output
            lines = []
            end = time.time() + seconds
            while time.time() < end:
                raw = ser.readline()
                if raw:
                    lines.append(raw.decode("utf-8", errors="replace").rstrip())
    except serial.SerialException as e:
        # Most common cause: Arduino's Serial Monitor already has the port open.
        return f"ERROR: could not open {port}: {e}. Is another program (like Serial Monitor) using it?"

    if not lines:
        return f"No output from {port} in {seconds}s. Check the baud rate and that the sketch prints to Serial."
    return "\n".join(lines)


if __name__ == "__main__":
    # stdio transport: the client talks to us over stdin/stdout.
    # That's why this file never uses print() - it would corrupt the messages.
    mcp.run(transport="stdio")
