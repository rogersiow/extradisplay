# ExtraDisplay

Stream your Mac/PC screen to any browser over Wi-Fi and use a tablet or phone as a wireless touchscreen secondary monitor — no cables, no apps to install on the second device.

## Demo

```
┌──────────────────┐        Wi-Fi        ┌─────────────────────┐
│  Your computer   │ ──────────────────► │  Tablet / browser   │
│  python server.py│   screen stream     │  http://192.168.x.x │
│                  │ ◄────────────────── │                     │
└──────────────────┘   touch / keyboard  └─────────────────────┘
```

## Quick start

**1. Install dependencies**

```bash
pip install -r requirements.txt
```

**2. Launch the app**

```bash
python app.py
```

A small window opens (the **ExtraDisplay** launcher). Click **▶ Start** — the
status turns to *Server ready* and the window shows the address to open on your
other device, e.g. `http://192.168.1.42`. Use the **Copy** button to grab it.

Two toggles:

- **Use default port** — serves on port `80` so the address has no `:port`
  suffix (binding port 80 may need elevated privileges; uncheck it to pick any
  other port, e.g. `8080`).
- **Enable touch** — when off, the second screen is view-only; when on, taps and
  the keyboard are forwarded to this computer.

**3. Open the address on your tablet / car browser**

Navigate to the address shown in the launcher. The screen appears full-bleed and
you can touch to control the host.

### Headless / CLI alternative

No GUI? Run the streaming server directly:

```bash
python server.py          # default port 8080
python server.py 9000     # custom port
```

Then open `http://<your-ip>:<port>` on the second device, enter the host:port in
the launch screen, and tap **▶ Start**.

## Features

| Feature | Detail |
|---|---|
| Desktop launcher | One-window `app.py` — Start/Stop, live server status, copyable address, port + touch toggles |
| Screen streaming | JPEG frames over WebSocket, ~15 fps |
| Touch → mouse | Tap, drag, scroll forwarded to the host |
| Keyboard | Physical keyboard (desktop) + on-screen keyboard button (mobile) |
| Multi-monitor | Set `MONITOR_INDEX` in `server.py` to choose which screen to stream |
| Quality/FPS | Tune `JPEG_QUALITY` and `FRAME_RATE` in `server.py` |

## Configuration

Open `server.py` and edit the constants at the top:

```python
FRAME_RATE    = 15   # target frames per second
JPEG_QUALITY  = 60   # 1-95; lower = smaller packets
MONITOR_INDEX = 1    # 1 = primary, 2 = secondary, 0 = all monitors combined
MAX_WIDTH     = 1920 # downscale frames wider than this
```

## Requirements

- Python 3.9+
- The server machine must be on the same Wi-Fi network as the client device
- No installation needed on the client — any modern browser works
