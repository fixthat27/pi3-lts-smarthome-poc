# Alpha Voice PKT trên Orange Pi 3 LTS

Pi nhận giọng tiếng Việt qua micro AC200, xử lý câu trên bo, gửi yêu cầu có xác thực tới LogicMachine và phát phản hồi qua jack 3,5 mm. Sau khi ghép nối, Pi chạy độc lập với máy cài đặt. [Hướng dẫn sử dụng](Huong-dan.md) có câu mẫu, cách chỉnh âm lượng riêng và cách quay lại dịch vụ cũ.

## Thử trên máy tính

Từ thư mục gốc repo, chạy với Python 3.9 trở lên. Hai lệnh này không cần mic, không kết nối tới LogicMachine và không bật tắt thiết bị.

```sh
python -X utf8 -B alpha-pkt/test.py
python -X utf8 -B alpha-pkt/test_speaker.py
```

| Thành phần | Vai trò |
|---|---|
| `voice_supervisor.py`, `voice_vi.py` | Thu âm, phát hiện giọng, giải mã câu, bỏ qua tiếng loa khi trả lời |
| `language.py`, `pkt.json` | Tách ý định, giá trị, ngoại lệ và lưu đối tượng gần nhất trong 25 giây |
| `client.py`, `pkt.lua` | Trao đổi trực tiếp với LogicMachine và giới hạn địa chỉ nhóm được phép |
| `speaker.py`, `make_voice.py` | Chọn và phát các đoạn giọng Việt được tạo sẵn |
| `connect.py`, `bridge.py`, `install.sh` | Công cụ triển khai riêng cho môi trường TechnicalOffice |

## Chuẩn bị Pi

Đây là bản nâng cấp cho [nền voice-vi](../deploy/pi/README.md) trên Armbian Bullseye. Cần người dùng `voicevi`, nhóm `audio`, `aplay`, `amixer`, `/usr/local/sbin/opi3-mic`, thư viện và mô hình trong `/opt/voice-vi`. Không chạy lại bộ cài MQTT trên Pi đang dùng Alpha Voice. Sao lưu cấu hình Pi và LogicMachine trước khi thay đổi.

Để tạo lại bộ giọng, chạy các lệnh sau trong thư mục `alpha-pkt` trên Pi đã có nền voice-vi. Nếu thư mục mô hình đã tồn tại, kiểm tra bản hiện có trước khi giải nén.

```bash
set -e
model=vits-piper-vi_VN-vais1000-medium-int8.tar.bz2
curl -fL "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/$model" -o "$model"
echo "60e8b82a27cfb9bfa527f5789f0879d02ec73a7397659973b937c823c326d5dd  $model" | sha256sum -c -
sudo install -d -m755 /opt/alpha-voice-vais /opt/alpha-pkt/speech
sudo tar -xjf "$model" --strip-components=1 --no-same-owner -C /opt/alpha-voice-vais
mkdir -p speech
python3 -IB make_voice.py speech
sudo install -m644 speech/*.pcm /opt/alpha-pkt/speech/
python3 -IB test_speaker.py --audio
```

## Ghép nối và kiểm tra

1. Trong bản làm việc riêng, thay các IP tài liệu `192.0.2.253` (LM), `192.0.2.254` (trivum), `192.0.2.36` (Wi-Fi Pi) và `192.0.2.213` (Ethernet Pi) trong các tệp Python, Lua, shell và systemd. Kiểm tra địa chỉ nhóm, DPT, phản hồi, vùng loa và giá trị cảnh trên đúng dự án. `pkt.json` và danh sách cho phép trong `pkt.lua` phải đồng bộ.
2. Trên LM, kiểm tra script resident `Alpha Voice PKT 608 v1`, sleep 0. Bản này kiểm tra ID 218 và SHA-256 nội dung script trước khi ghi khóa. Nếu cài trên máy khác, dùng ID được LM cấp và cập nhật `bridge.py` tương ứng. Không ghi đè script khác. Cần API LM5-MCP-PA có quyền thực thi và cấu hình cục bộ ngoài repo. Chỉ dùng mạng tin cậy.
3. Trên laptop, cấu hình `ALPHA_PI_HOST` là địa chỉ Pi, `ALPHA_LM_CERT_SHA256` là SHA-256 của chứng chỉ DER đã xác minh, dạng hex không dấu hai chấm. Tạo `session/known_hosts` chứa khóa công khai SSH đã xác minh của Pi dưới bí danh `alpha-pi-pkt`. Trình cài dùng OpenSSH, tài khoản root của Pi và mục TechnicalOffice trong `~/Documents/LM5-MCP-PA/danh-sach-lm.json`.
4. Chạy `python -X utf8 connect.py` trong thư mục này khi sẵn sàng cài. Sau khi xác minh đúng máy và bản cấu hình, tạo tệp rỗng `READY` tại đây để bắt đầu truyền gói. **Lần cài sẽ đổi khóa ghép nối**, dừng dịch vụ cũ và khởi động Alpha Voice ở chế độ `preview`. Xóa tệp READY cục bộ sau khi cài. Nếu bị gián đoạn giữa hai lần ghi khóa, cần ghép nối lại.
5. Kiểm tra `journalctl -u alpha-pkt -f -o cat` và nói thử. Chỉ sau khi đối chiếu trạng thái, chạy `echo live | sudo tee /etc/alpha-pkt/mode` để cho phép ghi. Ở chế độ này Pi luôn nghe và thực hiện ngay cả lệnh toàn phòng. Câu nói có thể bị nhận nhầm.

`activate-jack.sh` chỉ dùng cho nâng cấp từ đúng bản trước jack có mã băm khớp. Bỏ qua khi cài mới. Bộ cài công khai đã tách thông tin riêng và chưa được thử cài trên bo trống. Không có khóa ghép nối, thông tin đăng nhập, âm thanh phòng hay trọng số mô hình trong repo.
