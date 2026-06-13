import os
import sys
import socket
import threading
import asyncio
import json
import time

# ── Flask (HTTP — serves the web page) ───────────────────────────────────────
from flask import Flask, render_template
from flask_cors import CORS

# ── WebSocket (dedicated server — no Flask upgrade issues) ────────────────────
import websockets
from websockets.server import serve as ws_serve

# ── Mouse control ─────────────────────────────────────────────────────────────
from pynput.mouse import Button, Controller as MouseController

# ── QR Code ───────────────────────────────────────────────────────────────────
import qrcode
from PIL import Image, ImageTk

# ── Tkinter GUI ───────────────────────────────────────────────────────────────
import tkinter as tk
from tkinter import ttk

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────
HTTP_PORT = 5050
WS_PORT   = 5051

SENSITIVITY_DEFAULT = 1.5    # touchpad: pixels per pixel of finger drag
DEADZONE = 0.4
SMOOTH   = 0.4

# ─────────────────────────────────────────────────────────────────────────────
# AUTO-DETECT LOCAL IP
# ─────────────────────────────────────────────────────────────────────────────
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

LOCAL_IP   = get_local_ip()
SERVER_URL = f"http://{LOCAL_IP}:{HTTP_PORT}"
WS_URL     = f"ws://{LOCAL_IP}:{WS_PORT}"

# ─────────────────────────────────────────────────────────────────────────────
# FLASK APP
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
CORS(app)

@app.route("/")
@app.route("/remote")
def index():
    return render_template("remote.html", server_url=SERVER_URL, ws_url=WS_URL)

# ─────────────────────────────────────────────────────────────────────────────
# MOUSE STATE
# ─────────────────────────────────────────────────────────────────────────────
mouse = MouseController()

class State:
    sensitivity     = SENSITIVITY_DEFAULT
    locked          = False
    connected_count = 0
    smooth_dx       = 0.0
    smooth_dy       = 0.0
    status_callback = None

state = State()

# ─────────────────────────────────────────────────────────────────────────────
# WEBSOCKET HANDLER
# ─────────────────────────────────────────────────────────────────────────────
async def handle_phone(websocket):
    prev_beta  = None
    prev_gamma = None

    state.connected_count += 1
    if state.status_callback:
        state.status_callback("connected", state.connected_count)

    try:
        async for raw in websocket:
            try:
                msg = json.loads(raw)
            except Exception:
                continue

            t = msg.get("type", "")

            # ── Touchpad drag → direct relative move (works everywhere) ──
            if t == "move":
                if state.locked:
                    continue
                dx = float(msg.get("dx", 0)) * state.sensitivity
                dy = float(msg.get("dy", 0)) * state.sensitivity
                state.smooth_dx = SMOOTH * state.smooth_dx + (1 - SMOOTH) * dx
                state.smooth_dy = SMOOTH * state.smooth_dy + (1 - SMOOTH) * dy
                ix = int(state.smooth_dx)
                iy = int(state.smooth_dy)
                if ix != 0 or iy != 0:
                    mouse.move(ix, iy)

            # ── Gyro orientation → relative move (optional mode) ──
            elif t == "orientation":
                if state.locked:
                    continue
                beta  = float(msg.get("beta",  0))
                gamma = float(msg.get("gamma", 0))
                if prev_beta is None:
                    prev_beta  = beta
                    prev_gamma = gamma
                    continue
                d_beta  = beta  - prev_beta
                d_gamma = gamma - prev_gamma
                prev_beta  = beta
                prev_gamma = gamma
                if abs(d_gamma) < DEADZONE: d_gamma = 0.0
                if abs(d_beta)  < DEADZONE: d_beta  = 0.0
                raw_dx =  d_gamma * (state.sensitivity * 6)
                raw_dy =  d_beta  * (state.sensitivity * 6)
                state.smooth_dx = SMOOTH * state.smooth_dx + (1 - SMOOTH) * raw_dx
                state.smooth_dy = SMOOTH * state.smooth_dy + (1 - SMOOTH) * raw_dy
                dx = int(state.smooth_dx)
                dy = int(state.smooth_dy)
                if dx != 0 or dy != 0:
                    mouse.move(dx, dy)

            # ── Click ──
            elif t == "click":
                btn    = msg.get("button", "left")
                button = Button.left if btn == "left" else Button.right
                mouse.click(button, 1)

            # ── Double click ──
            elif t == "dblclick":
                mouse.click(Button.left, 2)

            # ── Scroll ──
            elif t == "scroll":
                direction = msg.get("direction", "up")
                mouse.scroll(0, 3 if direction == "up" else -3)

            # ── Sensitivity ──
            elif t == "sensitivity":
                s = float(msg.get("value", SENSITIVITY_DEFAULT))
                state.sensitivity = max(0.5, min(10.0, s))

            # ── Lock ──
            elif t == "lock":
                state.locked = bool(msg.get("locked", False))
                prev_beta  = None
                prev_gamma = None
                state.smooth_dx = 0.0
                state.smooth_dy = 0.0

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        state.connected_count = max(0, state.connected_count - 1)
        if state.status_callback:
            st = "connected" if state.connected_count > 0 else "disconnected"
            state.status_callback(st, state.connected_count)

# ─────────────────────────────────────────────────────────────────────────────
# QR CODE
# ─────────────────────────────────────────────────────────────────────────────
def generate_qr(url: str) -> Image.Image:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=3,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#f8fafc")
    return img.convert("RGB")

