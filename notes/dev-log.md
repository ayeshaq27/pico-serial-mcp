# Pico Serial MCP Server - Dev Log

An MCP server that lets an AI (Claude Code) read and control my robot's
Raspberry Pi Pico over serial.

## Progress

| Date | Milestone |
| --- | --- |
| Dec 8, 2026 | `list_ports` and `read_serial` working against `fake_pico.py`, tested in MCP Inspector |
| Dec 8, 2026 | Connected to Claude Code: asked "what is the sensor reading?" and Claude called `read_serial` on its own and summarised the sweep |
| Dec 8, 2026 | Added `send_command` (PING, STOP, START, GOTO, STATUS) |
| Dec 8, 2026 | Added `compile_sketch` and `flash_firmware` with approval required; real compile of `ping_test` used 7% of flash and 13% of RAM |

## Bugs and fixes

### 1. MCP library v2 broke the import (AI-written code was out of date)

- **Symptom:** `ModuleNotFoundError: No module named 'mcp.server.fastmcp'`
- **Cause:** pip installed `mcp` 2.x. The code Claude helped me write used the
  v1 API. In v2, `FastMCP` was renamed `MCPServer`
  (`from mcp.server.mcpserver import MCPServer`), and the transport moved to
  `run(transport="stdio")`.
- **How I found it:** the traceback pointed at the import line, and the error
  message linked to the official migration guide.
- **Fix:** updated the import, class name and `run()` call, and pinned
  `mcp[cli]>=2,<3` in requirements.txt so a future major version can't break
  it the same way.
- **Lesson:** AI suggestions can be written for an older library version.
  Check the installed version and the official docs, and pin major versions.

### 2. `mcp dev` couldn't start my server

- **Symptom:** Inspector showed `spawn uv ENOENT`.
- **Cause:** `mcp dev` launches the server with `uv`, which wasn't installed.
  Even with uv, it builds a temporary environment containing only `mcp`, so
  `import serial` (pyserial) would have failed next.
- **Fix:** launched Inspector directly and pointed it at my venv's Python:
  `npx @modelcontextprotocol/inspector .venv/bin/python server.py`
- **Lesson:** know how your tool actually gets started and which environment
  it runs in.

### 3. Pico wasn't with me

- **Problem:** couldn't test serial reading without the board.
- **Fix:** wrote `fake_pico.py`. It opens a pseudo-terminal (a pair of linked
  virtual serial ports) and prints fake sweep readings
  (`angle:30,distance_cm:46.3`) ten times a second.
- **Why it matters:** I can develop anywhere, and the same fake board will
  run the automated tests (you can't put a real board in CI).

### 4. Fake board would have read its own output as commands

- **Problem:** a pty starts in "terminal" mode with echo turned on. Once the
  fake Pico also listened for commands, the sweep lines it wrote could be
  echoed back and parsed as commands.
- **Fix:** `tty.setraw(sub)` puts the virtual port in raw mode (no echo, no
  line editing), the way a real USB serial link behaves.
- **Lesson:** a fake device is only useful if it behaves like the real one.

### 5. Flashing the fake port compiled everything, then failed

- **Symptom:** flashing `ping_test` to `/dev/ttys001` compiled the sketch,
  converted it to UF2, then failed with "No drive to deploy". Nothing on any
  board changed.
- **Cause:** `/dev/ttys001` is the fake Pico's virtual port. The Pico upload
  works by rebooting the board into bootloader mode, where it appears as a USB
  drive (RPI-RP2 / RP2350), then copying the UF2 file to it. A virtual port has
  no drive to reboot into.
- **Fix:** `flash_firmware` now checks the port is a real USB device (it has a
  USB vendor ID in `list_ports`) before compiling. A wrong port fails in under
  a second with a clear message listing the USB boards it did find.
- **Lesson:** validate inputs before the slow, risky part, and make errors
  tell the AI what to do next.

## Design decisions

- **Server runs natively on the Mac, not in Docker.** Docker on macOS can't
  easily reach USB serial devices.
- **Tool descriptions are written for the AI.** Claude chooses tools from the
  docstrings, so they say what the tool does and what each input means.
- **Limits on every tool.** `read_serial` listens for at most 30 seconds;
  `send_command` accepts one line under 100 characters and listens for at most
  10 seconds.
- **Errors come back as clear messages, not crashes.** For example, "Is
  another program (like Serial Monitor) using it?" lets Claude tell me how to
  fix the problem.
- **No `print()` in the server.** It talks to the client over stdin/stdout,
  and a stray print would corrupt the messages.
- **Compile and flash are separate tools.** `compile_sketch` never touches the
  board, so the AI can check a sketch freely. `flash_firmware` replaces the
  program on the board, so it's the one that needs approval.
- **Flashing always compiles first**, and only to a real USB board. A sketch
  that doesn't compile never gets near the board.
- **Sketches must live in `sketches/`.** A path like `../../etc` is refused,
  which limits what an agent can flash.
- **Approval for flashing.** `.claude/settings.json` has an `ask` rule for
  `flash_firmware`, so Claude Code asks before every flash.
- Flash logic was tested with a stand-in `arduino-cli` script before the real
  one was installed.

## Observations

- **Planned and verified:** asked to "stop the sweep and point straight
  ahead", Claude sent `GOTO 90` (which already stops the sweep), then `STATUS`
  to confirm `mode:holding,angle:90`.
- **Chose its own inputs:** for the distance straight ahead, it listened for 2
  seconds, averaged 20 readings (54.7 cm) and called the spread sensor noise.
- **Went beyond my tools:** in auto mode it also ran shell commands to look
  for the board. On a shared machine I'd limit that with permission settings.
- **Two layers of safety on flashing:** Claude asked in conversation first
  (the tool description tells it to), then Claude Code's `ask` rule showed a
  permission prompt, even in auto mode.
- **Caught a flaw in the fake board:** 10 readings a second is faster than a
  real servo sweep, so the fake should match the real sketch's timing.

## Next

- [x] `send_command`: send text commands to the board (tested with the fake Pico)
- [ ] Add the same command parser to the real Pico sketch (it only prints readings today)
- [x] `flash_firmware`: compile and upload a sketch with `arduino-cli`, with approval required
- [x] Install arduino-cli on the Mac and compile `ping_test` for real
- [ ] Flash `ping_test` to the Pico 2 W, then `send_command PING` to confirm it runs
- [ ] Test everything on the real Pico 2 W, and match fake_pico's output format and timing to the real sketch
