"""
ExtraDisplay — stream your screen to any browser over Wi-Fi.

Run on the host machine:
    python server.py [port]          # default port 8080

Then open http://<your-ip>:8080 on a tablet / secondary screen.
"""

import asyncio
import base64
import io
import json
import logging
import socket
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import mss
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

# Resolve paths relative to this file so the server works no matter what the
# current working directory is (e.g. when launched from the desktop GUI).
BASE_DIR   = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Configuration (edit these to suit your setup) ────────────────────────────

FRAME_RATE    = 15    # target FPS sent to the browser
JPEG_QUALITY  = 60    # 1–95; lower = smaller/faster, higher = sharper
MONITOR_INDEX = 1     # 0 = all monitors combined, 1 = primary, 2 = secondary …
MAX_WIDTH     = 1920  # downscale frames wider than this (saves bandwidth)

# When False, the host ignores incoming touch/mouse/keyboard events and the
# tablet acts as a view-only screen. Toggled by the desktop GUI's "Enable touch".
ENABLE_TOUCH  = True

# ── Input-control backend (optional) ─────────────────────────────────────────
# The server streams video regardless; input forwarding needs a display server.

_input_controller = None

def _init_input():
    global _input_controller

    # Try pyautogui first (great cross-platform support)
    try:
        import pyautogui
        pyautogui.FAILSAFE = False
        pyautogui.PAUSE = 0
        _input_controller = ("pyautogui", pyautogui)
        log.info("Input backend: pyautogui")
        return
    except Exception:
        pass

    # Try pynput (good on macOS / Linux with X11)
    try:
        from pynput.mouse import Controller as MouseCtrl, Button
        from pynput.keyboard import Controller as KbCtrl, Key
        mouse = MouseCtrl()
        kb    = KbCtrl()
        _input_controller = ("pynput", mouse, kb, Button, Key)
        log.info("Input backend: pynput")
        return
    except Exception:
        pass

    # Try xdotool on Linux (subprocess, no Python deps)
    try:
        import subprocess
        subprocess.run(["xdotool", "--version"], capture_output=True, check=True)
        _input_controller = ("xdotool",)
        log.info("Input backend: xdotool")
        return
    except Exception:
        pass

    log.warning(
        "No input backend available — screen streaming will work but "
        "touch/keyboard forwarding is disabled. "
        "Install pyautogui (pip install pyautogui) on your host machine."
    )


def _move(x: int, y: int):
    if not _input_controller: return
    b = _input_controller[0]
    if b == "pyautogui": _input_controller[1].moveTo(x, y)
    elif b == "pynput":  _input_controller[1].position = (x, y)
    elif b == "xdotool":
        import subprocess; subprocess.Popen(["xdotool", "mousemove", str(x), str(y)])


def _click(x: int, y: int, button: str = "left", down: bool = True):
    if not _input_controller: return
    b = _input_controller[0]
    if b == "pyautogui":
        ag = _input_controller[1]
        if down: ag.mouseDown(x, y, button=button)
        else:    ag.mouseUp(x, y, button=button)
    elif b == "pynput":
        mouse, _, _, Button, _ = _input_controller
        btn = {"left": Button.left, "right": Button.right, "middle": Button.middle}.get(button, Button.left)
        mouse.position = (x, y)
        if down: mouse.press(btn)
        else:    mouse.release(btn)
    elif b == "xdotool":
        import subprocess
        btn_num = {"left": "1", "middle": "2", "right": "3"}.get(button, "1")
        act = "mousedown" if down else "mouseup"
        subprocess.Popen(["xdotool", act, "--clearmodifiers", btn_num])


def _scroll(x: int, y: int, dy: float):
    if not _input_controller: return
    b = _input_controller[0]
    clicks = int(-dy / 3)
    if b == "pyautogui": _input_controller[1].scroll(clicks, x=x, y=y)
    elif b == "pynput":
        mouse = _input_controller[1]
        mouse.position = (x, y)
        mouse.scroll(0, clicks)
    elif b == "xdotool":
        import subprocess
        btn = "5" if clicks < 0 else "4"
        for _ in range(abs(clicks)):
            subprocess.Popen(["xdotool", "click", btn])


