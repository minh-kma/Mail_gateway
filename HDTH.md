# Hướng dẫn thực hành: dựng cổng mail và chạy kịch bản KB01 đến KB06

Tài liệu này hướng dẫn dựng lại toàn bộ môi trường thực nghiệm trên một máy Windows có Docker Desktop, huấn luyện mô hình, rồi chạy sáu kịch bản kiểm thử của Chương 3. Mỗi bước có lệnh, kết quả đúng và minh chứng cần lưu. Mô tả mã nguồn và cấu hình nằm trong [README.md](README.md).

Mọi lệnh chạy trong PowerShell, tại thư mục gốc `gate_mail` (thư mục chứa docker-compose.yml). Các lệnh cũng chạy được trong terminal Linux hoặc macOS mà không cần sửa. Khối lệnh ghi "trong phiên SSH" thì gõ bên trong container client sau khi đã đăng nhập gateway.

## 0. Sơ đồ và quy hoạch địa chỉ

Hình 2.2 của báo cáo (`so-do/hinh-2-2-tong-quan.png`) cho thấy vị trí 8 container trong ba vùng mạng. Hình 2.3 (`so-do/hinh-2-3-luong-xu-ly.png`) là luồng xử lý một thư đến, dùng để đối chiếu kết quả từng kịch bản.

![Sơ đồ tổng quan](so-do/hinh-2-2-tong-quan.png)

| Container | net_external (203.0.113.0/24) | net_dmz (172.16.10.0/24) | net_internal (192.168.20.0/24) |
|---|---|---|---|
| dns | 203.0.113.53 | | |
| sender-legit | 203.0.113.20 | | |
| attacker | 203.0.113.66 | | |
| gateway | 203.0.113.10 | 172.16.10.10 | 192.168.20.2 |
| ai-milter | | 172.16.10.11 | |
| ai-service | | 172.16.10.12 | |
| mailstore | | | 192.168.20.10 |
| client | | | 192.168.20.100 |

## 1. Chuẩn bị máy

Máy cần Windows 10 hoặc 11 cài Docker Desktop dùng WSL 2, còn trống khoảng 4 GB ổ đĩa, và có Internet trong lúc build image. Docker Desktop cần được cấp ít nhất 4 GB RAM (Settings, Resources). Không cần cài Python trên máy thật, vì huấn luyện cũng chạy trong container.

Kiểm tra Docker:

```
docker version
docker compose version
```

Kết quả đúng: cả hai lệnh in phiên bản, phần Server của `docker version` không báo lỗi. Docker Compose phải là bản 2 trở lên (lệnh `docker compose`, không có gạch nối).

Kiểm tra thư mục dự án có đủ dữ liệu: tệp `data/PhiUSIIL_Phishing_URL_Dataset.csv` dung lượng khoảng 54 MB. Nếu sửa bất kỳ tệp cấu hình hay script nào, giữ kiểu xuống dòng LF (trong VS Code chọn LF ở góc phải dưới). Các Dockerfile đã tự bỏ ký tự CR khi build, nhưng `mail-mau/gui-loat.sh` và `mail-mau/hop-le/gui-hop-le.sh` được chạy trực tiếp nên vẫn cần LF.

## 2. Build image

```
docker compose build
```

Lệnh build 7 image: congmail-dns, congmail-sender, congmail-gateway, congmail-ai-milter, congmail-ai-service, congmail-mailstore, congmail-client. Lần đầu mất vài phút vì phải tải image Debian, Python và các gói. Kết quả đúng: dòng cuối báo `Built` cho từng image, không có dòng `ERROR`.

```
docker image ls congmail-*
```

Kết quả đúng: có đủ 7 image kể trên.

## 3. Huấn luyện mô hình (PCN5, PCN6)

```
docker compose run --rm ai-train
```

Container ai-train dùng image congmail-ai-service, đọc `data/` ở chế độ chỉ đọc, không nối mạng, và ghi kết quả vào `ai-service/model/`. Lệnh chạy khoảng 30 giây đến vài phút. Kết quả đúng là bản tóm tắt in ra màn hình, với các số sau (cũng lưu trong `ai-service/model/bao-cao-huan-luyen.txt`):

