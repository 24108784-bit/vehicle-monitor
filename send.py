"""Trung tâm gửi tin cho xe: python send.py CAR01 "Mời đưa xe đi bảo dưỡng" """
import sys
from common import request

if len(sys.argv) < 3:
    sys.exit(__doc__)
print(request({"type": "queue", "from": "center", "to": sys.argv[1], "text": " ".join(sys.argv[2:])})["status"])
