# 🖱️ AirMouse — Phone as Wireless Mouse

Turn your smartphone into a wireless mouse — just scan a QR code. No app install needed.

---

## 🚀 How to Start

1. **Double-click** `START AirMouse.bat`
2. A window appears showing a **QR code**
3. **Open your phone camera** and scan the QR code
4. Tap **"Enable Motion Sensor"** on your phone
5. **Tilt your phone** to move the cursor!

---

## 📱 Phone Controls

| Action | How |
|--------|-----|
| Move cursor | Tilt phone in any direction |
| Left Click  | Tap **Left Click** button |
| Right Click | Tap **Right Click** button |
| Scroll | Tap **Scroll Up / Down** buttons |
| Pause mouse | Tap the 🔓 lock icon → 🔒 |

---

## ⚙️ Requirements

- **Python 3.8+** installed on PC
- Both PC and phone on the **same WiFi network**
- Phone browser: Chrome (Android) or Safari (iPhone)

---

## 🔧 Manual Start

```bash
pip install flask flask-socketio flask-cors pynput qrcode[pil] Pillow eventlet
python server.py
```

---

## 🛠️ Troubleshooting

| Problem | Fix |
|---------|-----|
| Phone page won't load | Make sure both are on same WiFi |
| Cursor not moving | Tap 🔓 icon to unlock, or allow motion permissions |
| iPhone motion not working | Tap "Enable Motion Sensor" button (required by iOS) |
| QR code error | Firewall may be blocking port 5050 — allow it |

**Windows Firewall:** If the phone can't reach the PC, allow Python through Windows Firewall (it will prompt you automatically).
