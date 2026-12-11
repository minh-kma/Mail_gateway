# Lệnh demo trên Docker Desktop

"Container X, tab Exec" nghĩa là: vào mục Containers, bấm tên container X, mở tab Exec rồi gõ lệnh trong khung bên dưới. Gõ lệnh đúng như trong khung, không thêm tên container hay `docker exec` ở đầu. Chỗ `<queue_id>` thay bằng mã hàng đợi thật, bỏ cả dấu `<` `>`.

## Bảng công cụ

| Công cụ | Chạy trong container | Dùng để |
|---|---|---|
| `dig` | sender-legit | Tra bản ghi DNS (MX, A, TXT) của tên miền lab; tùy chọn `+short` chỉ in kết quả |
| `swaks` | sender-legit, attacker | Gửi một thư qua SMTP tới gateway và in phản hồi của máy chủ |
| `sh` | sender-legit | Chạy script gửi nhiều thư (`gui-loat.sh`, `gui-hop-le.sh`) |
| `nmap` | attacker | Quét các cổng TCP của một máy |
| `nc` | attacker | Thử mở kết nối TCP tới một cổng |
| `tail` | gateway | In các dòng cuối của nhật ký `mail.log` và `decisions.jsonl` |
| `postqueue` | gateway | `-p` liệt kê hàng đợi của Postfix, `-i` giao ngay một thư |
| `postsuper` | gateway | `-H` thả thư khỏi hàng đợi giữ, `-d` xóa thư |
| `postcat` | gateway (qua SSH) | In nội dung một thư đang nằm trong hàng đợi |
| `grep` | gateway (qua SSH) | Lọc ra các dòng tiêu đề cần xem |
| `sudo` | gateway (qua SSH) | Chạy lệnh Postfix với quyền root khi đăng nhập bằng tài khoản admin |
| `echo` | gateway (qua SSH) | Thử ghi vào nhật ký của AI Milter để chứng minh không có quyền ghi |
| `ssh` | client | Đăng nhập gateway bằng tài khoản quản trị admin |
| `curl` | client | Đọc thư trong hộp thư qua IMAP |
| `doveadm` | mailstore | In tiêu đề các thư trong một hộp thư |
| `python3` | ai-milter | Gọi `/health` của AI Service, thử kết nối ra ngoài, chạy `thong_ke.py` |
| `python` | ai-service | Chạy `cham_diem.py` để chấm điểm URL, thử kết nối ra ngoài |
| `bash` | mọi container | Tùy chọn: gõ một lần sau khi mở Exec để dùng phím mũi tên lên gọi lại lệnh cũ |

## Kiểm tra trước khi demo

Bước 1. Mục Containers, mở rộng nhóm `congmail`: cả 8 container phải ở trạng thái Running.

Bước 2. Container `sender-legit`, tab Exec.

```
dig +short congty.lab MX
```

Tra bản ghi MX: thư gửi cho congty.lab phải tới mail.congty.lab.

```
dig +short mail.congty.lab
```

Tra IP của mail.congty.lab, phải là 203.0.113.10 (gateway).

```
dig +short doitac.lab TXT
```

Tra bản ghi SPF của doitac.lab: chỉ IP 203.0.113.20 được gửi thư.

```
dig +short _dmarc.doitac.lab TXT
```

Tra chính sách DMARC của doitac.lab: `p=reject`, thư giả mạo bị từ chối.

Bước 3. Container `dns`, tab Logs: thấy các dòng `query[MX] congty.lab from 203.0.113.20`, tức DNS lab vừa trả lời sender-legit.

Bước 4. Container `gateway`, tab Exec.

```
tail -n 5 /var/log/mail.log
```

In 5 dòng cuối nhật ký: OpenDMARC và Postfix đã khởi động.

Bước 5. Container `ai-milter`, tab Logs: dòng `AI Milter lắng nghe tại inet:9900@0.0.0.0` cho biết AI Milter đang chạy.

