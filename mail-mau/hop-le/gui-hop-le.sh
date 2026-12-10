#!/bin/sh
# Gửi 3 thư hợp lệ từ máy chủ thư của đối tác (doitac.lab) tới congty.lab.
# Chạy: docker exec sender-legit sh /mail-mau/hop-le/gui-hop-le.sh
D=/mail-mau/hop-le
for m in "hl01-nhac-thue.eml ketoan@doitac.lab ketoan@congty.lab" \
         "hl02-ban-tin.eml bantin@doitac.lab nhanvien@congty.lab" \
         "hl03-moi-hoi-thao.eml giamdoc@doitac.lab ketoan@congty.lab"; do
  set -- $m
  echo "== $1"
  swaks --server mail.congty.lab --from "$2" --to "$3" --data "@$D/$1" 2>&1 | grep -E 'queued as|^<\*\*'
done
