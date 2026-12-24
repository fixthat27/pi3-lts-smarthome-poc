# Nhận lệnh tiếng Việt trên Orange Pi 3 LTS

**Cập nhật sau triển khai** — [Dịch vụ voice-vi và broker Mosquitto](VOICE_VI_SERVICE.md) đã chạy thường trú trên Pi. Người dùng đã thử tắt đèn và tắt nhạc thành công. Xem [báo cáo giai đoạn A](BAO_CAO_GIAI_DOAN_A.md) để tra cấu hình đã triển khai. Các số liệu bên dưới mô tả giai đoạn thử nghiệm trước triển khai. Dừng `voice-vi` trước khi chạy `opi3-mic` riêng để tránh tranh chấp thiết bị thu.

**Kết luận ngày 23/12/2026** — Đã thu được giọng nói qua MIC1 trên bo và giải mã tiếng Việt ngay trên Orange Pi 3 LTS bằng CPU. Lỗi nhả reset ADC của driver AC200 có thể khắc phục theo từng phiên thu. Chưa cần mua mic khác cho thử nghiệm gần bo.

## Đo trực tiếp trên Pi

Orange Pi 3 LTS, Armbian 24.8.4 Bullseye, kernel 6.6.44-current-sunxi64, aarch64, 4 lõi, xung tối đa do kernel báo 1,8 GHz. Python 3.9.2, glibc 2.31. Khi kiểm tra có 1,9 GiB RAM tổng, 1,5 GiB khả dụng và 26 GiB trống trên phân vùng gốc. Dịch vụ `voice-command` đang chạy. Không thấy ESP32 trong danh sách USB hay cổng ttyACM/ttyUSB ở thời điểm kiểm tra.

Thử trên CPU với ba WAV tiếng Việt đi kèm [Zipformer VI 30M INT8 2026-02-09](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/zipformer-transducer-models.html). Mỗi lượt chạy theo thứ tự 0.wav (3,74 s), 1.wav (2,40 s), 2.wav (1,55 s). Mỗi cấu hình nạp model một lần và dự kiến chạy hai lượt. RTF bằng tổng thời gian xử lý chia cho 7,69 giây âm thanh mỗi lượt, không tính nạp model hay đọc file. RSS là đỉnh bộ nhớ của cả tiến trình thử nghiệm.

| Cấu hình | Nạp model | RTF lượt 1 / 2 | Giải mã 2.wav lượt 1 / 2 | RSS đỉnh |
|---|---:|---:|---:|---:|
| Zipformer 1 luồng | 6,62 s | 0,321 / 0,320 | 493 / 485 ms | 185 MiB |
| Zipformer 2 luồng | 6,55 s | 0,250 / 0,238 | 453 / 350 ms | 182 MiB |
| Zipformer 4 luồng | 6,54 s | 0,265 / 0,268 | 459 / 488 ms | 185 MiB |
| Vosk small VN 0.4 | 1,16 s | 7,607 / chưa xong | 17,70 s / chưa xong | 193 MiB (lượt 1) |

Dùng `sherpa-onnx==1.13.5`, `numpy==1.26.4`, CPU, greedy search, `encoder.int8.onnx`, `decoder.onnx`, `joiner.int8.onnx` và `tokens.txt`. Giữ model trong bộ nhớ với 2 luồng để tránh nạp lại sau mỗi câu. Zipformer trả về “ÂM LƯỢNG TV GIẢM” cho 2.wav.

