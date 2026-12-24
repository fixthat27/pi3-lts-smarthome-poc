# pi3-lts-smarthome-poc

Điều khiển đèn và nhạc phòng kỹ thuật bằng tiếng Việt trên Orange Pi 3 LTS. Pi thu từ MIC1 tích hợp, tách câu bằng Silero VAD, chạy Zipformer VI 30M INT8 qua sherpa-onnx và chỉ gửi các lệnh khớp toàn câu tới Mosquitto. LogicMachine nhận lệnh qua LAN. Luồng này chạy độc lập với laptop, Internet và ESP32 sau khi cài đặt.

| Việc cần làm | Tài liệu |
|---|---|
| Xem quyết định, 20 lệnh, 90 mẫu câu, kết quả thử và giới hạn | [Báo cáo giai đoạn A](voice-command/BAO_CAO_GIAI_DOAN_A.md) |
| Khôi phục một Pi mới, kiểm tra bản đang chạy | [Bộ cài và cấu hình Orange Pi](deploy/pi/README.md) |
| Dừng mic, chuyển PREVIEW/MQTT, đọc nhật ký | [Vận hành voice-vi](voice-command/VOICE_VI_SERVICE.md) |
| Tra lỗi AC200, benchmark model và phương án ESP32 làm mic/loa | [Thử nghiệm trên Pi](voice-command/ORANGE_PI_ASR_VI.md) |
| Tra luồng USB serial ESP32-S3 và broker laptop trước đây | [Tài liệu USB](voice-command/README.md) |

## Trạng thái đã xác nhận ngày 23/12/2026

- Pi dùng Wi-Fi tĩnh `192.168.1.36/24`. LogicMachine `192.168.1.253` kết nối MQTT 5 tới `192.168.1.36:1883`. Broker có xác thực và ACL, chưa dùng TLS. Chưa thực hiện DHCP Reservation trên router.
- `voice-vi` và `mosquitto` tự khởi động. Mic sẵn sàng trong khoảng 31–33 giây ở hai lần đo. Người dùng đã xác nhận tắt đèn, tắt nhạc trên thiết bị thật. `PUBACK` chỉ xác nhận broker nhận bản tin.
- **Máy đã triển khai đang ở `mqtt`, nghe liên tục và chưa có từ đánh thức.** Dừng riêng mic bằng `sudo systemctl stop voice-vi`. Bản cài mới mặc định `preview` để thử giọng trước khi điều khiển.
- Công cụ MIC1 kiểm tra model bo và kernel `6.6.44-current-sunxi64` trước khi thao tác I²C. Đọc lại [giới hạn driver](voice-command/ORANGE_PI_ASR_VI.md) khi nâng kernel.

## Kiểm thử mã trên máy phát triển

Dùng Python 3.9 và môi trường riêng. Từ thư mục gốc repo, chạy các lệnh sau trong PowerShell.

```powershell
py -3.9 -m venv .venv
.venv\Scripts\python.exe -m pip install -r voice-command/requirements.txt
.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s voice-command -v
```

Có 13 bài cho cầu nối USB và 5 bài cho tiếng Việt. Một bài cần có model và WAV đi kèm. Xem [cách chạy đủ bộ kiểm thử trên Pi](deploy/pi/README.md). Các kiểm thử dùng MQTT giả lập.

## Phạm vi lưu trữ

Bản đưa vào repo ngày 24/12/2026 gồm mã nguồn `voice-command/` và các tệp cài lại trong `deploy/pi/`. Tám tệp triển khai khớp [SHA-256 ghi nhận trên Pi](deploy/pi/installed.sha256) ngày 23/12. Tệp giới hạn LAN, chế độ và tham số mạng được ghi lại từ cấu hình quan sát cùng ngày. Các script chuẩn bị, cài, kiểm tra và thiết lập mạng được bổ sung khi đóng gói. Chưa chạy thử cài mới trên bo trống.

Repo không lưu mật khẩu, khóa SSH, dữ liệu ghi âm trong phòng, bản sao hồ sơ Wi-Fi, thư viện nhị phân hoặc trọng số model. [Bộ cài](deploy/pi/README.md) hướng dẫn lấy các gói theo phiên bản và tạo mật khẩu riêng. Firmware nằm trong [repo ESP32-S3](https://github.com/fixthat27/esp32_voice_edge_guide).
