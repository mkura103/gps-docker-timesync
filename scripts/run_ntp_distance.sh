#!/usr/bin/env bash
# 物理的な距離が違う NTP サーバーと同期したときのズレを、1 つずつ測る。
# ズレはコンテナの中で読んだ時計（pps_container_clock.py）と、ruler の両方で記録する。
# timesyncd は先に止めておく（このスクリプトは止めも再開もしない）。
# 使い方: scripts/run_ntp_distance.sh <1 サーバーあたりの秒数>
set -euo pipefail

cd "$(dirname "$0")/.."
SEC=${1:?1 サーバーあたりの秒数}

if systemctl is-active -q systemd-timesyncd; then
  echo "timesyncd が動いている。sudo systemctl stop systemd-timesyncd を先に実行する" >&2
  exit 1
fi

trap 'docker stop container-clock >/dev/null 2>&1 || true' EXIT

N=15
for MODE in ntp-tokyo ntp-us ntp-de; do
  LABEL="$N-$MODE"
  docker run -d --rm --name container-clock --device /dev/pps0 \
    -v "$PWD/scripts:/scripts:ro" -v "$PWD/data:/data" python:3.12-slim \
    sh -c "python /scripts/pps_container_clock.py --duration $SEC > /data/$LABEL-container-clock.csv" >/dev/null
  scripts/run_experiment.sh "$LABEL" "$MODE" "$SEC"
  docker stop container-clock >/dev/null 2>&1 || true
  N=$((N + 1))
done
echo "完了。timesyncd は sudo systemctl start systemd-timesyncd で再開する"
