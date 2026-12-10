"""Tests for the Pico tools, run against the fake Pico. No hardware needed."""

import pico_check
import pico_tools


# ---- reading ----

def test_read_serial_gets_sweep_readings(fake_port):
    out = pico_tools.read_serial(fake_port, seconds=1.0)
    lines = out.splitlines()
    assert len(lines) >= 3
    assert all(line.startswith("angle:") for line in lines)


def test_read_serial_angles_match_real_robot(fake_port):
    pico_tools.send_command(fake_port, "START")
    out = pico_tools.read_serial(fake_port, seconds=2.0)
    angles = [int(line.split(",")[0].split(":")[1]) for line in out.splitlines() if line.startswith("angle:")]
    assert min(angles) >= 30 and max(angles) <= 150


def test_read_serial_bad_port_gives_clear_error():
    out = pico_tools.read_serial("/dev/does-not-exist", seconds=0.5)
    assert out.startswith("ERROR: could not open")


# ---- commands ----

def test_ping_returns_pong(fake_port):
    assert "PONG" in pico_tools.send_command(fake_port, "PING").splitlines()


def test_goto_then_status(fake_port):
    assert "OK angle 90" in pico_tools.send_command(fake_port, "GOTO 90")
    assert "STATUS mode:holding,angle:90" in pico_tools.send_command(fake_port, "STATUS")
    pico_tools.send_command(fake_port, "START")


def test_unknown_command_is_reported(fake_port):
    assert "ERR unknown command: FLY" in pico_tools.send_command(fake_port, "FLY")


def test_empty_command_is_refused(fake_port):
    assert pico_tools.send_command(fake_port, "   ") == "ERROR: command is empty."


def test_long_or_multiline_command_is_refused(fake_port):
    assert pico_tools.send_command(fake_port, "A" * 101).startswith("ERROR")
    assert pico_tools.send_command(fake_port, "STOP\nSTART").startswith("ERROR")


# ---- sketches, compiling and flashing (no board or arduino-cli needed) ----

def test_list_sketches_includes_ping_test():
    assert "ping_test" in pico_tools.list_sketches()


def test_sketch_outside_sketches_folder_is_refused():
    assert pico_tools.compile_sketch("../../etc").startswith("ERROR")


def test_missing_sketch_is_refused():
    assert pico_tools.compile_sketch("no_such_sketch").startswith("ERROR: No sketch")


def test_missing_arduino_cli_gives_clear_error(monkeypatch):
    monkeypatch.setenv("PATH", "")
    out = pico_tools.compile_sketch("ping_test")
    assert "arduino-cli is not installed" in out


def test_flash_refuses_virtual_port(fake_port):
    out = pico_tools.flash_firmware("ping_test", fake_port)
    assert out.startswith(f"ERROR: {fake_port} is not a connected USB board")


# ---- the pico_check command-line tool ----

def test_pico_check_passes(fake_port):
    assert pico_check.main(["--skip-flash", "--port", fake_port]) == 0


def test_pico_check_fails_on_wrong_reply(fake_port):
    assert pico_check.main(["--skip-flash", "--port", fake_port, "--expect", "NOPE"]) == 1


def test_pico_check_needs_a_sketch_to_flash(fake_port):
    assert pico_check.main(["--port", fake_port]) == 1
