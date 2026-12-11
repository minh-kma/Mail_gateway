# Review mã nguồn dự án gate_mail

Tài liệu này giải thích từng thư mục và từng tệp của dự án: tệp đó làm gì, nối với tệp nào và dữ liệu đi qua chúng theo thứ tự nào. Lệnh chạy từng bước nằm trong [HDTH.md](HDTH.md); bảng tham số và giá trị điền báo cáo nằm trong [README.md](README.md). Mọi số liệu dưới đây khớp với code hiện tại: mô hình dùng 16 đặc trưng tính trên toàn bộ URL, T1 = 0,0601 và T2 = 0,5900.

## 1. Bức tranh chung

Dự án có hai phần chạy ở hai thời điểm khác nhau. Phần huấn luyện chỉ chạy một lần: container ai-train đọc tệp CSV trong `data/`, huấn luyện Random Forest rồi ghi mô hình vào `ai-service/model/`. Phần vận hành chạy liên tục: 8 container mô phỏng cổng mail của congty.lab, trong đó AI Service nạp mô hình vừa huấn luyện để chấm điểm URL trong từng thư.

Mã Python do đề tài tự viết chỉ nằm trong ba thư mục `common/`, `ai-service/` và `ai-milter/`, tổng cộng khoảng 800 dòng. Các thư mục còn lại chứa tệp cấu hình cho phần mềm có sẵn (Postfix, OpenDMARC, Dovecot, dnsmasq, sshd) và Dockerfile để đóng gói chúng thành image.

Hình 2.2 cho thấy vị trí 8 container trong ba vùng mạng.

![Hình 2.2. Sơ đồ tổng quan của hệ thống](so-do/hinh-2-2-tong-quan.png)

| Thư mục | Nội dung | Thuộc container | Dùng khi |
|---|---|---|---|
| (thư mục gốc) | docker-compose.yml, tệp cấu hình Docker và tài liệu | | build, chạy |
| data/ | Bộ dữ liệu PhiUSIIL | ai-train | huấn luyện |
| common/ | urlnorm.py, chuẩn hóa URL | ai-service, ai-train, ai-milter | huấn luyện và vận hành |
| ai-service/ | Trích đặc trưng, huấn luyện, API chấm điểm | ai-service, ai-train | huấn luyện và vận hành |
| ai-milter/ | Milter trích URL, ra quyết định, ghi nhật ký | ai-milter | vận hành |
| gateway/ | Cấu hình Postfix, OpenDMARC, sshd, rsyslog, sudo | gateway | vận hành |
| mailstore/ | Cấu hình Dovecot và tài khoản hộp thư | mailstore | vận hành |
| dns/ | Bản ghi DNS của lab | dns | vận hành |
| sender/ | Image có swaks, nmap, dig | sender-legit, attacker | chạy kịch bản |
| client/ | Image có curl, ssh | client | chạy kịch bản |
| mail-mau/ | Thư mẫu .eml và script gửi thư | sender-legit, attacker | chạy kịch bản |
| so-do/ | Hình 2.2, 2.3, 2.4 của báo cáo | | đọc tài liệu |
| ket-qua/ | Nơi chép nhật ký sau khi chạy | | thu minh chứng |

## 2. Tác dụng của từng tệp

### 2.1. Thư mục gốc

`docker-compose.yml` là tệp trung tâm. Tệp này khai báo 3 mạng, 1 volume, 8 container chạy thường trực và container ai-train thuộc profile `train`. Với mỗi container, nó cho biết image build từ Dockerfile nào, địa chỉ IP tĩnh, thư mục hoặc volume được gắn vào, biến môi trường và thứ tự khởi động. Phần lớn liên kết giữa các thư mục ở mục 3 được khai báo tại đây.

| Tệp | Tác dụng |
|---|---|
| docker-compose.yml | Khai báo mạng net_external (203.0.113.0/24), net_dmz (172.16.10.0/24), net_internal (192.168.20.0/24); hai mạng sau đặt `internal: true` nên không có đường ra ngoài. Khai báo volume milter-logs, IP, biến môi trường, healthcheck của ai-service |
| .dockerignore | Bỏ data/, ket-qua/, so-do/, mail-mau/, ai-service/model/, `__pycache__`, .venv/ và tệp .md khỏi build context. Cần tệp này vì ai-service và ai-milter build từ thư mục gốc; nếu không bỏ, tệp CSV 54 MB bị gửi vào Docker mỗi lần build |
| .gitattributes | Giữ kiểu xuống dòng LF cho tệp văn bản, vì dnsmasq và shell script đọc sai khi có ký tự CR |
| README.md | Mô tả dự án, bảng tham số, giá trị điền vào chỗ trống của báo cáo |
| HDTH.md | Hướng dẫn chạy từng bước, kịch bản KB01 đến KB06 và demo thư hợp lệ |
| HDTH-docker-desktop.md | Cùng các kịch bản của HDTH.md, chạy bằng tab Exec, Logs, Files, Inspect của Docker Desktop; mỗi lệnh ghi rõ container phải mở |
| LENH-DEMO.md | Bản rút gọn của HDTH-docker-desktop.md: bảng công cụ, rồi lệnh và nút bấm theo từng kịch bản, mỗi lệnh một dòng giải thích |
| review_code.md | Tài liệu này |

