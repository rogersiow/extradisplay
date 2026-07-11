# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

ExtraDisplay turns a tablet/phone browser into a wireless secondary touchscreen monitor for a Mac/PC. The host machine streams its screen as JPEG frames over a WebSocket; the browser client renders them to a canvas and forwards touch/mouse/keyboard events back over a second WebSocket, which the host replays as real input.

The entire application is two files:
- `server.py` — a single-file FastAPI/uvicorn backend (screen capture, WebSocket streaming, input replay)
- `static/index.html` — a single-file vanilla-JS frontend (no build step, no framework, inline `<style>`/`<script>`)

There is no test suite, linter config, or CI in this repo — don't assume tooling that isn't here.

## Commands

```bash
pip install -r requirements.txt   # install deps
python server.py                  # run on default port 8080
python server.py 9000             # run on a custom port
```

There's no build step for the frontend — `static/index.html` is served as-is by `StaticFiles`/`HTMLResponse`. Edit it directly and refresh the browser to see changes.

To test manually: start the server, then open the printed `http://<ip>:<port>` URL on a second device (or the same machine) on the same Wi-Fi network, enter `host:port` on the launch screen, and tap Start.

## Architecture

### Backend (`server.py`)

Configuration is a handful of module-level constants at the top of the file (`FRAME_RATE`, `JPEG_QUALITY`, `MONITOR_INDEX`, `MAX_WIDTH`) — there's no env var or config file layer, edit these directly.

Two WebSocket endpoints drive everything:
- `/ws/screen` — server-push loop: grabs a frame via `mss`, downsizes/encodes to JPEG via Pillow, base64-encodes it into a JSON `{"type": "frame", "data": ...}` message, paced to `FRAME_RATE`. Sends a `{"type": "meta", width, height}` message once at connect so the client can size its canvas.
- `/ws/input` — client-push loop: receives JSON pointer/keyboard events (`mousemove`, `mousedown`/`mouseup`, `dblclick`, `scroll`, `keydown`/`keyup`) with coordinates normalized to the client's *displayed* canvas size, rescales them into actual monitor pixel space (`display_w/h` → `mon_w/h`, offset by `mon_x/y`), and replays them via the input backend.

`GET /api/info` reports server IP, active monitor index/dimensions, fps/quality, and whether input replay is available — the frontend doesn't currently call it, but it's the diagnostic endpoint to hit when debugging a connection.

**Input backend is a runtime-detected, three-way fallback chain** (`_init_input`, called once at FastAPI `lifespan` startup): tries `pyautogui`, then `pynput`, then the `xdotool` CLI via subprocess, in that order, and disables input forwarding entirely (screen streaming still works) if none are available. `_move`/`_click`/`_scroll`/`_key` all branch on `_input_controller[0]` to call the right backend — when adding a new input action, extend all three branches in each of those four functions, plus `_KEY_MAP` if it's a named/special key.

Multi-monitor selection (`MONITOR_INDEX`) is resolved independently in three places (`/api/info`, `/ws/screen`, `/ws/input`) via `mss.mss().monitors` — each clamps with `min(MONITOR_INDEX, len(monitors) - 1)`. Keep these in sync if you change the selection logic.

### Frontend (`static/index.html`)

Single IIFE in the inline `<script>` tag, no modules/bundler. Two UI states toggled by CSS classes: `#launch` (address entry) and `#viewer` (canvas + HUD), switched via `showViewer()`/`showLaunch()`.

- Screen frames arrive as base64 JPEG in `screenWs.onmessage`, decoded through an `Image` element and drawn to the `<canvas>` (`drawFrame`); FPS/latency are computed client-side from frame timing and shown in `#stats`.
- All pointer/touch/keyboard listeners funnel into `sendInput()`, which always tags the payload with the current `display_w`/`display_h` (the canvas's rendered CSS size) so the server can rescale to real monitor coordinates — the coordinate contract between client and server is normalized `[0,1]` x/y plus these display dimensions, not raw pixels.
- `canvasCoords(e)` normalizes both mouse and touch events to the same `{x, y}` shape (fractional, relative to the canvas bounding rect).
- The HUD (disconnect/keyboard buttons + stats bar) auto-hides after 3s of inactivity (`showHud`/`hudTimer`) and reappears on tap/mousemove.
- Mobile text entry goes through a hidden offscreen `<input id="kbInput">` that's focused when the on-screen "⌨ Keyboard" HUD button is tapped, since there's no real hardware keyboard to listen to.

### Protocol conventions to preserve

- WebSocket messages are JSON text frames (not binary), with a `type` discriminator (`meta`, `frame` on `/ws/screen`; `mousemove`, `mousedown`, `mouseup`, `dblclick`, `scroll`, `keydown`, `keyup` on `/ws/input`).
- Input coordinates are always fractional (0–1) plus `display_w`/`display_h`, never raw client pixels — this is what lets the server correctly map a resized/letterboxed canvas back to real screen coordinates.