Với [vosk-model-small-vn-0.4](https://alphacephei.com/vosk/models) và libvosk 0.3.45 từ wheel ARM64, nạp model một lần, tạo và giải phóng recognizer cho từng file, đưa toàn bộ PCM vào một lần và lấy kết quả cuối. Lượt đầu mất lần lượt 22,30 s, 18,50 s và 17,70 s, trả về “tôn nữ ti vi gia” cho 2.wav. Lượt hai dừng ở giới hạn 90 giây của tiến trình sau khi hoàn thành file đầu. Thời gian gồm cả chi phí tạo recognizer. Chưa đo trường hợp giữ nguyên recognizer để nhận luồng liên tục hoặc giới hạn từ vựng.

Ba WAV đủ để kiểm tra khả năng chạy. Chưa thể suy ra độ chính xác trong phòng, thời gian chờ hết câu, độ trễ MQTT hay thời gian phản hồi của thiết bị. Chưa đo VAD, từ đánh thức hoặc TTS. [Model gốc của hynt](https://huggingface.co/hynt/Zipformer-30M-RNNT-6000h) ghi CC BY-NC-ND 4.0. Cần kiểm tra quyền sử dụng trước khi thương mại hóa hoặc phân phối bản chuyển đổi.

## Đường âm thanh

- [Sơ đồ Orange Pi 3 LTS v1.4, trang 12](https://linux-sunxi.org/images/9/9e/Orange_pi_3_LTS_Schematics_v1.4.pdf#page=12) có MIC1 và đầu ra analog L/R. Jack AV 3,5 mm không có đường mic tai nghe. Trên máy, ALSA báo `ac200audio` hỗ trợ thu/phát và HDMI chỉ phát.
- Mở trực tiếp AC200 stereo S16_LE ở 16 kHz trả về lỗi `Unsupported MCLK divider` (-22). Thiết lập 44,1 và 48 kHz thành công cả hai chiều. Chưa phát thử ra loa. Nếu dùng AC200, thử 48 kHz và chuyển đổi tần số trong phần mềm.
- Ban đầu MIC1, MIC2 và I2S ADC Capture đều tắt. Đã bật tạm đường thu. Cả hai kênh đều có peak và RMS bằng 0 trong 5 giây ở 48 kHz S16_LE với MIC1. Thử thêm 5 lượt 2 giây với các cấu hình MIC1, MIC2, cả hai, thay gain, 44,1/48 kHz và S24_LE ở 48 kHz vẫn toàn số 0. S32_LE bị từ chối trước khi thu. Kernel báo đường MIC Bias, ADC và I2S TX hoạt động khi thu.
- Tận dụng INMP441 trên S3 cần một chế độ firmware riêng để gửi PCM mono 16 kHz 16-bit qua USB Audio hoặc kênh dữ liệu tương đương. Luồng này cần 32.000 byte/s trước đóng gói. UART 115200 8N1 chỉ tải tối đa 11.520 byte/s. USB Serial/JTAG gốc khác UART vật lý, vẫn phải thay nội dung truyền và đo thông lượng. Console hiện gửi văn bản tiếng Anh nên không thể làm đầu vào âm thanh cho ASR trên Pi.
- Nếu cần báo bằng tiếng, ưu tiên loa có ampli qua jack 3,5 mm, loa USB Audio hoặc màn hình HDMI có loa. Với loa thụ động, có thể dùng ampli analog nhận line out. [MAX98357A](https://www.analog.com/en/products/MAX98357A.html) nhận I²S số. Trước khi chọn nó hoặc nối INMP441 trực tiếp, cần xác minh BCLK, LRCLK và chân dữ liệu đúng chiều trên header, pinmux, device tree và ALSA. Chưa xác nhận được đường I²S ngoài trên bo này.

## Cách dùng mic đã kiểm tra trên Pi

Công cụ [opi3_mic.py](opi3_mic.py) được cài tại `/usr/local/sbin/opi3-mic` với quyền 0700 của root. Chạy từ terminal trên Pi. Mặc định chỉ in biên độ mỗi giây. Lệnh thứ hai kiểm tra độ dài luồng PCM, không ghi file.

```bash
sudo /usr/local/sbin/opi3-mic --seconds 5
sudo /usr/local/sbin/opi3-mic --pcm --seconds 3 | wc -c
```

Kết quả mong đợi cho ba giây là 96.000 byte. Khi dùng với ASR, thay `wc -c` bằng tiến trình đọc PCM16LE mono 16 kHz từ stdin, mỗi 640 byte tương ứng 20 ms. Cấu hình ALSA chỉ áp dụng cho tiến trình thu. Âm thanh gốc là 48 kHz stereo, S16_LE. Chương trình bỏ đoạn đầu khi bật mic và nhả reset. Hai lệnh thử này không ghi WAV hay tự tạo dịch vụ nền. Nếu đã dừng dịch vụ thường trú để thử mic, chạy `sudo systemctl start voice-vi` để mở lại sau khi thử.

### Nguyên nhân lỗi và giới hạn

[Mã driver Armbian 6.6](https://github.com/armbian/build/blob/89476e86f/patch/kernel/archive/sunxi-6.6/patches.armbian/ASoC-AC200-Initial-driver.patch#L350-L353) dùng nhầm `AC200_SYS_MOD_RST_DAC` cho widget `RST SYS ADC`. [Driver nhánh 6.18](https://github.com/armbian/build/blob/main/patch/kernel/archive/sunxi-6.18/patches.armbian/drv-asoc-ac200-codec.patch#L349-L352) dùng `AC200_SYS_MOD_RST_ADC` đúng với [định nghĩa của Allwinner](https://github.com/Allwinner-Homlet/H6-BSP4.9-linux/blob/master/sound/soc/codecs/acx00.h#L162-L167). Trên máy này DAPM báo reset ADC ở thanh ghi 0x2002 với mask 0x4 thay vì 0x8.

Thử A/B/A trên MIC1 trong 8 giây cho thấy ban đầu cả hai kênh toàn 0. Giữ nguyên mixer và thêm bit 3 vào 0x2002 khi đang thu (0x8004 → 0x800c), RMS biến thiên trên cả hai kênh. Bỏ bit này thì cả hai kênh về 0. Trong lượt kiểm tra có một số mẫu chạm biên nên công cụ giảm Master Capture từ 160 xuống 156 khi thu. Khi kết thúc bình thường hoặc nhận SIGTERM, đã xác minh mixer khôi phục, clock và reset về 0, PCM đóng.

Công cụ dùng I²C trực tiếp trong khi driver quản lý codec, chỉ áp dụng cho Orange Pi 3 LTS trên kernel `6.6.44-current-sunxi64` với đúng lỗi và đúng thiết bị. Tránh chạy audio AC200 hoặc công cụ I²C khác cùng lúc. Dùng Ctrl+C để dừng, tránh SIGKILL vì khi đó không chạy được phần khôi phục. Khi nâng kernel hoặc thay driver đã sửa, kiểm tra lại bằng ALSA thông thường. Giải pháp lâu dài là dùng driver đã sửa đúng bit cho ADC. Không thay kernel trên máy đang vận hành để thực hiện phép thử này.

### Thử tiếng Việt trực tiếp

Đã thu 9 giây qua `opi3-mic --pcm --seconds 9` và chuyển 288.000 byte vào Zipformer 2 luồng ngay trên Pi. Peak 19.493, không thấy mẫu chạm biên. Giải mã cả đoạn nhận đúng “bật đèn phòng kỹ thuật” ba lần liên tiếp. Chia thủ công theo mốc 3 giây, mở rộng mỗi bên tối đa 0,3125 giây, hai đoạn đầu đúng và đoạn cuối thành “bật đèn phòng thi thuận”. Hàm `classify()` trả `LIGHT_ON` cho câu đúng, bỏ qua câu sai. Không phát MQTT. Một đoạn lặp cùng câu chưa đủ để ước lượng độ chính xác. Cần tách câu theo khoảng lặng hoặc nút nhấn, vì bộ so khớp cả câu sẽ bỏ qua chuỗi ba lệnh.

Khi công cụ kết thúc bằng cách dừng tiến trình thu, `arecord` có thể in `read error: Interrupted system call` trên stderr. Lần chạy thực tế trả đủ số byte và mã thoát 0. Khi tích hợp cần tách stderr khỏi PCM và kiểm tra cả số byte lẫn mã thoát.

### Tùy chọn đưa mic và loa ra ESP32-S3

Giữ Pi làm nơi chạy VAD, ASR, phân loại, MQTT và tạo lời phản hồi. Nếu cần đặt mic hoặc loa xa Pi, có thể triển khai một firmware riêng cho ESP32-S3 làm [USB Audio Class](https://components.espressif.com/components/espressif/usb_device_uac). Dùng cổng USB native nối tới Pi ở chế độ Linux, hai chiều PCM16 mono 16 kHz cố định. Kiểm tra cả `arecord -l` và `aplay -l` trước khi tích hợp.

Theo [I²S song công của ESP-IDF](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/i2s.html), hai chiều có thể dùng chung BCLK và WS với cấu hình tương thích. Có thể giữ GPIO5 cho BCLK, GPIO4 cho WS, GPIO6 nhận SD của INMP441. Chọn thêm một GPIO đầu ra còn trống cho DIN của [MAX98357A](https://www.analog.com/en/products/MAX98357A.html) sau khi xác minh sơ đồ bo, không nối chung hai đường dữ liệu. Dùng hai slot I²S 32 bit, đọc slot trái của mic và đưa cùng mẫu phát vào hai slot. Khi dùng mic tích hợp Pi có thể chỉ chọn đường phát trên ESP. Chưa nạp hay kiểm tra firmware này.

## Kế hoạch thử nghiệm ban đầu

1. Chạy tiến trình riêng trên Pi ở chế độ xem trước. Thu PCM, chuyển về mono 16 kHz, ban đầu dùng nút nhấn để xác định câu. Nếu nghe liên tục, thử Silero VAD để tách câu và thêm từ đánh thức riêng để xác định lúc chấp nhận lệnh. VAD chỉ xác định có giọng nói.
2. Đưa câu đã kết thúc vào Zipformer rồi chuẩn hóa và so khớp cả câu bằng tập lệnh tiếng Việt trong [commands.py](commands.py). Có thể đưa sự kiện JSON vào [bridge.py](bridge.py) qua stdin với `--port -`, không truyền `--execute`. Giữ dịch vụ serial hiện tại tách biệt. Khi triển khai chính thức, chỉ cho một nguồn phát lệnh để tránh trùng.
3. Thử trực tiếp `classify()` trên Pi bằng văn bản đã nhận đúng “BẬT ĐÈN”, “tắt đèn phòng kỹ thuật”, “bật chế độ họp”, “tắt nhạc”, “bật nhạc jazz”. Hàm bỏ qua “đừng bật đèn”, “không tắt nhạc”, “bật đèn và tắt đèn” và “ÂM LƯỢNG TV GIẢM”. Bộ thử ban đầu có 270 mẫu cho 20 lệnh, gồm cả tiếng Anh. Sau khi mở rộng nhóm tắt nhạc, từ điển chung có 291 mẫu. Dịch vụ thường trú chỉ dùng 90 mẫu tiếng Việt và loại nhánh khôi phục tiếng Anh vì “on the line” cũng kích hoạt LIGHT_ON. Chỉ thử TF-IDF/SVM khi cần nhiều cách diễn đạt, đo cả tỷ lệ nhận nhầm.
4. Đo độ đúng lệnh, nhầm bật/tắt, bỏ sót, kích hoạt ngoài ý muốn và độ trễ p50/p95 từ lúc ngừng nói. So sánh trên cùng câu, nhiều người nói, khoảng cách gần và xa, phòng yên và khi có nhạc. Chỉ bật MQTT sau khi kiểm tra ở chế độ xem trước.
5. Phát WAV thu sẵn để báo kết quả. Sau PUBACK chỉ báo “Đã gửi lệnh”. Chỉ báo “Đèn đã bật” khi có trạng thái mới phù hợp từ `devices/technical-office-light/state`, tránh dùng bản tin retained cũ. Hết thời gian chờ thì báo chưa xác nhận. Tạm dừng nhận lệnh khi loa phản hồi để tránh tự kích hoạt.

Ở bước đánh giá ban đầu, model và thư viện ASR được thử trong thư mục tạm với tài khoản không đặc quyền. Khi đó chỉ cài công cụ thu mic theo yêu cầu, chưa cài dịch vụ hoặc gửi MQTT. Sau khi kiểm tra mic và được yêu cầu triển khai giai đoạn A, đã cài model thường trú, Silero VAD, `voice-vi` và Mosquitto. Firmware ESP32 và kernel Pi vẫn giữ nguyên. Âm thanh phòng được xử lý trong RAM.
