#!/bin/sh
# Gửi N thư hợp lệ liên tiếp để đo độ trễ của AI Milter (PCN3).
# Chạy: docker exec sender-legit sh /mail-mau/gui-loat.sh 30
N=${1:-30}
i=1
while [ "$i" -le "$N" ]; do
  swaks --server mail.congty.lab --from kinhdoanh@doitac.lab --to ketoan@congty.lab \
        --data @/mail-mau/kb01-hop-le.eml --silent 2 >/dev/null 2>&1 \
    && echo "Thu $i: da gui" || echo "Thu $i: LOI"
  i=$((i + 1))
done
