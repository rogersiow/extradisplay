"""
ExtraDisplay 1.0 — desktop launcher.

A small native window that starts/stops the screen-streaming server and shows
the address to open on your tablet or car browser. This is the app shown in the
demo: press Start, then visit the address from the other device.

    python app.py

The heavy lifting (screen capture, WebSocket streaming, input replay) lives in
server.py; this module is just the GUI wrapper around it.
"""

import os
import subprocess
from pathlib import Path

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

import server

# Path to the compiled macOS virtual-display helper (built via
# virtualdisplay/build.sh). Absent until the user builds it.
VD_BINARY = Path(__file__).resolve().parent / "virtualdisplay" / "virtualdisplay"
VD_WIDTH, VD_HEIGHT = 1920, 1200   # Tesla Model 3/Y center-screen size

# ── Palette (kept close to the macOS look in the demo) ───────────────────────
BG        = "#ECECEC"   # window background
CARD      = "#F7F7F7"
TEXT      = "#1d1d1f"
MUTED     = "#6e6e73"
BLUE      = "#0a84ff"   # Start button
BLUE_DK   = "#0060df"
RED       = "#ff3b30"   # Stop button
RED_DK    = "#c81e16"
GREEN     = "#34c759"   # "Server ready" dot
GREY      = "#c4c4c6"   # "Server stopped" dot
FIELD_BG  = "#ffffff"
BORDER    = "#d2d2d7"

DEFAULT_PORT = 80


