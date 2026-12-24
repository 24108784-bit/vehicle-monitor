"""Ô tô (Client). Chạy: python car.py CAR01"""
import json, random, socket, sys, threading, time, xmlrpc.client
from common import *
from client_lib import listen

SIM_DT = 60  # mỗi mẫu (1 giây thật) mô phỏng 60 giây lái xe
HELP = """Lệnh:
  bd <nội dung>        yêu cầu bảo dưỡng (TCP)
  rpc <số km>          gọi các hàm từ xa
  direct <tin>         gửi trực tiếp tới monitor (tạm thời)
  queue <tên> <tin>    gửi qua hàng đợi (bền vững)
  warn <tin>           phát cảnh báo (Publish-Subscribe)
  stream               bật/tắt truyền cảm biến (UDP)
  quit"""

def sensor(car, state):
    state["speed"] = min(110, max(20, state["speed"] + random.uniform(-6, 6)))
    state["temp"] = min(112, max(75, state["temp"] + random.uniform(-2, 2.3)))
    state["fuel"] = max(0, state["fuel"] - state["speed"] * SIM_DT / 3600 * 8 / 100 / 50 * 100)
    state["tire"] = min(35, max(26, state["tire"] + random.uniform(-.3, .25)))
    state["seq"] += 1
    return {"car": car, "dt": SIM_DT, **{k: round(v, 2) for k, v in state.items()}}

def main():
    car = sys.argv[1] if len(sys.argv) > 1 else "CAR01"
    state = {"speed": 60, "temp": 90, "fuel": 80, "tire": 32, "seq": 0}
    streaming = threading.Event()
    streaming.set()

    def stream():
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        while True:
            streaming.wait()
            try:
                udp.sendto(json.dumps(sensor(car, state)).encode(), (HOST, UDP_PORT))
            except OSError:
                pass
            time.sleep(1)

    threading.Thread(target=stream, daemon=True).start()
    listen(car, [], lambda m: print(f"\n[TIN tới] {m['from']}: {m['text']}"))
    print(f"Xe {car} đang truyền dữ liệu.\n{HELP}")
    while True:
        try:
            cmd, _, arg = input("> ").strip().partition(" ")
            if cmd == "bd":
                r = request({"type": "maintenance", "car": car, "note": arg})
                print(f"Server xác nhận, mã phiếu #{r['ticket']}")
            elif cmd == "rpc":
                p = xmlrpc.client.ServerProxy(f"http://{HOST}:{RPC_PORT}")
                print(f"Tốc độ TB: {p.average_speed(car)} km/h")
                print(f"Tiêu thụ: {p.fuel_consumption(car)} L/100km")
                print(f"Thời gian đi {arg} km: {p.travel_time(car, float(arg))} phút")
            elif cmd == "direct":
                request({"from": car, "text": arg}, port=DIRECT_PORT, host=os.getenv("MONITOR_HOST", "127.0.0.1"))
                print("Bên nhận đã nhận")
            elif cmd == "queue":
                to, _, text = arg.partition(" ")
                print(request({"type": "queue", "from": car, "to": to, "text": text})["status"])
            elif cmd == "warn":
                r = request({"type": "alert", "car": car, "text": arg})
                print(f"Đã gửi tới {r['subscribers']} subscriber")
            elif cmd == "stream":
                streaming.clear() if streaming.is_set() else streaming.set()
                print("Đang truyền" if streaming.is_set() else "Đã tạm dừng")
            elif cmd == "quit":
                break
            elif cmd:
                print(HELP)
        except (KeyboardInterrupt, EOFError):
            break
        except (OSError, StopIteration):
            print("Lỗi: bên nhận không hoạt động")
        except (ValueError, xmlrpc.client.Fault) as e:
            print("Lỗi:", getattr(e, "faultString", e))

if __name__ == "__main__":
    import os
    main()