Bước 6. Container `ai-milter`, tab Exec.

```
python3 -c "import urllib.request; print(urllib.request.urlopen('http://172.16.10.12:8000/health').read().decode())"
```

Gọi AI Service qua mạng DMZ: mô hình đã nạp, có 16 đặc trưng, ngưỡng T1 và T2.

Bước 7. Container `ai-service`, tab Exec.

```
python cham_diem.py 'https://www.thuvienphapluat.vn/' 'https://www.webmail.congty-lab.com/' 'http://xacminh-taikhoan.online/dang-nhap?id=8812'
```

Chấm điểm URL của thư KB01, KB02, KB03: lần lượt allow (0.0000), quarantine (0.1148), block (1.0000).

## KB01. Thư hợp lệ và thư giả mạo tên miền đối tác

Bước 1. Container `sender-legit`, tab Exec.

```
swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
```

Gửi thư hợp lệ từ máy chủ của đối tác tới ketoan; máy gửi nhận `250 2.0.0 Ok: queued as`.

Bước 2. Container `gateway`, tab Exec.

```
tail -n 8 /var/log/mail.log
```

Xem OpenDMARC chấm `doitac.lab pass` và Postfix giao thư vào Mail Store (`status=sent`).

```
tail -n 1 /var/log/ai-milter/decisions.jsonl
```

Xem quyết định của AI Milter cho thư vừa gửi: `max_score` 0.0, `verdict` allow.

Bước 3. Container `ai-service`, tab Logs: dòng `POST /predict HTTP/1.1" 200 OK` từ 172.16.10.11 là lời gọi chấm điểm của AI Milter.

Bước 4. Container `mailstore`, tab Exec.

```
doveadm fetch -u ketoan@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict hdr.authentication-results" mailbox INBOX all
```

Xem thư đã vào hộp ketoan, có tiêu đề X-Phishing và kết quả `dmarc=pass`, `spf=pass`.

Bước 5. Container `client`, tab Exec.

```
curl -s --user "ketoan@congty.lab:matkhau123" "imap://192.168.20.10/INBOX" -X "UID SEARCH ALL"
```

Đăng nhập IMAP bằng tài khoản ketoan và liệt kê mã các thư trong INBOX.

```
curl -s --user "ketoan@congty.lab:matkhau123" "imap://192.168.20.10/INBOX;UID=1;SECTION=HEADER.FIELDS%20(FROM%20SUBJECT%20X-PHISHING-SCORE%20X-PHISHING-VERDICT)"
```

Đọc bốn trường tiêu đề của thư số 1 qua IMAP, giống máy nhân viên đọc thư.

Bước 6. Container `attacker`, tab Exec.

```
swaks --server mail.congty.lab --from giamdoc@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-gia-mao.eml"
```

Gửi thư mạo danh giamdoc@doitac.lab từ máy tấn công; nhận `550 5.7.1 rejected by DMARC policy`.

Bước 7. Container `gateway`, tab Exec.

```
tail -n 6 /var/log/mail.log
```

Xem OpenDMARC chấm `doitac.lab fail` và dòng `milter-reject` từ chối thư giả mạo.

## KB02. Thư có URL đáng ngờ bị cách ly, quản trị viên xử lý qua SSH

Bước 1. Container `attacker`, tab Exec.

```
swaks --server mail.congty.lab --from it-support@hotro-congty.lab --to nhanvien@congty.lab --data "@/mail-mau/kb02-cach-ly.eml"
```

Gửi thư có link đáng ngờ từ tên miền không có DMARC; máy gửi vẫn nhận `250 Ok` vì thư bị giữ lại chứ không bị từ chối.

Bước 2. Container `gateway`, tab Exec.

```
tail -n 5 /var/log/mail.log
```

Xem dòng `milter-hold`: AI Milter yêu cầu Postfix giữ thư.

```
tail -n 1 /var/log/ai-milter/decisions.jsonl
```

Xem URL lấy được từ phần HTML của thư, điểm 0.114833 và quyết định `quarantine`.

