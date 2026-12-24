# Vận hành giọng nói tiếng Việt trên Orange Pi 3 LTS

Xem [báo cáo giai đoạn A](BAO_CAO_GIAI_DOAN_A.md) để tra đủ 20 lệnh, 90 mẫu câu được hỗ trợ theo nhóm, vị trí tệp trên Pi và các thay đổi từ đường USB cũ.

Ngày 23/12/2026, Pi đã tự khởi động `mosquitto.service` và `voice-vi.service`. Chế độ đang dùng là `mqtt`. Mic tích hợp nghe liên tục, chưa có từ đánh thức. Người khác hoặc loa phát đúng câu lệnh cũng có thể điều khiển thiết bị. Nói từng câu ngắn và chừa khoảng một giây yên lặng giữa các câu.

## Kiểm tra và tạm dừng

Chạy trong terminal trên Pi. Dòng `LISTENING` cho biết model đã nạp và luồng mic đã có mẫu. Dòng `HEALTH` xuất hiện khoảng mỗi phút. Nhấn Ctrl+C để thoát xem log.

```bash
systemctl is-enabled voice-vi mosquitto
systemctl is-active voice-vi mosquitto
cat /etc/voice-vi/mode
sudo ss -tn state established sport = :1883
sudo journalctl -u voice-vi -f -o cat
```

| Việc cần làm | Lệnh |
|---|---|
| Tắt mic ngay, giữ broker chạy | `sudo systemctl stop voice-vi` |
| Mở lại mic | `sudo systemctl start voice-vi` |
| Tắt mic cả sau lần cấp điện tiếp theo | `sudo systemctl disable --now voice-vi` |
| Khôi phục tự chạy | `sudo systemctl enable --now voice-vi` |
| Xem các lần kết nối của LogicMachine | `sudo grep smarthome-lm-client /var/log/mosquitto/mosquitto.log` |

Để thử giọng nói mà không phát lệnh, chuyển về `preview`. Sau khi khởi động lại dịch vụ, đợi dòng `LISTENING ... (PREVIEW)` trước khi nói thử.

```bash
echo preview | sudo tee /etc/voice-vi/mode
sudo systemctl restart voice-vi
sudo journalctl -u voice-vi -n 10 -f -o cat
```

Để bật lại điều khiển thật sau thử nghiệm, chạy riêng hai lệnh sau.

```bash
echo mqtt | sudo tee /etc/voice-vi/mode
sudo systemctl restart voice-vi
```

## Đường đi của lệnh

1. [Tiến trình giám sát](voice_supervisor.py) chạy bộ nhận dạng dưới tài khoản `voicevi`. Khi model sẵn sàng, nó mở [opi3-mic](opi3_mic.py) bằng quyền root để nhả reset ADC trên đúng kernel `6.6.44-current-sunxi64`. ALSA chuyển stereo 48 kHz sang PCM16LE mono 16 kHz. Khi dừng, công cụ khôi phục mixer và bit reset. Nếu đổi kernel, kiểm tra lại driver AC200 trước khi dùng công cụ. Không chạy thêm ứng dụng AC200 trong lúc dịch vụ đang nghe.
2. [Bộ nhận dạng](voice_vi.py) dùng Silero VAD 5.1.2, cửa sổ 512 mẫu, ngưỡng 0,62, tối thiểu 200 ms giọng nói và 400 ms yên lặng. Giữ thêm tối đa 300 ms trước câu và 200 ms sau câu. Khi đã chạy đủ 12 giờ và gặp khoảng yên lặng, làm mới bộ đếm VAD để tránh tràn chỉ số mẫu 32 bit. Zipformer VI 30M INT8 chạy CPU hai luồng, giữ trong bộ nhớ.
3. Chỉ so khớp toàn câu thuộc tập tiếng Việt trong [commands.py](commands.py). Bỏ qua câu không khớp, đoạn nói trên 6 giây và kết quả muộn quá 3 giây tính từ lúc VAD chốt đoạn. Hàng đợi có tối đa hai đoạn chờ. Âm thanh chỉ ở trong RAM. Khi chạy MQTT, log ghi intent và thời gian, không ghi nguyên văn hội thoại. Khi chạy PREVIEW, chỉ một số từ trong bộ lệnh có thể xuất hiện trong dòng chẩn đoán từ chối.
4. Mỗi lệnh dùng một kết nối MQTT 5 nội bộ tới `127.0.0.1:1883`, Client ID `opi3-voice-vi`, QoS 1, retain=false, thời hạn bản tin 3 giây. Không phát lại lệnh sau mất kết nối. `PUBACK` xác nhận broker nhận lệnh. Kiểm tra trạng thái thực trên LogicMachine hoặc thiết bị. Chưa có loa báo kết quả hoặc xử lý phản hồi từ topic state.