### 2.2. data/

Thư mục chỉ có tệp `PhiUSIIL_Phishing_URL_Dataset.csv`, gồm 235.795 URL (134.850 hợp lệ, 100.945 phishing), dung lượng khoảng 54 MB. `train.py` chỉ đọc hai cột URL và label. Thư mục này chỉ được gắn vào ai-train ở chế độ chỉ đọc; AI Service lúc chạy không cần dữ liệu gốc.

### 2.3. common/urlnorm.py

Đây là tệp dùng chung duy nhất giữa AI Milter và AI Service. Tệp có ba hàm:

- `normalize_url(raw)` bỏ khoảng trắng và dấu câu dính ở cuối URL, thêm `http://` cho URL bắt đầu bằng `www.`, đổi scheme và tên máy sang chữ thường, bỏ cổng mặc định và phần `#fragment`, đổi đường dẫn rỗng thành `/`. URL không phải http hoặc https thì trả về None.
- `split_host(url)` trả về tên máy (đã bỏ `www.`, cổng và phần đứng trước `@`) cùng cờ cho biết URL có ký tự `@` trước tên máy hay không.
- `is_ip(host)` kiểm tra tên máy có phải địa chỉ IPv4.

Một URL phải được chuẩn hóa giống hệt nhau ở bốn nơi: lúc làm sạch dữ liệu (train.py), lúc tính đặc trưng (features.py), lúc trích URL từ thư (url_extract.py) và lúc kiểm tra luật dự phòng (fallback.py). Nếu mỗi nơi chuẩn hóa một kiểu, cùng một URL có thể cho ra hai vectơ đặc trưng khác nhau giữa lúc huấn luyện và lúc chạy thật. Tệp không tự chạy; Dockerfile của ai-service và ai-milter chép nó vào thư mục `/app` của image.

### 2.4. ai-service/

| Tệp | Tác dụng | Chạy ở |
|---|---|---|
| lists.py | Danh sách cố định: 42 TLD hay bị lạm dụng (F8), 24 dịch vụ rút gọn link (F9), 6 từ khóa (F10), 55 thương hiệu (F11) và 7 hậu tố cấp hai (com, net, org, gov, edu, ac, co) để tìm tên miền chính | được import |
| features.py | Hàm `extract(url)` trả về 16 số theo thứ tự `FEATURE_NAMES`; hàm `main_domain(host)` lấy tên miền chính cho F11 | được import |
| train.py | Luồng huấn luyện: đọc CSV, làm sạch, cân bằng, chia tập, trích đặc trưng, huấn luyện, chọn T1 và T2, đánh giá, ghi kết quả | ai-train, hoặc Python trên máy thật (HDTH.md mục 3.1) |
| main.py | API FastAPI với GET /health và POST /predict | ai-service |
| cham_diem.py | Lệnh chấm điểm thử URL, in điểm, vùng quyết định và 16 đặc trưng | ai-service, gọi bằng `docker exec` |
| requirements.txt | Ghim phiên bản fastapi, uvicorn, scikit-learn 1.9.1, scipy, numpy, pandas, joblib, rapidfuzz | lúc build |
| Dockerfile | Image python:3.11-slim-bookworm, cài thư viện, chép 6 tệp .py vào /app, mặc định chạy uvicorn ở cổng 8000 | lúc build |
| model/ | Chứa kết quả của train.py; trên máy thật chỉ có .gitkeep cho tới khi huấn luyện | |

Trong 16 đặc trưng, F1 đến F9 và F11 tính trên tên máy; F10 và F12 đến F16 tính trên cả URL, gồm scheme, tiền tố `www.`, đường dẫn và tham số. Bảng đầy đủ nằm ở README.md mục 3.2.

`train.py` ghi 5 tệp vào `/model`, tức thư mục `ai-service/model/` trên máy thật:

| Tệp | Nội dung | Ai đọc |
|---|---|---|
| model.joblib | Mô hình Random Forest, danh sách tên đặc trưng, phiên bản scikit-learn; khoảng 4 MB | main.py |
| thresholds.json | T1 = 0.060091968821599326, T2 = 0.59 | main.py |
| metrics.json | Số URL sau từng bước làm sạch, kích thước các tập, chỉ số tại T1 và T2, độ quan trọng đặc trưng | người viết báo cáo |
| bao-cao-huan-luyen.txt | Bản tóm tắt dễ đọc của metrics.json | người viết báo cáo |
| pr-kiem-dinh.csv | Precision, recall, FPR tại mọi ngưỡng trên tập kiểm định | người viết báo cáo |

`main.py` làm ba việc khi khởi động. Nếu chưa có model.joblib, dịch vụ dừng và báo cần huấn luyện. Nếu danh sách đặc trưng lưu trong model.joblib khác `FEATURE_NAMES` của features.py, dịch vụ cũng dừng; trường hợp này xảy ra khi sửa features.py mà quên huấn luyện lại. Cuối cùng, dịch vụ đọc thresholds.json. POST /predict nhận tối đa 200 URL và trả về điểm của từng URL, điểm cao nhất và hai ngưỡng. Vì T1, T2 đi kèm câu trả lời, AI Milter không cần cấu hình ngưỡng riêng.

ai-service và ai-train dùng chung image `congmail-ai-service` nhưng chạy khác nhau. ai-train chạy `python train.py`, không nối mạng (`network_mode: none`), gắn `data/` chỉ đọc và `model/` có quyền ghi. ai-service chạy uvicorn trong mạng DMZ, gắn `model/` chỉ đọc và có healthcheck gọi GET /health 5 giây một lần.

### 2.5. ai-milter/

| Tệp | Tác dụng |
|---|---|
| ai_milter.py | Lớp `AIMilter` viết bằng pymilter, nghe ở `inet:9900@0.0.0.0`. Lớp này gom tiêu đề và thân thư; ở bước kết thúc thư (eom) thì trích URL, gọi AI Service, so điểm với T1 và T2, rồi thêm tiêu đề, cách ly hoặc từ chối thư và ghi nhật ký |
| url_extract.py | Hàm `extract_urls(raw)` đọc phần text/plain và text/html, bỏ qua tệp đính kèm. Thư viện email của Python giải mã base64, quoted-printable và bảng mã. Hàm lấy href của thẻ `<a>`, `<area>` cùng URL trong chữ hiển thị, chuẩn hóa, loại trùng, giữ tối đa 100 URL |
| fallback.py | Hàm `match(url)` trả về `blocklist`, `ip_host`, `at_sign` hoặc None; chỉ dùng khi AI Service lỗi |
| blocklist.txt | 3 tên miền của lab: xacminh-taikhoan.online, congty-lab.com, paypa1-secure-login.top; khớp cả tên miền con |
| thong_ke.py | Đọc decisions.jsonl, in số thư theo quyết định và theo ai_status, độ trễ trung bình, p50, p95, lớn nhất và dòng đánh giá PCN3 |
| entrypoint.sh | Trao quyền ghi thư mục nhật ký cho tài khoản `milter`, rồi chạy ai_milter.py bằng tài khoản này thay vì root |
| Dockerfile | Image debian:bookworm-slim, cài python3 và python3-milter (gói pymilter của Debian), chép 7 tệp kể cả urlnorm.py, tạo tài khoản milter |