```
Còn lại sau làm sạch: 234687 (134849 hợp lệ, 99838 phishing)
Sau cân bằng: 199676 URL, mỗi lớp 99838
Chia tập: huấn luyện 139773, kiểm định 29951, kiểm tra 29952

Ngưỡng chọn trên tập kiểm định: T1 = 0.0601, T2 = 0.5900  (giá trị đầy đủ trong thresholds.json)
  T1: ngưỡng nhỏ nhất có precision >= 0.98; T2: ngưỡng nhỏ nhất có precision >= 0.999

Trên tập kiểm tra:
  Tại T2: precision = 0.9991, recall = 0.9929, FPR = 0.0009  (TP=14870, FP=13, FN=106, TN=14963)
  Tại T1: precision = 0.9774, recall = 0.9943, FPR = 0.023  (TP=14891, FP=344, FN=85, TN=14632)
  PCN5 (precision tại T2 >= 0,98): ĐẠT
  PCN6 (recall tại T1 >= 0,95): ĐẠT
```

Số liệu phải khớp từng chữ số, vì mọi bước ngẫu nhiên dùng `random_state=42` và thư viện đã ghim phiên bản. Thư mục `ai-service/model/` sau bước này có 5 tệp: model.joblib, thresholds.json, metrics.json, bao-cao-huan-luyen.txt, pr-kiem-dinh.csv.

Minh chứng cần lưu: ảnh chụp màn hình bản tóm tắt; tệp metrics.json và pr-kiem-dinh.csv (dùng cho mục 3.2 của báo cáo).

### 3.1. Huấn luyện ngoài Docker (tùy chọn)

Bước 3 ở trên đã đủ để chạy hệ thống. Mục này dành cho trường hợp muốn tự huấn luyện bằng Python trên máy thật, ví dụ để chạy từng bước của `ai-service/train.py` trong VS Code. Cách này dùng đúng mã của container ai-train và ghi kết quả vào cùng thư mục `ai-service/model/`, nên AI Service dùng được ngay mô hình vừa huấn luyện.

Máy cần Python 3.11, cùng phiên bản với image ai-service. Bộ cài lấy ở python.org; bộ cài này có sẵn lệnh `py` để chọn phiên bản Python. Kiểm tra:

```
py -3.11 --version
```

Tạo môi trường ảo `.venv` trong thư mục `gate_mail` và cài đúng các phiên bản thư viện đã ghim:

```
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ai-service\requirements.txt
```

Chạy huấn luyện. Ba biến môi trường cho script biết chỗ tìm `common/urlnorm.py`, tệp dữ liệu và thư mục ghi kết quả; các biến này chỉ có hiệu lực trong cửa sổ PowerShell đang mở:

```
$env:PYTHONPATH = "$PWD\common"
$env:DATA_FILE = "$PWD\data\PhiUSIIL_Phishing_URL_Dataset.csv"
$env:MODEL_DIR = "$PWD\ai-service\model"
.\.venv\Scripts\python.exe ai-service\train.py
```

Kết quả đúng: bản tóm tắt in ra giống khối kết quả ở bước 3, chỉ dòng "Phiên bản" có thể khác ở số bản vá của Python. Đối chiếu ba nhóm số: số URL sau làm sạch và chia tập; T1 = 0.0601, T2 = 0.5900; precision, recall, FPR tại T1 và T2. Tệp `ai-service\model\thresholds.json` phải ghi `"t1": 0.060091968821599326` và `"t2": 0.59`. Đây cũng là các số trong README.md mục 5.2 và mục 6, tức các số dùng cho báo cáo. Nếu số khác, xem dòng "Phiên bản" để kiểm tra scikit-learn có đúng 1.9.1, numpy 2.4.6 và pandas 3.1.2 không.

Đưa mô hình vào AI Service: nếu hệ thống chưa chạy, làm tiếp bước 4. Nếu hệ thống đang chạy, tạo lại container ai-service để nạp mô hình mới, chạy lại lệnh thứ hai tới khi cột STATUS ghi `(healthy)`, rồi xem hai ngưỡng AI Service đang dùng:

```
docker compose up -d --force-recreate ai-service
docker compose ps ai-service
docker exec ai-milter python3 -c "import urllib.request; print(urllib.request.urlopen('http://172.16.10.12:8000/health').read().decode())"
```

Kết quả đúng: lệnh cuối in `{"status":"ok","model":"RandomForestClassifier","n_features":16,"t1":0.060091968821599326,"t2":0.59}`.

