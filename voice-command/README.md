# voice-command

**[Báo cáo giai đoạn A ngày 23/12/2026](BAO_CAO_GIAI_DOAN_A.md)** tổng hợp các quyết định, 20 lệnh tiếng Việt, tệp đã thay đổi, kết quả thử thật và phần giữ chỗ DHCP còn chờ quyền quản trị router.

**Cấu hình đang chạy từ 23/12/2026** — Orange Pi thu trực tiếp qua MIC1, nhận tiếng Việt bằng Silero VAD và Zipformer, gửi lệnh tới Mosquitto trên Pi. LogicMachine kết nối tới `192.168.1.36:1883`. Xem [cách vận hành, tắt mic và kiểm tra kết nối](VOICE_VI_SERVICE.md). Phần bên dưới mô tả đường USB serial từ ESP32 và broker trên laptop đã dùng trước đây. Hai dịch vụ có cấu hình riêng.

## Phương án USB serial từ ESP32-S3

ESP32-S3 xuất transcript qua USB serial 115200 baud. Orange Pi nhận từng dòng,
so khớp cả câu rồi gửi MQTT QoS 1, retain=false theo `app/mqtt/client.py`
của smarthome-edge-poc. Pi chạy Python 3.9 trở lên. Mô hình Oído hiện tại
trên S3 nhận tiếng Anh. Có thể thử văn bản tiếng Việt bằng stdin.

## Khi đổi IP laptop chạy Mosquitto

Nếu đã thấy `[INTENT] LIGHT_ON` rồi `[MQTT] Publish failed ... timed out`,
hãy kiểm tra địa chỉ broker trước. Ví dụ ngày 16/12/2026, laptop chạy
Mosquitto ở `192.168.1.35`, Orange Pi ở `192.168.1.36` và dịch vụ trên Pi
vẫn trỏ tới địa chỉ cũ `192.168.1.32`.

1. Trên Windows, chạy `ipconfig` để lấy IPv4 của laptop trên cùng LAN với
   Pi. Chạy `docker ps` để kiểm tra container Mosquitto có chuyển tiếp
   `1883->1883/tcp`. Khi đã chạy Mosquitto, bỏ qua bước chạy broker Python.
2. Trong MQTT configuration của LogicMachine, đặt **Broker IP / Hostname**
   bằng IPv4 của laptop. Với broker thử nghiệm hiện tại, chọn cổng `1883`,
   MQTT `5`, không mã hóa, để trống tài khoản, dùng Client ID riêng
   `smarthome-lm-client`, keep-alive `60` giây rồi nhấn **Save**.
   Chỉ dùng cấu hình này trong LAN thử nghiệm tin cậy.
3. Sửa `MQTT_HOST` trong `voice-command/.env` trên laptop và
   `/root/voice-command/.env` trên Pi thành cùng IP đó. Giữ nguyên cấu hình
   serial. Trên Pi chạy `systemctl restart voice-command`. Không cần cài lại.
4. Để thử mà không điều khiển thiết bị, trên PowerShell chạy lệnh dưới
   đây trước, thay `epic_johnson` bằng tên container trong `docker ps`.

```powershell
docker exec epic_johnson mosquitto_sub -t voice-command/check -v -q 1 -C 1 -R -W 60
```

Trong vòng 60 giây, chạy trên Pi với quyền root. Đoạn này dùng cấu hình
MQTT mà dịch vụ đã nạp, với Client ID riêng để tránh ngắt kết nối đang có.

```bash
cd /root/voice-command
PYTHONPATH=vendor python3 - <<'PY'
import os, subprocess
from pathlib import Path
from bridge import publish
from commands import Command

pid = subprocess.check_output(
    ["systemctl", "show", "voice-command", "-p", "MainPID", "--value"], text=True
).strip()
env = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
os.environ.update(v.decode().split("=", 1) for v in env if v.startswith(b"MQTT_"))
os.environ["MQTT_CLIENT_ID"] = "voice-pi-verify"
publish(Command("voice-command/check", "pi-ok"))
print("PUBACK voice-command/check")
PY
```

Pi phải in `PUBACK voice-command/check` và PowerShell phải hiện
`voice-command/check pi-ok`. Phép thử này xác nhận đường truyền qua broker.
Để kiểm tra đèn, theo dõi `journalctl -u voice-command -f` trong lần ra
lệnh tiếp theo và đối chiếu với trạng thái đèn thực tế.

## Chạy thử trên laptop và cài trên Pi

Chạy các lệnh PowerShell dưới đây từ thư mục chứa `voice-command`. Broker
thử nghiệm dùng Python 3.10 trở lên, bind vào IP LAN của laptop, TCP 1883.
Dùng trong LAN tin cậy vì kết nối MQTT này không mã hóa. Kiểm tra IP bằng
`ipconfig` nếu laptop đổi mạng. Chỉ chạy một broker trên cùng IP và cổng.

