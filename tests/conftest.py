"""Shared test setup: start a fake Pico for the tests, then stop it afterwards."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # so tests can `import pico_tools`


@pytest.fixture(scope="session")
def fake_port():
    """Run fake_pico.py and return the virtual serial port it opens."""
    proc = subprocess.Popen(
        [sys.executable, "-u", str(ROOT / "fake_pico.py")],
        stdout=subprocess.PIPE, text=True,
    )
    first_line = proc.stdout.readline()  # "Fake Pico running on: /dev/ttys005"
    port = first_line.strip().split()[-1]
    yield port
    proc.terminate()
    proc.wait(timeout=5)
