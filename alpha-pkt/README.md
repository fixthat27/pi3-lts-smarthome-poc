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

## Hiểu câu tiếng Việt bằng Multilingual E5 Small

Khi bộ xử lý cũ từ chối câu, E5 so sánh nghĩa với các nhóm câu mẫu ngay trên CPU của Pi. Bộ kiểm tra đối chiếu vị trí đèn, hướng điều chỉnh và độ chênh lệch giữa hai dự đoán tốt nhất. E5 hỗ trợ bật tắt một đèn, phát và tạm dừng nhạc, thay đổi âm lượng 5 đơn vị và hỏi trạng thái. Ví dụ “Nhạc đang lấn át cuộc nói chuyện” có thể giảm âm lượng ngay trong chế độ live. Hội thoại thông thường cũng có thể kích hoạt nhầm. Nên thử ở preview trước.

### Cài thêm sau khi đã cài Alpha PKT

Chạy bằng tài khoản quản trị trên Armbian ARM64 có Python 3.9, pip, curl và NumPy 1.26.4 trong lib. Nếu Pi không có Internet, tải hai tệp model và wheel tương ứng trên máy khác rồi chuyển sang Pi.

Nguồn [Multilingual E5 Small](https://huggingface.co/intfloat/multilingual-e5-small) và [bản ONNX của Xenova](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78).

```bash
set -eu
cd /opt/alpha-pkt
mkdir -p e5
url=https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78
curl -fL "$url/onnx/model_quantized.onnx" -o e5/model_quantized.onnx
curl -fL "$url/tokenizer.json" -o e5/tokenizer.json
sha256sum -c <<'HASHES'
f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193  e5/model_quantized.onnx
0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39  e5/tokenizer.json
HASHES
python3 -m pip install --only-binary=:all: --no-deps --target e5 onnxruntime==1.16.3 tokenizers==0.15.2
PYTHONPATH=lib python3 -B -c 'from semantic import Model; m=Model(); m.np.save(m.cache_path,m.mat)'
chmod -R a+rX,go-w e5
runuser -u voicevi -- python3 -IB test_e5.py
systemctl restart alpha-pkt
journalctl -u alpha-pkt -n 15 --no-pager
```

Kiểm tra nhật ký có `E5 ready` và `LISTENING`. Nếu model thiếu hoặc không nạp được, dịch vụ vẫn dùng bộ xử lý cũ. Để ngừng dùng E5, đổi tên thư mục e5 rồi khởi động lại dịch vụ. Khi đổi nhóm mẫu, tên tệp vector tự thay đổi. Chạy lại lệnh tạo vector để giảm thời gian khởi động. Bộ kiểm thử chỉ lập kế hoạch, không gửi lệnh đến thiết bị.

## Nâng cấp v2 — Tối ưu độ trễ & Xử lý 4 tầng (`METRICS_AND_LOGS.md`)

- **Phản hồi nhanh & chế độ im lặng:** Giảm ngưỡng Silero VAD (`threshold=0.48`, `min_silence_duration=0.30s`), Zipformer `greedy_search` 3 luồng CPU, đặt `/etc/alpha-pkt/jack-level = 0` khi không cần phát loa, và gửi lệnh LogicMachine bất đồng bộ trên luồng riêng (lệnh mới ghi đè lệnh chờ chưa kịp gửi).
- **Tier 0 (`language.py`):** Chuẩn hóa lỗi nghe nhầm dấu ASR, hỗ trợ số tắt tiếng Việt (`21..99`, `hai không`..`chín không`), phiên âm 10 danh sách nhạc, mở rộng đối tượng (*"thêm phòng Lab nữa"*), chỉnh tương đối (*"hơi tối"*, *"hơi chói"*), hoàn tác (*"quay lại như cũ"*), và ngữ cảnh `120s`.
- **Tier 0.5 (`habit.py`, `taste.py`, `music_chat.py`):** Học thói quen cảnh/đèn theo khung giờ (`habits.json`) và contextual bandit gợi ý nhạc theo ngữ cảnh.
- **Tier 1 (`semantic.py`):** Mở rộng E5 lên 25 lớp ý định, cache vector theo hash + LRU 64 câu, lọc ngữ cảnh hội thoại để tránh kích hoạt nhầm cảnh.
- **Tier 2 (`cloud_planner.py`):** Fallback tùy chọn (mặc định tắt cho tới khi cấu hình `/etc/alpha-pkt/cloud.json`), chỉ chạy khi Tier 0–1 bỏ qua và câu `>= 5` từ có ngữ cảnh thiết bị, validate JSON chặt với `pkt.json`.

Xem thông số đo đạc chi tiết và log kiểm chứng tại [METRICS_AND_LOGS.md](METRICS_AND_LOGS.md).

```sh
python -X utf8 -B alpha-pkt/test_music.py
python -X utf8 -B alpha-pkt/test_chat.py
python -X utf8 -B alpha-pkt/test_live_fix.py
```