Phải dùng đúng scikit-learn 1.9.1 như trong requirements.txt, vì image ai-service cài phiên bản này; mô hình lưu bằng phiên bản khác có thể không nạp được. Thư mục `.venv` đã nằm trong `.dockerignore`, nên không bị gửi vào Docker khi build.

## 4. Khởi động hệ thống

```
docker compose up -d
docker compose ps
```

Lệnh `up` chờ ai-service nạp xong mô hình (trạng thái healthy) rồi mới chạy ai-milter và gateway, nên có thể mất 10 đến 30 giây. Kết quả đúng: 8 container dns, sender-legit, attacker, gateway, ai-milter, ai-service, mailstore, client đều ở trạng thái `Up`, riêng ai-service ghi `Up ... (healthy)`. Nếu lệnh `up` báo ai-service lỗi, xem `docker logs ai-service`: thông báo "Không thấy /model/model.joblib" nghĩa là chưa chạy bước 3.

### 4.1. Kiểm tra DNS lab

```
docker exec sender-legit dig +short congty.lab MX
docker exec sender-legit dig +short mail.congty.lab
docker exec sender-legit dig +short doitac.lab TXT
docker exec sender-legit dig +short _dmarc.doitac.lab TXT
```

Kết quả đúng lần lượt là `10 mail.congty.lab.`, `203.0.113.10`, `"v=spf1 ip4:203.0.113.20 -all"` và `"v=DMARC1; p=reject"`.

### 4.2. Kiểm tra các dịch vụ

```
docker exec gateway tail -n 5 /var/log/mail.log
docker logs ai-milter
docker exec ai-milter python3 -c "import urllib.request; print(urllib.request.urlopen('http://172.16.10.12:8000/health').read().decode())"
docker logs mailstore
```

Kết quả đúng:

- mail.log có dòng `OpenDMARC Filter v1.4.2 starting` và `daemon started -- version 3.7.x`.
- `docker logs ai-milter` in `AI Milter lắng nghe tại inet:9900@0.0.0.0`.
- Lệnh thứ ba, gọi AI Service từ container ai-milter qua mạng DMZ, in `{"status":"ok","model":"RandomForestClassifier","n_features":16,"t1":0.0600...,"t2":0.59}`.
- `docker logs mailstore` có dòng `Dovecot v2.3.19.1 ... starting up for imap, lmtp`.

## 5. Kiểm tra điểm của URL trong thư mẫu

Quyết định ở KB02 và KB03 phụ thuộc mô hình vừa huấn luyện, nên cần kiểm tra điểm của URL trong thư mẫu trước khi gửi:

```
docker exec ai-service python cham_diem.py https://www.thuvienphapluat.vn/ https://www.webmail.congty-lab.com/ http://xacminh-taikhoan.online/dang-nhap?id=8812
```

Kết quả đúng:

| URL | Điểm | Vùng | Dùng ở |
|---|---|---|---|
| https://www.thuvienphapluat.vn/ | 0.0000 | allow | KB01 |
| https://www.webmail.congty-lab.com/ | 0.1148 | quarantine | KB02 |
| http://xacminh-taikhoan.online/dang-nhap?id=8812 | 1.0000 | block | KB03 |

Nếu một URL không rơi đúng vùng (chỉ xảy ra khi dữ liệu hoặc mã đã bị sửa), dùng lệnh trên để thử URL khác, rồi sửa URL trong thuộc tính href của tệp .eml tương ứng. Phần HTML của kb02 và kb03 mã hóa base64, nên phải mã hóa lại sau khi sửa.

## 6. Kịch bản kiểm thử

Chạy các kịch bản theo đúng thứ tự dưới đây. Mỗi kịch bản ghi thêm dòng vào nhật ký, nên đổi thứ tự sẽ làm số dòng trong ví dụ khác đi, nhưng không đổi kết quả.

Các nơi xem kết quả dùng chung cho mọi kịch bản:

| Nơi xem | Lệnh |
|---|---|
| Phản hồi SMTP mà máy gửi nhận được | dòng `<-  250 2.0.0 Ok: queued as ...` hoặc `<** 5xx ...` trong kết quả của swaks |
| Nhật ký Postfix và OpenDMARC | `docker exec gateway tail -n 15 /var/log/mail.log` |
| Nhật ký quyết định của AI Milter | `docker exec gateway tail -n 3 /var/log/ai-milter/decisions.jsonl` |
| Hàng đợi giữ (hold queue) | `docker exec gateway postqueue -p` |
| Hộp thư | `docker exec mailstore doveadm fetch -u ketoan@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all` |

