#!/bin/sh
# Volume milter-logs có thể được tạo với chủ sở hữu root; trao quyền ghi cho
# tài khoản milter rồi chạy milter bằng tài khoản thường (không chạy bằng root).
set -e
mkdir -p /var/log/ai-milter
chown milter:milter /var/log/ai-milter
exec runuser -u milter -- python3 -u /app/ai_milter.py
