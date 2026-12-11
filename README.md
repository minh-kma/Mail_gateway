# Thực nghiệm cổng mail congty.lab kết hợp AI phát hiện phishing

Thư mục này chứa mã nguồn, cấu hình và dữ liệu để dựng lại môi trường thực nghiệm của đề tài trên Docker. Hệ thống gồm Mail Gateway (Postfix và OpenDMARC), AI Milter, AI Service (Random Forest), Mail Store (Dovecot) và ba container mô phỏng Internet. Thiết kế bám theo Chương 2 của báo cáo. Các bước chạy chi tiết và sáu kịch bản kiểm thử KB01 đến KB06 nằm trong [HDTH.md](HDTH.md).

## 1. Cấu trúc thư mục

```
gate_mail/
├── README.md                  Mô tả dự án, mã nguồn, cách chạy
├── HDTH.md                    Hướng dẫn thực hành từng bước, kịch bản KB01 đến KB06
├── HDTH-docker-desktop.md     Chạy demo KB01 đến KB06 bằng tab Exec của Docker Desktop
├── LENH-DEMO.md               Bản rút gọn: bảng công cụ và lệnh demo theo từng kịch bản
├── review_code.md             Giải thích từng tệp, liên kết giữa các tệp, luồng dữ liệu
├── docker-compose.yml         3 mạng, 1 volume, 8 container và bộ huấn luyện ai-train
├── .dockerignore              Bỏ data/, ket-qua/, mail-mau/ khỏi build context
├── .gitattributes             Giữ kiểu xuống dòng LF cho tệp văn bản
├── data/
│   └── PhiUSIIL_Phishing_URL_Dataset.csv    Bộ dữ liệu PhiUSIIL (235.795 URL)
├── common/
│   └── urlnorm.py             Chuẩn hóa URL, tách tên máy (dùng chung cho AI Milter và AI Service)
├── ai-service/                AI Service và luồng huấn luyện (chung một image)
│   ├── Dockerfile
│   ├── requirements.txt       Phiên bản thư viện đã ghim
│   ├── lists.py               Danh sách TLD, dịch vụ rút gọn link, từ khóa, thương hiệu
│   ├── features.py            Khối trích 16 đặc trưng từ toàn bộ URL (Bảng 2.6)
│   ├── train.py               Làm sạch dữ liệu, huấn luyện, chọn T1 và T2, đánh giá
│   ├── main.py                API FastAPI: GET /health, POST /predict
│   ├── cham_diem.py           Chấm điểm thử URL từ dòng lệnh
│   └── model/                 Kết quả huấn luyện, sinh ra khi chạy train.py
├── ai-milter/
│   ├── Dockerfile
│   ├── entrypoint.sh          Trao quyền ghi volume nhật ký rồi chạy milter bằng tài khoản thường
│   ├── ai_milter.py           Milter: trích URL, gọi AI Service, ra quyết định, ghi nhật ký
│   ├── url_extract.py         Trích URL từ phần text/plain và text/html
│   ├── fallback.py            Luật dự phòng khi AI Service lỗi
│   ├── blocklist.txt          Danh sách chặn của luật dự phòng
│   └── thong_ke.py            Thống kê decisions.jsonl: số thư theo quyết định, độ trễ p95
├── gateway/
│   ├── Dockerfile
│   ├── entrypoint.sh          Khởi động rsyslog, OpenDMARC, sshd, Postfix
│   ├── postfix/main.cf        Cấu hình Postfix
│   ├── postfix/vmailbox       Địa chỉ hợp lệ của congty.lab
│   ├── opendmarc/opendmarc.conf
│   ├── ssh/sshd_config        sshd chỉ nghe ở 192.168.20.2
│   ├── rsyslog.conf           Ghi nhật ký Postfix, OpenDMARC vào /var/log/mail.log
│   └── sudoers-admin          Quyền sudo giới hạn cho tài khoản admin
├── mailstore/
│   ├── Dockerfile
│   ├── dovecot.conf           LMTP cổng 24, IMAP cổng 143
│   └── users                  Tài khoản hộp thư
├── dns/
│   ├── Dockerfile
│   └── lab.conf               Bản ghi DNS (Bảng 2.5)
├── sender/Dockerfile          Image dùng chung cho sender-legit và attacker (swaks, nmap, dig)
├── client/Dockerfile          Máy nhân viên và quản trị viên (curl, ssh)
├── mail-mau/                  Thư mẫu .eml cho các kịch bản và script gửi loạt thư
│   └── hop-le/                3 thư hợp lệ để demo và script gửi cả 3 thư
├── so-do/                     Hình 2.2 (tổng quan), Hình 2.3 (luồng xử lý), Hình 2.4 (module AI) của báo cáo
└── ket-qua/                   Nơi chép nhật ký và số liệu sau khi chạy kịch bản
```

