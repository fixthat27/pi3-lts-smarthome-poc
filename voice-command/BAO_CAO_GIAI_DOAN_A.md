# Báo cáo giai đoạn A · Nhận lệnh tiếng Việt trên Orange Pi 3 LTS

**Ngày đối chiếu 23/12/2026** · [Vận hành và dừng mic](VOICE_VI_SERVICE.md) · [Đo model và sửa mic](ORANGE_PI_ASR_VI.md) · [Hệ thống USB trước đây](README.md)

**Kết quả** — Cấp nguồn cho Pi và chờ khoảng 31–35 giây theo hai phiên đã quan sát. Pi tự mở mic tích hợp, nhận lệnh tiếng Việt và chạy broker MQTT. Để đèn và nhạc hoạt động, LogicMachine phải bật và kết nối được tới Pi trong LAN. Luồng này chạy được khi không có laptop, Internet hoặc ESP32.

**Hai giới hạn cần nhớ** — Mic đang nghe liên tục ở chế độ `mqtt`, chưa có từ đánh thức. IP tĩnh đã lưu trên Pi, còn việc giữ chỗ DHCP trên router chưa thực hiện được vì chưa có quyền quản trị.

## 1. Những quyết định đã thực hiện

| Giai đoạn | Quyết định và lý do | Kết quả |
|---|---|---|
| Chọn kiến trúc | Ưu tiên tiếng Việt và thử mic có sẵn trước khi mua phần cứng. Chuyển nhận dạng và broker sang Pi, giữ phần phân loại lệnh trên Pi. | Dùng MIC1 trên bo. Giữ ESP32-S3, INMP441 và MAX98357A cho phương án mở rộng. |
| Chọn model | So sánh Zipformer VI 30M INT8 và Vosk small VN 0.4 trên cùng Pi. Chọn sherpa-onnx, Zipformer, CPU 2 luồng, greedy search. | Giữ model trong RAM. Hai luồng có thời gian xử lý tốt nhất trong các cấu hình đã đo. |
| Khôi phục mic | Đo mức tín hiệu từng đợt, thử mixer rồi kiểm tra bit reset ADC. Ban đầu chỉ cài công cụ thu theo yêu cầu vì chưa có bộ header khớp kernel. | Mở được mic qua I²C theo từng phiên thu. Giữ nguyên kernel. Sau khi thử giọng thật, tích hợp công cụ vào dịch vụ thường trú theo yêu cầu tiếp theo. |
| Tách và nhận câu | Dùng Silero VAD để xác định ranh giới câu. So khớp toàn câu theo danh sách tiếng Việt cho phép. | Loại nhánh đoán gần đúng tiếng Anh vì “on the line” từng khớp bật đèn. Chưa triển khai Faster-Whisper, TF-IDF/SVM hoặc mô hình ngôn ngữ để suy đoán lệnh. |
| Kiểm thử và kết nối | Chạy `preview` với mic thật trước, thử broker bằng topic riêng, sau đó mới bật `mqtt`. | Người dùng đổi cấu hình LogicMachine từ laptop `192.168.1.35` sang Pi `192.168.1.36` và lưu tài khoản mới. Broker xác nhận client đã kết nối. |
| Tắt nhạc | Mở rộng lệnh `MUSIC_OFF` vốn đã có bốn mẫu tiếng Việt. | Thêm 21 mẫu, nâng lên 25 cách nói. Giữ nguyên topic và payload `0`. Người dùng đã thử và xác nhận nhạc tắt. |
| Tự chạy và giữ IP | Bật dịch vụ lúc khởi động, tự nối lại Wi-Fi và đổi địa chỉ do DHCP cấp sang IPv4 tĩnh trên cùng hồ sơ mạng. | Đã thấy IP đúng, mic chạy, LogicMachine kết nối và broker nhận lệnh trong phiên khởi động sau khi lưu cấu hình. |

### Phân biệt hai đường nhận lệnh

