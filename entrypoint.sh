#!/bin/sh
set -eu

# ntp, ntp-*: NTP サーバー / nmea: GPS の NMEA / pps: GPS の NMEA と PPS
SYNC_MODE="${SYNC_MODE:-nmea}"
GPS_DEVICE="${GPS_DEVICE:-/dev/ttyACM0}"
# 1: システム時計を合わせる / 0: ズレを測るだけ
CLOCK_CONTROL="${CLOCK_CONTROL:-1}"

CONF="/etc/chrony/modes/${SYNC_MODE}.conf"
if [ ! -f "$CONF" ]; then
    echo "SYNC_MODE が不正です: $SYNC_MODE" >&2
    exit 1
fi

# GPS を使う方式のときだけ gpsd を起動する（-n: クライアントが無くても受信を続ける）
case "$SYNC_MODE" in
    ntp|ntp-*) ;;
    *) gpsd -n "$GPS_DEVICE" ;;
esac

# chronyd のソケットとドリフトファイルの置き場所を用意する（chronyd は 750 以外を拒否する）
mkdir -p /run/chrony /var/lib/chrony
chown _chrony:_chrony /run/chrony /var/lib/chrony
chmod 750 /run/chrony

CHRONY_OPTS=""
if [ "$CLOCK_CONTROL" = "0" ]; then
    # -x: システム時計を変更しない
    CHRONY_OPTS="-x"
fi

# chronyd をフォアグラウンドで起動する（-d: ログを標準エラーに出す）
exec chronyd -d $CHRONY_OPTS -u _chrony -f "$CONF"
