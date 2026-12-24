"""Trang web giám sát: python web.py  rồi mở http://localhost:8080"""
import json, socket, threading, time, xmlrpc.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from client_lib import listen
from common import *

cars, events, lock = {}, [], threading.Lock()

PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Giám sát ô tô</title>
<style>body{font-family:sans-serif;max-width:800px;margin:auto;padding:16px}
table{width:100%;border-collapse:collapse}th,td{border:1px solid #ccc;padding:8px;text-align:center}
th{background:#0f3057;color:#fff}</style>
<h2>Trung tâm giám sát ô tô</h2><p id="s"></p>
<table><thead><tr><th>Xe<th>km/h<th>°C<th>Xăng %<th>Lốp psi<th>Gói mất<th>Trạng thái</tr></thead><tbody id="t"></tbody></table>
<h3>Gọi hàm từ xa (RPC)</h3>
<table><thead><tr><th>Xe<th>Tốc độ TB (km/h)<th>Lít/100km<th>Phút đi 100 km</tr></thead><tbody id="p"></tbody></table>
<h3>Gửi tin cho xe (hàng đợi bền vững)</h3>
<input id="to" value="CAR01" size="8"> <input id="txt" placeholder="Nội dung"> <button onclick="gui()">Gửi</button> <b id="kq"></b>
<h3>Thông báo</h3><ul id="e"></ul>
<script>
function fill(body, rows){
  body.replaceChildren(...rows.map(v=>{const r=document.createElement('tr'); v.forEach(x=>r.insertCell().textContent=x); return r}));
}
async function gui(){
  const r = await fetch('/send',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({to:to.value,text:txt.value})});
  kq.textContent = (await r.json()).status;
}
async function load(){
  try{
    const d = await (await fetch('/data')).json();
    fill(t, Object.values(d.cars).map(c=>[c.car,c.speed,c.temp,c.fuel,c.tire,c.lost,c.online?'Online':'Offline']));
    fill(p, d.rpc);
    e.replaceChildren(...d.events.map(x=>Object.assign(document.createElement('li'),{textContent:x})));
    s.textContent='Cập nhật lúc '+new Date().toLocaleTimeString();
  }catch{s.textContent='Mất kết nối tới web.py'}
}
setInterval(load,1000); load();
</script>"""

def log(text):
    with lock:
        events.insert(0, f"{time.strftime('%H:%M:%S')} {text}")
        del events[15:]

def on_message(m):
    if m["type"] == "telemetry":
        with lock:
            old = cars.get(m["car"])
            lost = old["lost"] + max(m["seq"] - old["seq"] - 1, 0) if old else 0
            cars[m["car"]] = {**m, "lost": lost, "at": time.time()}
    else:
        label = {"alert": "Publish-Subscribe", "maintenance": "TCP bảo dưỡng", "message": "Hàng đợi"}
        log(f"[{label.get(m['type'], m['type'])}] {m.get('car') or m.get('from')}: {m['text']}")

def direct_server():
    srv = socket.create_server(("0.0.0.0", DIRECT_PORT))
    while True:
        conn, _ = srv.accept()
        with conn:
            try:
                conn.settimeout(3)
                m = next(lines(conn))
                log(f"[Trực tiếp] {m['from']}: {m['text']}")
                send(conn, {"ok": True})
            except (OSError, ValueError, KeyError, StopIteration):
                pass

def rpc_rows(names):
    p = xmlrpc.client.ServerProxy(f"http://{HOST}:{RPC_PORT}")
    rows = []
    for c in names:
        try:
            rows.append([c, p.average_speed(c), p.fuel_consumption(c), p.travel_time(c, 100)])
        except (OSError, xmlrpc.client.Error):
            rows.append([c, "-", "-", "-"])
    return rows

class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if self.path != "/data":
            return self.reply(PAGE, "text/html")
        with lock:
            now = {n: {**c, "online": time.time() - c["at"] < 3} for n, c in sorted(cars.items())}
            ev = list(events)
        self.reply(json.dumps({"cars": now, "events": ev, "rpc": rpc_rows(now)}))

    def do_POST(self):
        if self.path != "/send" or self.headers.get("Content-Type") != "application/json":
            return self.send_error(400)
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            r = request({"type": "queue", "from": "center", "to": d["to"], "text": d["text"]})
            status = "Đã giao" if r["status"] == "delivered" else "Xe offline, đã lưu vào hàng đợi"
        except OSError:
            status = "Server không hoạt động"
        self.reply(json.dumps({"status": status}))

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    threading.Thread(target=direct_server, daemon=True).start()
    listen("center", ["telemetry", "alert", "maintenance"], on_message, log)
    print("Mở http://localhost:8080")
    ThreadingHTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
