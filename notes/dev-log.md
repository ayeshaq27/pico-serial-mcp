# Pico Serial MCP Server - Dev Log

An MCP server that lets an AI (Claude Code) read and control my robot's
Raspberry Pi Pico over serial.

## Progress

| Date | Milestone |
| --- | --- |
| Dec 8, 2026 | `list_ports` and `read_serial` tools working, tested in MCP Inspector |
| Dec 8, 2026 | Built `fake_pico.py` to develop without the board |
| Dec 8, 2026 | Connected to Claude Code: asked "what is the sensor reading?" and Claude called `read_serial` on its own and summarised the sweep |
| Dec 8, 2026 | Added `send_command` (PING, STOP, START, GOTO, STATUS); fake Pico now understands commands |
| Dec 8, 2026 | Added `list_sketches`, `compile_sketch` and `flash_firmware` (wrapping `arduino-cli`), plus a `ping_test` sketch; logic tested with a stand-in arduino-cli |
| Dec 8, 2026 | Installed arduino-cli; Claude compiled `ping_test` for real: 310,600 bytes of flash (7%), 70,472 bytes of RAM (13%) |
| Dec 8, 2026 | Approval rule confirmed: Claude Code asked permission before `flash_firmware`, even in auto mode |
| Dec 8, 2026 | `flash_firmware` now refuses ports that aren't USB boards |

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

### 6. arduino-cli upgraded the Arduino IDE's board package

- **What happened:** I already had the Pico board package (6.2.0) from the
  Arduino IDE. `arduino-cli core install` replaced it with 6.5.0, because both
  tools share `~/Library/Arduino15`.
- **Lesson:** tools that share a config folder affect each other. If an old
  sketch acts differently in the IDE, check this first.

### Small ones

- Typo in the npx package name (`@modecontextprotocol`) gave an npm 404.
- The downloaded `.gitignore` lost its leading dot, so git wouldn't have used
  it. Renamed it with `mv gitignore .gitignore`.
- `claude` was "command not found" after installing, because `~/.local/bin`
  wasn't on my PATH. Added it in `~/.zshrc`.

## Design decisions

- **Server runs natively on the Mac, not in Docker.** Docker on macOS can't
  easily reach USB serial devices.
- **Tool descriptions are written for the AI.** Claude chooses tools from the
  docstrings, so they say what the tool does, what each input means and give
  an example port.
- **Limits on every tool.** `read_serial` caps listening time at 30 seconds so
  an AI can't leave it hanging.
- **Errors come back as clear messages, not crashes.** For example, "Is
  another program (like Serial Monitor) using it?" lets Claude tell me how to
  fix the problem.
- **No `print()` in the server.** It talks to the client over stdin/stdout,
  and a stray print would corrupt the messages.
- **`send_command` only accepts one short line** (under 100 characters, no
  newlines), so the AI can't send a burst of commands at once. It listens for
  at most 10 seconds.
- **Clear buffer before sending.** `reset_input_buffer()` drops old sweep
  output, so the reply after the command is easier to find. The sweep lines
  still come back too; Claude picks out the `OK`/`ERR` line.
- **Fake Pico uses `select()` instead of `sleep()`.** It still prints 10
  readings a second but reacts to a command immediately.
- **Compile and flash are separate tools.** `compile_sketch` never touches the
  board, so the AI can check a sketch freely. `flash_firmware` replaces the
  program on the board, so it's the one that needs approval.
- **Flashing always compiles first.** A sketch that doesn't compile never gets
  near the board.
- **Sketches must live in `sketches/`.** The AI can only name a sketch in that
  folder; a path like `../../etc` is refused. Limits what an agent can flash.
- **Approval for flashing in Claude Code.** `.claude/settings.json` has an
  `ask` rule for `flash_firmware`, so it asks before every flash.
- **The flash tool's description tells the AI to be careful**: only flash when
  asked, and say which sketch and port first.
- **arduino-cli output is trimmed to the last 30 lines.** Compiler logs are
  long; errors are at the end, and a shorter result is easier for the AI.
- **Board ID is a setting with a default** (`rp2040:rp2040:rpipico2w`), so the
  same tools work for other boards.
- **Tested with a stand-in `arduino-cli`**: a small shell script that prints
  its arguments and fails on a broken sketch. Checked the right commands are
  built, a compile failure stops the upload, missing sketches and paths
  outside `sketches/` are refused, and a missing arduino-cli gives a clear
  error.
- **Server is scoped to this project** in Claude Code (local config), so it
  only loads when I work in this folder.

## Observations

- Claude Code was in **auto mode**, so it ran `read_serial` without asking.
  Fine for a read-only tool; anything that changes hardware (flashing) should
  require approval.
- **"Stop the sweep and point straight ahead"**: Claude sent `GOTO 90` (which
  already stops the sweep) instead of `STOP` then `GOTO 90`, then sent
  `STATUS` to confirm `mode:holding,angle:90`. It chose an efficient plan and
  verified the result instead of assuming the command worked.
- **"What's the distance straight ahead?"**: Claude listened for 2 seconds
  instead of the default 1, averaged 20 readings (54.7 cm, range 53-57) and
  said the spread was sensor noise. It picked the tool's inputs itself.
- **"Is the board alive?"**: besides my tools, Claude ran 2 shell commands to
  look for the fake Pico's process and the real USB port. In auto mode an
  agent can reach beyond the tools you give it. On a shared engineering
  machine I'd limit that with permission settings.
- **Claude flagged the fake board's timing**: 10 readings a second is faster
  than a real servo sweep. A fake should match the real device, so I'll time
  the real sketch and match it.
- **Flashing had two layers of safety.** Claude asked "do you want me to flash
  it?" in conversation (the tool description tells it to), and Claude Code's
  `ask` rule showed a permission prompt before the tool ran.
- **Claude explained the failed upload correctly**: UF2 conversion worked, no
  bootloader drive was found, and `/dev/ttys001` is a virtual port. It
  suggested plugging in the real Pico or holding BOOTSEL.
- Claude noticed `/dev/ttys001` was a pseudo-terminal and that the repo has a
  fake Pico, and said the data might not be from the real robot. It checked
  where the data came from instead of assuming.

## Next

- [x] `send_command`: send text commands to the board (tested with the fake Pico)
- [ ] Add the same command parser to the real Pico sketch (it only prints readings today)
- [x] `flash_firmware`: compile and upload a sketch with `arduino-cli`, with approval required
- [x] Install arduino-cli on the Mac and compile `ping_test` for real
- [ ] Flash `ping_test` to the Pico 2 W, then `send_command PING` to confirm it runs
- [ ] Test everything on the real Pico 2 W, and match fake_pico's output format and timing to the real sketch