```
postqueue -p
```

Liệt kê hàng đợi: mã có dấu `!` ở cuối là thư đang bị giữ. Ghi lại mã này, bỏ dấu `!`.

Bước 3. Container `client`, tab Exec.

```
ssh admin@192.168.20.2
```

Đăng nhập SSH vào gateway từ mạng nội bộ. Lần đầu gõ `yes`, mật khẩu `admin123` (màn hình không hiện ký tự khi gõ). Dấu nhắc đổi thành `admin@mail:~$`.

Bước 4. Vẫn ở tab Exec của client, trong phiên SSH vừa mở.

```
sudo postqueue -p
```

Quản trị viên xem hàng đợi của gateway.

```
sudo postcat -q <queue_id> | grep -E "^(Subject|X-Phishing|Authentication-Results)"
```

In các dòng Subject, X-Phishing-Score, X-Phishing-Verdict và Authentication-Results của thư bị giữ.

```
tail -n 2 /var/log/ai-milter/decisions.jsonl
```

Đọc nhật ký quyết định của AI Milter từ tài khoản admin.

```
echo thu-ghi >> /var/log/ai-milter/decisions.jsonl
```

Thử ghi vào nhật ký; lỗi `Permission denied` chứng minh nhật ký chỉ cho đọc.

```
sudo postsuper -H <queue_id>
```

Thả thư khỏi hàng đợi giữ (`released from hold`).

```
sudo postqueue -i <queue_id>
```

Yêu cầu giao ngay thư vừa thả, không chờ lần quét hàng đợi kế tiếp.

```
exit
```

Thoát phiên SSH, quay về dấu nhắc `#` của client.

Bước 5. Container `mailstore`, tab Exec.

```
doveadm fetch -u nhanvien@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
```

Xác nhận thư đã vào hộp nhanvien, tiêu đề vẫn ghi `quarantine`.

Cách xử lý thứ hai, xóa thư:

Bước 6. Container `attacker`, tab Exec: gửi lại thư bằng lệnh swaks ở bước 1.

Bước 7. Container `gateway`, tab Exec.

```
postqueue -p
```

Lấy mã hàng đợi của thư mới.

Bước 8. Container `client`, tab Exec.

```
ssh admin@192.168.20.2
```

Đăng nhập lại gateway, mật khẩu `admin123`.

```
sudo postsuper -d <queue_id>
```

Xóa thư phishing khỏi hàng đợi (`removed`).

```
sudo postqueue -p
```

Kiểm tra hàng đợi đã trống (`Mail queue is empty`).

```
exit
```

Thoát phiên SSH.

## KB03. Thư có URL phishing bị chặn

Bước 1. Container `attacker`, tab Exec.

```
swaks --server mail.congty.lab --from canhbao@nganhang-vn.lab --to nhanvien@congty.lab --data "@/mail-mau/kb03-chan.eml"
```

Gửi thư có link phishing; nhận `550 5.7.1 Message rejected: phishing URL detected`.

Bước 2. Container `gateway`, tab Exec.

```
tail -n 3 /var/log/mail.log
```

Xem dòng `milter-reject` do AI Milter từ chối thư.

```
tail -n 1 /var/log/ai-milter/decisions.jsonl
```

Xem điểm 1.0 và quyết định `block`.

```
postqueue -p
```

Hàng đợi trống: thư bị chặn không được lưu trên gateway.

## PCN3. Đo độ trễ của AI Milter (làm trước KB05)

Bước 1. Container `sender-legit`, tab Exec.

```
sh /mail-mau/gui-loat.sh 30
```

Gửi liên tiếp 30 thư hợp lệ có URL.

Bước 2. Container `ai-milter`, tab Exec.

```
python3 thong_ke.py --cuoi 30
```

Tính độ trễ trung bình, p50, p95 của 30 thư cuối; dòng cuối phải là `PCN3 (p95 <= 2000 ms): ĐẠT`.

