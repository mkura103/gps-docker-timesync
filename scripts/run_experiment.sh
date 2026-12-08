#!/bin/sh
# 同期方式を指定してズレを記録する
# 使い方: scripts/run_experiment.sh <ラベル> <方式> <秒数>
#   方式: none、ntp、nmea、nmea-cal、pps のどれか
#         "ntp+nmea" のように + でつなぐと、複数のコンテナで同時に時計を合わせる
set -eu

LABEL="$1"
MODES="$2"
DURATION="$3"
IMAGE="gps-docker-timesync:latest"

cd "$(dirname "$0")/.."
mkdir -p data

docker compose build -q timesync

# ものさしを起動する
LABEL="$LABEL" docker compose up -d ruler

# none のときは時計を合わせるコンテナを起動しない
STARTED=""
for MODE in $(echo "$MODES" | tr '+' ' '); do
    [ "$MODE" = "none" ] && continue
    NAME="gps-timesync-$MODE"
    # GPS を使う方式だけ受信機と PPS を渡す
    DEVICES=""
    if [ "$MODE" != "ntp" ]; then
        DEVICES="--device /dev/ttyACM0 --device /dev/pps0"
    fi
    docker run -d --rm --name "$NAME" --cap-add SYS_TIME $DEVICES \
        -e SYNC_MODE="$MODE" -e CLOCK_CONTROL=1 "$IMAGE" >/dev/null
    STARTED="$STARTED $NAME"
done

sleep "$DURATION"

for NAME in $STARTED; do
    docker stop "$NAME" >/dev/null
done
docker compose down
echo "記録: data/${LABEL}.csv"