## 2. Thành phần, địa chỉ và cổng

Mọi container dùng IP tĩnh, đúng Bảng 2.4 của báo cáo. Không container nào mở cổng ra máy thật, nên mọi thao tác đều qua lệnh `docker exec`.

| Container | Mạng | IP | Dịch vụ, cổng | Image |
|---|---|---|---|---|
| dns | External | 203.0.113.53 | dnsmasq, 53 | congmail-dns |
| sender-legit | External | 203.0.113.20 | swaks (máy chủ thư doitac.lab) | congmail-sender |
| attacker | External | 203.0.113.66 | swaks, nmap | congmail-sender |
| gateway | External, DMZ, Internal | 203.0.113.10, 172.16.10.10, 192.168.20.2 | Postfix 25, OpenDMARC 127.0.0.1:8893, sshd 192.168.20.2:22 | congmail-gateway |
| ai-milter | DMZ | 172.16.10.11 | milter 9900 | congmail-ai-milter |
| ai-service | DMZ | 172.16.10.12 | HTTP 8000 | congmail-ai-service |
| mailstore | Internal | 192.168.20.10 | LMTP 24, IMAP 143 | congmail-mailstore |
| client | Internal | 192.168.20.100 | curl, ssh | congmail-client |
| ai-train | không nối mạng | | chỉ chạy khi huấn luyện | congmail-ai-service |

Mạng net_dmz và net_internal đặt `internal: true` nên không có đường ra ngoài. ai-service có healthcheck gọi GET /health; ai-milter chỉ được khởi động khi ai-service đã healthy, tức đã nạp xong mô hình. Volume `milter-logs` chứa tệp decisions.jsonl: ai-milter gắn ở chế độ ghi, gateway gắn ở chế độ chỉ đọc (`:ro`). Ba thư mục trên máy thật được gắn vào container: `data/` vào ai-train (chỉ đọc), `ai-service/model/` vào ai-train (ghi) và ai-service (chỉ đọc), `mail-mau/` vào sender-legit và attacker (chỉ đọc).

Tài khoản dùng trong lab:

| Tài khoản | Mật khẩu | Dùng ở đâu |
|---|---|---|
| admin | admin123 | SSH vào gateway (192.168.20.2) từ client; đặt trong docker-compose.yml |
| ketoan@congty.lab | matkhau123 | Hộp thư trên mailstore, đọc qua IMAP |
| nhanvien@congty.lab | matkhau123 | Hộp thư trên mailstore, đọc qua IMAP |

## 3. Mã nguồn

### 3.1. common/urlnorm.py

Tệp này được chép vào cả image ai-milter và ai-service, nên AI Milter, script huấn luyện và khối trích đặc trưng chuẩn hóa URL theo cùng một cách. Hàm `normalize_url` bỏ khoảng trắng và dấu câu dính ở cuối URL, thêm `http://` cho URL bắt đầu bằng `www.`, đổi scheme và tên máy sang chữ thường, bỏ cổng mặc định và phần `#fragment`. Hàm `split_host` bỏ scheme, tiền tố `www.`, cổng, rồi trả về tên máy cùng cờ cho biết có ký tự `@` đứng trước tên máy hay không. Hàm `is_ip` kiểm tra tên máy có phải IPv4.

### 3.2. AI Service (ai-service/)

`features.py` tính 16 đặc trưng trên toàn bộ URL đã chuẩn hóa. F1 đến F9 và F11 tính trên tên máy (đã bỏ scheme, `www.`, cổng và phần trước `@`); F10 và F12 đến F16 tính trên cả scheme, tiền tố `www.`, đường dẫn và tham số.

