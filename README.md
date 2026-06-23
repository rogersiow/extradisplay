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

## Extend vs. mirror

By default ExtraDisplay *captures an existing monitor* — so out of the box it
**mirrors** your main screen. To get a true **extended** desktop (a separate
space you drag windows onto), the host OS needs a real second display to render
onto. Two ways:

- **Hardware** — plug in a headless HDMI/USB-C "dummy plug" (~$10). It shows up
  as a second monitor; pick it in the launcher's **Display to stream** dropdown.
- **Software (macOS)** — build the bundled virtual-display helper:

  ```bash
  cd virtualdisplay && ./build.sh
  ```

  Then in the launcher tick **Create virtual display**, choose the new display in
  **Display to stream**, and press **Start**. See
  [`virtualdisplay/README.md`](virtualdisplay/README.md) — it uses a private
  macOS API and is for local use on your own Mac.

This is what makes the *parked-car second monitor* setup work: a virtual display
sized for the car screen (1920×1200), streamed over Wi-Fi to the car's browser.

## Features

| Feature | Detail |
|---|---|
| Desktop launcher | One-window `app.py` — Start/Stop, live server status, copyable address, port + touch toggles |
| Display picker | Choose which monitor to stream right in the launcher |
| Virtual display (macOS) | Create a software-only extended desktop to stream (`virtualdisplay/`) |
| Screen streaming | JPEG frames over WebSocket, ~15 fps |
| Touch → mouse | Tap, drag, scroll forwarded to the host |
| Keyboard | Physical keyboard (desktop) + on-screen keyboard button (mobile) |
| Multi-monitor | Pick a display in the launcher, or set `MONITOR_INDEX` in `server.py` |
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
