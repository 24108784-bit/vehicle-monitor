"""Màn hình giám sát (Subscriber). Chạy: python monitor.py [tên] [cổng nhận trực tiếp]"""
import os, socket, sys, threading, time
from common import *
from client_lib import listen

name = sys.argv[1] if len(sys.argv) > 1 else "center"
port = int(sys.argv[2]) if len(sys.argv) > 2 else DIRECT_PORT
cars, events, lock = {}, [], threading.Lock()

def draw():
    print("\033[2J\033[H" + f"=== GIÁM SÁT [{name}] {time.strftime('%H:%M:%S')} ===")
    print(f"{'Xe':8}{'km/h':>7}{'°C':>7}{'Xăng%':>8}{'Lốp psi':>9}{'seq':>6}{'mất':>5}")
    for c, d in sorted(cars.items()):
        print(f"{c:8}{d['speed']:7.1f}{d['temp']:7.1f}{d['fuel']:8.1f}{d['tire']:9.1f}{d['seq']:6.0f}{d['lost']:5.0f}")
    print("\n--- Thông báo ---", *events[-8:], sep="\n")

def log(text):
    with lock:
        events.append(f"{time.strftime('%H:%M:%S')} {text}")
        draw()

def on_message(m):
    if m["type"] == "telemetry":
        with lock:
            old = cars.get(m["car"])
            lost = old["lost"] + max(m["seq"] - old["seq"] - 1, 0) if old else 0
            cars[m["car"]] = {**m, "lost": lost}
            draw()
    elif m["type"] == "alert":
        log(f"[CẢNH BÁO] {m['car']}: {m['text']}")
    else:
        log(f"[HÀNG ĐỢI] {m['from']}: {m['text']}")

def direct_server():
    srv = socket.create_server(("0.0.0.0", port))
    while True:
        conn, _ = srv.accept()
        with conn:
            try:
                conn.settimeout(3)
                m = next(lines(conn))
                log(f"[TRỰC TIẾP] {m['from']}: {m['text']}")
                send(conn, {"ok": True})
            except (OSError, ValueError, KeyError, StopIteration):
                pass

if __name__ == "__main__":
    os.system("")  # bật mã ANSI trên Windows
    threading.Thread(target=direct_server, daemon=True).start()
    listen(name, ["telemetry", "alert"], on_message, log)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
