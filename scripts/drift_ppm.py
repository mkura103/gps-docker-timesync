#!/usr/bin/env python3
"""ruler の CSV からズレの傾きを直線で求め、ppm で出力する（正: 時計が進む）。

使い方: python3 scripts/drift_ppm.py data/<ラベル>.csv
"""

import csv
import sys
from datetime import datetime


def main():
    rows = list(csv.DictReader(open(sys.argv[1])))
    t0 = datetime.strptime(rows[0]["time_utc"], "%Y-%m-%dT%H:%M:%SZ")
    x = [(datetime.strptime(r["time_utc"], "%Y-%m-%dT%H:%M:%SZ") - t0).total_seconds()
         for r in rows]
    y = [float(r["offset_ms"]) / 1000 for r in rows]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    print(f"{slope * 1e6:.4f}")


if __name__ == "__main__":
    main()