```powershell
py -3 -m venv voice-command/.venv
voice-command/.venv/Scripts/python.exe -m pip install amqtt==0.12.2 -r voice-command/requirements.txt
voice-command/.venv/Scripts/python.exe voice-command/laptop_broker.py --init 192.168.1.32
```

Lần đầu `--init` sinh mật khẩu ngẫu nhiên trong `voice-command/.env`.
Giữ file này riêng tư. Những lần sau bỏ `--init 192.168.1.32`. Dùng Ctrl+C
để dừng broker chạy ở terminal. Nếu đã có broker, tự tạo `.env` bằng các dòng
`MQTT_HOST=...`, `MQTT_PORT=1883`, `SERIAL_PORT=/dev/ttyACM0`,
`SERIAL_FORMAT=json` và thêm `MQTT_USERNAME`, `MQTT_PASSWORD` khi cần.

Cắm dây USB dữ liệu từ cổng xuất console S3 vào Pi. Từ PowerShell thứ hai,
sau khi đã xác minh host key của Pi bằng SSH, chạy một lần:

```powershell
py -3 voice-command/deploy.py root@192.168.1.30
```

SSH hỏi mật khẩu trong terminal. Có thể thêm
`--identity "$env:USERPROFILE\.ssh\id_ed25519_orangepi"` nếu Pi đã nhận khóa.
Dùng `--offline scratch/voice-wheels` khi laptop có sẵn hai wheel từ
`pip download -r voice-command/requirements.txt -d scratch/voice-wheels`.

Trình cài chuyển mã, cấu hình và hai thư viện qua SSH. Pi kiểm tra phiên bản
Python, chạy unit test và gửi `orangepi` đến `voice-command/check` trước khi
cài dịch vụ systemd vào `/root/voice-command`. Thư mục hoặc service đã có
sẽ khiến trình cài dừng. Khi bước kiểm tra thất bại, xem đường dẫn staging
in trên terminal và kiểm tra broker, IP, TCP 1883 từ Pi và thông tin đăng nhập.

## Vận hành trên Pi

```bash
ls -l /dev/serial/by-id/
systemctl status voice-command
journalctl -u voice-command -f
```

Dịch vụ ghi nguyên văn câu nhận được vào journal trên Pi trước khi so khớp,
kể cả câu bị bỏ qua. Nội dung này có thể chứa thông tin riêng tư. Kiểm tra
log trước khi chia sẻ. Ví dụ khi nói hai câu liên tiếp:

```text
INFO [TRANSCRIPT] "turn on the life"
INFO [INTENT] Unrecognized, skipped
INFO [TRANSCRIPT] "turn on the light"
INFO [INTENT] LIGHT_ON
INFO [MQTT] PUBACK devices/technical-office-light/toggle 1
```

Trong chế độ console, `[TRANSCRIPT] (empty)` nghĩa là ESP đã trả về câu rỗng.
Pi bỏ qua câu đó. Khi chạy thử không có `--execute`, dòng `[PREVIEW]` cho biết
topic và payload dự kiến. Chỉ `[MQTT] PUBACK` mới xác nhận broker đã nhận lệnh.

Đặt `SERIAL_PORT` trong `/root/voice-command/.env` thành đường dẫn by-id của
bo nếu có, hoặc chọn đúng `/dev/ttyACM0` hay `/dev/ttyUSB0`. Khi đổi broker,
sửa MQTT_HOST, MQTT_PORT và tài khoản trong cùng file. Sau mỗi lần đổi chạy
`systemctl restart voice-command`. Dừng bằng `systemctl disable --now voice-command`.

Mặc định đọc JSON có type=transcript, is_final=true, transcript, confidence
(có thể null), audio_duration_ms, inference_latency_ms và timestamp_ms.
Bỏ qua chẩn đoán, fixture và timestamp lặp trong phiên. Bản ghi heap ở
stage boot đặt lại mốc thời gian. Nếu firmware chỉ in `[TRANSCRIPT] ...`,
chọn `SERIAL_FORMAT=console`. Firmware BOOT `532ae75` in dạng
`[TRANSCRIPT] "turn on the light"`. Giữ BOOT trong khi nói rồi thả để giải mã.
Chế độ này coi mỗi dòng như vậy là câu cuối
và không có timestamp để lọc trùng. Mỗi phiên chỉ đọc một định dạng.
Khi rút USB, chương trình thử mở lại sau 3 giây.

## Câu thử

| Câu nói | Topic | Payload |
| --- | --- | --- |
| Turn on the light | devices/technical-office-light/toggle | 1 |
| Turn off the lights | devices/technical-office-light/toggle | 0 |
| Meeting mode | devices/technical-office-light/mode | 2 |
| Turn on the music | devices/technical-office-music/toggle | 1 |
| Stop music | devices/technical-office-music/toggle | 0 |
| Play jazz | devices/technical-office-music/mode | 1 |