_KEY_MAP = {
    "Backspace": "backspace", "Tab": "tab", "Enter": "enter",
    "Escape": "esc", "Delete": "delete",
    "ArrowLeft": "left", "ArrowRight": "right",
    "ArrowUp": "up",    "ArrowDown": "down",
    "Home": "home", "End": "end", "PageUp": "pageup", "PageDown": "pagedown",
    "Control": "ctrl", "Alt": "alt", "Shift": "shift", "Meta": "command",
    **{f"F{i}": f"f{i}" for i in range(1, 13)},
}

def _key(key: str, down: bool):
    if not _input_controller: return
    b = _input_controller[0]
    if b == "pyautogui":
        ag  = _input_controller[1]
        mapped = _KEY_MAP.get(key, key.lower() if len(key) == 1 else None)
        if not mapped: return
        if down: ag.keyDown(mapped)
        else:    ag.keyUp(mapped)
    elif b == "pynput":
        _, _, kb, _, Key = _input_controller
        special = {
            "Backspace": Key.backspace, "Tab": Key.tab, "Enter": Key.enter,
            "Escape": Key.esc, "Delete": Key.delete,
            "ArrowLeft": Key.left, "ArrowRight": Key.right,
            "ArrowUp": Key.up, "ArrowDown": Key.down,
            "Home": Key.home, "End": Key.end,
            "PageUp": Key.page_up, "PageDown": Key.page_down,
            "Control": Key.ctrl, "Alt": Key.alt, "Shift": Key.shift,
            "Meta": Key.cmd,
        }
        mapped = special.get(key, key if len(key) == 1 else None)
        if not mapped: return
        if down: kb.press(mapped)
        else:    kb.release(mapped)
    elif b == "xdotool":
        import subprocess
        mapped = _KEY_MAP.get(key, key.lower() if len(key) == 1 else None)
        if not mapped: return
        act = "keydown" if down else "keyup"
        subprocess.Popen(["xdotool", act, mapped])


# ── Screen capture ────────────────────────────────────────────────────────────

