# Alpha Voice · Phòng Kỹ thuật

Orange Pi 3 LTS · Armbian · TechnicalOffice, trang 608

## Thử trước bằng câu chỉ đọc

Nói gần micro, mỗi lần một câu. Không cần từ đánh thức. Dùng “Âm lượng đang bao nhiêu” hoặc “Kiểm tra đèn phòng Lab”. Pi trả lời tiếng Việt qua loa có nguồn nối vào jack 3,5 mm trên bo. Đợi giọng đọc kết thúc khoảng nửa giây trước khi nói câu tiếp. Micro vẫn thu, nhưng Pi bỏ qua âm thanh trong khi loa phát và 0,38 giây sau đó để tránh nghe lại lời của mình.

## Phản hồi qua loa

- Với câu hỏi, Pi đọc giá trị LogicMachine đang lưu. Câu “Kiểm tra phòng” đọc số lộ đèn đang bật cùng âm lượng hoặc tên các đèn nếu chỉ có vài đèn sáng.
- Với câu điều khiển, Pi báo đã gửi yêu cầu sau khi LogicMachine nhận lệnh. Dòng PKT OK trong nhật ký chưa xác nhận độc lập trạng thái vật lý.
- Lỗi kết nối có thông báo riêng. Pi thường im lặng nếu câu chưa rõ để tránh phản hồi liên tục với tạp âm. Không có bước chờ xác nhận.
- Mức giọng đọc riêng được đặt trong `/etc/alpha-pkt/jack-level` (0–100, đang đặt 85). Từ phiên quản trị Pi, dùng `echo 65 > /etc/alpha-pkt/jack-level` để giảm mức giọng đọc, hoặc đặt 0 để tắt tiếng phản hồi. Áp dụng từ câu kế tiếp. Các lệnh “tăng âm lượng” và “giảm âm lượng” vẫn điều khiển nhạc trivum.
- Ngõ phát cố định là ALSA `hw:ac200audio,0`, 48 kHz, hai kênh. Dòng JACK OK cho biết Pi đã phát xong qua ALSA. Nếu không nghe, kiểm tra dây jack, nguồn, chế độ AUX và núm âm lượng của loa ngoài.

