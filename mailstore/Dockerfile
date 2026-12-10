# Mail Store: Dovecot (LMTP + IMAP)
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends dovecot-imapd dovecot-lmtpd \
 && rm -rf /var/lib/apt/lists/*
COPY dovecot.conf /etc/dovecot/dovecot.conf
COPY users /etc/dovecot/users
# sed: bỏ ký tự CR nếu tệp bị lưu kiểu xuống dòng Windows (CRLF)
# vmail (uid 5000): tài khoản sở hữu mọi hộp thư
RUN sed -i 's/\r$//' /etc/dovecot/dovecot.conf /etc/dovecot/users \
 && groupadd -g 5000 vmail && useradd -u 5000 -g vmail -d /var/mail -s /usr/sbin/nologin vmail \
 && mkdir -p /var/mail && chown vmail:vmail /var/mail \
 && chown root:dovecot /etc/dovecot/users && chmod 0640 /etc/dovecot/users
EXPOSE 24 143
CMD ["dovecot", "-F"]