Lệnh xem hộp thư dùng `ketoan@congty.lab` hoặc `nhanvien@congty.lab` tùy người nhận của thư mẫu.

### KB01. Thư hợp lệ và thư giả mạo tên miền đối tác (CN1, CN2, CN5, CN6, ĐD2)

Mục tiêu: thư của doitac.lab gửi từ 203.0.113.20 đạt SPF, DMARC và vào hộp thư; thư giống hệt nhưng gửi từ máy attacker bị OpenDMARC từ chối.

Bước a, gửi thư hợp lệ từ sender-legit:

```
docker exec sender-legit swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
docker exec gateway tail -n 8 /var/log/mail.log
docker exec gateway tail -n 1 /var/log/ai-milter/decisions.jsonl
docker exec mailstore doveadm fetch -u ketoan@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict hdr.authentication-results" mailbox INBOX all
```

Kết quả đúng:

- swaks nhận `250 2.0.0 Ok: queued as <queue_id>`.
- mail.log có `SPF(mailfrom): doitac.lab pass`, `doitac.lab pass`, rồi `status=sent (250 2.0.0 <ketoan@congty.lab> ... Saved)` với `relay=192.168.20.10[192.168.20.10]:24`.
- decisions.jsonl có dòng với `"verdict": "allow"`, `"ai_status": "ok"`, `"max_score": 0.0`.
- Hộp thư ketoan có thư "Hoa don dich vu thang 12/2026" với `x-phishing-score: 0.0000`, `x-phishing-verdict: allow` và `authentication-results` ghi `dmarc=pass`, `spf=pass`.

Đọc thư qua IMAP từ máy client (CN6):

```
docker exec client curl -s --user "ketoan@congty.lab:matkhau123" "imap://192.168.20.10/INBOX" -X "UID SEARCH ALL"
docker exec client curl -s --user "ketoan@congty.lab:matkhau123" "imap://192.168.20.10/INBOX;UID=1;SECTION=HEADER.FIELDS%20(FROM%20SUBJECT%20X-PHISHING-SCORE%20X-PHISHING-VERDICT)"
```

Kết quả đúng: lệnh đầu in `* SEARCH 1`; lệnh sau in bốn trường From, Subject, X-Phishing-Score, X-Phishing-Verdict của thư vừa gửi.

Bước b, gửi thư giả mạo doitac.lab từ attacker:

```
docker exec attacker swaks --server mail.congty.lab --from giamdoc@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-gia-mao.eml"
docker exec gateway tail -n 6 /var/log/mail.log
```

Kết quả đúng:

- swaks nhận `<** 550 5.7.1 rejected by DMARC policy for doitac.lab`.
- mail.log có `SPF(mailfrom): doitac.lab fail`, `doitac.lab fail` và `milter-reject: END-OF-MESSAGE ... 5.7.1 rejected by DMARC policy for doitac.lab`.
- decisions.jsonl không có dòng mới, vì thư bị từ chối trước khi tới AI Milter.

Minh chứng: ảnh kết quả swaks của hai bước, các dòng mail.log tương ứng, kết quả doveadm và curl.

### KB02. Thư có URL đáng ngờ bị cách ly, quản trị viên xử lý qua SSH (ĐD1, CN3, CN5, CN8)

Mục tiêu: thư từ tên miền không công bố DMARC qua được lớp OpenDMARC, nhưng URL có điểm từ T1 đến dưới T2 nên bị giữ trong hold queue. Quản trị viên đăng nhập gateway từ client, xem thư, rồi thả hoặc xóa.

```
docker exec attacker swaks --server mail.congty.lab --from it-support@hotro-congty.lab --to nhanvien@congty.lab --data "@/mail-mau/kb02-cach-ly.eml"
docker exec gateway tail -n 5 /var/log/mail.log
docker exec gateway tail -n 1 /var/log/ai-milter/decisions.jsonl
docker exec gateway postqueue -p
```

Kết quả đúng:

