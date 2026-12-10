# Mail Gateway: Postfix + OpenDMARC + sshd
FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN echo "postfix postfix/main_mailer_type select No configuration" | debconf-set-selections \
 && apt-get update \
 && apt-get install -y --no-install-recommends postfix opendmarc openssh-server rsyslog sudo dnsutils procps less \
 && rm -rf /var/lib/apt/lists/*

COPY postfix/main.cf postfix/vmailbox /etc/postfix/
COPY opendmarc/opendmarc.conf /etc/opendmarc.conf
COPY ssh/sshd_config /etc/ssh/sshd_config
COPY rsyslog.conf /etc/rsyslog.conf
COPY sudoers-admin /etc/sudoers.d/admin
COPY entrypoint.sh /entrypoint.sh

# sed: bỏ ký tự CR nếu tệp bị lưu kiểu xuống dòng Windows (CRLF)
# postconf -F: tắt chroot của Postfix, trong container không cần và dễ gây lỗi DNS
# useradd: tài khoản quản trị admin, thuộc nhóm adm để đọc /var/log/mail.log
RUN sed -i 's/\r$//' /etc/postfix/main.cf /etc/postfix/vmailbox /etc/opendmarc.conf \
        /etc/ssh/sshd_config /etc/rsyslog.conf /etc/sudoers.d/admin /entrypoint.sh \
 && chmod 0440 /etc/sudoers.d/admin && chmod +x /entrypoint.sh \
 && postconf -F '*/*/chroot = n' \
 && useradd -m -s /bin/bash -G adm admin \
 && mkdir -p /var/log/ai-milter

EXPOSE 25
ENTRYPOINT ["/entrypoint.sh"]
