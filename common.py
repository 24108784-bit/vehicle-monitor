"""Cấu hình và giao thức chung: mỗi thông điệp TCP là 1 dòng JSON."""
import json, os, socket, sys

HOST = os.getenv("SERVER_HOST", "127.0.0.1")
TCP_PORT, UDP_PORT, RPC_PORT, DIRECT_PORT = 9000, 9001, 9002, 9100

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

def send(sock, msg):
    sock.sendall((json.dumps(msg, ensure_ascii=False) + "\n").encode())

def lines(sock):
    with sock.makefile("r", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)

def request(msg, port=TCP_PORT, host=None):
    """Gửi 1 yêu cầu TCP và chờ 1 phản hồi."""
    with socket.create_connection((host or HOST, port), timeout=3) as s:
        send(s, msg)
        return next(lines(s))
