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


@mcp.tool()
def send_command(port: str, command: str, seconds: float = 1.0, baud: int = 115200) -> str:
    """Send one text command to the board, then return what it prints back.

    Use this to control the robot, for example:
      PING        check the board is alive (replies PONG)
      STOP        stop the sensor sweep
      START       start the sweep again
      GOTO 90     point the sensor at 90 degrees (0-180)
      STATUS      show the current mode and angle

    Args:
        port: the serial port, from list_ports (e.g. /dev/cu.usbmodem1101)
        command: the command text, one line, no newline needed
        seconds: how long to listen for the reply, between 0.2 and 10
        baud: must match Serial.begin(...) in the Arduino sketch
    """
    command = command.strip()
    if not command:
        return "ERROR: command is empty."
    if "\n" in command or len(command) > 100:
        return "ERROR: send one short command (one line, under 100 characters)."
    seconds = max(0.2, min(seconds, 10.0))

    try:
        with serial.Serial(port, baud, timeout=0.2) as ser:
            ser.reset_input_buffer()            # ignore anything printed before the command
            ser.write((command + "\n").encode())  # the board reads up to the newline
            ser.flush()                         # make sure every byte has been sent
            lines = []
            end = time.time() + seconds
            while time.time() < end:
                raw = ser.readline()
                if raw:
                    lines.append(raw.decode("utf-8", errors="replace").rstrip())
    except serial.SerialException as e:
        return f"ERROR: could not open {port}: {e}. Is another program (like Serial Monitor) using it?"

    if not lines:
        return f"Sent '{command}' but got no reply in {seconds}s. The sketch may not read commands from Serial."
    return "\n".join(lines)


if __name__ == "__main__":
    # stdio transport: the client talks to us over stdin/stdout.
    # That's why this file never uses print() - it would corrupt the messages.
    mcp.run(transport="stdio")