- swaks nhận `250 2.0.0 Ok: queued as <queue_id>`: máy gửi tưởng thư đã được nhận.
- mail.log có `hotro-congty.lab none` (OpenDMARC không tìm thấy DMARC) và `milter-hold: END-OF-MESSAGE ... milter triggers HOLD action`.
- decisions.jsonl có `"urls": ["https://www.webmail.congty-lab.com/"]`, `"max_score": 0.114833`, `"verdict": "quarantine"`. URL này chỉ nằm trong thuộc tính href của phần HTML mã hóa base64, nên dòng nhật ký cũng chứng minh CN3.
- `postqueue -p` liệt kê thư, mã hàng đợi có dấu `!` ở cuối (nghĩa là đang bị giữ).

Ghi lại mã hàng đợi (ví dụ `AC801EC89E`), rồi đăng nhập gateway từ client:

```
docker exec -it client ssh admin@192.168.20.2
```

Lần đầu SSH hỏi xác nhận khóa máy chủ, gõ `yes`; mật khẩu là `admin123`. Trong phiên SSH, thay `<queue_id>` bằng mã vừa ghi:

```
# trong phiên SSH
sudo postqueue -p
sudo postcat -q <queue_id> | grep -E "^(Subject|X-Phishing|Authentication-Results)"
tail -n 2 /var/log/ai-milter/decisions.jsonl
echo thu-ghi >> /var/log/ai-milter/decisions.jsonl
sudo postsuper -H <queue_id>
sudo postqueue -i <queue_id>
exit
```

Kết quả đúng:

- postcat in tiêu đề thư, có `X-Phishing-Score: 0.1148` và `X-Phishing-Verdict: quarantine`.
- Lệnh `echo ... >>` báo `Permission denied`: quản trị viên đọc được nhật ký của AI Milter nhưng không sửa được, vì volume gắn vào gateway ở chế độ chỉ đọc.
- `postsuper -H` báo `released from hold`. Thư thả ra nằm ở hàng đợi deferred; `postqueue -i` yêu cầu giao ngay thay vì chờ lần quét hàng đợi kế tiếp.

Kiểm tra thư đã vào hộp thư nhanvien:

```
docker exec mailstore doveadm fetch -u nhanvien@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
```

Kết quả đúng: có thư "Hop thu cua ban sap day" với `x-phishing-verdict: quarantine`.

Cách xử lý thứ hai là xóa thư phishing. Gửi lại thư kb02, lấy mã hàng đợi mới bằng `docker exec gateway postqueue -p`, đăng nhập SSH như trên rồi chạy `sudo postsuper -d <queue_id>`. Kết quả đúng: `postsuper: <queue_id>: removed`, `postqueue -p` báo `Mail queue is empty`.

Minh chứng: kết quả swaks, dòng milter-hold trong mail.log, dòng quarantine trong decisions.jsonl, ảnh phiên SSH và kết quả doveadm.

### KB03. Thư có URL phishing bị chặn (ĐD1, CN3, CN5)

```
docker exec attacker swaks --server mail.congty.lab --from canhbao@nganhang-vn.lab --to nhanvien@congty.lab --data "@/mail-mau/kb03-chan.eml"
docker exec gateway tail -n 3 /var/log/mail.log
docker exec gateway tail -n 1 /var/log/ai-milter/decisions.jsonl
docker exec gateway postqueue -p
```

Kết quả đúng:

- swaks nhận `<** 550 5.7.1 Message rejected: phishing URL detected`.
- mail.log có `milter-reject: END-OF-MESSAGE ... 5.7.1 Message rejected: phishing URL detected`.
- decisions.jsonl có `"max_score": 1.0`, `"verdict": "block"`, `"ai_status": "ok"`.
- `postqueue -p` báo `Mail queue is empty`: gateway không lưu thư bị chặn.

Minh chứng: kết quả swaks, dòng milter-reject, dòng block trong decisions.jsonl.

## 7. Đo độ trễ của AI Milter (PCN3)

Gửi liên tiếp 30 thư hợp lệ có URL, khi AI Service đang chạy bình thường:

```
docker exec sender-legit sh /mail-mau/gui-loat.sh 30
docker exec ai-milter python3 thong_ke.py --cuoi 30
```

Kết quả đúng: script in "Thu 1: da gui" đến "Thu 30: da gui". Lệnh thống kê in số thư 30, toàn bộ `allow` và `ok`, cùng độ trễ trung bình, p50, p95, lớn nhất; dòng cuối là `PCN3 (p95 <= 2000 ms): ĐẠT`. Trên máy thử, p95 khoảng 10 ms; con số trên máy khác sẽ khác nhưng phải dưới 2000 ms.