| Mã | Đặc trưng | Tính trên |
|---|---|---|
| F1 | Độ dài tên máy | tên máy |
| F2 | Số dấu chấm (số tên miền con) | tên máy |
| F3 | Số dấu gạch ngang | tên máy |
| F4 | Tỷ lệ chữ số | tên máy |
| F5 | Entropy Shannon theo tần suất ký tự | tên máy |
| F6 | Tên máy là địa chỉ IPv4 | tên máy |
| F7 | Có `@` đứng trước tên máy | phần netloc của URL |
| F8 | TLD thuộc danh sách hay bị lạm dụng | tên máy |
| F9 | Thuộc danh sách dịch vụ rút gọn link | tên máy |
| F10 | Số lần xuất hiện 6 từ khóa login, verify, secure, account, update, bank | toàn URL |
| F11 | Khoảng cách Levenshtein nhỏ nhất từ tên miền chính tới danh sách thương hiệu | tên miền chính |
| F12 | Độ dài toàn URL | toàn URL |
| F13 | Độ dài đường dẫn và tham số sau tên máy (dấu `/` đứng một mình tính là 0) | đường dẫn, tham số |
| F14 | Số ký tự `?`, `=`, `&`, `%` | toàn URL |
| F15 | Dùng HTTPS (1 hoặc 0) | scheme |
| F16 | Tên máy có tiền tố `www.` (1 hoặc 0) | netloc |

Tên miền chính dùng cho F11 là nhãn đứng trước TLD, hoặc trước hậu tố cấp hai như `com.vn`. Khoảng cách Levenshtein tính bằng thư viện rapidfuzz. Các danh sách cố định nằm trong `lists.py`: 42 TLD, 24 dịch vụ rút gọn link, 6 từ khóa và 55 thương hiệu. Sửa danh sách nào thì phải huấn luyện lại.

`train.py` là luồng huấn luyện ở Hình 2.4, chạy theo thứ tự sau:

1. Đọc cột URL và label của PhiUSIIL, đảo nhãn để 1 là phishing.
2. Chuẩn hóa URL bằng `normalize_url`, loại URL lỗi, URL mang cả hai nhãn, URL trùng.
3. Lấy ngẫu nhiên lớp hợp lệ cho bằng số URL phishing.
4. Chia 70/15/15 có phân tầng theo nhãn.
5. Trích 16 đặc trưng.
6. Huấn luyện `RandomForestClassifier` với tham số mặc định (100 cây, mỗi nút xét căn bậc hai số đặc trưng, tức 4 trong 16 đặc trưng).
7. Trên tập kiểm định, chọn T1 là ngưỡng nhỏ nhất có precision từ 0,98 trở lên, T2 là ngưỡng nhỏ nhất có precision từ 0,999 trở lên. Script dừng nếu không tìm được T1 < T2.
8. Giữ cố định T1, T2 và đo precision, recall, FPR trên tập kiểm tra, rồi đối chiếu PCN5 (precision tại T2 từ 0,98) và PCN6 (recall tại T1 từ 0,95).

Cả hai ngưỡng được chọn theo precision vì với 16 đặc trưng, recall trên tập kiểm định vẫn là 0,971 ngay cả ở ngưỡng 1,0. Nếu giữ quy tắc "T1 là ngưỡng lớn nhất có recall từ 0,95", T1 bằng 1,0 và lớn hơn T2, nên không còn vùng cách ly. T1 lấy đúng mức precision 0,98 của PCN5; T2 chặt hơn (0,999) vì thư bị chặn không được ai xem lại.
9. Ghi kết quả vào `ai-service/model/`.

Mọi bước ngẫu nhiên dùng `random_state=42` và thư viện được ghim phiên bản trong `requirements.txt`, nên chạy lại cho cùng kết quả. Các tệp sinh ra:

| Tệp | Nội dung |
|---|---|
| model.joblib | Mô hình Random Forest và danh sách tên đặc trưng |
| thresholds.json | T1, T2 với đầy đủ chữ số |
| metrics.json | Số URL sau từng bước làm sạch, kích thước các tập, chỉ số tại T1 và T2, độ quan trọng đặc trưng |
| bao-cao-huan-luyen.txt | Bản tóm tắt của metrics.json, dễ đọc |
| pr-kiem-dinh.csv | Precision, recall, FPR tại mọi ngưỡng trên tập kiểm định, dùng để vẽ đường precision-recall |

