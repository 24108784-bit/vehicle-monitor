"""Kết nối dài tới Server, tự kết nối lại khi mất."""
import socket, threading, time
from common import *

def listen(name, topics, on_message, on_status=print):
    def run():
        up = None
        while True:
            try:
                with socket.create_connection((HOST, TCP_PORT), timeout=3) as s:
                    s.settimeout(None)
                    send(s, {"type": "connect", "name": name, "topics": topics})
                    for m in lines(s):
                        if m["type"] == "connected":
                            up = True
                            on_status("Đã kết nối Server")
                            continue
                        on_message(m)
                        if "id" in m:
                            send(s, {"type": "received", "id": m["id"]})
            except OSError:
                pass
            if up is not False:
                on_status("Mất kết nối Server, đang thử lại...")
            up = False
            time.sleep(1)
    threading.Thread(target=run, daemon=True).start()