def capture_frame(sct, monitor: dict, max_w: int, quality: int) -> bytes:
    raw = sct.grab(monitor)
    img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    if img.width > max_w:
        ratio = max_w / img.width
        img = img.resize((max_w, int(img.height * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=False)
    return buf.getvalue()


# ── WebSocket connection manager ──────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self._active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self._active.append(ws)
        log.info("Screen client connected  (total: %d)", len(self._active))

    def disconnect(self, ws: WebSocket):
        self._active.discard(ws) if hasattr(self._active, "discard") else self._active.remove(ws)
        log.info("Screen client disconnected (total: %d)", len(self._active))


manager = ConnectionManager()


# ── FastAPI app ───────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    _init_input()
    yield

app = FastAPI(title="ExtraDisplay", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def root():
    return HTMLResponse((STATIC_DIR / "index.html").read_text())


@app.get("/api/info")
async def info():
    with mss.mss() as sct:
        monitors = sct.monitors
        idx = min(MONITOR_INDEX, len(monitors) - 1)
        mon = monitors[idx]
    return {
        "server_ip":       _local_ip(),
        "monitor_index":   idx,
        "width":           mon["width"],
        "height":          mon["height"],
        "fps":             FRAME_RATE,
        "quality":         JPEG_QUALITY,
        "input_available": _input_controller is not None,
    }


@app.websocket("/ws/screen")
async def ws_screen(websocket: WebSocket):
    """Continuously stream JPEG frames to the browser client."""
    await manager.connect(websocket)
    frame_interval = 1.0 / FRAME_RATE

    try:
        with mss.mss() as sct:
            monitors = sct.monitors
            idx      = min(MONITOR_INDEX, len(monitors) - 1)
            monitor  = monitors[idx]

            # Send display dimensions so the client can size its canvas
            await websocket.send_text(json.dumps({
                "type":   "meta",
                "width":  monitor["width"],
                "height": monitor["height"],
            }))

            while True:
                t0 = time.monotonic()
                jpeg = capture_frame(sct, monitor, MAX_WIDTH, JPEG_QUALITY)
                await websocket.send_text(json.dumps({
                    "type": "frame",
                    "data": base64.b64encode(jpeg).decode(),
                }))
                elapsed = time.monotonic() - t0
                wait = frame_interval - elapsed
                if wait > 0:
                    await asyncio.sleep(wait)

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as exc:
        log.error("Stream error: %s", exc)
        manager.disconnect(websocket)


@app.websocket("/ws/input")
async def ws_input(websocket: WebSocket):
    """Receive pointer/keyboard events from the browser and replay them."""
    await websocket.accept()
    log.info("Input channel opened")

    with mss.mss() as sct:
        monitors  = sct.monitors
        idx       = min(MONITOR_INDEX, len(monitors) - 1)
        monitor   = monitors[idx]
        mon_w, mon_h = monitor["width"],  monitor["height"]
        mon_x, mon_y = monitor["left"],   monitor["top"]

    try:
        while True:
            ev = json.loads(await websocket.receive_text())
            t  = ev.get("type")

            # View-only mode: keep the socket alive but drop every event.
            if not ENABLE_TOUCH:
                continue

            # Client sends pixel coords relative to the displayed image size
            nx = ev.get("x", 0)
            ny = ev.get("y", 0)

            dw = ev.get("display_w", mon_w)
            dh = ev.get("display_h", mon_h)

            # Scale from display space → actual monitor space
            sx = int(nx * dw * (mon_w / dw)) + mon_x
            sy = int(ny * dh * (mon_h / dh)) + mon_y

            if   t == "mousemove":  _move(sx, sy)
            elif t == "mousedown":  _click(sx, sy, ev.get("button", "left"), down=True)
            elif t == "mouseup":    _click(sx, sy, ev.get("button", "left"), down=False)
            elif t == "dblclick":
                _click(sx, sy); await asyncio.sleep(0.05); _click(sx, sy)
            elif t == "scroll":     _scroll(sx, sy, ev.get("dy", 0))
            elif t == "keydown":    _key(ev.get("key", ""), down=True)
            elif t == "keyup":      _key(ev.get("key", ""), down=False)

    except WebSocketDisconnect:
        log.info("Input channel closed")
    except Exception as exc:
        log.error("Input error: %s", exc)


# ── Utility ───────────────────────────────────────────────────────────────────

def _local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def address_for(port: int) -> str:
    """The URL a second device should open. Port 80 is left implicit."""
    ip = _local_ip()
    return f"http://{ip}" if port == 80 else f"http://{ip}:{port}"


def list_monitors() -> list[tuple[int, str]]:
    """Enumerate streamable displays as (mss_index, label) pairs.

    mss exposes monitors[0] as the union of all screens and monitors[1:] as the
    individual displays, which is the indexing MONITOR_INDEX uses.
    """
    try:
        with mss.mss() as sct:
            mons = sct.monitors
        out = [(i, f"Display {i}  ({m['width']}×{m['height']})")
               for i, m in enumerate(mons[1:], start=1)]
        return out or [(1, "Primary display")]
    except Exception:
        return [(1, "Primary display")]


# ── Embeddable server controller ──────────────────────────────────────────────
# Lets the desktop GUI start/stop the streaming server in a background thread
# without blocking the UI event loop.

class ScreenServer:
    def __init__(self):
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, port: int = 8080, enable_touch: bool = True,
              monitor_index: int | None = None) -> None:
        """Spin up uvicorn on a daemon thread. No-op if already running."""
        if self.running:
            return

        global ENABLE_TOUCH, MONITOR_INDEX
        ENABLE_TOUCH = enable_touch
        if monitor_index is not None:
            MONITOR_INDEX = monitor_index

        config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="warning")
        self._server = uvicorn.Server(config)
        # uvicorn only installs signal handlers on the main thread, so running
        # here is safe; we drive shutdown via the should_exit flag below.
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._server = None
        self._thread = None


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    ip   = _local_ip()
    banner = f"""
  ╔══════════════════════════════════════════════════╗
  ║              ExtraDisplay  🖥                    ║
  ╠══════════════════════════════════════════════════╣
  ║  Server:  http://{ip}:{port:<5}                    ║
  ║  Open that URL in your tablet browser            ║
  ╚══════════════════════════════════════════════════╝"""
    print(banner)
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