class PillButton(tk.Canvas):
    """A rounded, solid-colour button — tk.Button can't be tinted on macOS."""

    def __init__(self, parent, text, color, color_active, command, width=240, height=44):
        super().__init__(parent, width=width, height=height,
                         bg=CARD, highlightthickness=0, cursor="hand2")
        # Note: _w/_h are reserved by tkinter (widget path), so use _bw/_bh.
        self._bw, self._bh = width, height
        self._color, self._color_active = color, color_active
        self._command = command
        self._font = tkfont.Font(family="Helvetica", size=15, weight="bold")
        self.bind("<Button-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.configure_button(text, color, color_active)

    def configure_button(self, text, color, color_active):
        self._color, self._color_active = color, color_active
        self._text = text
        self._draw(color)

    def _rounded(self, fill, radius=11):
        self.delete("all")
        w, h, r = self._bw, self._bh, radius
        self.create_oval(0, 0, 2*r, 2*r, fill=fill, outline=fill)
        self.create_oval(w-2*r, 0, w, 2*r, fill=fill, outline=fill)
        self.create_oval(0, h-2*r, 2*r, h, fill=fill, outline=fill)
        self.create_oval(w-2*r, h-2*r, w, h, fill=fill, outline=fill)
        self.create_rectangle(r, 0, w-r, h, fill=fill, outline=fill)
        self.create_rectangle(0, r, w, h-r, fill=fill, outline=fill)
        self.create_text(w//2, h//2, text=self._text, fill="white", font=self._font)

    def _draw(self, fill):
        self._rounded(fill)

    def _on_press(self, _):
        self._draw(self._color_active)

    def _on_release(self, _):
        self._draw(self._color)
        if self._command:
            self._command()


class ExtraDisplayApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.srv = server.ScreenServer()

        self._vd_proc: subprocess.Popen | None = None
        self.monitor_indices: list[int] = [1]

        root.title("ExtraDisplay 1.0")
        root.configure(bg=BG)
        root.resizable(False, False)
        try:
            root.geometry("440x470")
        except tk.TclError:
            pass

        card = tk.Frame(root, bg=CARD, highlightbackground=BORDER,
                        highlightthickness=1)
        card.pack(fill="both", expand=True, padx=14, pady=14)

        tk.Label(card, text="ExtraDisplay", bg=CARD, fg=TEXT,
                 font=("Helvetica", 17, "bold")).pack(anchor="w", padx=22, pady=(20, 0))
        tk.Label(card, text="Stream extended display to web browser over Wi-Fi.",
                 bg=CARD, fg=MUTED, font=("Helvetica", 11)).pack(anchor="w", padx=22, pady=(2, 14))

        # Display picker: which monitor to stream
        pick = tk.Frame(card, bg=CARD)
        pick.pack(fill="x", padx=22)
        tk.Label(pick, text="Display to stream", bg=CARD, fg=MUTED,
                 font=("Helvetica", 11)).pack(side="left")
        self.monitor_box = ttk.Combobox(pick, state="readonly", width=22,
                                        font=("Helvetica", 11))
        self.monitor_box.pack(side="left", padx=(8, 6))
        self.refresh_btn = tk.Button(pick, text="⟳", command=self._refresh_monitors,
                                     relief="flat", bg="#e6e6e9", fg=TEXT, bd=0,
                                     font=("Helvetica", 11), cursor="hand2",
                                     padx=8, pady=1, highlightthickness=0)
        self.refresh_btn.pack(side="left")

        # Virtual display: create an extended desktop just for the car/tablet
        vd = tk.Frame(card, bg=CARD)
        vd.pack(fill="x", padx=22, pady=(10, 0))
        self.vd_enabled = tk.BooleanVar(value=False)
        self.vd_check = tk.Checkbutton(
            vd, text=f"Create virtual display ({VD_WIDTH}×{VD_HEIGHT})",
            variable=self.vd_enabled, command=self._toggle_vd, bg=CARD, fg=TEXT,
            activebackground=CARD, font=("Helvetica", 11), highlightthickness=0, bd=0)
        self.vd_check.pack(anchor="w")
        self.vd_hint = tk.Label(vd, text="", bg=CARD, fg=MUTED, font=("Helvetica", 9))
        self.vd_hint.pack(anchor="w")

        # Start / Stop pill button
        self.btn = PillButton(card, "▶  Start", BLUE, BLUE_DK, self.toggle)
        self.btn.pack(pady=(14, 12))

        # Status dot + text
        status = tk.Frame(card, bg=CARD)
        status.pack()
        self.dot = tk.Canvas(status, width=12, height=12, bg=CARD, highlightthickness=0)
        self.dot.pack(side="left", padx=(0, 6))
        self._draw_dot(GREY)
        self.status_text = tk.Label(status, text="Server stopped", bg=CARD, fg=MUTED,
                                    font=("Helvetica", 11))
        self.status_text.pack(side="left")

        # Address row (shown only while running)
        self.addr_frame = tk.Frame(card, bg=CARD)
        tk.Label(self.addr_frame, text="Visit this address from another computer:",
                 bg=CARD, fg=MUTED, font=("Helvetica", 10)).pack(anchor="w")
        row = tk.Frame(self.addr_frame, bg=CARD)
        row.pack(fill="x", pady=(4, 0))
        self.addr_var = tk.StringVar(value="")
        self.addr_entry = tk.Entry(row, textvariable=self.addr_var, state="readonly",
                                   readonlybackground=FIELD_BG, fg=TEXT, relief="solid",
                                   bd=1, font=("Helvetica", 13), justify="left")
        self.addr_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.copy_btn = tk.Button(row, text="Copy", command=self.copy_address,
                                  relief="flat", bg="#e6e6e9", fg=TEXT,
                                  font=("Helvetica", 10), cursor="hand2", bd=0,
                                  padx=10, pady=4, highlightthickness=0)
        self.copy_btn.pack(side="left", padx=(6, 0))

        # Options row: default port + enable touch
        opts = tk.Frame(card, bg=CARD)
        opts.pack(fill="x", padx=22, pady=(16, 14))
        self.opts = opts

        self.default_port = tk.BooleanVar(value=True)
        self.touch_enabled = tk.BooleanVar(value=True)
        self.port_var = tk.StringVar(value=str(DEFAULT_PORT))

        tk.Checkbutton(opts, text="Use default port", variable=self.default_port,
                       command=self._sync_port_field, bg=CARD, fg=TEXT,
                       activebackground=CARD, font=("Helvetica", 11),
                       highlightthickness=0, bd=0).pack(side="left")
        self.port_entry = tk.Entry(opts, textvariable=self.port_var, width=6,
                                   relief="solid", bd=1, font=("Helvetica", 11),
                                   justify="center")
        self.port_entry.pack(side="left", padx=(8, 0), ipady=2)

        tk.Checkbutton(opts, text="Enable touch", variable=self.touch_enabled,
                       bg=CARD, fg=TEXT, activebackground=CARD,
                       font=("Helvetica", 11), highlightthickness=0,
                       bd=0).pack(side="right")

        self._sync_port_field()
        self._refresh_monitors()
        self._init_vd_control()
        root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ── helpers ──────────────────────────────────────────────────────────────
    def _draw_dot(self, color):
        self.dot.delete("all")
        self.dot.create_oval(1, 1, 11, 11, fill=color, outline=color)

    def _sync_port_field(self):
        if self.default_port.get():
            self.port_var.set(str(DEFAULT_PORT))
            self.port_entry.configure(state="disabled")
        else:
            self.port_entry.configure(state="normal")

    def _current_port(self) -> int:
        if self.default_port.get():
            return DEFAULT_PORT
        try:
            return max(1, min(65535, int(self.port_var.get())))
        except ValueError:
            return DEFAULT_PORT

    # ── display selection ──────────────────────────────────────────────────────
    def _refresh_monitors(self, select_last: bool = False):
        monitors = server.list_monitors()
        self.monitor_indices = [idx for idx, _ in monitors]
        labels = [label for _, label in monitors]
        prev = self.monitor_box.current()
        self.monitor_box.configure(values=labels)
        if select_last or prev < 0 or prev >= len(labels):
            self.monitor_box.current(len(labels) - 1 if select_last else 0)
        else:
            self.monitor_box.current(prev)

    def _selected_monitor_index(self) -> int:
        i = self.monitor_box.current()
        if 0 <= i < len(self.monitor_indices):
            return self.monitor_indices[i]
        return 1

    # ── virtual display (macOS helper) ─────────────────────────────────────────
    def _vd_available(self) -> bool:
        return VD_BINARY.exists() and os.access(VD_BINARY, os.X_OK)

    def _init_vd_control(self):
        if self._vd_available():
            self.vd_hint.configure(text="Adds a software-only screen to extend onto.")
        else:
            self.vd_check.configure(state="disabled")
            self.vd_hint.configure(
                text="Build virtualdisplay/ first (see virtualdisplay/README.md).")

    def _toggle_vd(self):
        if self.vd_enabled.get():
            self._start_vd()
        else:
            self._stop_vd()

    def _start_vd(self):
        if self._vd_proc is not None:
            return
        try:
            self._vd_proc = subprocess.Popen(
                [str(VD_BINARY), "--width", str(VD_WIDTH), "--height", str(VD_HEIGHT)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as exc:
            self.vd_enabled.set(False)
            self.vd_hint.configure(text=f"Could not start helper: {exc}", fg=RED)
            return
        self.vd_hint.configure(text="Virtual display active — select it below.", fg=MUTED)
        # Give macOS a moment to register the new display, then pick it.
        self.root.after(1500, lambda: self._refresh_monitors(select_last=True))

    def _stop_vd(self):
        if self._vd_proc is not None:
            self._vd_proc.terminate()
            try:
                self._vd_proc.wait(timeout=3)
            except Exception:
                self._vd_proc.kill()
            self._vd_proc = None
        self.vd_hint.configure(text="Adds a software-only screen to extend onto.", fg=MUTED)
        self.root.after(800, self._refresh_monitors)

    def _set_config_state(self, enabled: bool):
        state = "readonly" if enabled else "disabled"
        self.monitor_box.configure(state=state)
        btn_state = "normal" if enabled else "disabled"
        self.refresh_btn.configure(state=btn_state)
        if self._vd_available():
            self.vd_check.configure(state=btn_state)

    # ── start / stop ─────────────────────────────────────────────────────────
    def toggle(self):
        if self.srv.running:
            self.stop()
        else:
            self.start()

    def start(self):
        port = self._current_port()
        try:
            self.srv.start(port=port, enable_touch=self.touch_enabled.get(),
                           monitor_index=self._selected_monitor_index())
        except Exception as exc:  # pragma: no cover - surfaced in the status line
            self.status_text.configure(text=f"Failed: {exc}", fg=RED)
            return

        self.btn.configure_button("■  Stop", RED, RED_DK)
        self._draw_dot(GREEN)
        self.status_text.configure(text="Server ready", fg=TEXT)
        self.addr_var.set(server.address_for(port))
        # Insert the address row just above the options row.
        self.addr_frame.pack(fill="x", padx=22, pady=(14, 4), before=self.opts)
        self._set_config_state(False)
        self.port_entry.configure(state="disabled")

    def stop(self):
        self.srv.stop()
        self.btn.configure_button("▶  Start", BLUE, BLUE_DK)
        self._draw_dot(GREY)
        self.status_text.configure(text="Server stopped", fg=MUTED)
        self.addr_frame.pack_forget()
        self._set_config_state(True)
        self._sync_port_field()

    def copy_address(self):
        addr = self.addr_var.get()
        if not addr:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(addr)
        self.copy_btn.configure(text="Copied")
        self.root.after(1200, lambda: self.copy_btn.configure(text="Copy"))

    def on_close(self):
        try:
            self.srv.stop()
            self._stop_vd()
        finally:
            self.root.destroy()


def main():
    root = tk.Tk()
    ExtraDisplayApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
