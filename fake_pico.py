"""Fake Pico: pretends to be a board on a serial port.

It prints sweep readings and also understands a few text commands,
so you can develop and test without the real board.

    python fake_pico.py

It prints a port path like /dev/ttys005. Pass that path to the MCP tools.
(list_ports won't show it, because it's a virtual port, not a USB device.)

Commands (send one per line):
    PING        -> PONG
    STOP        -> stops the sweep
    START       -> starts the sweep again
    GOTO <deg>  -> stops and points the sensor at that angle (0-180)
    STATUS      -> prints the current mode and angle
"""

import math
import os
import pty
import random
import select
import tty

# A pty is a pair of linked virtual ports: what we write to `main`
# comes out of `sub`, and what a program writes to `sub` comes out of `main`,
# exactly like a real board's USB serial port.
main, sub = pty.openpty()

# Raw mode: no echo and no line editing. Without this, the fake board
# would read its own output back as if it were a command.
tty.setraw(sub)

print(f"Fake Pico running on: {os.ttyname(sub)}")
print("Press Ctrl+C to stop.")

angle, step = 0, 15
sweeping = True
buffer = b""


def send(text: str) -> None:
    """Write one line to the serial port, like Serial.println() on the Pico."""
    os.write(main, (text + "\r\n").encode())


def handle(command: str) -> None:
    """Act on one command line, like a command parser in the Arduino sketch."""
    global angle, sweeping
    parts = command.strip().upper().split()
    if not parts:
        return
    name = parts[0]

    if name == "PING":
        send("PONG")
    elif name == "STOP":
        sweeping = False
        send("OK stopped")
    elif name == "START":
        sweeping = True
        send("OK sweeping")
    elif name == "GOTO" and len(parts) == 2 and parts[1].isdigit() and 0 <= int(parts[1]) <= 180:
        sweeping = False
        angle = int(parts[1])
        send(f"OK angle {angle}")
    elif name == "STATUS":
        mode = "sweeping" if sweeping else "holding"
        send(f"STATUS mode:{mode},angle:{angle}")
    else:
        send(f"ERR unknown command: {command.strip()}")


try:
    while True:
        # Wait up to 0.1 s for incoming data. This replaces time.sleep(0.1):
        # we still print 10 readings a second, but react to commands right away.
        ready, _, _ = select.select([main], [], [], 0.1)
        if ready:
            buffer += os.read(main, 1024)
            # A command ends at a newline; there may be several in one read.
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                handle(line.decode(errors="replace"))
            continue

        # Fake "wall" at about 40 cm, plus noise like a real ultrasonic sensor.
        distance = 40 + 15 * math.sin(math.radians(angle)) + random.uniform(-2, 2)
        send(f"angle:{angle},distance_cm:{distance:.1f}")

        if sweeping:
            angle += step
            if angle in (0, 180):  # sweep back and forth like the servo
                step = -step
except KeyboardInterrupt:
    pass
