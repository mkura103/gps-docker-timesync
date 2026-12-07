#!/usr/bin/env python3
"""PPS の到着時刻から、システム時計のズレを測る。

カーネルの PPS ドライバは、パルスが来た瞬間のシステム時計の値を
/sys/class/pps/ppsN/{assert,clear} に記録する。
PPS は UTC の秒の頭で立ち上がるので、記録値の小数部がそのままシステム時計のズレになる。
"""

import argparse
import sys
import time
from datetime import datetime, timezone


def read_edge(path):
    """sysfs の "秒.ナノ秒#連番" を (ナノ秒の整数, 連番) で返す。"""
    with open(path) as f:
        text = f.read().strip()
    stamp, seq = text.split("#")
    sec, nsec = stamp.split(".")
    return int(sec) * 1_000_000_000 + int(nsec), int(seq)


def offset_ns(edge_ns, delay_ns):
    """秒の頭からのズレを -0.5 秒から +0.5 秒の範囲で返す。正ならシステム時計が進んでいる。"""
    frac = (edge_ns - delay_ns) % 1_000_000_000
    if frac >= 500_000_000:
        frac -= 1_000_000_000
    return frac


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default="pps0", help="PPS デバイス名")
    # FT232H の DCD# は負論理のため、PPS の立ち上がりは clear 側に記録される
    parser.add_argument("--edge", default="clear", choices=["assert", "clear"])
    parser.add_argument("--delay-us", type=float, default=0.0,
                        help="PPS が届くまでの遅れ（マイクロ秒）。ズレから差し引く")
    parser.add_argument("--duration", type=float, default=0.0,
                        help="測定する秒数。0 なら止めるまで続ける")
    args = parser.parse_args()

    path = f"/sys/class/pps/{args.device}/{args.edge}"
    delay_ns = int(args.delay_us * 1000)
    start = time.monotonic()
    last_seq = None
    last_edge = None

    print("time_utc,seq,offset_ms,interval_error_us", flush=True)
    while args.duration == 0 or time.monotonic() - start < args.duration:
        edge, seq = read_edge(path)
        if seq != last_seq:
            # 連続する 2 つのパルスの間隔と 1 秒の差。到着時刻のばらつきを表す
            interval = ""
            if last_edge is not None and seq - last_seq >= 1:
                n = seq - last_seq
                interval = f"{((edge - last_edge) - n * 1_000_000_000) / 1000:.1f}"
            utc = datetime.fromtimestamp(edge // 1_000_000_000, timezone.utc)
            print(f"{utc:%Y-%m-%dT%H:%M:%SZ},{seq},"
                  f"{offset_ns(edge, delay_ns) / 1e6:.3f},{interval}", flush=True)
            last_seq, last_edge = seq, edge
        time.sleep(0.1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
