# Khôi phục Orange Pi 3 LTS

Chạy lệnh từ thư mục gốc `pi3-lts-smarthome-poc` trừ khi có chỉ dẫn khác. Thiết bị gốc chạy Armbian 24.8.4 Bullseye ARM64, kernel `6.6.44-current-sunxi64` và Python 3.9.2. Bộ cài dành cho máy mới cùng cấu hình, dùng riêng cho ứng dụng này. Đọc [báo cáo giai đoạn A](../../voice-command/BAO_CAO_GIAI_DOAN_A.md) để xem các quyết định và giới hạn.

## 1. Kiểm tra Pi đang chạy

Với Pi đã triển khai, chỉ cần sao chép repo vào một thư mục riêng rồi kiểm tra. Các lệnh dưới đây không bật mic, phát lệnh, thay mạng hay khởi động lại dịch vụ.

```bash
sha256sum -c deploy/pi/installed.sha256
sudo bash deploy/pi/verify.sh
```

Lệnh đầu so sánh mã trong bản clone với tám tệp đã kiểm tra trên Pi ngày 23/12/2026. Lệnh sau kiểm tra trực tiếp tệp đích, giới hạn LAN và trạng thái tự chạy. Xem thêm cột địa chỉ Wi-Fi, kết nối từ LogicMachine và dòng `LISTENING` hoặc `HEALTH` gần nhất. Một kết nối TCP đang mở chưa xác nhận thiết bị đã thực hiện lệnh.

| Nguồn trong repo | Đích trên Pi |
|---|---|
| [Mã ứng dụng](../../voice-command/) gồm `voice_vi.py`, `voice_supervisor.py`, `commands.py`, `test_voice_vi.py` | `/opt/voice-vi/` |
| [opi3_mic.py](../../voice-command/opi3_mic.py) | `/usr/local/sbin/opi3-mic`, root, 0700 |
| [voice-vi.service](../../voice-command/voice-vi.service) | `/etc/systemd/system/voice-vi.service` |
| [voice-vi.conf](../../voice-command/voice-vi.conf) | `/etc/mosquitto/conf.d/voice-vi.conf` |
| [voice-vi.acl](../../voice-command/voice-vi.acl) | `/etc/mosquitto/voice-vi.acl` |
| [voice-lan.conf](voice-lan.conf) | `/etc/systemd/system/mosquitto.service.d/voice-lan.conf` |
| [mode](mode) | Giá trị `mqtt` ghi nhận ở `/etc/voice-vi/mode` trên máy gốc |
| [requirements-arm64.txt](requirements-arm64.txt), [models.sha256](models.sha256) | `/opt/voice-vi/lib/`, `/opt/voice-vi/model/` và `/opt/voice-vi/silero_vad.onnx` |

## 2. Chuẩn bị thư viện và model ở máy có Internet

Dùng Python 3, pip và curl. [prepare.py](prepare.py) tải bốn wheel cho CPython 3.9 Linux ARM64 và hai gói model vào thư mục ngoài repo. Kiểm tra SHA-256 trước khi cài. Trên Windows có thể chạy `py -3 deploy/pi/prepare.py "$env:TEMP\pi-voice-cache"`. Trên Linux dùng lệnh dưới đây.

```bash
python3 deploy/pi/prepare.py "$HOME/pi-voice-cache"
```