## KB04. Quét cổng từ Internet giả lập

Bước 1. Container `attacker`, tab Exec.

```
nmap -Pn -p- 203.0.113.10
```

Quét đủ 65.535 cổng TCP của gateway; chỉ cổng 25 (SMTP) mở.

```
nmap -Pn -p 22,24,143,8000,9900 172.16.10.11 172.16.10.12 192.168.20.10 192.168.20.2
```

Quét các cổng dịch vụ ở vùng DMZ và Internal; tất cả `filtered`.

```
nc -zv -w 3 172.16.10.12 8000
```

Thử kết nối thẳng tới AI Service; báo `timed out`.

Bước 2. Container `ai-service`, tab Exec.

```
python -c "import socket; socket.create_connection(('203.0.113.53', 53), timeout=3)"
```

Thử kết nối từ AI Service ra vùng External; báo `Network is unreachable`.

Bước 3. Container `ai-milter`, tab Exec.

```
python3 -c "import socket; socket.create_connection(('203.0.113.53', 53), timeout=3)"
```

Thử tương tự từ AI Milter; cũng báo `Network is unreachable`.

Bước 4. Container `gateway`, tab Inspect: mục `Networks` có ba mạng với IP 203.0.113.10, 172.16.10.10, 192.168.20.2.

Bước 5. Container `ai-service`, tab Inspect: mục `Networks` chỉ có congmail_net_dmz (172.16.10.12).

## KB05. Lớp AI gặp sự cố

Bước 1. Mục Containers, dòng `ai-service`, bấm nút Stop (hình vuông): giả lập AI Service bị sập. Chờ trạng thái Exited.

Bước 2. Container `attacker`, tab Exec.

```
swaks --server mail.congty.lab --from it-support@hotro-congty.lab --to nhanvien@congty.lab --data "@/mail-mau/kb05-du-phong.eml"
```

Gửi thư có link dạng IP khi AI không trả lời; lệnh chậm khoảng 2 giây.

Bước 3. Container `sender-legit`, tab Exec.

```
swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
```

Gửi thư hợp lệ khi AI không trả lời.

Bước 4. Container `gateway`, tab Exec.

```
tail -n 2 /var/log/ai-milter/decisions.jsonl
```

Xem luật dự phòng: thư kb05 bị `quarantine` (`timeout; fallback=ip_host`), thư hợp lệ được `allow` (`timeout`).

```
postqueue -p
```

Thư kb05 đang bị giữ trong hàng đợi.

Bước 5. Container `mailstore`, tab Exec.

```
doveadm fetch -u ketoan@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
```

Thư hợp lệ mới nhất có `x-phishing-verdict: ai-unavailable`.

Bước 6. Mục Containers, dòng `ai-service`, bấm nút Start.

Bước 7. Container `ai-milter`, tab Exec.

```
python3 -c "import urllib.request; print(urllib.request.urlopen('http://172.16.10.12:8000/health').read().decode())"
```

Chờ AI Service nạp xong mô hình: chạy lại tới khi in `"status":"ok"`; lỗi `Connection refused` nghĩa là chưa xong.

Bước 8. Mục Containers, dòng `ai-service`, menu ba chấm, chọn Pause: giả lập AI Service bị treo.

Bước 9. Container `sender-legit`, tab Exec.

```
swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
```

Gửi thư hợp lệ khi AI Service bị treo.

Bước 10. Container `gateway`, tab Exec.

```
tail -n 1 /var/log/ai-milter/decisions.jsonl
```

Xem `timeout`, `latency_ms` khoảng 2000: AI Milter không chờ quá 2 giây.

Bước 11. Mục Containers, dòng `ai-service`, menu ba chấm, chọn Resume.

Bước 12. Mục Containers, dòng `ai-milter`, bấm nút Stop: giả lập AI Milter bị sập.

Bước 13. Container `sender-legit`, tab Exec.

```
swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
```

Gửi thư hợp lệ khi AI Milter dừng; vẫn nhận `250 Ok`, chậm khoảng 5 giây.

