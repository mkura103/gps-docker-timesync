FROM debian:bookworm-slim

# gpsd: GPS 受信機を読む / chrony: 時刻を合わせる / gpsd-clients: 受信状態の確認用
RUN apt-get update \
    && apt-get install -y --no-install-recommends gpsd gpsd-clients chrony \
    && rm -rf /var/lib/apt/lists/*

COPY chrony/ /etc/chrony/modes/
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