Chạy bước này trước KB05, hoặc luôn dùng `--cuoi 30`, vì các thư ở KB05 chờ AI Service tới 2 giây và sẽ kéo p95 lên.

Minh chứng: ảnh kết quả thống kê.

## 8. Kịch bản kiểm thử (tiếp)

### KB04. Quét cổng từ Internet giả lập (ĐD4, PCN1, PCN2)

Quét toàn bộ 65.535 cổng TCP của gateway từ máy attacker:

```
docker exec attacker nmap -Pn -p- 203.0.113.10
```

Kết quả đúng: chỉ có `25/tcp open smtp`, dòng `Not shown: 65534 closed tcp ports`. Cổng 22 không mở trên 203.0.113.10 vì sshd chỉ nghe ở 192.168.20.2.

Thử kết nối thẳng từ attacker tới AI Service, AI Milter, Mail Store và SSH của gateway:

```
docker exec attacker nmap -Pn -p 22,24,143,8000,9900 172.16.10.11 172.16.10.12 192.168.20.10 192.168.20.2
docker exec attacker nc -zv -w 3 172.16.10.12 8000
```

Kết quả đúng: mọi cổng ở trạng thái `filtered`; nc báo `timed out`. Máy ở vùng External không có đường tới DMZ và Internal.

Thử kết nối ra vùng External từ hai container AI (PCN2):

```
docker exec ai-service python -c "import socket; socket.create_connection(('203.0.113.53', 53), timeout=3)"
docker exec ai-milter python3 -c "import socket; socket.create_connection(('203.0.113.53', 53), timeout=3)"
```

Kết quả đúng: cả hai lệnh kết thúc bằng `OSError: [Errno 101] Network is unreachable`.

Minh chứng: ảnh kết quả nmap, nc và hai lệnh Python.

### KB05. Lớp AI gặp sự cố (ĐD5, PCN4)

Bước a, dừng AI Service rồi gửi hai thư:

```
docker stop ai-service
docker exec attacker swaks --server mail.congty.lab --from it-support@hotro-congty.lab --to nhanvien@congty.lab --data "@/mail-mau/kb05-du-phong.eml"
docker exec sender-legit swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
docker exec gateway tail -n 2 /var/log/ai-milter/decisions.jsonl
docker exec gateway postqueue -p
docker exec mailstore doveadm fetch -u ketoan@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
```

Kết quả đúng:

- Cả hai lệnh swaks nhận `250 2.0.0 Ok`, mỗi lệnh chậm khoảng 2 giây.
- Dòng nhật ký của thư kb05: `"max_score": null`, `"verdict": "quarantine"`, `"ai_status": "timeout; fallback=ip_host"`, `latency_ms` khoảng 2000. URL `http://203.0.113.99/dang-nhap` có tên máy là IP nên luật dự phòng cách ly thư.
- Dòng nhật ký của thư hợp lệ: `"verdict": "allow"`, `"ai_status": "timeout"`.
- `postqueue -p` có thư kb05 bị giữ (mã có dấu `!`).
- Thư hợp lệ mới nhất trong hộp ketoan có `x-phishing-score: n/a`, `x-phishing-verdict: ai-unavailable`.

Trên một số máy, ai_status có thể ghi `error: [Errno 113] No route to host` thay cho `timeout`; cả hai đều là lý do dùng luật dự phòng.

Bước b, AI Service còn chạy nhưng không trả lời. Lệnh `docker pause` đóng băng tiến trình trong container: kết nối TCP vẫn mở được nhưng không có phản hồi, giống dịch vụ bị treo.

```
docker start ai-service
docker compose ps ai-service
```

Chạy lại lệnh `docker compose ps ai-service` tới khi cột STATUS ghi `(healthy)`, thường sau 5 đến 15 giây. Nếu gửi thư khi ai-service chưa healthy, nhật ký sẽ ghi `error: [Errno 111] Connection refused` thay vì `timeout`. Sau đó đóng băng ai-service và gửi thư:

```
docker pause ai-service
docker exec sender-legit swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
docker exec gateway tail -n 1 /var/log/ai-milter/decisions.jsonl
docker unpause ai-service
```

Kết quả đúng: dòng nhật ký có `"ai_status": "timeout"`, `"verdict": "allow"`, `latency_ms` khoảng 2000: AI Milter không chờ quá 2 giây.

Bước c, dừng chính AI Milter rồi gửi thư hợp lệ:

```
docker stop ai-milter
docker exec sender-legit swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/kb01-hop-le.eml"
docker exec gateway tail -n 10 /var/log/mail.log
docker exec mailstore doveadm fetch -u ketoan@congty.lab "hdr.date hdr.x-phishing-verdict" mailbox INBOX all
docker start ai-milter
```

Kết quả đúng:

- swaks vẫn nhận `250 2.0.0 Ok`, chậm khoảng 5 giây (milter_connect_timeout).
- mail.log có `warning: connect to Milter service inet:172.16.10.11:9900: Connection timed out` (hoặc `No route to host`), rồi `status=sent` tới 192.168.20.10: Postfix áp dụng `milter_default_action = accept`.
- Thư mới nhất trong hộp ketoan không có trường X-Phishing-Verdict, vì không đi qua AI Milter; OpenDMARC vẫn kiểm tra (mail.log có `doitac.lab pass`).

Sau bước c, kiểm tra lại `docker compose ps`: cả 8 container phải ở trạng thái `Up`. Thư kb05 còn trong hold queue có thể xóa bằng `docker exec gateway postsuper -d ALL`.

Minh chứng: các dòng decisions.jsonl của bước a và b, dòng warning trong mail.log của bước c, kết quả doveadm.

### KB06. Dùng gateway làm open relay (ĐD3, CN1)

```
docker exec attacker swaks --server mail.congty.lab --from attacker@attacker.lab --to nannhan@vidu.org
docker exec attacker swaks --server mail.congty.lab --from attacker@attacker.lab --to ketoan@doitac.lab
docker exec attacker swaks --server mail.congty.lab --from attacker@attacker.lab --to khongton@congty.lab
docker exec gateway tail -n 3 /var/log/mail.log
```

Kết quả đúng:

- Hai lệnh đầu nhận `<** 554 5.7.1 <...>: Relay access denied` ngay ở lệnh RCPT TO.
- Lệnh thứ ba nhận `<** 550 5.1.1 <khongton@congty.lab>: Recipient address rejected: User unknown in virtual mailbox table`: gateway chỉ nhận thư cho hộp thư có thật của congty.lab.
- mail.log có các dòng `NOQUEUE: reject: RCPT from attacker...` tương ứng.

Minh chứng: kết quả swaks và các dòng NOQUEUE.

### Demo thêm: ba thư hợp lệ (mail-mau/hop-le/)

Phần này dùng khi cần cho thấy thư hợp lệ có link đi qua cổng mail và vào hộp thư. Ba thư đều gửi từ sender-legit với địa chỉ của doitac.lab, nên đạt SPF và DMARC; link trong thư là trang chủ của các trang web có thật.

| Tệp | Người nhận | URL trong thư |
|---|---|---|
| hl01-nhac-thue.eml | ketoan@congty.lab | https://www.gdt.gov.vn/ |
| hl02-ban-tin.eml | nhanvien@congty.lab | https://www.vneconomy.vn/, https://www.gso.gov.vn/ |
| hl03-moi-hoi-thao.eml | ketoan@congty.lab | https://www.thuvienphapluat.vn/, https://www.dichvucong.gov.vn/ |

Gửi cả ba thư bằng script, rồi xem nhật ký và hộp thư:

```
docker exec sender-legit sh /mail-mau/hop-le/gui-hop-le.sh
docker exec gateway tail -n 3 /var/log/ai-milter/decisions.jsonl
docker exec mailstore doveadm fetch -u ketoan@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
docker exec mailstore doveadm fetch -u nhanvien@congty.lab "hdr.subject hdr.x-phishing-score hdr.x-phishing-verdict" mailbox INBOX all
```

Script in tên từng thư và dòng `250 2.0.0 Ok: queued as ...` của thư đó. Muốn gửi từng thư riêng, dùng một trong ba lệnh:

```
docker exec sender-legit swaks --server mail.congty.lab --from ketoan@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/hop-le/hl01-nhac-thue.eml"
docker exec sender-legit swaks --server mail.congty.lab --from bantin@doitac.lab --to nhanvien@congty.lab --data "@/mail-mau/hop-le/hl02-ban-tin.eml"
docker exec sender-legit swaks --server mail.congty.lab --from giamdoc@doitac.lab --to ketoan@congty.lab --data "@/mail-mau/hop-le/hl03-moi-hoi-thao.eml"
```

