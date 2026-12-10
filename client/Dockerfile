# Client: máy nhân viên và quản trị viên trong mạng Internal
# curl đọc thư qua IMAP; ssh/sshpass để quản trị viên đăng nhập Mail Gateway
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl openssh-client sshpass netcat-openbsd iputils-ping \
 && rm -rf /var/lib/apt/lists/*
CMD ["sleep", "infinity"]
