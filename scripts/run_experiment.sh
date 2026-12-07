#!/bin/sh
# 1 つの同期方式でズレを記録する
# 使い方: scripts/run_experiment.sh <ラベル> <none|ntp|nmea|pps> <秒数>
set -eu

LABEL="$1"
MODE="$2"
DURATION="$3"

cd "$(dirname "$0")/.."
mkdir -p data

# ものさしを起動する
LABEL="$LABEL" docker compose up -d ruler

# none のときは時計を合わせるコンテナを起動しない
if [ "$MODE" != "none" ]; then
    SYNC_MODE="$MODE" CLOCK_CONTROL=1 docker compose --profile sync up -d --build timesync
fi

sleep "$DURATION"

docker compose --profile sync down
echo "記録: data/${LABEL}.csv"