`main.py` nạp model.joblib và thresholds.json một lần khi khởi động; nếu chưa có model thì dừng và báo cần huấn luyện. API gồm hai đường dẫn. `GET /health` trả trạng thái và hai ngưỡng:

```
{"status": "ok", "model": "RandomForestClassifier", "n_features": 16, "t1": 0.0600..., "t2": 0.59}
```

`POST /predict` nhận danh sách URL và trả điểm của từng URL, điểm cao nhất và hai ngưỡng:

```
Yêu cầu:  {"urls": ["https://www.webmail.congty-lab.com/"]}
Trả lời:  {"scores": [{"url": "https://www.webmail.congty-lab.com/", "score": 0.1148333...}],
           "max_score": 0.1148333..., "t1": 0.0600..., "t2": 0.59}
```

Điểm không bị làm tròn để AI Milter so đúng với ngưỡng; tiêu đề X-Phishing-Score chỉ hiện 4 chữ số. AI Service trả cả T1, T2 kèm điểm, vì hai ngưỡng gắn với mô hình đã huấn luyện. Nhờ vậy AI Milter không cần cấu hình ngưỡng riêng, và huấn luyện lại thì ngưỡng mới tự có hiệu lực khi khởi động lại ai-service.

`cham_diem.py` in điểm, vùng quyết định và 16 đặc trưng của URL nhập từ dòng lệnh. Công cụ này dùng để kiểm tra URL trong thư mẫu trước khi chạy kịch bản.

### 3.3. AI Milter (ai-milter/)

`ai_milter.py` dùng thư viện pymilter (gói python3-milter của Debian). Postfix gọi milter này sau OpenDMARC. Milter gom tiêu đề và thân thư, rồi xử lý ở bước kết thúc thư (eom):

1. `url_extract.py` đọc các phần text/plain và text/html, bỏ qua tệp đính kèm. Thư viện email của Python giải mã base64, quoted-printable và bảng mã. Với HTML, milter lấy thuộc tính href của thẻ `<a>`, `<area>` và URL trong chữ hiển thị. URL được chuẩn hóa, loại trùng, tối đa 100 URL một thư.
2. Thư không có URL nhận điểm 0, quyết định allow, không gọi AI Service.
3. Thư có URL: gửi `POST /predict` tới `http://172.16.10.12:8000/predict`, chờ tối đa 2 giây (biến `AI_TIMEOUT`).
4. So điểm cao nhất với T1, T2 theo Bảng 2.7. Allow và quarantine được thêm hai trường tiêu đề `X-Phishing-Score`, `X-Phishing-Verdict`; quarantine còn gọi lệnh cách ly để Postfix đưa thư vào hold queue. Block trả `550 5.7.1 Message rejected: phishing URL detected`.
5. AI Service lỗi hoặc quá 2 giây: dùng luật dự phòng trong `fallback.py`. Thư có URL thuộc `blocklist.txt`, URL có tên máy là IPv4 hoặc có `@` trước tên máy thì bị cách ly; thư còn lại được cho qua với `X-Phishing-Verdict: ai-unavailable`.
6. Ghi một dòng JSON vào `/var/log/ai-milter/decisions.jsonl` và in cùng dòng đó ra `docker logs ai-milter`.

Mỗi dòng nhật ký có đúng 10 trường của Bảng 2.8, ví dụ:

```json
{"time": "2026-12-10T04:40:32+00:00", "queue_id": "AC801EC89E", "from": "it-support@hotro-congty.lab", "to": ["nhanvien@congty.lab"], "subject": "Hop thu cua ban sap day", "urls": ["https://www.webmail.congty-lab.com/"], "max_score": 0.114833, "verdict": "quarantine", "ai_status": "ok", "latency_ms": 12.7}
```

Trường `time` ghi theo giờ UTC. Trường `latency_ms` tính từ lúc milter nhận xong thân thư tới lúc có quyết định. Trường `ai_status` nhận một trong các giá trị: `ok` (AI Service trả điểm), `no_url` (thư không có URL), `timeout` hoặc `error: <lý do>` (phải dùng luật dự phòng). Khi luật dự phòng khớp, ai_status có thêm hậu tố như `; fallback=ip_host`.

`entrypoint.sh` trao quyền ghi thư mục nhật ký cho tài khoản `milter` rồi chạy milter bằng tài khoản này, không chạy bằng root. `thong_ke.py` đọc decisions.jsonl và in số thư theo quyết định, theo ai_status, độ trễ trung bình, p50, p95 và lớn nhất; tùy chọn `--cuoi N` chỉ tính N dòng cuối.

