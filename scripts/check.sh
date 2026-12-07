#!/bin/sh
# コンテナ内から GPS の受信状態と時刻のズレを表示する
set -eu

CONTAINER="${CONTAINER:-gps-timesync}"

echo "== GPS 受信状態（TPV を 1 件） =="
docker exec "$CONTAINER" gpspipe -w -n 10 | grep -m1 '"class":"TPV"' || echo "TPV を受信できていません"

echo
echo "== chrony の参照元 =="
docker exec "$CONTAINER" chronyc -n sources -v

echo
echo "== GPS 時刻とシステム時計のズレ =="
docker exec "$CONTAINER" chronyc -n tracking
