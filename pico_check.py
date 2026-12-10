"""pico_check: flash a sketch to a Pico, send a command, and check the reply.

Examples:
    # Full check on the real board: compile, flash, then PING and expect PONG
    python pico_check.py ping_test --port /dev/cu.usbmodem1301

    # Test whatever is already running (no flashing), e.g. the fake Pico
    python pico_check.py --skip-flash --port /dev/ttys001 --command STATUS --expect STATUS

Exit code 0 means PASS and 1 means FAIL, so scripts and CI can use the result.
The pass/fail decision is plain code, not AI, so it gives the same answer every time.
"""

import argparse
import sys
import time

import serial

import pico_tools


def wait_for_port(port: str, timeout: float) -> bool:
    """After flashing, the board reboots and its USB port disappears for a moment.
    Keep trying to open it until it comes back or we run out of time."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            with serial.Serial(port, 115200, timeout=0.1):
                return True
        except serial.SerialException:
            time.sleep(0.5)
    return False


def run_check(sketch, port, command, expect, skip_flash, boot_wait, reply_seconds) -> bool:
    """Run each step, print what happened, and return True only if every step passed."""
    if not skip_flash:
        if not sketch:
            print("FAIL  no sketch given (or use --skip-flash)")
            return False
        print(f"..    flashing {sketch} to {port}")
        result = pico_tools.flash_firmware(sketch, port)
        if not result.startswith("UPLOADED OK"):
            print("FAIL  flash\n" + result)
            return False
        print("OK    flash")

        if not wait_for_port(port, boot_wait):
            print(f"FAIL  {port} did not come back within {boot_wait}s after flashing")
            return False
        print("OK    board rebooted")

    reply = pico_tools.send_command(port, command, seconds=reply_seconds)
    if reply.startswith("ERROR"):
        print("FAIL  send\n" + reply)
        return False

    # Look for the expected text on its own line, so "PONG" doesn't match "PONGX".
    reply_lines = [line.strip() for line in reply.splitlines()]
    if any(line == expect or line.startswith(expect + " ") or line.startswith(expect + ":")
           for line in reply_lines):
        print(f"OK    sent {command!r}, got {expect!r}")
        return True

    print(f"FAIL  sent {command!r}, expected {expect!r}, got:")
    for line in reply_lines[:10]:
        print(f"      {line}")
    return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Flash a Pico and check it responds.")
    parser.add_argument("sketch", nargs="?", help="sketch name in sketches/ (e.g. ping_test)")
    parser.add_argument("--port", required=True, help="serial port, e.g. /dev/cu.usbmodem1301")
    parser.add_argument("--command", default="PING", help="command to send (default: PING)")
    parser.add_argument("--expect", default="PONG", help="reply that means pass (default: PONG)")
    parser.add_argument("--skip-flash", action="store_true", help="test what is already running")
    parser.add_argument("--boot-wait", type=float, default=15.0, help="seconds to wait after flashing")
    parser.add_argument("--reply-seconds", type=float, default=1.0, help="seconds to listen for the reply")
    args = parser.parse_args(argv)

    start = time.time()
    passed = run_check(args.sketch, args.port, args.command, args.expect,
                       args.skip_flash, args.boot_wait, args.reply_seconds)
    print(f"{'PASS' if passed else 'FAIL'} in {time.time() - start:.1f}s")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
