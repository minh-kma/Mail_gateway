FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends swaks dnsutils nmap netcat-openbsd curl ca-certificates iproute2 iputils-ping \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /mail-mau
CMD ["sleep", "infinity"]