# ─────────────────────────────────────────────────────────────────────────────
# TKINTER GUI
# ─────────────────────────────────────────────────────────────────────────────
class AirMouseGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("AirMouse")
        self.root.configure(bg="#0f172a")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        w, h = 480, 620
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
        self._build_ui()
        self._load_qr()

    def _build_ui(self):
        BG   = "#0f172a"
        CARD = "#1e293b"
        ACC  = "#6366f1"
        TXT  = "#f1f5f9"
        SUB  = "#94a3b8"

        hdr = tk.Frame(self.root, bg=BG, pady=14)
        hdr.pack(fill="x")
        tk.Label(hdr, text="AirMouse", font=("Segoe UI", 24, "bold"),
                 fg=TXT, bg=BG).pack()
        tk.Label(hdr, text="Works on any browser — no app needed",
                 font=("Segoe UI", 11), fg=SUB, bg=BG).pack()

        card = tk.Frame(self.root, bg=CARD, padx=16, pady=16)
        card.pack(padx=24, pady=(0, 10), fill="x")
        self.qr_label = tk.Label(card, bg=CARD)
        self.qr_label.pack()
        tk.Label(card, text=SERVER_URL, font=("Consolas", 11),
                 fg=ACC, bg=CARD).pack(pady=(8, 0))

        sr = tk.Frame(self.root, bg=BG, pady=4)
        sr.pack(fill="x", padx=24)
        self.dot = tk.Label(sr, text="\u25cf", font=("Segoe UI", 14),
                             fg="#ef4444", bg=BG)
        self.dot.pack(side="left")
        self.status_lbl = tk.Label(sr, text="Waiting for phone...",
                                    font=("Segoe UI", 11), fg=SUB, bg=BG)
        self.status_lbl.pack(side="left", padx=(6, 0))
        self.count_lbl = tk.Label(sr, text="", font=("Segoe UI", 10), fg=SUB, bg=BG)
        self.count_lbl.pack(side="right")

        tk.Frame(self.root, bg="#334155", height=1).pack(fill="x", padx=24, pady=10)

        sf = tk.Frame(self.root, bg=BG, padx=24)
        sf.pack(fill="x")
        tk.Label(sf, text="Sensitivity", font=("Segoe UI", 11, "bold"),
                 fg=TXT, bg=BG).pack(anchor="w")

        self.sens_var = tk.DoubleVar(value=SENSITIVITY_DEFAULT)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TScale", background=BG, troughcolor=CARD,
                        sliderlength=20, sliderrelief="flat")
        ttk.Scale(sf, from_=0.5, to=10.0, orient="horizontal",
                  variable=self.sens_var, command=self._on_sens).pack(fill="x", pady=(4, 0))

        row = tk.Frame(sf, bg=BG)
        row.pack(fill="x")
        tk.Label(row, text="Slow", font=("Segoe UI", 9), fg=SUB, bg=BG).pack(side="left")
        self.sv = tk.Label(row, text=f"{SENSITIVITY_DEFAULT:.1f}",
                            font=("Segoe UI", 9), fg=ACC, bg=BG)
        self.sv.pack(side="left", expand=True)
        tk.Label(row, text="Fast", font=("Segoe UI", 9), fg=SUB, bg=BG).pack(side="right")

        ft = tk.Frame(self.root, bg=BG, pady=10)
        ft.pack(fill="x", side="bottom")
        tk.Label(ft, text="Swipe trackpad to move  |  Tap buttons to click",
                 font=("Segoe UI", 9), fg=SUB, bg=BG).pack()
        tk.Label(ft, text=f"WS port: {WS_PORT}  |  Both on same WiFi",
                 font=("Segoe UI", 9), fg="#475569", bg=BG).pack()

    def _load_qr(self):
        try:
            img = generate_qr(SERVER_URL)
            img = img.resize((260, 260), Image.LANCZOS)
            self._qr_photo = ImageTk.PhotoImage(img)
            self.qr_label.configure(image=self._qr_photo)
        except Exception as e:
            self.qr_label.configure(text=f"QR Error: {e}", fg="red")

    def _on_sens(self, val):
        s = float(val)
        state.sensitivity = s
        self.sv.configure(text=f"{s:.1f}")

    def update_status(self, status: str, count: int):
        self.root.after(0, self._apply_status, status, count)

    def _apply_status(self, status: str, count: int):
        if status == "connected":
            self.dot.configure(fg="#22c55e")
            self.status_lbl.configure(text="Phone connected!")
            self.count_lbl.configure(text=f"{count} device(s)")
        else:
            self.dot.configure(fg="#ef4444")
            self.status_lbl.configure(text="Waiting for phone...")
            self.count_lbl.configure(text="")

    def on_close(self):
        self.root.destroy()
        os._exit(0)

# ─────────────────────────────────────────────────────────────────────────────
# SERVER THREADS
# ─────────────────────────────────────────────────────────────────────────────
def run_flask():
    import logging
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    app.run(host="0.0.0.0", port=HTTP_PORT, threaded=True, use_reloader=False)

def run_websocket():
    async def _main():
        async with ws_serve(handle_phone, "0.0.0.0", WS_PORT):
            await asyncio.Future()
    asyncio.run(_main())

# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(f"AirMouse starting...")
    print(f"  Page : {SERVER_URL}")
    print(f"  WS   : {WS_URL}")

    threading.Thread(target=run_flask,     daemon=True).start()
    threading.Thread(target=run_websocket, daemon=True).start()
    time.sleep(1.0)

    root = tk.Tk()
    gui  = AirMouseGUI(root)
    state.status_callback = gui.update_status

    root.mainloop()