ai_milter.py đọc bốn biến môi trường: `AI_SERVICE_URL` (http://172.16.10.12:8000/predict, đặt trong docker-compose.yml), `AI_TIMEOUT` (2 giây, đặt trong docker-compose.yml), `MILTER_SOCKET` và `DECISION_LOG` (dùng giá trị mặc định trong code). Tệp được đặt tên `ai_milter.py` thay vì `milter.py`, vì pymilter có module C tên `milter` và đặt trùng tên sẽ làm Python nạp nhầm tệp.

### 2.6. gateway/

| Tệp | Đích trong image | Tác dụng |
|---|---|---|
| postfix/main.cf | /etc/postfix/main.cf | Chỉ nhận thư cho congty.lab, từ chối chuyển tiếp; khai báo hai milter theo thứ tự OpenDMARC rồi AI Milter; chuyển thư sang Mail Store qua LMTP; `milter_default_action = accept`; thời gian chờ milter 5 giây khi kết nối, 10 giây khi trao đổi |
| postfix/vmailbox | /etc/postfix/vmailbox | 2 địa chỉ hợp lệ ketoan@congty.lab, nhanvien@congty.lab; entrypoint.sh chạy `postmap` để tạo tệp tra cứu vmailbox.db |
| opendmarc/opendmarc.conf | /etc/opendmarc.conf | OpenDMARC nghe ở 127.0.0.1:8893, tự kiểm tra SPF (`SPFSelfValidate`), từ chối thư không đạt DMARC khi tên miền đặt p=reject (`RejectFailures`) |
| ssh/sshd_config | /etc/ssh/sshd_config | sshd chỉ nghe ở 192.168.20.2, chỉ cho tài khoản admin, cấm root |
| rsyslog.conf | /etc/rsyslog.conf | Ghi nhật ký của Postfix và OpenDMARC vào /var/log/mail.log, nhóm adm được đọc |
| sudoers-admin | /etc/sudoers.d/admin | Cho admin chạy `postqueue`, `postsuper`, `postcat` bằng quyền root, không hỏi mật khẩu |
| entrypoint.sh | /entrypoint.sh | Đặt mật khẩu admin, tạo khóa SSH, chạy postmap, rồi khởi động lần lượt rsyslogd, opendmarc, sshd và cuối cùng Postfix ở foreground |
| Dockerfile | | Cài postfix, opendmarc, openssh-server, rsyslog, sudo; bỏ ký tự CR trong tệp cấu hình; tắt chroot của Postfix; tạo tài khoản admin thuộc nhóm adm; tạo thư mục /var/log/ai-milter để gắn volume |

### 2.7. mailstore/

`dovecot.conf` bật hai giao thức LMTP (cổng 24) và IMAP (cổng 143), không dùng TLS và cho đăng nhập mật khẩu dạng rõ vì lab chạy trong mạng Internal. Tài khoản lấy từ tệp `users`; mọi hộp thư thuộc tài khoản hệ thống vmail (uid 5000) và nằm ở `/var/mail/congty.lab/<tên>/Maildir`. Tệp `users` có hai dòng cho ketoan@congty.lab và nhanvien@congty.lab, mật khẩu `matkhau123`. Dockerfile cài dovecot-imapd, dovecot-lmtpd, chép hai tệp trên và tạo tài khoản vmail.

### 2.8. dns/

`lab.conf` là cấu hình dnsmasq, đóng vai DNS công cộng của Internet giả lập. Tệp có 5 bản ghi: MX của congty.lab trỏ tới mail.congty.lab, bản ghi A của mail.congty.lab (203.0.113.10) và mail.doitac.lab (203.0.113.20), bản ghi SPF và DMARC của doitac.lab. Dòng `local=/lab/` làm mọi tên `.lab` không có bản ghi trả về NXDOMAIN, nên tên miền tự đặt của kẻ tấn công như hotro-congty.lab không có SPF và DMARC. Dockerfile cài dnsmasq-base và chạy dnsmasq ở foreground.

### 2.9. sender/ và client/

Hai thư mục chỉ có Dockerfile. Image `congmail-sender` cài swaks, dig, nmap, nc, curl và dùng chung cho hai container: sender-legit (IP 203.0.113.20, trùng với bản ghi SPF của doitac.lab) và attacker (IP 203.0.113.66). Image `congmail-client` cài curl để đọc thư qua IMAP, ssh và sshpass để quản trị viên đăng nhập gateway. Ba container này chạy `sleep infinity` và đặt `init: true` để `docker compose down` dừng chúng ngay.

### 2.10. mail-mau/

| Tệp | Gửi từ | URL trong thư | Dùng ở |
|---|---|---|---|
| kb01-hop-le.eml | sender-legit | https://www.thuvienphapluat.vn/ | KB01, KB05, đo độ trễ |
| kb01-gia-mao.eml | attacker | không có | KB01 |
| kb02-cach-ly.eml | attacker | https://www.webmail.congty-lab.com/ (trong href của phần HTML mã hóa base64) | KB02 |
| kb03-chan.eml | attacker | http://xacminh-taikhoan.online/dang-nhap?id=8812 | KB03 |
| kb05-du-phong.eml | attacker | http://203.0.113.99/dang-nhap | KB05 |
| gui-loat.sh | sender-legit | gửi N lần kb01-hop-le.eml | đo độ trễ (PCN3) |
| hop-le/hl01-nhac-thue.eml | sender-legit | https://www.gdt.gov.vn/ | demo thư hợp lệ |
| hop-le/hl02-ban-tin.eml | sender-legit | https://www.vneconomy.vn/, https://www.gso.gov.vn/ | demo thư hợp lệ |
| hop-le/hl03-moi-hoi-thao.eml | sender-legit | https://www.thuvienphapluat.vn/, https://www.dichvucong.gov.vn/ | demo thư hợp lệ |
| hop-le/gui-hop-le.sh | sender-legit | gửi lần lượt 3 thư hợp lệ | demo thư hợp lệ |

Các tệp .eml ghi `%DATE%` và `%MESSAGEID%` ở tiêu đề; swaks thay hai chuỗi này bằng ngày giờ và Message-Id thật lúc gửi.

### 2.11. so-do/ và ket-qua/

`so-do/` chứa ba hình của báo cáo, mỗi hình có tệp .html (bản vẽ gốc) và .png (bản để chèn): Hình 2.2 tổng quan hệ thống, Hình 2.3 luồng xử lý một thư, Hình 2.4 luồng huấn luyện và chấm điểm của module AI. `ket-qua/` ban đầu chỉ có .gitkeep; HDTH.md mục 9 dùng `docker cp` để chép mail.log và decisions.jsonl vào đây sau khi chạy hết các kịch bản.

## 3. Các tệp liên kết với nhau thế nào

### 3.1. Liên kết qua import của Python

| Tệp | Import từ | Để làm gì |
|---|---|---|
| features.py | lists.py, urlnorm.py, thư viện rapidfuzz | Lấy danh sách cố định, chuẩn hóa URL, tách tên máy, tính khoảng cách Levenshtein |
| train.py | features.py, urlnorm.py | Chuẩn hóa URL của dữ liệu, trích đặc trưng |
| main.py | features.py | Kiểm tra danh sách đặc trưng của mô hình, trích đặc trưng khi chấm điểm |
| cham_diem.py | features.py, main.py, urlnorm.py | Dùng lại đúng hàm `score_urls` và ngưỡng của API, nên điểm in ra giống điểm AI Milter nhận được |
| ai_milter.py | url_extract.py, fallback.py, pymilter | Trích URL, luật dự phòng, giao tiếp milter với Postfix |
| url_extract.py | urlnorm.py | Chuẩn hóa URL trích được |
| fallback.py | urlnorm.py | Tách tên máy, kiểm tra IPv4 |
| thong_ke.py | chỉ thư viện chuẩn | Đọc decisions.jsonl |

AI Milter và AI Service không import mã của nhau. Hai bên chỉ trao đổi qua HTTP bằng JSON, và phần mã chung duy nhất là urlnorm.py được chép vào cả hai image.

### 3.2. Liên kết qua build image

| Image | Dockerfile | Build context | Tệp chép vào image |
|---|---|---|---|
| congmail-ai-service | ai-service/Dockerfile | thư mục gốc | requirements.txt, common/urlnorm.py, lists.py, features.py, main.py, train.py, cham_diem.py |
| congmail-ai-milter | ai-milter/Dockerfile | thư mục gốc | common/urlnorm.py, ai_milter.py, url_extract.py, fallback.py, thong_ke.py, blocklist.txt, entrypoint.sh |
| congmail-gateway | gateway/Dockerfile | gateway/ | 6 tệp cấu hình và entrypoint.sh ở mục 2.6 |
| congmail-mailstore | mailstore/Dockerfile | mailstore/ | dovecot.conf, users |
| congmail-dns | dns/Dockerfile | dns/ | lab.conf |
| congmail-sender | sender/Dockerfile | sender/ | không chép tệp, chỉ cài gói |
| congmail-client | client/Dockerfile | client/ | không chép tệp, chỉ cài gói |

Tệp được chép vào image thì sửa xong phải build lại (`docker compose up -d --build`). Ngược lại, mail-mau/ và ai-service/model/ được gắn từ máy thật, nên sửa thư mẫu không cần build; còn mô hình mới chỉ có hiệu lực sau `docker compose up -d --force-recreate ai-service`.

### 3.3. Liên kết qua thư mục gắn và volume

| Nguồn trên máy thật | Gắn vào container | Đường dẫn trong container | Chế độ | Tệp dùng |
|---|---|---|---|---|
| ./data | ai-train | /data | chỉ đọc | train.py đọc CSV |
| ./ai-service/model | ai-train | /model | ghi | train.py ghi 5 tệp kết quả |
| ./ai-service/model | ai-service | /model | chỉ đọc | main.py nạp model.joblib, thresholds.json |
| volume milter-logs | ai-milter | /var/log/ai-milter | ghi | ai_milter.py ghi decisions.jsonl; thong_ke.py đọc |
| volume milter-logs | gateway | /var/log/ai-milter | chỉ đọc | quản trị viên đọc nhật ký qua SSH nhưng không sửa được |
| ./mail-mau | sender-legit, attacker | /mail-mau | chỉ đọc | swaks gửi thư bằng `--data @/mail-mau/...` |

### 3.4. Liên kết qua mạng và cổng

| Từ | Tới | Địa chỉ, cổng | Giao thức | Khai báo ở |
|---|---|---|---|---|
| sender-legit, attacker, gateway | dns | 203.0.113.53:53 | DNS | docker-compose.yml (`dns:`), dns/lab.conf |
| sender-legit, attacker | gateway | mail.congty.lab, 203.0.113.10:25 | SMTP | dns/lab.conf, Postfix nghe mọi địa chỉ |
| Postfix | OpenDMARC (cùng container gateway) | 127.0.0.1:8893 | milter | main.cf (`smtpd_milters`), opendmarc.conf (`Socket`) |
| Postfix | ai-milter | 172.16.10.11:9900 | milter | main.cf (`smtpd_milters`), ai_milter.py (`MILTER_SOCKET`) |
| ai-milter | ai-service | 172.16.10.12:8000, POST /predict | HTTP, JSON | docker-compose.yml (`AI_SERVICE_URL`), Dockerfile của ai-service (cổng uvicorn) |
| Postfix | mailstore | 192.168.20.10:24 | LMTP | main.cf (`virtual_transport`), dovecot.conf |
| client | mailstore | 192.168.20.10:143 | IMAP | dovecot.conf |
| client | gateway | 192.168.20.2:22 | SSH | sshd_config (`ListenAddress`) |

Gateway là container duy nhất nối cả ba mạng. Máy ở vùng External không có đường tới DMZ và Internal, còn ai-milter và ai-service không có đường ra External; KB04 kiểm chứng hai điều này.

### 3.5. Giá trị khai báo ở một tệp và phải khớp ở tệp khác

| Giá trị | Khai báo ở | Phải khớp với |
|---|---|---|
| 172.16.10.11, cổng 9900 | docker-compose.yml (IP ai-milter) | main.cf `smtpd_milters`; cổng mặc định trong ai_milter.py |
| http://172.16.10.12:8000/predict | docker-compose.yml (`AI_SERVICE_URL`) | IP của ai-service; cổng 8000 trong Dockerfile của ai-service |
| AI_TIMEOUT = 2 giây | docker-compose.yml | `milter_content_timeout = 10s` trong main.cf phải lớn hơn, để AI Milter kịp dùng luật dự phòng |
| 127.0.0.1:8893 | opendmarc.conf | main.cf `smtpd_milters` |
| 192.168.20.10:24 | dovecot.conf, IP mailstore trong docker-compose.yml | main.cf `virtual_transport` |
| 192.168.20.2 | docker-compose.yml (IP gateway trong net_internal) | sshd_config `ListenAddress` |
| 203.0.113.10 | docker-compose.yml (IP gateway trong net_external) | bản ghi A của mail.congty.lab trong lab.conf |
| 203.0.113.20 | docker-compose.yml (IP sender-legit) | bản ghi SPF của doitac.lab trong lab.conf |
| ketoan, nhanvien @congty.lab | gateway/postfix/vmailbox | mailstore/users; người nhận trong mail-mau |
| ADMIN_PASSWORD | docker-compose.yml | gateway/entrypoint.sh (`chpasswd`) |
| FEATURE_NAMES (16 tên) | features.py | danh sách lưu trong model.joblib; main.py so hai danh sách khi khởi động |
| T1, T2 | thresholds.json do train.py ghi | câu trả lời của main.py; phép so sánh trong ai_milter.py |
| Cách chuẩn hóa URL | common/urlnorm.py | train.py, features.py, url_extract.py, fallback.py |

## 4. Dữ liệu chạy như thế nào

### 4.1. Luồng huấn luyện

![Hình 2.4. Luồng huấn luyện và luồng chấm điểm của module AI](so-do/hinh-2-4-module-ai.png)

Lệnh `docker compose run --rm ai-train` tạo container từ image congmail-ai-service, không nối mạng, rồi chạy train.py. Khi chạy ngoài Docker theo HDTH.md mục 3.1, ba biến môi trường PYTHONPATH, DATA_FILE, MODEL_DIR thay cho phần khai báo của container ai-train, còn các bước và kết quả giữ nguyên. Dữ liệu đi qua các bước sau:

1. Đọc cột URL và label của 235.795 dòng. PhiUSIIL ghi 1 là hợp lệ, nên script đảo lại thành y = 1 − label để 1 là phishing.
2. Chuẩn hóa từng URL bằng `normalize_url`, loại URL mang cả hai nhãn (1 URL) và URL trùng (1.106 URL). Còn 234.687 URL: 134.849 hợp lệ, 99.838 phishing.
3. Lấy ngẫu nhiên 99.838 URL hợp lệ cho bằng số URL phishing, được 199.676 URL.
4. Chia 70/15/15 có phân tầng theo nhãn, `random_state=42`: huấn luyện 139.773, kiểm định 29.951, kiểm tra 29.952 URL.
5. Gọi `features.extract` cho từng URL, được ma trận 16 cột.
6. Huấn luyện `RandomForestClassifier` với tham số mặc định: 100 cây, mỗi nút xét 4 trong 16 đặc trưng.
7. Chấm điểm tập kiểm định, chọn T1 là ngưỡng nhỏ nhất có precision từ 0,98 trở lên (0,0601) và T2 là ngưỡng nhỏ nhất có precision từ 0,999 trở lên (0,5900).
8. Giữ cố định hai ngưỡng, đo trên tập kiểm tra. Tại T2: precision 0,9991, recall 0,9929, FPR 0,0009. Tại T1: precision 0,9774, recall 0,9943, FPR 0,0230. PCN5 và PCN6 đạt.
9. Ghi 5 tệp kết quả vào ai-service/model/ (mục 2.4).

### 4.2. Luồng khởi động

Lệnh `docker compose up -d` khởi động container theo quan hệ `depends_on` trong docker-compose.yml. ai-service chạy uvicorn; main.py nạp model.joblib và thresholds.json. Healthcheck gọi GET /health 5 giây một lần; khi ai-service ở trạng thái healthy, ai-milter mới được chạy và mở cổng 9900. gateway khởi động sau dns, mailstore và ai-milter, vì phụ thuộc cả ba. entrypoint.sh của gateway đặt mật khẩu admin, tạo khóa SSH, chạy postmap cho vmailbox, rồi khởi động rsyslogd, opendmarc, sshd và Postfix.

### 4.3. Luồng xử lý một thư

![Hình 2.3. Luồng xử lý một thư đến](so-do/hinh-2-3-luong-xu-ly.png)

Ví dụ với lệnh `docker exec sender-legit swaks --server mail.congty.lab ... --data "@/mail-mau/kb01-hop-le.eml"`:

1. swaks đọc tệp .eml trong /mail-mau, thay `%DATE%` và `%MESSAGEID%`, hỏi DNS lab địa chỉ của mail.congty.lab (203.0.113.10), rồi mở phiên SMTP tới cổng 25 của gateway.
2. Ở lệnh RCPT TO, Postfix kiểm tra người nhận. Tên miền khác congty.lab bị từ chối `554 Relay access denied`; địa chỉ không có trong vmailbox bị từ chối `550 5.1.1` (KB06).
3. Trong phiên SMTP, Postfix chuyển người gửi, người nhận và nội dung thư cho các milter theo thứ tự trong `smtpd_milters`, OpenDMARC trước, AI Milter sau. Ở cuối thư, OpenDMARC kiểm tra SPF theo IP máy gửi và bản ghi TXT, rồi kiểm tra DMARC theo tên miền trong trường From. Nếu DMARC thất bại và tên miền đặt p=reject, Postfix trả `550 5.7.1 rejected by DMARC policy` và không gọi bước eom của AI Milter, nên decisions.jsonl không có dòng mới (KB01 bước b). Nếu đạt, OpenDMARC thêm trường Authentication-Results.
4. AI Milter nhận người gửi, người nhận, tiêu đề, thân thư, rồi ở bước eom gọi `extract_urls`. Thư không có URL nhận điểm 0, quyết định allow, ai_status `no_url`, không gọi AI Service.
5. Thư có URL: AI Milter gửi `{"urls": [...]}` tới POST /predict và chờ tối đa 2 giây. main.py trích 16 đặc trưng cho từng URL, mô hình trả xác suất phishing làm điểm, rồi API trả về điểm từng URL, điểm cao nhất, T1 và T2.
6. AI Milter so điểm cao nhất với hai ngưỡng. Dưới T1 là allow; từ T1 đến dưới T2 là quarantine; từ T2 trở lên là block.
7. AI Milter trả lệnh cho Postfix:
   - allow: thêm `X-Phishing-Score`, `X-Phishing-Verdict: allow`. Postfix chuyển thư qua LMTP tới 192.168.20.10:24, Dovecot lưu vào Maildir của người nhận.
   - quarantine: thêm hai trường tiêu đề và gọi lệnh cách ly. Postfix đưa thư vào hold queue, mail.log ghi `milter-hold`, máy gửi vẫn nhận `250 Ok`.
   - block: trả `550 5.7.1 Message rejected: phishing URL detected`. Postfix không lưu thư.
8. AI Milter ghi một dòng JSON 10 trường vào decisions.jsonl và in cùng dòng ra `docker logs ai-milter`. Postfix và OpenDMARC ghi nhật ký qua rsyslog vào /var/log/mail.log; hai nhật ký ghép với nhau bằng queue_id.
9. Nhân viên đọc thư từ client bằng curl qua IMAP (192.168.20.10:143), đăng nhập bằng tài khoản trong mailstore/users.
10. Với thư bị cách ly, quản trị viên SSH từ client vào 192.168.20.2, dùng `sudo postqueue -p` để xem hàng đợi, `sudo postcat -q` để xem thư, `sudo postsuper -H` và `sudo postqueue -i` để thả thư, hoặc `sudo postsuper -d` để xóa (KB02).

### 4.4. Khi lớp AI gặp sự cố

Nếu AI Service ngừng hoặc quá 2 giây không trả lời, `ask_ai` ném lỗi và ai_milter.py chuyển sang `fallback.match` cho từng URL. Chỉ cần một URL khớp blocklist, có tên máy là IP hoặc có `@` trước tên máy là thư bị cách ly, ai_status ghi kiểu `timeout; fallback=ip_host`. Thư không khớp được cho qua với `X-Phishing-Score: n/a` và `X-Phishing-Verdict: ai-unavailable`. Luật dự phòng không bao giờ chặn thư.

Nếu chính AI Milter ngừng, Postfix không kết nối được tới 172.16.10.11:9900 trong 5 giây (`milter_connect_timeout`) và áp dụng `milter_default_action = accept`. Thư vẫn qua kiểm tra của OpenDMARC rồi vào hộp thư, nhưng không có trường X-Phishing. KB05 kiểm chứng cả hai trường hợp.

### 4.5. Ví dụ: URL của thư KB02 đi qua hệ thống

Thư kb02-cach-ly.eml có URL `https://www.webmail.congty-lab.com/` nằm trong thuộc tính href của phần HTML mã hóa base64. url_extract.py giải mã phần HTML, lấy href và chuẩn hóa. features.py tính ra vectơ sau (tên máy sau khi bỏ `www.` là `webmail.congty-lab.com`):

| F1 | F2 | F3 | F4 | F5 | F6 | F7 | F8 | F9 | F10 | F11 | F12 | F13 | F14 | F15 | F16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 22 | 2 | 1 | 0 | 3,8231 | 0 | 0 | 0 | 0 | 0 | 7 | 35 | 0 | 0 | 1 | 1 |

Mô hình cho điểm 0,1148. Điểm này nằm giữa T1 = 0,0601 và T2 = 0,5900 nên AI Milter cách ly thư. Dòng nhật ký ghi `"max_score": 0.114833, "verdict": "quarantine"`, còn tiêu đề thư trong hold queue có `X-Phishing-Score: 0.1148`.

### 4.6. Nơi dữ liệu được lưu

| Dữ liệu | Nơi lưu | Còn sau `docker compose down` |
|---|---|---|
| Mô hình và kết quả huấn luyện | ai-service/model/ trên máy thật | còn |
| decisions.jsonl | volume milter-logs | còn; mất khi chạy `docker compose down -v` |
| mail.log | /var/log/mail.log trong container gateway | mất |
| Thư bị cách ly | hold queue của Postfix trong container gateway | mất |
| Hộp thư | /var/mail/congty.lab/ trong container mailstore | mất |
| Minh chứng đã chép ra | ket-qua/ trên máy thật | còn |

## 5. Kịch bản kiểm thử dùng những tệp nào

| Kịch bản | Thư mẫu hoặc lệnh | Tệp code và cấu hình được kiểm chứng |
|---|---|---|
| KB01 | kb01-hop-le.eml từ sender-legit, kb01-gia-mao.eml từ attacker | dns/lab.conf, opendmarc.conf, main.cf, dovecot.conf, mailstore/users |
| KB02 | kb02-cach-ly.eml từ attacker | url_extract.py, features.py, main.py, ai_milter.py, sshd_config, sudoers-admin, volume milter-logs chỉ đọc |
| KB03 | kb03-chan.eml từ attacker | ai_milter.py (trả 550 5.7.1) |
| Đo độ trễ (PCN3) | gui-loat.sh, thong_ke.py | trường latency_ms do ai_milter.py ghi |
| KB04 | nmap, nc, lệnh Python mở socket | mạng `internal: true` trong docker-compose.yml, sshd_config |
| KB05 | kb05-du-phong.eml, kb01-hop-le.eml, `docker stop`, `docker pause` | fallback.py, blocklist.txt, AI_TIMEOUT, `milter_default_action` trong main.cf |
| KB06 | swaks gửi tới tên miền khác và địa chỉ không tồn tại | `smtpd_relay_restrictions`, vmailbox trong main.cf |
| Demo thư hợp lệ | hop-le/*.eml, gui-hop-le.sh | toàn bộ luồng, kết quả allow |