Kết quả đúng:

- Mỗi thư nhận `250 2.0.0 Ok: queued as <queue_id>`.
- decisions.jsonl có ba dòng `"verdict": "allow"`, `"ai_status": "ok"`, `"max_score": 0.0`; dòng của hl02 và hl03 có hai URL.
- Hộp ketoan có thư "Nhac han nop to khai thue quy 4/2026" và "Moi du hoi thao hoa don dien tu ngay 18/12", hộp nhanvien có thư "Ban tin thi truong tuan 50/2026", cả ba có `x-phishing-score: 0.0000` và `x-phishing-verdict: allow`.

Muốn demo bằng thư khác, kiểm tra trước điểm của từng URL trong thư bằng `cham_diem.py` (mục 5), vì link có đường dẫn hoặc không có `www.` thường bị chấm điểm cao (README.md mục 6).

Minh chứng: kết quả script, ba dòng decisions.jsonl, kết quả doveadm.

## 9. Thu thập minh chứng

Chép nhật ký từ container ra thư mục `ket-qua/` trên máy thật:

```
docker cp gateway:/var/log/mail.log ket-qua/mail.log
docker cp ai-milter:/var/log/ai-milter/decisions.jsonl ket-qua/decisions.jsonl
docker exec ai-milter python3 thong_ke.py
```

Lệnh cuối in thống kê toàn bộ nhật ký sau khi chạy hết các kịch bản. Dòng PCN3 ở đây báo KHÔNG ĐẠT là bình thường, vì nhật ký có các thư của KB05 chờ AI Service 2 giây; PCN3 được đánh giá bằng kết quả ở mục 7. Kết quả huấn luyện đã có sẵn trong `ai-service/model/`. Giờ trong mọi nhật ký là UTC; giờ Việt Nam bằng UTC cộng 7. Để ghép nhật ký của Postfix và AI Milter cho một thư, tìm cùng một queue_id trong hai tệp.

## 10. Dừng và chạy lại

```
docker compose down
```

Lệnh dừng và xóa 8 container cùng 3 mạng, giữ lại image và volume milter-logs. Chạy lại bằng `docker compose up -d`; nhật ký của AI Milter cũ vẫn còn. Muốn làm lại từ đầu với nhật ký trống:

```
docker compose down -v
docker compose up -d
```

Hộp thư và hàng đợi Postfix nằm trong container nên mất sau `docker compose down`. Mô hình trong `ai-service/model/` nằm trên máy thật nên được giữ; chỉ cần huấn luyện lại khi sửa dữ liệu, features.py hoặc lists.py, và sau đó phải chạy `docker compose up -d --force-recreate ai-service` để nạp mô hình mới. Sửa mã của ai-milter hay cấu hình gateway thì chạy `docker compose up -d --build`.

## 11. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| ai-service dừng ngay sau khi chạy | Chưa có `ai-service/model/model.joblib` | Chạy bước 3 rồi `docker compose up -d` |
| `docker compose up` báo trùng dải địa chỉ (Pool overlaps) | Mạng LAN hoặc VPN của máy đang dùng 192.168.20.0/24 hoặc 172.16.10.0/24 | Tắt VPN, hoặc xóa mạng Docker cũ bằng `docker network prune` |
| dnsmasq không trả bản ghi, script gui-loat.sh báo lỗi lạ | Tệp bị đổi sang xuống dòng CRLF | Đổi lại LF, build lại với `docker compose build` |
| Chữ tiếng Việt trong PowerShell bị lỗi font | Console chưa dùng UTF-8 | Chạy `[Console]::OutputEncoding = [Text.Encoding]::UTF8` trước các lệnh, hoặc mở tệp kết quả bằng VS Code |
| swaks báo không phân giải được mail.congty.lab | Container dns chưa chạy | `docker compose ps`, `docker logs dns` |
| Thư hợp lệ tự viết bị cách ly hoặc bị chặn | Link có đường dẫn hoặc không có `www.` bị mô hình chấm điểm cao (README.md mục 6) | Kiểm tra URL bằng `cham_diem.py` trước khi đưa vào thư; dùng link trang chủ dạng `https://www.<tên miền>/` |
| Nhật ký của AI Milter không có dòng mới | Thư bị OpenDMARC hoặc Postfix từ chối trước khi tới AI Milter, hoặc ai-milter đang dừng | Xem mail.log và `docker compose ps` |