Tên tệp là `ai_milter.py` chứ không phải `milter.py`, vì thư viện pymilter có module C tên `milter`; đặt trùng tên sẽ làm Python nạp nhầm tệp.

### 3.4. Mail Gateway (gateway/)

Các tham số chính trong `postfix/main.cf`:

| Tham số | Giá trị | Ý nghĩa |
|---|---|---|
| mydestination | localhost | congty.lab không giao cục bộ mà chuyển sang Mail Store |
| mynetworks | 127.0.0.0/8 | Chỉ chính gateway được chuyển tiếp thư |
| smtpd_relay_restrictions | permit_mynetworks, reject_unauth_destination | Từ chối chuyển tiếp tới tên miền khác bằng mã 554 (CN1, ĐD3) |
| virtual_mailbox_domains, virtual_mailbox_maps | congty.lab, hash:/etc/postfix/vmailbox | Chỉ nhận thư cho địa chỉ có trong vmailbox, địa chỉ khác bị từ chối 550 5.1.1 |
| virtual_transport | lmtp:inet:192.168.20.10:24 | Chuyển thư sang Dovecot bằng LMTP (CN6) |
| smtpd_milters | inet:127.0.0.1:8893, inet:172.16.10.11:9900 | OpenDMARC trước, AI Milter sau |
| milter_default_action | accept | Milter lỗi thì vẫn nhận thư (PCN4) |
| milter_connect_timeout | 5s | Thời gian chờ kết nối tới milter |
| milter_command_timeout, milter_content_timeout | 10s | Lớn hơn 2 giây để AI Milter kịp dùng luật dự phòng |

Chroot của Postfix được tắt trong Dockerfile vì container không cần và chroot làm Postfix không đọc được cấu hình DNS. OpenDMARC bật `SPFSelfValidate` để tự kiểm tra SPF và `RejectFailures` để từ chối thư không đạt DMARC khi tên miền đặt `p=reject`. sshd chỉ nghe ở 192.168.20.2, chỉ cho tài khoản `admin`, cấm root. Tài khoản admin thuộc nhóm `adm` để đọc `/var/log/mail.log`, và chỉ được dùng sudo cho ba lệnh `postqueue`, `postsuper`, `postcat`. `entrypoint.sh` đặt mật khẩu admin từ biến `ADMIN_PASSWORD`, khởi động rsyslog, OpenDMARC, sshd, cuối cùng chạy Postfix ở foreground.

### 3.5. Mail Store, DNS, máy gửi thư, client

Mail Store chạy Dovecot 2.3 với hộp thư Maildir tại `/var/mail/congty.lab/<tên>`; LMTP nghe ở cổng 24, IMAP ở cổng 143, tài khoản lấy từ tệp `users`. Lab không dùng TLS nên Dovecot cho phép mật khẩu dạng rõ trong mạng Internal. DNS chạy dnsmasq với 5 bản ghi của Bảng 2.5; tên miền `.lab` không có bản ghi thì trả NXDOMAIN, nên tên miền tự đặt của kẻ tấn công không có SPF và DMARC. Image `congmail-sender` có swaks, dig, nmap, nc. Client có curl để đọc thư qua IMAP và ssh, sshpass để đăng nhập gateway.

### 3.6. Thư mẫu (mail-mau/)

