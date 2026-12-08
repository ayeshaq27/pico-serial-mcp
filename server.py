"""Pico Serial MCP Server - step 1: list_ports and read_serial.

Run with MCP Inspector:  mcp dev server.py
"""

import subprocess
import time
from pathlib import Path

import serial
from serial.tools import list_ports as serial_list_ports
from mcp.server.mcpserver import MCPServer

# The name Claude (or any MCP client) sees for this server.
mcp = MCPServer("pico-serial", version="0.1.0")

# The only folder the AI may compile or flash sketches from.
SKETCH_ROOT = Path(__file__).parent / "sketches"

# Board ID for arduino-cli: Raspberry Pi Pico 2 W on the Arduino-Pico core.
DEFAULT_FQBN = "rp2040:rp2040:rpipico2w"


def _find_sketch(sketch: str) -> Path:
    """Turn a sketch name into a folder inside SKETCH_ROOT, or raise ValueError."""
    folder = (SKETCH_ROOT / sketch).resolve()
    if SKETCH_ROOT.resolve() not in folder.parents:
        raise ValueError(f"'{sketch}' is outside the sketches folder.")
    if not (folder / f"{folder.name}.ino").is_file():
        raise ValueError(f"No sketch at sketches/{sketch}/{folder.name}.ino")
    return folder


def _run_arduino_cli(args: list[str], timeout: int) -> tuple[bool, str]:
    """Run arduino-cli and return (success, the last part of its output)."""
    try:
        result = subprocess.run(
            ["arduino-cli", *args], capture_output=True, text=True, timeout=timeout
        )
    except FileNotFoundError:
        return False, "arduino-cli is not installed or not on PATH."
    except subprocess.TimeoutExpired:
        return False, f"arduino-cli took longer than {timeout}s and was stopped."
    output = (result.stdout + result.stderr).strip()
    tail = "\n".join(output.splitlines()[-30:])  # compiler logs are long; keep the end
    return result.returncode == 0, tail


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


@mcp.tool()
def list_sketches() -> list[str]:
    """List the Arduino sketches that compile_sketch and flash_firmware can use."""
    if not SKETCH_ROOT.is_dir():
        return []
    return sorted(p.name for p in SKETCH_ROOT.iterdir() if (p / f"{p.name}.ino").is_file())


@mcp.tool()
def compile_sketch(sketch: str, fqbn: str = DEFAULT_FQBN) -> str:
    """Compile an Arduino sketch without touching any board. Safe to run any time.

    Args:
        sketch: sketch name from list_sketches (e.g. ping_test)
        fqbn: arduino-cli board ID (default: Raspberry Pi Pico 2 W)
    """
    try:
        folder = _find_sketch(sketch)
    except ValueError as e:
        return f"ERROR: {e}"
    ok, log = _run_arduino_cli(["compile", "--fqbn", fqbn, str(folder)], timeout=300)
    return ("COMPILED OK\n" if ok else "COMPILE FAILED\n") + log


@mcp.tool()
def flash_firmware(sketch: str, port: str, fqbn: str = DEFAULT_FQBN) -> str:
    """Compile a sketch and upload it to the board, REPLACING the program on it.

    This changes the hardware. Only use it when the user has asked to flash,
    and say which sketch and port you will use first.

    Args:
        sketch: sketch name from list_sketches (e.g. ping_test)
        port: the board's serial port, from list_ports
        fqbn: arduino-cli board ID (default: Raspberry Pi Pico 2 W)
    """
    try:
        folder = _find_sketch(sketch)
    except ValueError as e:
        return f"ERROR: {e}"

    # Only flash a real USB board. Virtual ports (like the fake Pico) can't be flashed.
    usb_ports = [p.device for p in serial_list_ports.comports() if p.vid is not None]
    if port not in usb_ports:
        return (f"ERROR: {port} is not a connected USB board, so nothing was compiled or uploaded. "
                f"USB boards found: {usb_ports or 'none'}. Use list_ports to find the Pico.")

    # Compile first, so a broken sketch never gets near the board.
    ok, log = _run_arduino_cli(["compile", "--fqbn", fqbn, str(folder)], timeout=300)
    if not ok:
        return "COMPILE FAILED, nothing was uploaded\n" + log

    ok, log = _run_arduino_cli(["upload", "-p", port, "--fqbn", fqbn, str(folder)], timeout=120)
    return ("UPLOADED OK\n" if ok else "UPLOAD FAILED\n") + log


if __name__ == "__main__":
    # stdio transport: the client talks to us over stdin/stdout.
    # That's why this file never uses print() - it would corrupt the messages.
    mcp.run(transport="stdio")