| Câu ví dụ | Topic | Payload |
|---|---|---|
| Bật đèn phòng kỹ thuật | `devices/technical-office-light/toggle` | `1` |
| Tắt đèn phòng kỹ thuật | `devices/technical-office-light/toggle` | `0` |
| Bật chế độ họp | `devices/technical-office-light/mode` | `2` |
| Bật nhạc | `devices/technical-office-music/toggle` | `1` |
| Tắt nhạc, dừng nhạc, ngừng nhạc | `devices/technical-office-music/toggle` | `0` |
| Dừng phát nhạc đi, tắt nhạc phòng kỹ thuật | `devices/technical-office-music/toggle` | `0` |
| Nghe nhạc jazz | `devices/technical-office-music/mode` | `1` |

## Kết nối LogicMachine

LogicMachine ở `192.168.1.253` đăng nhập broker Pi `192.168.1.36`, cổng TCP 1883, MQTT 5, keep-alive 60 giây, Client ID `smarthome-lm-client`, tài khoản `logicmachine`. Các subscription phía LogicMachine dùng QoS 0. Giữ Client ID này riêng cho LogicMachine.

### IP tĩnh trên Wi-Fi

Hồ sơ NetworkManager `ALHA CCI HOME_5G` trên `wlan0` lưu IPv4 tĩnh `192.168.1.36/24`, gateway `192.168.1.1` và DNS `192.168.1.1`, `123.23.23.23`. Pi ưu tiên hồ sơ này ở mức 100, tự thử lại không giới hạn và kiểm tra trùng IP trong 1,5 giây khi kết nối. Thiết lập chỉ áp dụng cho mạng Wi-Fi này.

**Chưa cấu hình DHCP Reservation trong đợt này** vì chưa có quyền quản trị router. Chưa xác minh được dải DHCP và các địa chỉ đã giữ chỗ. Ba lượt dò ARP chưa thấy xung đột tại thời điểm kiểm tra. Khi Pi tắt, router vẫn có thể cấp `.36` cho thiết bị khác. Khi có quyền, giữ chỗ `192.168.1.36` cho MAC Wi-Fi `14:be:2f:c6:55:52` hoặc loại địa chỉ này khỏi dải cấp phát động.

Kiểm tra bằng `ip -4 address show dev wlan0` và `ip -4 route`. Ngày 23/12/2026, sau khi áp dụng, Pi báo `valid_lft forever`, route mặc định `proto static`. Kết nối TCP tới LogicMachine vẫn giữ nguyên. Bản sao cấu hình DHCP trước khi đổi nằm trong `/root/wifi-before-static.UshVN8Mz/` trên Pi. Nếu cần quay lại DHCP, chạy `sudo /root/wifi-before-static.UshVN8Mz/restore.sh` từ terminal trực tiếp trên Pi. Thao tác này kết nối lại Wi-Fi và có thể thay đổi IP.

Broker dùng [cấu hình riêng](voice-vi.conf) và [ACL theo tài khoản](voice-vi.acl). Hệ thống giới hạn dịch vụ Mosquitto ở localhost và LAN 192.168.1.0/24 qua drop-in `/etc/systemd/system/mosquitto.service.d/voice-lan.conf`. Cổng 1883 không mã hóa TLS. Chỉ dùng trên LAN tin cậy, không chuyển tiếp cổng ra Internet. Mật khẩu của LogicMachine nằm ở `/root/logicmachine-mqtt.secret` trên Pi, quyền 0600. Dịch vụ dùng mật khẩu riêng trong `/etc/voice-vi/mqtt.secret`. Không đưa các file này vào dự án.