| Tệp | Gửi từ | URL trong thư | Điểm | Kết quả mong đợi | Kịch bản |
|---|---|---|---|---|---|
| kb01-hop-le.eml | sender-legit, From kinhdoanh@doitac.lab | https://www.thuvienphapluat.vn/ | 0,0000 | SPF, DMARC pass; allow; vào hộp ketoan | KB01, KB05, đo độ trễ |
| kb01-gia-mao.eml | attacker, From giamdoc@doitac.lab | không có | | OpenDMARC từ chối 550 5.7.1 | KB01 |
| kb02-cach-ly.eml | attacker, From it-support@hotro-congty.lab | https://www.webmail.congty-lab.com/ | 0,1148 | quarantine, nằm trong hold queue | KB02 |
| kb03-chan.eml | attacker, From canhbao@nganhang-vn.lab | http://xacminh-taikhoan.online/dang-nhap?id=8812 | 1,0000 | block, 550 5.7.1 | KB03 |
| kb05-du-phong.eml | attacker, From it-support@hotro-congty.lab | http://203.0.113.99/dang-nhap | 1,0000 | khi AI Service ngừng: luật dự phòng cách ly (ip_host) | KB05 |
| gui-loat.sh | sender-legit | | | gửi N lần kb01-hop-le.eml để đo độ trễ | PCN3 |
| hop-le/hl01-nhac-thue.eml | sender-legit, From ketoan@doitac.lab | https://www.gdt.gov.vn/ | 0,0000 | allow, vào hộp ketoan | demo thư hợp lệ |
| hop-le/hl02-ban-tin.eml | sender-legit, From bantin@doitac.lab | https://www.vneconomy.vn/, https://www.gso.gov.vn/ | 0,0000 | allow, vào hộp nhanvien | demo thư hợp lệ |
| hop-le/hl03-moi-hoi-thao.eml | sender-legit, From giamdoc@doitac.lab | https://www.thuvienphapluat.vn/, https://www.dichvucong.gov.vn/ | 0,0000 | allow, vào hộp ketoan | demo thư hợp lệ |
| hop-le/gui-hop-le.sh | sender-legit | | | gửi lần lượt 3 thư hợp lệ | demo thư hợp lệ |

Thư kb02 và kb03 có hai phần: text/plain mã hóa quoted-printable và text/html mã hóa base64, URL chỉ nằm trong thuộc tính href. Hai thư này kiểm tra luôn việc giải mã và trích href của CN3. Thư hl02, hl03 có cùng cấu trúc hai phần, mỗi thư hai URL; điểm của thư là điểm cao nhất trong các URL. Điểm trong bảng là điểm của mô hình huấn luyện với `random_state=42` và các phiên bản trong requirements.txt.

## 4. Cách chạy nhanh

Chạy trong PowerShell (hoặc terminal bất kỳ) tại thư mục `gate_mail`:

```
docker compose build
docker compose run --rm ai-train
docker compose up -d
docker compose ps
```

Lệnh thứ hai huấn luyện mô hình, mất khoảng 30 giây đến vài phút tùy máy. Muốn huấn luyện bằng Python trên máy thật thay cho container ai-train, xem HDTH.md mục 3.1. Sau khi 8 container chạy, làm theo [HDTH.md](HDTH.md) mục 5 trở đi để chạy kịch bản. Muốn trình bày bằng giao diện Docker Desktop thay cho PowerShell, dùng [HDTH-docker-desktop.md](HDTH-docker-desktop.md). Tắt hệ thống bằng `docker compose down`; thêm `-v` để xóa luôn nhật ký của AI Milter.

## 5. Đối chiếu với báo cáo

### 5.1. Yêu cầu và nơi kiểm chứng

| Mã | Thành phần, tệp cấu hình | Kiểm chứng trong HDTH.md |
|---|---|---|
| CN1 | gateway/postfix/main.cf, vmailbox | KB06 |
| CN2 | gateway/opendmarc/opendmarc.conf | KB01 |
| CN3 | ai-milter/url_extract.py | KB02, KB03 (thư nhiều phần, base64, quoted-printable) |
| CN4 | ai-service/main.py, ai-milter/ai_milter.py | KB01 đến KB03 |
| CN5 | ai-milter/ai_milter.py, Postfix | KB01 (allow), KB02 (quarantine), KB03 (block) |
| CN6 | Postfix virtual_transport, mailstore/dovecot.conf | KB01 (đọc thư qua IMAP) |
| CN7 | ai-milter/ai_milter.py | mọi kịch bản có thư tới AI Milter |
| CN8 | gateway/ssh/sshd_config, sudoers-admin, volume milter-logs | KB02 (thả hoặc xóa thư bị cách ly) |
| PCN1 | sshd chỉ nghe ở 192.168.20.2, docker-compose.yml | KB04 |
| PCN2 | mạng internal: true | KB04 |
| PCN3 | latency_ms, ai-milter/thong_ke.py | Mục 7 của HDTH.md |
| PCN4 | AI_TIMEOUT, fallback.py, milter_default_action | KB05 |
| PCN5, PCN6 | ai-service/train.py | Mục 3 của HDTH.md |