Đèn dùng off/party/meeting/relax/work/break ứng với 0–5. Nhạc dùng
jazz/pop/rock/america's country/ur/christmasfm/alpha/vpop/usuk/energetic
ứng với 1–10. Xem `commands.py` để thêm mẫu câu. Mỗi câu được nhận diện
mở một kết nối MQTT riêng và chờ PUBACK. Khi lỗi, chương trình ghi log và
tiếp tục nhận câu mới. PUBACK xác nhận broker nhận lệnh. Kiểm tra trạng thái
thiết bị trên topic tương ứng kết thúc bằng `/state`.

Thử từ thư mục cài trên Pi, chỉ xem lệnh dự kiến:

```bash
cd /root/voice-command
export PYTHONPATH="$PWD/vendor"
python3 -m unittest -v
echo '{"type":"transcript","transcript":"turn on the light","is_final":true,"confidence":null,"audio_duration_ms":1300,"inference_latency_ms":600,"timestamp_ms":2000}' | python3 bridge.py --port -
```

Khi chạy thủ công, `bridge.py` lấy cấu hình từ biến môi trường và chỉ gửi
khi có `--execute`. Dịch vụ systemd nạp `.env` và tự bật tùy chọn này.

## Theo dõi âm thanh và nhận lệnh đèn

Ở chế độ `console`, dùng `journalctl -u voice-command -f` để xem `[MIC]`, `[TRANSCRIPT]`, `[INTENT]` và `[STATS]`. Dòng `[STATS]` có thể xuất hiện sau kết quả MQTT. Chỉ transcript được đưa vào bộ nhận lệnh. Nhật ký giữ nguyên lời nhận dạng, kể cả khi bỏ qua lệnh.

Với firmware có bộ đệm, thời lượng Audio bao gồm cả phần âm thanh trước và sau khi giữ BOOT. Để so hai cổng USB, đặt mic cùng vị trí, giữ yên trong 20 giây sau mỗi lần cấp nguồn rồi so ba dòng `[MIC] Idle`. RMS là mức tín hiệu sau khi loại DC. Peak và Clipped lần lượt là biên độ đỉnh và số mẫu chạm biên PCM16. Âm thanh phòng và nguồn điện cùng ảnh hưởng phép đo.

Bộ nhận lệnh ưu tiên câu chuẩn. Riêng lệnh bật/tắt đèn tiếng Anh có thêm các biến thể dưới đây. Transcript trong log vẫn giữ nguyên.

| Thành phần | Biến thể được nhận |
| --- | --- |
| Tên đèn | `light`, `lights`, `lite`, `line`, `lines`, `life`, `lives`, `like` |
| Động từ | `turn`, `term`, `tern`, `switch` |
| Trạng thái | `on`, `off`. Chỉ nhận `of` là `off` khi có cả động từ và tên đèn. |

Ví dụ `on the line` và `uh life on` bật đèn. Các câu `turn off the lives`, `turn of life` và `term the line of` tắt đèn. Hệ thống chỉ khớp cả câu, kể cả khi có từ đệm `uh`, `um` hoặc cụm `can you`, `could you` trước động từ. Cụm nói thông thường trùng khớp hoàn toàn như `on the line` cũng có thể bật đèn. Câu phủ định, có cả hai trạng thái, `life of` và `like or` bị bỏ qua. Các biến thể này chỉ áp dụng cho bật/tắt đèn.

## Kiểm tra trên thiết bị ngày 12/12/2026

ESP32-S3 báo phiên bản ứng dụng `532ae75`, ESP-IDF 6.1 và
`[READY] Hold BOOT to record.` qua USB Serial/JTAG. Profile mặc định của
bản mã này là `en-nemo8-greedy`. Console không in hash model đang chạy.
Orange Pi 3 LTS chạy Python 3.9.2, nhận dữ liệu trên `/dev/ttyACM0` qua
đường dẫn by-id, 115200 baud, chế độ `console`. Cả 6 unit test đạt trên Pi.

Trong phiên thử trực tiếp, trình đọc gọi `bridge.process` trên Pi với
chế độ gửi MQTT. Hai lần nhấn BOOT cho các bản ghi sau.

| Transcript ESP | Audio | Decode | Broker laptop |
| --- | ---: | ---: | --- |
| turn on the light | 1640 ms | 2612 ms | PUBACK, client nhận payload 1 |
| light on | 2120 ms | 3305 ms | PUBACK |

Cả hai gửi đến `devices/technical-office-light/toggle`, QoS 1, retain=false.
Một lượt trước đó bị bỏ qua vì câu chưa khớp. Thời gian Decode lấy từ
`[STATS]` của ESP. Trạng thái đèn vật lý chưa được xác minh. Sau phiên thử,
systemd báo `active`, `enabled` và tiến trình đã mở lại đúng cổng USB.