- **Đang dùng cho tiếng Việt** — MIC1 → AC200 → PCM mono 16 kHz → Silero VAD → Zipformer → so khớp câu → Mosquitto trên Pi → LogicMachine → thiết bị.
- **Đường USB cũ** — ESP32-S3 chạy Oído tiếng Anh, gửi văn bản qua serial 115200 về `bridge.py` trên Pi. Dịch vụ `voice-command` ở `/root/voice-command` vẫn được bật, đang chạy và có cấu hình broker riêng. Bản `commands.py` ở đây vẫn là bản trước khi mở rộng lệnh tắt nhạc. Khi dùng lại ESP32 cần kiểm tra đích MQTT và tránh hai nguồn phát cùng lệnh.
- Không sửa firmware, model trên ESP32 hoặc ứng dụng `smarthome-edge-poc` trong đợt này. [Phase 1 của ESP32](https://github.com/fixthat27/esp32_voice_edge_guide/blob/f43656aa1b1faadfa63a95460f595027663bd8e9/docs/VALIDATION.md) vẫn kết thúc ở văn bản trên console. Giai đoạn A trong báo cáo này thuộc Orange Pi.

## 2. Căn cứ kỹ thuật

**Nền tảng.** Orange Pi 3 LTS chạy Armbian 24.8.4 Bullseye ARM64, kernel `6.6.44-current-sunxi64`, 4 lõi CPU, RAM khoảng 1,9 GiB. Thử bằng ba WAV đi kèm model, tổng 7,69 giây mỗi lượt. RTF là thời gian xử lý chia cho thời lượng âm thanh, càng thấp càng nhanh.

| Cấu hình | Nạp model | RTF hai lượt | Bộ nhớ đỉnh của tiến trình thử |
|---|---:|---:|---:|
| Zipformer 1 luồng | 6,62 s | 0,321 / 0,320 | 185 MiB |
| **Zipformer 2 luồng** | **6,55 s** | **0,250 / 0,238** | **182 MiB** |
| Zipformer 4 luồng | 6,54 s | 0,265 / 0,268 | 185 MiB |
| Vosk small VN 0.4 | 1,16 s | 7,607 / dừng ở giới hạn 90 s | 193 MiB ở lượt đầu |

Vosk tạo bộ nhận dạng mới cho từng file. Kết quả chỉ mô tả cách thử này. Ba WAV chưa đủ để đánh giá độ chính xác tiếng Việt trong phòng. [Biên bản đo](ORANGE_PI_ASR_VI.md) có thông số và nguồn model. [Trang model gốc](https://huggingface.co/hynt/Zipformer-30M-RNNT-6000h) ghi CC BY-NC-ND 4.0. Cần rà soát quyền sử dụng trước khi thương mại hóa hoặc phân phối bản chuyển đổi.

**Lỗi mic.** AC200 từ chối thu trực tiếp 16 kHz do bộ chia MCLK. Thu 44,1/48 kHz mở được nhưng ban đầu cả hai kênh đều bằng 0, kể cả sau đổi mixer. Driver dùng bit 2 của DAC thay cho bit 3 của ADC. Phép thử `0x8004 → 0x800c → 0x8004` ở thanh ghi `0x2002` cho kết quả im lặng → có tín hiệu → im lặng. Công cụ `opi3-mic` nhả reset khi thu, giảm gain từ 160 xuống 156, nhận stereo 48 kHz S16_LE và dùng ALSA chuyển sang PCM16LE mono 16 kHz.

**Vòng đời mic.** Tiến trình giám sát chạy với quyền root, chờ bộ nhận dạng chạy bằng tài khoản `voicevi` sẵn sàng rồi mở mic. Đã sửa lỗi quyền khi dừng bằng cách dừng mic trước, khôi phục mixer và reset, sau đó để bộ nhận dạng thoát khi hết dữ liệu. Tránh chạy đồng thời công cụ khác trên AC200 hoặc dừng cưỡng bức. Khi nâng kernel cần kiểm tra lại driver và bỏ thao tác I²C nếu driver đã sửa lỗi.

**Lọc câu.** Sau lượt PREVIEW đầu chưa nhận được lệnh, chỉnh ngưỡng VAD từ 0,50 lên 0,62, thời gian giọng nói tối thiểu từ 220 xuống 200 ms và khoảng lặng từ 550 xuống 400 ms. Mỗi khung có 512 mẫu, tương ứng 32 ms. Giữ thêm tối đa 300 ms đầu và 200 ms cuối câu. Làm mới bộ đếm VAD sau 12 giờ khi có ít nhất một giây yên lặng để tránh tràn chỉ số mẫu.

**Giới hạn xử lý.** Hàng đợi tối đa hai đoạn chờ. Bỏ đoạn nói trên 6 giây, kết quả muộn quá 3 giây sau khi VAD chốt câu và câu không khớp sau chuẩn hóa Unicode, chữ hoa và khoảng trắng. Âm thanh phòng được xử lý trong RAM trên Pi. Khi chạy MQTT, log ghi mã lệnh, thời gian và tình trạng xử lý. PREVIEW có thể hiển thị một số từ chẩn đoán trong danh sách cho phép. Nếu mic trả toàn số 0 trong 60 giây, dịch vụ báo lỗi để systemd khởi động lại.

## 3. Danh sách lệnh và MQTT

Đã đếm trực tiếp trên Pi. Từ điển chung tăng từ 270 lên 291 mẫu song ngữ. Dịch vụ `voice-vi` lấy **90 mẫu tiếng Việt cho 20 lệnh**, gồm 4 lệnh bật/tắt, 6 chế độ đèn và 10 chế độ nhạc. Mỗi hàng dưới đây dùng một topic riêng.

| Topic | Payload và ý nghĩa | Câu mẫu | Số mẫu |
|---|---|---|---:|
| `devices/technical-office-light/toggle` | `1` bật, `0` tắt | “bật đèn phòng kỹ thuật”, “tắt đèn” | 7 bật, 3 tắt |
| `devices/technical-office-light/mode` | `0` tắt chế độ, `1` tiệc tùng, `2` họp, `3` thư giãn, `4` làm việc, `5` nghỉ ngơi | “tắt chế độ đèn”, “bật chế độ họp” | 18 |
| `devices/technical-office-music/toggle` | `1` bật, `0` tắt | “bật nhạc lên”, “dừng nhạc giúp tôi” | 7 bật, 25 tắt |
| `devices/technical-office-music/mode` | `1` jazz, `2` pop, `3` rock, `4` america's country, `5` ur, `6` christmasfm, `7` alpha, `8` vpop, `9` usuk, `10` energetic | “nghe nhạc jazz”, “bật nhạc rock” | 30 |

### Cách nói đủ 90 mẫu câu

| Nhóm | Cụm mở đầu | Phần kết |
|---|---|---|
| Bật đèn và bật nhạc | “bật đèn”, “mở đèn”, “bật nhạc”, “mở nhạc” | Dừng ngay hoặc thêm “đi”, “phòng kỹ thuật”. Riêng “bật đèn” và “bật nhạc” có thể thêm “lên”. |
| Tắt đèn | “tắt đèn” | Dừng ngay hoặc thêm “đi”, “phòng kỹ thuật”. |
| Tắt nhạc | “tắt nhạc”, “dừng nhạc”, “ngừng nhạc”, “dừng phát nhạc”, “ngừng phát nhạc” | Dừng ngay hoặc thêm “đi”, “giúp tôi”, “phòng kỹ thuật”, “trong phòng kỹ thuật”. |
| Chọn chế độ đèn | “đèn chế độ”, “chế độ”, “bật chế độ” | Thêm một trong năm tên chế độ đèn từ mã 1 đến 5 trong bảng trên. |
| Tắt chế độ đèn | Dùng trọn câu “tắt chế độ đèn”, “đèn chế độ tắt” hoặc “chế độ tắt” | Dừng ngay. |
| Chọn chế độ nhạc | “nghe nhạc”, “bật nhạc”, “chế độ” | Thêm một trong mười tên chế độ nhạc trong bảng trên. |

Nói từng câu và nghỉ khoảng một giây. Xem [từ điển](commands.py) và [bộ lọc đang chạy](voice_vi.py). Một mẫu có trong mã vẫn có thể bị ASR nghe sai, nhất là tên riêng.

### Cấu hình MQTT

| Thành phần | Cấu hình đã áp dụng |
|---|---|
| Dịch vụ giọng nói | MQTT 5 tới `127.0.0.1:1883`, tài khoản `voicevi`, Client ID `opi3-voice-vi`. Mỗi lệnh mở một phiên, QoS 1, retain tắt, hạn bản tin 3 giây. Ứng dụng bỏ lệnh lỗi và không xếp hàng phát lại sau khi kết nối lại. |
| Mosquitto | Cổng TCP 1883, yêu cầu đăng nhập, phân quyền theo topic. Cấu hình systemd giới hạn localhost và `192.168.1.0/24`. Chưa bật TLS, chỉ dùng trong LAN tin cậy và tránh chuyển tiếp cổng ra Internet. |
| LogicMachine | `192.168.1.253` kết nối `192.168.1.36:1883`, MQTT 5, tài khoản `logicmachine`, Client ID `smarthome-lm-client`, keep-alive 60 giây. Bốn topic điều khiển ở trên được đăng ký QoS 0. |
| Thử nghiệm và phản hồi | `voice-command/check` dành cho kiểm tra riêng. LogicMachine còn đăng ký `technical_office/test/light/all_on`, tài khoản giọng nói không có quyền ghi topic này. ACL cho phép LogicMachine ghi trạng thái đèn, nhạc và dữ liệu cảm biến. Dịch vụ giọng nói chưa đọc trạng thái. |

**Cách đọc log** — `INTENT` cho biết bộ lọc đã khớp câu. `PUBACK` xác nhận broker đã nhận bản tin. Để xác nhận thiết bị thực sự đổi trạng thái cần quan sát thiết bị hoặc nhận phản hồi mới từ LogicMachine. Một lệnh có thể bị bỏ lỡ khi LogicMachine mất kết nối.

## 4. Khởi động, Wi-Fi và DHCP

| Mục | Giá trị kiểm tra trên Pi |
|---|---|
| Hồ sơ NetworkManager | `ALHA CCI HOME_5G` trên `wlan0`, MAC `14:be:2f:c6:55:52` |
| Địa chỉ | Từ DHCP có thời hạn sang `192.168.1.36/24`, `ipv4.method=manual`, gateway `192.168.1.1`, DNS `192.168.1.1` và `123.23.23.23` |
| Kết nối lại | `autoconnect=yes`, ưu tiên 100, số lần thử lại `0` nghĩa là không giới hạn, kiểm tra trùng địa chỉ trong 1,5 giây |
| Tự khởi động | `NetworkManager`, `mosquitto`, `voice-vi` đều `enabled` và `active`. Hai dịch vụ MQTT và giọng nói khởi động lại khi lỗi. `voice-vi` đợi 8 giây trước khi thử lại. |

Sau khi đổi IP, đã kiểm tra route `proto static`, thời hạn địa chỉ `forever`, DNS và kết nối MQTT. Đã hủy bộ hẹn giờ khôi phục sau khi xác minh. Hồ sơ Wi-Fi được lưu lúc 11:08 UTC ngày 23/12. Trong phiên khởi động sau đó, Mosquitto chạy ở giây 14,96, `voice-vi` ở giây 14,99, Wi-Fi kết nối thành công ở giây 19,68 và mic báo `LISTENING (MQTT)` ở giây 30,76. Pi vẫn giữ `.36`. Broker ghi nhận đúng client của LogicMachine từ `.253` và cả năm subscription.

**Chưa có quyền quản trị router.** Chưa kiểm tra được dải cấp phát hoặc xác nhận đã có reservation từ trước. Chưa tạo reservation trong đợt này. Ba lần dò ARP chưa thấy thiết bị khác trả lời cho `.36` tại thời điểm đo. Router vẫn có thể cấp trùng IP khi Pi tắt. Kiểm tra trùng địa chỉ trên Pi chỉ giúp phát hiện xung đột khi kết nối.

Khi có quyền quản trị, giữ `192.168.1.36` cho MAC Wi-Fi `14:be:2f:c6:55:52` hoặc loại `.36` khỏi dải cấp phát động. Sau đó thử khởi động lại router khi Pi đang chạy và thử cấp nguồn lại cả hệ thống. Chưa có bằng chứng về hai tình huống này. IP đã đặt chỉ áp dụng cho hồ sơ Wi-Fi nêu trên.

## 5. Những gì đã kiểm thử

| Phép thử | Kết quả và giới hạn |
|---|---|
| Mic thật, chưa gửi MQTT | 9 giây, 288.000 byte PCM, peak 19.493, không chạm biên. Giải mã cả đoạn nhận đúng “bật đèn phòng kỹ thuật” ba lần. Cắt cứng từng 3 giây làm sai câu cuối thành “phòng thi thuận”, dẫn tới quyết định dùng VAD. |
| PREVIEW sau chỉnh VAD | `LIGHT_ON` giải mã 454 ms, `LIGHT_OFF` 383 ms. Không thấy lệnh thứ ba khi thử thêm “đừng bật đèn”. Chưa đủ mẫu để kết luận luôn loại đúng câu phủ định. |
| Kiểm thử phần mềm | Chạy lại [5 bài kiểm thử](test_voice_vi.py) trên Pi đạt 5/5. Bao gồm chấp nhận và từ chối câu, chín biến thể tắt nhạc với MQTT giả lập, chặn phát khi xem trước hoặc quá hạn và phát lại WAV mẫu qua VAD/ASR trước và sau reset VAD. Kiểm tra thêm cả 90 chuỗi trong từ điển đều khớp lại đúng ánh xạ. |
| Broker thử riêng | Đã kiểm tra QoS 1, retain tắt, payload tắt nhạc `0`, từ chối truy cập ẩn danh và từ chối LogicMachine ghi vào topic kiểm tra. |
| Điều khiển thật | Broker xác nhận `LIGHT_OFF` 309 ms, `LIGHT_ON` 334 ms và `MUSIC_OFF` 323 ms giải mã. Đoạn “tắt nhạc” dài 980 ms. **Người dùng xác nhận đèn đã tắt và nhạc đã tắt** sau khi chủ động nói. |
| Đối chiếu sau khởi động | Nhật ký ghi `LIGHT_OFF` 239 ms, `LIGHT_ON` 271 ms, `MUSIC_OFF` 312 ms, cả ba có `PUBACK`. ALSA đang thu, log `HEALTH` có tín hiệu, hàng đợi trống ở lần quan sát cuối. Không phát lệnh mới để lập báo cáo. |

Các số mili giây giải mã chưa gồm thời gian đợi hết câu, truyền MQTT hoặc phản hồi thiết bị. Chưa xác nhận vật lý toàn bộ 20 lệnh, chưa đo độ chính xác theo người nói, tiếng ồn, khoảng cách, tỷ lệ kích hoạt nhầm hoặc độ trễ toàn trình p50/p95.

## 6. Tệp đã thêm, sửa và vị trí triển khai

Các liên kết dưới đây trỏ đến bản trong thư mục `voice-command/` trên máy phát triển. Đã so SHA-256 của tám tệp triển khai trong bảng với bản trên Pi, cả tám đều khớp tại thời điểm kiểm tra.

| Tệp dự án | Thay đổi | Đích trên Pi |
|---|---|---|
| [opi3_mic.py](opi3_mic.py) | Thêm công cụ mở mic, đo mức và xuất PCM | `/usr/local/sbin/opi3-mic`, quyền 0700 |
| [voice_supervisor.py](voice_supervisor.py) | Thêm quản lý tiến trình, tách quyền và dừng mic đúng thứ tự | `/opt/voice-vi/voice_supervisor.py` |
| [voice_vi.py](voice_vi.py) | Thêm VAD, ASR, so khớp và gửi MQTT | `/opt/voice-vi/voice_vi.py` |
| [commands.py](commands.py) | Mở rộng nhóm lệnh tắt nhạc | `/opt/voice-vi/commands.py` |
| [test_voice_vi.py](test_voice_vi.py) | Thêm kiểm thử giọng nói tiếng Việt | `/opt/voice-vi/test_voice_vi.py` |
| [voice-vi.service](voice-vi.service) | Thêm dịch vụ systemd và giới hạn quyền | `/etc/systemd/system/voice-vi.service` |
| [voice-vi.conf](voice-vi.conf) | Thêm cấu hình broker | `/etc/mosquitto/conf.d/voice-vi.conf` |
| [voice-vi.acl](voice-vi.acl) | Thêm phân quyền theo tài khoản | `/etc/mosquitto/voice-vi.acl` |

**Các thành phần cài hoặc cấu hình trực tiếp trên Pi**

- Python 3.9.2, thư viện riêng trong `/opt/voice-vi/lib` gồm sherpa-onnx 1.13.5, NumPy 1.26.4 và paho-mqtt 2.1.0. Zipformer VI 30M INT8 bản 2026-02-09 nằm trong `/opt/voice-vi/model`. Silero VAD 5.1.2 nằm tại `/opt/voice-vi/silero_vad.onnx`.
- Mosquitto và mosquitto-clients `2.0.11-1+deb11u2` từ gói Debian Bullseye ARM64 đã đối chiếu SHA-256. Giới hạn mạng ở `/etc/systemd/system/mosquitto.service.d/voice-lan.conf`. Chế độ nhận lệnh ở `/etc/voice-vi/mode`.
- Trên Pi có tệp xác thực broker `/etc/mosquitto/voice-vi.passwd`, mật khẩu dịch vụ `/etc/voice-vi/mqtt.secret` (0640) và bản lưu mật khẩu client `/root/logicmachine-mqtt.secret` (0600). Không đưa nội dung bí mật vào báo cáo hoặc Git.
- Bản sao trước khi mở rộng lệnh nhạc ở `/root/voice-vi-before-music-wki_zxxd/`. Bản sao cấu hình mạng cũ và công cụ về DHCP ở `/root/wifi-before-static.UshVN8Mz/restore.sh`. Khôi phục DHCP có thể làm đổi IP và ngắt SSH.
- Đã cập nhật [README](README.md), ghi [kết quả thử nghiệm](ORANGE_PI_ASR_VI.md), [hướng dẫn vận hành](VOICE_VI_SERVICE.md) và bổ sung báo cáo này. Thư mục dự án chưa bao gồm đầy đủ model, thư viện, tài khoản và cấu hình hệ thống để phục hồi nguyên máy. `deploy.py` phục vụ đường USB cũ.

## 7. Việc còn lại và phương án phần cứng

1. **Ưu tiên mạng.** Khi có quyền, hoàn tất giữ chỗ IP và kiểm tra mất điện như mục 4. Hiện vẫn có thể dùng hệ thống trong LAN.
2. **Giảm kích hoạt nhầm.** Cân nhắc từ đánh thức như “Alpha ơi” hoặc nút nhấn. VAD phát hiện giọng nói, chưa phân biệt người ra lệnh với người khác hoặc tiếng từ loa. Nên thử thêm các câu phủ định, câu ghép và câu nói khi đang phát nhạc trong `preview`.
3. **Phản hồi kết quả.** Chưa tích hợp loa, WAV hoặc TTS. Có thể thử loa có ampli qua jack 3,5 mm, USB Audio hoặc HDMI. Chỉ báo “Đã gửi lệnh” sau PUBACK. Chờ trạng thái mới khớp lệnh rồi mới báo kết quả thực, bỏ qua trạng thái cũ và tạm ngừng nhận lệnh lúc phát lời đáp.
4. **Giai đoạn B tùy chọn.** Nếu cần đặt mic và loa xa Pi, dùng ESP32-S3 làm thiết bị USB Audio hai chiều. INMP441 thu, MAX98357A nhận I²S để phát ra loa, Pi vẫn xử lý giọng nói và MQTT. PCM 16 kHz mono 16 bit cần 32.000 byte/s mỗi chiều, vượt mức 11.520 byte/s của UART 115200 8N1. Chưa viết hoặc nạp firmware này, chưa chốt chân dữ liệu loa hay kiểm thử thu phát đồng thời. Xem [phương án nối phần cứng](ORANGE_PI_ASR_VI.md).

Để dừng nghe ngay mà vẫn giữ broker, chạy `sudo systemctl stop voice-vi` trên Pi. Dùng `sudo systemctl start voice-vi` để mở lại. Xem [hướng dẫn vận hành](VOICE_VI_SERVICE.md) để chuyển PREVIEW, kiểm tra log hoặc thay đổi chế độ tự khởi động.