Giọng Việt được tạo trên Pi bằng [Piper vi_VN-vais1000-medium-int8 qua sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models). Dữ liệu [VAIS 1000](https://ieee-dataport.org/documents/vais-1000-vietnamese-speech-synthesis-corpus) theo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Các đoạn giọng tạo sẵn được cắt khoảng lặng, chuẩn hóa và ghép theo kết quả. Tệp MODEL_CARD nằm trong /opt/alpha-voice-vais. Thư mục /opt/alpha-pkt/speech chứa các đoạn PCM. Không chuyển câu nói của anh lên máy chủ TTS.

## Cách nói

| Ý định | Ví dụ |
|---|---|
| Bật tắt đèn | Bật đèn phòng nghiên cứu • Tắt đèn bàn họp và bật đèn phòng Lab |
| Chỉnh độ sáng | Chỉnh quanh bàn họp về bốn mươi phần trăm • Sáng hơn chút |
| Chỉnh nhiệt độ màu | Chuyển đèn bàn trà sang màu vàng ấm • Đèn quanh bàn họp 4000 kelvin |
| Câu ghép | Mở nhạc Tết rồi giảm âm lượng xuống 20% |
| Câu nối tiếp | Nhỏ thêm chút nữa • Giảm thêm 5% |
| Ngoại lệ | Tắt hết đèn trừ phòng Lab |
| Cảnh | Sắp họp rồi • Đến giờ làm việc rồi • Cho anh chợp mắt một lát |
| Loa | Mở nhạc • Tắt tiếng • Mở lại tiếng • Tạm dừng nhạc • Phát tiếp • Chuyển bài • Bài trước |
| Kiểm tra | Trạng thái • Đèn nào đang bật • Âm lượng đang bao nhiêu |

Trong 25 giây sau lệnh được chấp nhận, Pi có thể hiểu câu tiếp theo dựa trên thiết bị vừa chỉnh. Tất cả lệnh hợp lệ đều thực hiện ngay sau một câu, kể cả “tắt phòng” và lệnh điều khiển cả 14 lộ đèn. Không còn khoảng chờ để hủy lệnh. Câu có phần chưa hiểu thường bị bỏ qua. Hệ thống luôn nghe khi dịch vụ chạy, tránh để TV, loa hoặc cuộc trò chuyện phát ra câu điều khiển ngoài ý muốn.

## Phạm vi

- 6 cảnh gồm Làm việc, Tưng bừng, Thư giãn, Họp, Nghỉ trưa và Tắt phòng.
- 7 đèn bật tắt gồm Bàn họp, Phòng Lab, Bàn làm việc đơn, Bàn làm việc đôi, Tường phòng trà, Tường tiền sảnh và Đèn tiền sảnh.
- 7 nhóm chỉnh sáng gồm Quanh bàn họp, Rọi bàn họp, Quanh bàn làm việc, Bàn trưởng phòng, Rọi tranh trưởng phòng, Bàn trà và Rọi tranh bàn trà.
- 4 nhóm chỉnh nhiệt độ màu gồm Quanh bàn họp, Quanh bàn làm việc, Bàn trà và Rọi tranh bàn trà. Quy ước trong phần mềm là 3000 K cho màu ấm, 4000 K cho trung tính và 5400 K cho trắng, giữ trong khoảng 2700–6500 K. Chưa đo thực tế từng bộ đèn.
- 10 lựa chọn theo LogicMachine gồm Jazz, Pop, Rock, Country, Hiphop, Holiday, Alpha, Tết, USUK và nhạc trẻ. Khi đổi danh sách, script 188 hiện có của LM đặt âm lượng 25%. Nếu có mức âm lượng ở cuối câu, Pi gửi mức đó sau khi chọn nhạc.
- Chưa bật chọn/lưu preset Spotify vì trivum từng trả về tên khác với preset được yêu cầu. Chủ đề sáng/tối, hiệu ứng trang, thao tác trên trình duyệt và hẹn giờ chưa nằm trong bản chạy này.

## Vận hành

Pi xử lý micro bằng Silero VAD và Zipformer tiếng Việt tại chỗ. Bộ phân tích dùng ví dụ câu, độ tương đồng từ và cụm ký tự, quy tắc tách đối tượng, mức, phủ định và ngữ cảnh ngắn. Không gửi âm thanh cho dịch vụ đám mây. Tên chức năng và kết quả được ghi vào nhật ký, không ghi file âm thanh. Chất lượng phụ thuộc micro và cách phát âm.

Pi liên lạc trực tiếp với LM ở 192.0.2.253 qua TCP 47963, dùng HMAC xác thực từng yêu cầu và phản hồi, không mã hóa nội dung gói. Chỉ sử dụng trên LAN tin cậy. Dịch vụ LM giới hạn IP nguồn 192.0.2.36 và 192.0.2.213. Nếu đổi IP hay thay mạng, cần rà soát lại. Lệnh không được xếp hàng để phát bù. Chức năng đọc dùng giá trị LM đang lưu, có thể chậm hơn thiết bị. Lệnh nhiều bước có thể thực hiện một phần nếu mạng lỗi.

Trên Pi, chạy các lệnh sau ở phiên quản trị.

```sh
systemctl status alpha-pkt --no-pager
journalctl -u alpha-pkt -f -o cat
```

Để thử mà không điều khiển thật, chuyển sang preview. Thay preview bằng live khi muốn bật lại.

```sh
echo preview > /etc/alpha-pkt/mode
```

Để dừng nghe, chạy `systemctl stop alpha-pkt`. Để khôi phục bộ nhận giọng nói cũ, chạy `bash /opt/alpha-pkt/undo.sh`. Script này khôi phục voice-vi trên Pi. Nếu ngừng sử dụng lâu dài, tắt thêm script 218 “Alpha Voice PKT 608 v1” trong LogicMachine. Không xóa /opt/voice-vi vì bản mới dùng chung mô hình và thư viện.

## Mã nguồn

Bản công khai dùng địa chỉ mạng ví dụ. Xem README trước khi triển khai. Không chứa mật khẩu, khóa ghép nối, mô hình âm thanh hay cấu hình quản trị LM. Tệp test.py kiểm thử văn bản, không tác động thiết bị. Không cần chạy lại connect.py để sử dụng. Chạy lại trình cài sẽ thay khóa ghép nối. Không dùng nguyên cấu hình ở công trình khác.
