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

**2. Start the server**

```bash
python server.py          # default port 8080
python server.py 9000     # custom port
```

You'll see:

```
ExtraDisplay running at http://192.168.1.42:8080
Open that URL in your tablet / second screen browser
```

**3. Open the URL on your tablet**

Navigate to `http://192.168.1.42:8080` (use the IP shown in your terminal).  
Enter the host:port in the launch screen and tap **▶ Start**.

## Features

| Feature | Detail |
|---|---|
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
