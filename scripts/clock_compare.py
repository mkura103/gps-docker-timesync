#!/usr/bin/env python3
"""CLOCK_REALTIME と CLOCK_MONOTONIC の差を ns で出力する。

ホストとコンテナで実行して値を比べると、壁時計が同じものかを確かめられる。
2 つの時計は同じ周波数補正を受けるので、壁時計が共有されていれば差は一致する。
読み取りの間隔が最も短かった回の値を使う。
使い方:
  python3 scripts/clock_compare.py
  docker run --rm -v "$PWD/scripts:/scripts:ro" python:3.12-slim python /scripts/clock_compare.py
"""

import time

best = None
for _ in range(20000):
    m0 = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    r = time.clock_gettime_ns(time.CLOCK_REALTIME)
    m1 = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    if best is None or m1 - m0 < best[0]:
        best = (m1 - m0, r - (m0 + m1) // 2)
print(f"realtime-monotonic={best[1]} ns（読み取り間隔 {best[0]} ns）")
