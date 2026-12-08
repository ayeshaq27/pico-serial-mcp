"""Fake Pico: pretends to be a board printing sweep readings on a serial port.

Use it when the real Pico isn't with you, and later in tests.

    python fake_pico.py

It prints a port path like /dev/ttys005. Pass that path to read_serial.
(list_ports won't show it, because it's a virtual port, not a USB device.)
"""

import math
import os
import pty
import random
import time

# A pty is a pair of linked virtual ports: what we write to `main`
# comes out of `sub`, exactly like a real board's USB serial port.
main, sub = pty.openpty()
print(f"Fake Pico running on: {os.ttyname(sub)}")
print("Press Ctrl+C to stop.")

angle, step = 0, 15
try:
    while True:
        # Fake "wall" at about 40 cm, plus some noise like a real ultrasonic sensor.
        distance = 40 + 15 * math.sin(math.radians(angle)) + random.uniform(-2, 2)
        os.write(main, f"angle:{angle},distance_cm:{distance:.1f}\r\n".encode())

        angle += step
        if angle in (0, 180):  # sweep back and forth like the servo
            step = -step
        time.sleep(0.1)
except KeyboardInterrupt:
    pass