Mosquitto 2.0.11-1+deb11u2 được cài bằng các gói Debian Bullseye ARM64 đối chiếu SHA-256 với danh mục đã xác minh chữ ký. Các file triển khai nằm trong `/opt/voice-vi`, dùng Python 3.9.2, sherpa-onnx 1.13.5, numpy 1.26.4 và paho-mqtt 2.1.0. Dịch vụ USB cũ `voice-command` vẫn có cấu hình riêng. Không cần ESP32 hoặc broker laptop cho đường mic trên Pi.

## Bằng chứng kiểm thử

- Cả năm bài kiểm thử đạt trên Pi, gồm nhận và từ chối câu lệnh, kiểm tra chín cách nói tắt nhạc với hàm gửi MQTT giả lập, ngăn phát ở PREVIEW hoặc khi trễ, hai đoạn WAV tách bằng Silero trước và sau khi làm mới VAD. Chạy lại bằng lệnh bên dưới.
- NetworkManager tự kết nối Wi-Fi ở cấp hệ thống. Cả Mosquitto và voice-vi đều được bật trong `multi-user.target`, tự khởi động lại nếu gặp lỗi. Sau khi cấp nguồn, dự trù khoảng 35 giây và kiểm tra `LISTENING`. Nhận giọng nói và broker chạy tại chỗ. Để điều khiển thiết bị cần LogicMachine đang bật và kết nối được tới Pi qua LAN.
- Lượt PREVIEW đầu chưa khớp lệnh. Sau chỉnh VAD và bổ sung âm thanh hai đầu, mic nhận LIGHT_ON trong 454 ms và LIGHT_OFF trong 383 ms. Không có lệnh thứ ba trong lần thử có câu phủ định. Thời gian trên chỉ gồm giải mã.
- Thử riêng `voice-command/check` đã xác nhận QoS 1, không retain. Đã kiểm tra broker từ chối kết nối ẩn danh và từ chối tài khoản LogicMachine ghi vào topic thử.
- Nhật ký phiên khởi động thực tế ghi Mosquitto và voice-vi bắt đầu khoảng giây 16,5 và mic có mẫu ở giây 32,5. LogicMachine đăng ký bốn topic điều khiển và `technical_office/test/light/all_on`. Dịch vụ giọng nói chỉ được ghi bốn topic điều khiển và topic thử.
- Phiên khởi động sau khi lưu IP tĩnh ngày 23/12/2026 ghi hai dịch vụ bắt đầu ở giây 14,96 và 14,99, Wi-Fi hoạt động ở giây 19,68 và mic sẵn sàng ở giây 30,76. Pi giữ `192.168.1.36`, LogicMachine kết nối lại và broker xác nhận `LIGHT_OFF`, `LIGHT_ON`, `MUSIC_OFF`. Chưa xác minh trường hợp khởi động lại router hoặc mất điện đồng thời cả hệ thống.
- Khi chạy MQTT, LIGHT_OFF giải mã 309 ms, LIGHT_ON 334 ms. Cả hai được broker xác nhận. Người dùng xác nhận đã chủ động ra lệnh tắt và đèn đã hoạt động. Các chế độ nhạc và đèn khác chưa thử trên thiết bị thật.
- Lệnh “tắt nhạc” qua mic thật cho `MUSIC_OFF` với đoạn âm thanh 980 ms, giải mã 323 ms. Broker trả `PUBACK devices/technical-office-music/toggle 0` và người dùng xác nhận nhạc đã tắt. Phép thử riêng trên broker tạm kiểm tra đúng payload `0`, QoS 1 và retain=false.

```bash
cd /opt/voice-vi
sudo -u voicevi env VI_MODEL_TEST=1 OPENBLAS_NUM_THREADS=1 python3 -B -m unittest test_voice_vi -v
sudo journalctl -b -u voice-vi -u mosquitto -o short-monotonic --no-pager
```
