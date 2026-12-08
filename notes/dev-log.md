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
- **Server is scoped to this project** in Claude Code (local config), so it
  only loads when I work in this folder.

## Observations

- Claude Code was in **auto mode**, so it ran `read_serial` without asking.
  Fine for a read-only tool; anything that changes hardware (flashing) should
  require approval.
- Claude noticed `/dev/ttys001` was a pseudo-terminal and that the repo has a
  fake Pico, and said the data might not be from the real robot. It checked
  where the data came from instead of assuming.

## Next

- [x] `send_command`: send text commands to the board (tested with the fake Pico)
- [ ] Add the same command parser to the real Pico sketch (it only prints readings today)
- [ ] `flash_firmware`: compile and upload a sketch with `arduino-cli`, with approval required
- [ ] Test everything on the real Pico 2 W, and match fake_pico's output to the real sketch
