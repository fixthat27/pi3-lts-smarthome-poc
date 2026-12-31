# Thông số kỹ thuật & Nhật ký hiệu năng Alpha Voice PKT (v2)

Báo cáo tổng hợp thông số vận hành, cấu hình tối ưu độ trễ và log thực tế trên **Orange Pi 3 LTS** (đã ẩn địa chỉ mạng nội bộ và dữ liệu cá nhân).

## 1. Phần cứng & Môi trường thực thi

| Hạng mục | Cấu hình |
|---|---|
| Bo mạch | Orange Pi 3 LTS V1.4 (Allwinner H6, 4 nhân ARM Cortex-A53 64-bit) |
| Bộ nhớ | RAM `1923 MB`, Swap `961 MB`, microSD `32 GB` |
| Hệ điều hành | Armbian 24.8.4 (Debian 11.11 Bullseye), Kernel `6.6.44-current-sunxi64` |
| Âm thanh | Codec AC200 tích hợp (`hw:ac200audio,0`) |
| Dịch vụ | `alpha-pkt.service` (`ProtectSystem=strict`, `ReadWritePaths=/run /var/lib/alpha-pkt`) |

## 2. Cấu hình 4 tầng xử lý & tham số tối ưu

| Thành phần | Thông số / Cơ chế | Mục tiêu |
|---|---|---|
| Silero VAD (`voice_vi.py`) | `threshold=0.48`, `min_speech_duration=0.14s`, `min_silence_duration=0.30s`, pre-roll `300 ms`, post-roll `150 ms` | Bắt trọn âm đầu câu ngắn (*"bật đèn"*, *"tắt điện"*) và cắt trễ cuối câu |
| Zipformer VI (`voice_vi.py`) | `greedy_search`, `num_threads=3` | Tối ưu CPU trên 4 nhân Cortex-A53 |
| Tier 0 (`language.py`) | Chuẩn hóa lỗi dấu ASR, số tắt tiếng Việt (`21..99`, `hai không`..`chín không`), đổi ý (`thôi ...`), nối tiếp mở rộng khu vực (`thêm ... nữa`), hoàn tác (`quay lại như cũ`), cửa sổ ngữ cảnh `120s` | Phản ứng `~1 ms` không cần AI |
| Tier 0.5 (`habit.py`, `taste.py`, `music_chat.py`) | Học thói quen cảnh/đèn theo khung giờ + contextual bandit 10 playlist | Tự chọn theo giờ & ngữ cảnh phòng |
| Tier 1 (`semantic.py`) | Multilingual E5 Small ONNX (`118 MB`), 25 lớp ý định, cache vector theo hash + LRU 64 câu | Xử lý câu tự nhiên nội bộ (~50 ms), siết ngưỡng tránh kích hoạt nhầm cảnh |
| Tier 2 (`cloud_planner.py`) | Fallback tùy chọn qua `/etc/alpha-pkt/cloud.json`, chỉ nhận câu `>= 5` từ có từ khóa thiết bị khi Tier 0–1 bỏ qua, timeout `2.5s`, kiểm tra JSON chặt với `pkt.json` | Lệnh đơn giản không bao giờ gọi Cloud |
| Giao tiếp LM (`client.py`) | Gửi bất đồng bộ trên luồng riêng (`_sender_loop`), lệnh mới ghi đè lệnh chờ chưa gửi; `jack-level=0` bỏ qua TTS/aplay | Không chặn micro khi Trivum/LM xử lý chậm |

## 3. Đo đạc độ trễ thực tế từ nhật ký vận hành

| Tác vụ | Thời gian nhận dạng + lập lệnh (Pi) | Thời gian xác nhận LM/Trivum |
|---|---:|---:|
| Bật / tắt toàn bộ 14 lộ đèn | `221–345 ms` | `320–452 ms` |
| Bật / tắt 1 lộ đèn đơn lẻ | `286–381 ms` | `44–61 ms` |
| Chuyển cảnh (`Nghỉ trưa`, `Thư giãn`, `Làm việc`) | `345–439 ms` | `49–57 ms` |
| Điều chỉnh âm lượng (`Âm lượng`) | `219–502 ms` | `41–65 ms` |
| Dừng phát nhạc | `197 ms` | `49 ms` |
| Chuyển bài / lùi bài (`STEP`) | `235–451 ms` | `72–88 ms` *(hoặc ~1,4s khi Trivum tải chậm, chạy bất đồng bộ)* |
| Chỉnh sáng tương đối 7 nhóm dimmer (`HƠI TỐI`) | `360 ms` | `192 ms` |
| Fallback ngữ nghĩa E5 | `457–532 ms` | `61–72 ms` |

## 4. Trích đoạn log vận hành sạch & Kiểm thử

```text
INFO E5 ready
INFO ASR mode: greedy_search
INFO LISTENING Silero VAD + Zipformer VI (PKT)
INFO PKT 321 ms ['Bàn họp', ..., 'Rọi tranh bàn trà'] (TẮT ĐÈN)
INFO PKT OK 326ms [('Bàn họp', False), ...]
INFO PKT 345 ms ['Bàn họp', ..., 'Rọi tranh bàn trà'] (BẬT ĐÈN)
INFO PKT OK 320ms [('Bàn họp', True), ...]
INFO PKT 481 ms ['Âm lượng'] (MƯỜI LĂM PHẦN TRĂM)
INFO PKT OK 47ms [('Âm lượng', 15)]
INFO PKT 256 ms ['Chuyển bài'] (CHUYẾN BAY TIẾP)
INFO PKT OK 81ms [('Chuyển bài', 1)]
INFO PKT 385 ms ['Nghỉ trưa'] (ĐI NGỦ THÔI)
INFO PKT OK 56ms [('Nghỉ trưa', 5)]
INFO PKT 381 ms ['Làm việc'] (CHẾ ĐỘ LÀM VIỆC)
INFO PKT OK 51ms [('Làm việc', 4)]
```

### Kết quả kiểm thử tự động
- `python -X utf8 -B alpha-pkt/test.py` → `PASS 106 checks | plan 608 | no bus writes`
- `python -X utf8 -B alpha-pkt/test_music.py` → `PASS` (contextual bandit + tích hợp mô phỏng)
- `python -X utf8 -B alpha-pkt/test_chat.py` → `PASS` (hội thoại chọn nhạc + từ chối + hết hạn)
- `python -X utf8 -B alpha-pkt/test_live_fix.py` → `PASS` (fuzzy ASR, ngữ cảnh đa lượt + hoàn tác, học thói quen, cổng lọc Cloud, async latest-wins)
