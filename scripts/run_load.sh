#!/usr/bin/env bash
# CPU 全コアに負荷をかけた状態で、補正なし・NTP・PPS のズレを順に測る。
# 3 つを通して、FT232H と COM の比較と温度も記録する。
# timesyncd は先に止めておく（このスクリプトは止めも再開もしない）。
# 使い方: scripts/run_load.sh <1 方式あたりの秒数>
set -euo pipefail

cd "$(dirname "$0")/.."
SEC=${1:?1 方式あたりの秒数}
TOTAL=$((SEC * 3 + 120))

if systemctl is-active -q systemd-timesyncd; then
  echo "timesyncd が動いている。sudo systemctl stop systemd-timesyncd を先に実行する" >&2
  exit 1
fi

COMPARE_PID=""
TEMP_PID=""
cleanup() {
  docker stop cpu-load com-watchdog >/dev/null 2>&1 || true
  kill "$COMPARE_PID" "$TEMP_PID" 2>/dev/null || true
}
trap cleanup EXIT

# 負荷: 論理コアの数だけ無限ループを回す
docker run -d --rm --name cpu-load python:3.12-slim python -c "
import multiprocessing as m
def spin():
    while True:
        pass
ps = [m.Process(target=spin) for _ in range(m.cpu_count())]
[p.start() for p in ps]
[p.join() for p in ps]
" >/dev/null

# COM の PPS が止まったら再開させる監視
docker run -d --rm --name com-watchdog --device /dev/ttyS0 \
  -v "$PWD/scripts:/scripts:ro" python:3.12-slim \
  python /scripts/com_watchdog.py --duration "$TOTAL" >/dev/null

python3 scripts/temp_log.py "$TOTAL" > data/12-load-temp.csv &
TEMP_PID=$!
python3 scripts/pps_compare.py --duration "$TOTAL" > data/12-load-ruler-delay.csv &
COMPARE_PID=$!

# 周波数補正を 0 にして、自動補正も止める
docker run --rm --cap-add SYS_TIME -v "$PWD/scripts:/scripts:ro" \
  python:3.12-slim python /scripts/set_clock_freq.py 0

scripts/run_experiment.sh 12-load-none none "$SEC"
scripts/run_experiment.sh 13-load-ntp ntp "$SEC"
scripts/run_experiment.sh 14-load-pps pps "$SEC"

docker logs com-watchdog > data/12-load-watchdog.log 2>&1 || true
echo "完了。timesyncd は sudo systemctl start systemd-timesyncd で再開する"
