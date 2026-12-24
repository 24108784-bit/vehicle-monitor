# Mô phỏng trao đổi thông tin giữa ô tô và trung tâm giám sát

Yêu cầu Python 3.8+, không cần thư viện ngoài.

## Chạy (mỗi lệnh một cửa sổ terminal)
```bash
python server.py
python monitor.py center 9100
python monitor.py police 9101   # subscriber thứ hai
python car.py CAR01
python car.py CAR02
```
Chạy khác máy: đặt biến môi trường `SERVER_HOST` (và `MONITOR_HOST` cho lệnh `direct`), mở cổng 9000, 9001, 9002, 9100.

Giao diện web: `python web.py` (hoặc bấm đúp `chay_web.bat`), mở http://localhost:8080. `web.py` dùng tên `center` và cổng 9100 nên không chạy cùng `monitor.py center`.

## Kiến trúc
| Cơ chế | Giao thức / cổng | Đặc điểm |
|---|---|---|
| Bảo dưỡng + xác nhận | TCP 9000 | Tin cậy, có phản hồi |
| Cảm biến (dòng dữ liệu) | UDP 9001 | 1 gói/giây, có số thứ tự để đếm gói mất |
| RPC | XML-RPC 9002 | `average_speed`, `fuel_consumption`, `travel_time` |
| Tạm thời, trực tiếp | TCP 9100 (xe → monitor) | Bên nhận tắt thì gửi thất bại |
| Bền vững | Hàng đợi SQLite trên Server | Xóa sau khi bên nhận xác nhận (at-least-once) |
| Publish–Subscribe | Chủ đề `alert`, `telemetry` | Chỉ subscriber đang online nhận được |

## Kịch bản demo
1. Xe: `bd thay dầu`, `rpc 100`, `warn va chạm` (cả hai monitor cùng nhận).
2. Tắt monitor `center`, trên xe gõ `direct xin chào` → báo lỗi. Gõ `queue center xin chào` → `stored`. Mở lại monitor → nhận được tin.
3. Tắt xe CAR01, chạy `python send.py CAR01 "Mời đi bảo dưỡng"`, mở lại xe → nhận tin.
4. Tắt Server rồi mở lại: xe và monitor tự kết nối lại; cột `mất` tăng theo số gói UDP bị mất.

Kiểm thử tự động (tắt Server trước): `python test_scenarios.py`

## So sánh
| Cơ chế | Ưu điểm | Hạn chế | Phù hợp |
|---|---|---|---|
| TCP | Tin cậy, đúng thứ tự | Tốn chi phí kết nối | Bảo dưỡng |
| UDP | Nhẹ, độ trễ thấp | Có thể mất, sai thứ tự | Cảm biến |
| RPC | Gọi như hàm cục bộ | Đồng bộ, phụ thuộc Server | Tính toán từ xa |
| Trực tiếp | Đơn giản, không qua trung gian | Hai bên phải cùng chạy | Trao đổi tức thời |
| Hàng đợi | Không cần cùng online | Cần lưu trữ, có thể lặp tin | Thông báo quan trọng |
| Pub–Sub | Tách bên gửi và bên nhận | Bản này không lưu cho subscriber offline | Cảnh báo |

## Giới hạn
Lịch sử cảm biến nằm trong bộ nhớ nên mất khi Server tắt. Chưa có xác thực và mã hóa, chỉ dùng để học tập.
