"""Trung tâm giám sát: TCP, UDP, RPC, hàng đợi bền vững, Publish-Subscribe."""
import json, socket, socketserver, sqlite3, threading, time
from xmlrpc.server import SimpleXMLRPCServer
from common import *

TANK_LITERS = 50
lock = threading.RLock()
online = {}    # tên -> (socket, tập chủ đề)
history = {}   # mã xe -> các mẫu cảm biến
warned = set()
db = sqlite3.connect("monitor.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY AUTOINCREMENT, dest TEXT, body TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS maintenance(id INTEGER PRIMARY KEY, car TEXT, note TEXT, at TEXT)")

def push(name, msg):
    try:
        send(online[name][0], msg)
        return True
    except (OSError, KeyError):
        online.pop(name, None)
        return False

def publish(topic, msg):
    with lock:
        return sum(push(n, msg) for n, (_, t) in list(online.items()) if topic in t)

def alert(car, text):
    print(f"[CẢNH BÁO] {car}: {text}")
    return publish("alert", {"type": "alert", "car": car, "text": text})

class TCPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        sock, name = self.request, None
        try:
            for m in lines(sock):
                kind = m["type"]
                if kind == "maintenance":
                    with lock:
                        cur = db.execute("INSERT INTO maintenance(car,note,at) VALUES(?,?,?)",
                                         (m["car"], m["note"], time.ctime()))
                        db.commit()
                    print(f"[BẢO DƯỠNG] {m['car']}: {m['note']}")
                    publish("maintenance", {"type": "maintenance", "car": m["car"], "text": m["note"]})
                    send(sock, {"type": "ack", "ticket": cur.lastrowid})
                elif kind == "queue":
                    with lock:  # lưu xuống đĩa trước, sau đó mới thử giao
                        body = {"type": "message", "from": m["from"], "text": m["text"]}
                        mid = db.execute("INSERT INTO queue(dest,body) VALUES(?,?)",
                                         (m["to"], json.dumps(body))).lastrowid
                        db.commit()
                        sent = m["to"] in online and push(m["to"], {**body, "id": mid})
                    send(sock, {"type": "ack", "status": "delivered" if sent else "stored"})
                elif kind == "alert":
                    send(sock, {"type": "ack", "subscribers": alert(m["car"], m["text"])})
                elif kind == "connect":  # kết nối dài: đăng ký + nhận tin tồn
                    name = m["name"]
                    with lock:
                        online[name] = (sock, set(m["topics"]))
                        send(sock, {"type": "connected"})
                        for mid, body in db.execute("SELECT id,body FROM queue WHERE dest=? ORDER BY id", (name,)).fetchall():
                            push(name, {**json.loads(body), "id": mid})
                    print(f"[ONLINE] {name} {m['topics']}")
                elif kind == "received":  # chỉ xóa khi bên nhận đã xác nhận
                    with lock:
                        db.execute("DELETE FROM queue WHERE id=?", (m["id"],))
                        db.commit()
        except (OSError, ValueError, KeyError):
            pass
        finally:
            with lock:
                if name and online.get(name, (None,))[0] is sock:
                    del online[name]
                    print(f"[OFFLINE] {name}")

class UDPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            d = json.loads(self.request[0])
            car = d["car"]
            checks = {"nhiệt độ động cơ cao": d["temp"] > 105,
                      "sắp hết nhiên liệu": d["fuel"] < 10,
                      "áp suất lốp thấp": d["tire"] < 28}
        except (ValueError, KeyError, TypeError):
            return
        with lock:
            history.setdefault(car, []).append(d)
            del history[car][:-300]
            publish("telemetry", {"type": "telemetry", **d})
            for text, bad in checks.items():
                if bad and (car, text) not in warned:
                    warned.add((car, text))
                    alert(car, text)
                elif not bad:
                    warned.discard((car, text))

# ---- Các thủ tục gọi từ xa ----
def samples(car):
    with lock:
        data = list(history.get(car, []))
    if not data:
        raise ValueError(f"Chưa có dữ liệu của {car}")
    return data

def average_speed(car):
    data = samples(car)
    return round(sum(d["speed"] for d in data) / len(data), 1)

def fuel_consumption(car):
    """Lít/100 km, tính từ mức nhiên liệu giảm và quãng đường đã đi."""
    data = samples(car)
    km = sum(d["speed"] * d["dt"] / 3600 for d in data[1:])
    used = max(data[0]["fuel"] - data[-1]["fuel"], 0) / 100 * TANK_LITERS
    return round(used / km * 100, 2) if km else 0.0

def travel_time(car, distance_km):
    """Số phút dự kiến theo tốc độ trung bình."""
    v = average_speed(car)
    if v <= 0 or distance_km < 0:
        raise ValueError("Không ước tính được")
    return round(distance_km / v * 60, 1)

class TCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True

if __name__ == "__main__":
    tcp = TCPServer(("0.0.0.0", TCP_PORT), TCPHandler)
    udp = socketserver.UDPServer(("0.0.0.0", UDP_PORT), UDPHandler)
    rpc = SimpleXMLRPCServer(("0.0.0.0", RPC_PORT), logRequests=False)
    for f in (average_speed, fuel_consumption, travel_time):
        rpc.register_function(f)
    for s in (tcp, udp):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print(f"Server chạy: TCP {TCP_PORT}, UDP {UDP_PORT}, RPC {RPC_PORT}")
    try:
        rpc.serve_forever()
    except KeyboardInterrupt:
        print("Đã dừng")
