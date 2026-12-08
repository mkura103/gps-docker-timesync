#!/usr/bin/env bash
# 周波数補正を固定値で入れたとき、時計がどれだけずれにくくなるかを測る。
#   1. 周波数補正 0 で放置し、水晶そのもののズレの速さを測る
#   2. 測った速さを打ち消す周波数補正を入れて、さらに放置する
# 温度は全体を通して記録する。終わったら timesyncd を再開する。
# 使い方: scripts/run_freqcal.sh <補正なしの秒数> <補正ありの秒数>
set -euo pipefail

cd "$(dirname "$0")/.."
FREE=${1:?補正なしの秒数}
CAL=${2:?補正ありの秒数}

set_freq() {
  docker run --rm --cap-add SYS_TIME -v "$PWD/scripts:/scripts:ro" \
    python:3.12-slim python /scripts/set_clock_freq.py "$1"
}

# 停止に認証が要る環境では待ち続けるので、止まっていれば何もしない
if systemctl is-active -q systemd-timesyncd; then
  systemctl stop systemd-timesyncd
fi
python3 scripts/temp_log.py $((FREE + CAL + 60)) > data/9-freqcal-temp.csv &
TEMP_PID=$!

set_freq 0
scripts/run_experiment.sh 9-free-freq0 none "$FREE"

PPM=$(python3 scripts/drift_ppm.py data/9-free-freq0.csv)
echo "補正なしのズレの速さ: ${PPM} ppm"
set_freq "$(python3 -c "print(-$PPM)")"
scripts/run_experiment.sh 10-free-freqcal none "$CAL"

wait "$TEMP_PID" || true
timeout 120 systemctl start systemd-timesyncd \
  || echo "timesyncd を再開できなかった。sudo systemctl start systemd-timesyncd を実行する"
systemctl is-active systemd-timesyncd || true
