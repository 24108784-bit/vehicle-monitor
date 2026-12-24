"""Kiểm thử tự động. Tắt server đang chạy trước khi chạy: python test_scenarios.py"""
import json, os, queue, socket, subprocess, sys, tempfile, time, xmlrpc.client
from common import *
from client_lib import listen

HERE = os.path.dirname(os.path.abspath(__file__))
work = tempfile.mkdtemp()

def start():
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "server.py")], cwd=work, stdout=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection((HOST, TCP_PORT), .2).close()
            return p
        except OSError:
            time.sleep(.1)
    raise RuntimeError("Server không khởi động")

def stop(p):
    p.terminate(); p.wait()

def check(name, ok):
    print(("ĐẠT " if ok else "LỖI ") + name)
    assert ok

def udp(seq, fuel):
    d = dict(car="CAR01", speed=60, temp=90, fuel=fuel, tire=32, seq=seq, dt=60)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(json.dumps(d).encode(), (HOST, UDP_PORT))
    time.sleep(.05)

def subscriber(name):
    q = queue.Queue()
    listen(name, ["alert", "telemetry"], q.put, lambda s: s.startswith("Đã") and q.put({"type": "up"}))
    assert q.get(timeout=5)["type"] == "up"
    return q

def q_msg(to, text):
    return request({"type": "queue", "from": "CAR01", "to": to, "text": text})["status"]

server = start()
try:
    check("TCP: bảo dưỡng có xác nhận", request({"type": "maintenance", "car": "CAR01", "note": "thay dầu"})["ticket"] == 1)
    a, b = subscriber("A"), subscriber("B")
    r = request({"type": "alert", "car": "CAR01", "text": "nóng máy"})
    check("Pub-Sub: cả 2 subscriber nhận cảnh báo", r["subscribers"] == 2 and a.get(timeout=2) == b.get(timeout=2))
    udp(1, 80); udp(2, 78.4)  # 1 km/mẫu; 0,8 L = 1,6% -> 80 L/100km (số giả để kiểm công thức)
    check("Stream: UDP được chuyển tiếp tới monitor", a.get(timeout=2)["seq"] == 1)
    p = xmlrpc.client.ServerProxy(f"http://{HOST}:{RPC_PORT}")
    check("RPC: tốc độ, tiêu thụ, thời gian", (p.average_speed("CAR01"), p.fuel_consumption("CAR01"), p.travel_time("CAR01", 30)) == (60, 80, 30))
    check("Hàng đợi: lưu khi bên nhận offline", q_msg("C", "tin 1") == "stored")
    stop(server)
    try:
        q_msg("C", "tin mất"); failed = False
    except OSError:
        failed = True
    check("TCP: Server tắt thì bên gửi nhận lỗi", failed)
    udp(3, 78)  # gói này mất, bên gửi không hề biết
    server = start()
    c = subscriber("C")
    check("Bền vững: tin còn sau khi Server khởi động lại", c.get(timeout=3)["text"] == "tin 1")
    time.sleep(2)  # chờ A tự kết nối lại
    while not a.empty(): a.get()
    udp(4, 77)
    check("Kết nối lại: subscriber tự nhận tiếp, gói UDP cũ bị mất", a.get(timeout=3)["seq"] == 4)
    print("Tất cả kịch bản đều đạt")
finally:
    stop(server)