### 5.2. Giá trị dùng để điền vào chỗ trống của báo cáo

Các số dưới đây lấy từ lần chạy `docker compose run --rm ai-train` với dữ liệu trong `data/`. Chạy lại trên máy khác phải ra đúng các số này; nếu khác, kiểm tra lại tệp dữ liệu và phiên bản thư viện.

| Chỗ trống trong báo cáo | Giá trị |
|---|---|
| Số URL sau làm sạch (mục 2.3.1) | 234.687 URL: 134.849 hợp lệ, 99.838 phishing (loại 1.106 URL trùng, 1 URL mang hai nhãn) |
| Sau cân bằng và chia 70/15/15 | 199.676 URL; huấn luyện 139.773, kiểm định 29.951, kiểm tra 29.952 |
| Số đặc trưng (mục 2.3.2, Bảng 2.6) | 16 đặc trưng, bảng ở mục 3.2 của README; mỗi nút của cây xét 4 đặc trưng |
| Quy tắc chọn ngưỡng (mục 2.4) | T1 nhỏ nhất có precision từ 0,98; T2 nhỏ nhất có precision từ 0,999 (trên tập kiểm định) |
| T1, T2 (mục 2.4) | T1 = 0,0601; T2 = 0,5900 (giá trị đầy đủ trong thresholds.json) |
| milter_content_timeout (mục 2.4) | 10 giây |
| Danh sách chặn (mục 2.4) | 3 tên miền, do nhóm tự lập cho lab, cần thay bằng nguồn công khai nếu triển khai thật |
| Danh sách TLD (F8), thương hiệu (F11) | 42 TLD và 55 thương hiệu do nhóm tự lập, chưa có nguồn |

### 5.3. Điểm bổ sung so với nội dung báo cáo

- Thư được thả bằng `postsuper -H` chuyển sang hàng đợi deferred và chỉ được giao ở lần quét hàng đợi kế tiếp (tối đa khoảng 5 phút). Muốn giao ngay, quản trị viên chạy thêm `postqueue -i <queue_id>`.
- Quản trị viên chạy `postqueue`, `postsuper`, `postcat` qua sudo, vì các lệnh này cần quyền root hoặc nằm ngoài PATH của tài khoản thường.
- Trường `to` trong nhật ký là mảng JSON, vì một thư có thể có nhiều người nhận. Trường `ai_status` có thêm giá trị `no_url` cho thư không có URL.
- Khi container ai-service bị dừng, ai_status thường ghi `timeout`, không phải `error`, vì địa chỉ 172.16.10.12 biến mất và kết nối phải chờ hết 2 giây.
- Máy client dùng curl làm trình đọc thư qua IMAP.

## 6. Kết quả tham chiếu và lưu ý về mô hình

Trên tập kiểm tra 29.952 URL, mô hình đạt PCN5 và PCN6. Tại T2: precision 0,9991, recall 0,9929, FPR 0,0009. Tại T1: precision 0,9774, recall 0,9943, FPR 0,0230. Trong 14.976 URL hợp lệ của tập kiểm tra, 14.632 URL được cho qua, 331 URL bị cách ly và 13 URL bị chặn; trong 14.976 URL phishing, 14.870 URL bị chặn, 21 URL bị cách ly và 85 URL lọt qua.

Ba đặc trưng quan trọng nhất là F15 dùng HTTPS (0,436), F16 có tiền tố www. (0,255) và F12 độ dài toàn URL (0,079). F6 và F7 có độ quan trọng dưới 0,001, vì trong 235.795 URL của PhiUSIIL chỉ 608 URL có tên máy là IP và 10 URL có @ trước tên máy.

Các số trên đo trên tập kiểm tra của PhiUSIIL. Trong bộ dữ liệu này mọi URL hợp lệ là trang chủ dạng `https://www.<tên miền>/`, nên với URL ngoài bộ dữ liệu, link hợp lệ có đường dẫn hoặc không có `www.` bị chấm điểm cao: `https://thuvienphapluat.vn/van-ban/thue-phi-le-phi/hoa-don-dien-tu.aspx` và `https://vnexpress.net/` đều được 1,0000. Vì vậy các thư mẫu hợp lệ dùng link trang chủ dạng `https://www.<tên miền>/`. Trước khi đưa một URL mới vào thư mẫu, kiểm tra điểm bằng `cham_diem.py`.