Nguồn tải gồm [Zipformer tiếng Việt](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/zipformer-transducer-models.html), [Silero VAD v5.1.2](https://github.com/snakers4/silero-vad/tree/v5.1.2/src/silero_vad/data) và PyPI. Mã SHA-256 của model được tính từ các gói tải về ngày đóng gói. [Model gốc](https://huggingface.co/hynt/Zipformer-30M-RNNT-6000h) ghi CC BY-NC-ND 4.0. Kiểm tra quyền sử dụng nếu dự định thương mại hóa hoặc phân phối.

Chuyển repo và thư mục cache qua kênh tin cậy sang Pi. Chỉ dùng thư mục cache chứa các gói đã kiểm tra. Pi cần có sẵn hệ điều hành và các gói hệ thống ở bước sau. Nếu Pi có Internet, có thể chuẩn bị cache trực tiếp trên Pi.

## 3. Cài lên bo mới

Thực hiện trên máy sạch với Mosquitto mặc định của Debian. Không chạy trên thiết bị đang phục vụ hoặc máy có broker dùng chung. Không cấp IP `192.168.1.36` cho bo mới khi bo cũ vẫn dùng địa chỉ này. Cài các phụ thuộc từ kho có chữ ký phù hợp với bản Debian của máy.

```bash
sudo apt-get update
sudo apt-get install python3 python3-pip alsa-utils i2c-tools bzip2 libgomp1 libatomic1 mosquitto mosquitto-clients network-manager
```

Phiên bản Mosquitto đã dùng trên bo gốc là `2.0.11-1+deb11u2`. Khi kho Bullseye trả 404, kiểm tra kho lưu trữ và chữ ký danh mục trước khi cài. Giữ kiểm tra chữ ký APT. Xác nhận NetworkManager đã quản lý Wi-Fi, ALSA có card `ac200audio` và debugfs có đường DAPM như [guard của công cụ mic](../../voice-command/opi3_mic.py).

```bash
sudo bash deploy/pi/install.sh "$HOME/pi-voice-cache"
sudo journalctl -u voice-vi -n 15 -f -o cat
```

[install.sh](install.sh) kiểm tra bo và kernel, từ chối ghi đè cấu hình đã có, cài thư viện từ cache, tạo tài khoản `voicevi` và chạy thử bằng WAV mẫu. Sau đó script tạo mật khẩu, cài ACL, cấu hình broker, khởi động lại Mosquitto và bật mic ở **PREVIEW**. Chờ `LISTENING ... (PREVIEW)` trước khi nói. Bấm Ctrl+C để thoát xem log. Nếu cài đặt bị ngắt, kiểm tra các tệp đã tạo trước khi thử lại. Script không tự hoàn tác các bước cài dở.

Tệp xác thực do Pi tạo riêng gồm `/etc/mosquitto/voice-vi.passwd`, `/etc/voice-vi/mqtt.secret` và `/root/logicmachine-mqtt.secret`. Bản clone không thể khôi phục mật khẩu gốc. Đặt lại mật khẩu client LogicMachine khi thay Pi. Tắt dịch vụ bằng `sudo systemctl disable --now voice-vi` nếu cần dừng nghe qua các lần khởi động.

## 4. Địa chỉ Wi-Fi và LogicMachine

[network.sh](network.sh) là bước tùy chọn tách riêng. Chỉ áp dụng trên đúng MAC `14:be:2f:c6:55:52` và Wi-Fi `ALHA CCI HOME_5G`. Chạy từ console tại chỗ vì Wi-Fi sẽ kết nối lại. Script sao lưu hồ sơ riêng trong `/root` trước khi đổi. Không sao chép bản sao này vào Git.

```bash
sudo bash deploy/pi/network.sh --apply
```

Pi dùng `192.168.1.36/24`, gateway `192.168.1.1`, DNS `192.168.1.1` và `123.23.23.23`. Với bo thay thế, kiểm tra MAC thực và dải mạng trước khi áp dụng tham số bằng NetworkManager. Nếu đổi subnet, cập nhật cả [giới hạn LAN](voice-lan.conf). Chưa có quyền tạo DHCP Reservation. Khi có quyền, giữ chỗ IP cho MAC đang sử dụng hoặc loại địa chỉ này khỏi dải cấp phát động.

Để quay về DHCP trên hệ thống cài mới, dùng console trên Pi, kiểm tra đúng hồ sơ đang dùng và chạy các lệnh sau. Địa chỉ có thể đổi.

```bash
id=$(nmcli -g GENERAL.CON-UUID device show wlan0)
sudo nmcli connection modify uuid "$id" ipv4.method auto ipv4.addresses "" ipv4.gateway "" ipv4.dns ""
sudo nmcli connection up uuid "$id" ifname wlan0
```

Trên LogicMachine, bật MQTT 5, host `192.168.1.36`, TCP 1883, TLS tắt, tài khoản `logicmachine`, Client ID `smarthome-lm-client` và keep-alive 60 giây. Chỉ dùng trong LAN tin cậy. Lấy mật khẩu trực tiếp từ tệp root trên Pi, tránh gửi qua chat. Đối chiếu bốn topic điều khiển với [bảng lệnh](../../voice-command/BAO_CAO_GIAI_DOAN_A.md). Các script không thay đổi chương trình trên LogicMachine.

## 5. Thử và cho phép điều khiển

Trong PREVIEW, thử “bật đèn phòng kỹ thuật”, “tắt đèn phòng kỹ thuật”, “tắt nhạc” và câu phủ định. Kiểm tra log trước khi chuyển sang MQTT. Muốn chạy lại năm bài kiểm thử với WAV thật, dùng lệnh sau.

```bash
(cd /opt/voice-vi && sudo -u voicevi env VI_MODEL_TEST=1 OPENBLAS_NUM_THREADS=1 python3 -B -m unittest test_voice_vi -v)
```

Chỉ khi sẵn sàng điều khiển thiết bị thật mới áp dụng chế độ đã lưu.

```bash
sudo install -m 0640 -g voicevi deploy/pi/mode /etc/voice-vi/mode
sudo systemctl restart voice-vi
sudo bash deploy/pi/verify.sh
```

Xem [hướng dẫn vận hành](../../voice-command/VOICE_VI_SERVICE.md) để về PREVIEW hoặc đọc log. Không dùng `voice-command/deploy.py` cho dịch vụ này. Đó là trình cài cầu nối USB cũ với `.env` riêng và broker riêng. Trên bo gốc, dịch vụ cũ vẫn tồn tại và dùng bộ từ điển trước khi mở rộng lệnh tắt nhạc.

### Đối chiếu dịch vụ USB cũ

Bản `/root/voice-command/commands.py` ngày 16/12/2026 có SHA-256 `bb75dc10f558c12dbf69c1247f14a949e0498f15cec27cc79db060b0734f9f18`. [Bản vá lưu trữ](legacy-usb-commands.patch) tái tạo đúng phiên bản 270 mẫu từ bản trong repo theo chênh lệch đã đọc trên Pi. Chỉ dùng bản vá trong thư mục tạm nếu cần tái hiện hành vi cũ. Không áp dụng vào bản đang chạy hoặc thư mục làm việc chính.

```bash
folder=$(mktemp -d)
mkdir "$folder/voice-command"
cp voice-command/commands.py "$folder/voice-command/"
git -C "$folder" -c core.autocrlf=false apply "$PWD/deploy/pi/legacy-usb-commands.patch"
sha256sum "$folder/voice-command/commands.py"
```

Xem [hướng dẫn USB](../../voice-command/README.md) và [mẫu biến môi trường](../../voice-command/.env.example). Không sao chép tài khoản của `voice-vi` sang cầu nối này. Khi chuyển sang bo khác cần xác minh lại broker, cổng serial và thông tin đăng nhập trước khi bật `--execute`.