Bước 14. Container `gateway`, tab Exec.

```
tail -n 10 /var/log/mail.log
```

Xem `warning: connect to Milter service ...` rồi `status=sent`: Postfix bỏ qua AI Milter và vẫn giao thư.

Bước 15. Container `mailstore`, tab Exec.

```
doveadm fetch -u ketoan@congty.lab "hdr.date hdr.x-phishing-verdict" mailbox INBOX all
```

Thư mới nhất không có X-Phishing-Verdict vì không đi qua AI Milter.

Bước 16. Mục Containers, dòng `ai-milter`, bấm nút Start.

Bước 17. Container `gateway`, tab Exec.

```
postsuper -d ALL
```

Xóa thư kb05 còn trong hàng đợi để dọn dẹp sau kịch bản.

## KB06. Dùng gateway làm open relay

Bước 1. Container `attacker`, tab Exec.

```
swaks --server mail.congty.lab --from attacker@attacker.lab --to nannhan@vidu.org
```

Nhờ gateway chuyển thư ra tên miền bên ngoài; bị từ chối `554 5.7.1 Relay access denied`.

```
swaks --server mail.congty.lab --from attacker@attacker.lab --to ketoan@doitac.lab
```

Thử chuyển thư tới tên miền đối tác; cũng bị `554 Relay access denied`.

```
swaks --server mail.congty.lab --from attacker@attacker.lab --to khongton@congty.lab
```

Gửi tới hộp thư không tồn tại của congty.lab; bị `550 5.1.1 User unknown`.

Bước 2. Container `gateway`, tab Exec.

```
tail -n 3 /var/log/mail.log
```

Xem dòng `NOQUEUE: reject: RCPT from attacker` của các lần từ chối.

## Demo thêm: ba thư hợp lệ

Bước 1. Container `sender-legit`, tab Exec.

```
sh /mail-mau/hop-le/gui-hop-le.sh
```

Gửi lần lượt ba thư hợp lệ trong `mail-mau/hop-le/`; mỗi thư nhận `250 Ok`.

Muốn gửi từng thư thay cho script, dùng một trong ba lệnh sau, cũng trong sender-legit:

```
swaks --server mail.congty.lab --from ketoan@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/hop-le/hl01-nhac-thue.eml"
```

Gửi thư nhắc nộp thuế tới ketoan.

```
swaks --server mail.congty.lab --from bantin@doitac.lab --to nhanvien@congty.lab --data "@/mail-mau/hop-le/hl02-ban-tin.eml"
```

Gửi bản tin thị trường có hai link tới nhanvien.

```
swaks --server mail.congty.lab --from giamdoc@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/hop-le/hl03-moi-hoi-thao.eml"
```

Gửi thư mời hội thảo có hai link tới ketoan.

Bước 2. Container `gateway`, tab Exec.

```
tail -n 3 /var/log/ai-milter/decisions.jsonl
```

Xem ba thư đều `allow`, điểm 0.0.

Bước 3. Container `mailstore`, tab Exec.

```
doveadm fetch -u ketoan@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
```

Xem hai thư hl01 và hl03 trong hộp ketoan.

```
doveadm fetch -u nhanvien@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
```

Xem thư hl02 trong hộp nhanvien.

## Lấy minh chứng

Bước 1. Container `gateway`, tab Files: mở `/var/log/mail.log`, nhấp chuột phải vào tệp để tải về, lưu vào `ket-qua/mail.log`.

Bước 2. Container `ai-milter`, tab Files: mở `/var/log/ai-milter/decisions.jsonl`, tải về và lưu vào `ket-qua/decisions.jsonl`.

Bước 3. Container `ai-milter`, tab Exec.

```
python3 thong_ke.py
```

Thống kê toàn bộ nhật ký sau buổi demo. Dòng PCN3 ở đây báo KHÔNG ĐẠT là bình thường vì có các thư KB05 chờ 2 giây.
