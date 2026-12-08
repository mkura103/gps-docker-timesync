#!/usr/bin/env python3
"""マザーボードと CPU の温度を一定間隔で CSV に出力する。

使い方: python3 scripts/temp_log.py <秒数> > data/<ラベル>-temp.csv
"""

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# 記録するセンサー（hwmon の name）。番号は起動ごとに変わるので名前で探す
TARGETS = ("gigabyte_wmi", "coretemp", "acpitz")
INTERVAL = 10


def sensors():
    found = []
    for d in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        name = (d / "name").read_text().strip()
        if name not in TARGETS:
            continue
        for f in sorted(d.glob("temp*_input")):
            label = d / f.name.replace("_input", "_label")
            tag = label.read_text().strip() if label.exists() else f.name[:-6]
            found.append((f"{name}:{tag}".replace(" ", "_"), f))
    return found


def main():
    duration = float(sys.argv[1])
    cols = sensors()
    print("time_utc," + ",".join(c for c, _ in cols), flush=True)
    end = time.time() + duration
    while time.time() < end:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        vals = [f"{int(p.read_text()) / 1000:.1f}" for _, p in cols]
        print(now + "," + ",".join(vals), flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
