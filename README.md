# pico-serial-mcp

![tests](https://github.com/ayeshaq27/pico-serial-mcp/actions/workflows/tests.yml/badge.svg)

Lets an AI agent (Claude Code) find, read, command and **flash** the Raspberry Pi
Pico 2 W on my 4WD robot car, through an MCP server. A command-line tool reuses the
same code to flash a board and check it responds, for scripts and CI.

In plain English: I can type *"flash ping_test to the Pico and check it's running"*,
and Claude compiles the sketch, asks my permission, uploads it, sends `PING`, and
confirms the board replied `PONG`.

## Results on real hardware

Tested on my Freenove 4WD car (Raspberry Pi Pico 2 W, servo-mounted ultrasonic sensor):

- Claude found the Pico by its USB vendor ID (`0x2E8A`) among 4 serial ports
- Compiled `ping_test`: 310,600 bytes of flash (7%), 70,472 bytes of RAM (13%)
- Flashed `ping_test`, then Claude sent `PING` on its own and got `PONG`
- Restored the robot's real WiFi sweep firmware with the same tool, then confirmed it
  end to end: ROS2 `sweep_scan_node` received 9/9 readings per sweep and published
  `LaserScan` on `/scan`, shown in RViz
- `pico_check` flash-and-verify on the real board: **10/10 passes, about 15 s per run** (compile, upload, reboot, then PING/PONG)
## How it fits together

```
Claude Code ──MCP (stdio)──> server.py ──┐
                                         ├──> pico_tools.py ──USB serial──> Pico 2 W
pico_check.py (CLI, CI) ─────────────────┘         │
                                                   └──> arduino-cli (compile / upload)
```

## Tools

| Tool | What it does | Safety |
| --- | --- | --- |
| `list_ports` | Lists serial devices and their USB IDs | Read-only |
| `read_serial` | Listens to the board for a few seconds | At most 30 s |
| `send_command` | Sends one command (`PING`, `STATUS`, `GOTO 90`...) and returns the reply | One line under 100 characters, at most 10 s |
| `list_sketches` | Lists sketches in `sketches/` | Read-only |
| `compile_sketch` | Compiles a sketch with arduino-cli | Never touches the board |
| `flash_firmware` | Compiles, then uploads to the board | Real USB boards only, compiles first, Claude Code asks permission every time |

## Design decisions

- **Reading is automatic; changing hardware needs approval.** `.claude/settings.json`
  makes Claude Code ask before every `flash_firmware` call, even in auto mode.
- **A broken sketch never reaches the board.** Flashing always compiles first.
- **Agents can only flash what's in `sketches/`.** Paths like `../../etc` are refused.
- **Errors tell the AI what to do next**, e.g. *"Is another program (like Serial
  Monitor) using it?"*, instead of crashing.
- **Pass/fail is plain code, not AI**, so `pico_check` gives the same answer every time.
- **One set of functions, two front ends.** `server.py` (for Claude) and
  `pico_check.py` (for scripts) both call `pico_tools.py`.
- **A fake board for development and CI.** `fake_pico.py` opens a virtual serial port
  and behaves like the robot: the same 30–150° sweep in 15° steps, about 1.4 s per
  sweep, plus the same commands.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
brew install arduino-cli   # plus the rp2040 core, see notes/dev-log.md

# Connect to Claude Code (use absolute paths)
claude mcp add pico-serial -- $(pwd)/.venv/bin/python $(pwd)/server.py
```

## Usage

```bash
# Flash and verify on the real board
python pico_check.py ping_test --port /dev/cu.usbmodem1301

# Without hardware: start the fake board, then test against it
python fake_pico.py                  # prints a port like /dev/ttys001
python pico_check.py --skip-flash --port /dev/ttys001
```

Exit code 0 means pass and 1 means fail.

## Tests

```bash
pytest -v
```

16 tests run against the fake Pico, so they need no hardware. GitHub Actions runs them
on every push.

## Bugs and lessons

The full list is in [`notes/dev-log.md`](notes/dev-log.md). Highlights:

- The MCP library's v2 renamed `FastMCP`; AI-suggested code used the old API.
- The fake board read its own output as commands until its port was put in raw mode.
- Flashing a virtual port wasted a full compile, so `flash_firmware` now checks for a
  real USB board first.

## Next

- An `--explain` mode where a Claude agent investigates a failed check using these tools
- A firmware command parser on the real robot, so `send_command` can drive it
