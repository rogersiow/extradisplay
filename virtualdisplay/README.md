# ExtraDisplay virtual display (macOS)

A tiny command-line helper that creates a **real extended display** on macOS —
a monitor that exists only in software. Drag windows onto it and stream it with
ExtraDisplay to get a genuine second desktop on your tablet or Tesla screen,
instead of a mirror of your main display.

It uses Apple's private `CGVirtualDisplay` CoreGraphics API (the same mechanism
behind apps like BetterDisplay).

> ⚠️ **Undocumented API.** This relies on private Apple symbols. It is known to
> work on macOS 11–14 (Big Sur → Sonoma). Apple can change the layout in any
> release; if it stops working, see *Troubleshooting* below. There is no App
> Store path for this — it's for running locally on your own Mac.

## Build

Needs Xcode Command Line Tools (`xcode-select --install`):

```bash
cd virtualdisplay
./build.sh
```

This produces the `virtualdisplay` binary in this folder.

## Run

```bash
./virtualdisplay --width 1920 --height 1200      # Tesla Model 3/Y sized
```

Leave it running. A new display appears in **System Settings → Displays**, set
to *Extend* by default. Press **Ctrl-C** to remove it.

Options:

| Flag | Default | Notes |
|---|---|---|
| `--width`   | 1920 | Display width in pixels |
| `--height`  | 1200 | Display height in pixels |
| `--refresh` | 60   | Refresh rate (Hz) |
| `--hidpi`   | off  | Enable a Retina/HiDPI backing (text looks larger/crisper) |
| `--name`    | ExtraDisplay | Name shown in System Settings |

## Use it with ExtraDisplay

You don't have to run this by hand — the ExtraDisplay launcher (`app.py`) can
start and stop it for you. Once it's built here, the app shows a **"Create
virtual display"** control; tick it, then pick the new display in the **Display
to stream** dropdown and press **Start**.

## Troubleshooting

- **`CGVirtualDisplay returned nil` / crash on launch** — almost always a
  property-type mismatch for your macOS version. Open `CGVirtualDisplay.h` and
  try switching the pixel-count properties (`maxPixelsWide` / `maxPixelsHigh`
  and the mode `width` / `height`) between `uint32_t` and `NSUInteger`, then
  rebuild.
- **Display appears but ExtraDisplay streams the wrong screen** — choose it in
  the app's *Display to stream* dropdown (or set `MONITOR_INDEX` in
  `server.py`).
- **Black/empty stream** — grant **Screen Recording** permission to your
  terminal (or the Python app) in *System Settings → Privacy & Security → Screen
  Recording*, then restart it.
