#!/bin/sh
# Khởi động các dịch vụ của Mail Gateway theo thứ tự: rsyslog, OpenDMARC, sshd, Postfix
set -e
echo "admin:${ADMIN_PASSWORD:-admin123}" | chpasswd
ssh-keygen -A >/dev/null
postmap /etc/postfix/vmailbox

rm -f /run/rsyslogd.pid
rsyslogd

mkdir -p /run/opendmarc
chown opendmarc:opendmarc /run/opendmarc
rm -f /run/opendmarc/opendmarc.pid
opendmarc -c /etc/opendmarc.conf

mkdir -p /run/sshd
/usr/sbin/sshd

# Postfix chạy ở foreground để container không thoát
exec postfix start-fg
