#!/usr/bin/env python3
"""2 つの PPS デバイスで同じパルスの記録時刻を比べ、差を CSV で出力する。

delay_us は「device_a の時刻 - device_b の時刻」。正なら device_a が遅れて記録している。
使い方: python3 scripts/pps_compare.py --a pps0 --b pps1 --duration 3600 > data/11-ruler-delay.csv
"""

import argparse
import time
from datetime import datetime, timezone
from pathlib import Path


def read(device, edge):
    """sysfs の記録を (時刻[秒], 通し番号) で返す。"""
    text = (Path("/sys/class/pps") / device / edge).read_text().strip()
    stamp, seq = text.split("#")
    sec, frac = stamp.split(".")
    return int(sec), int(frac), int(seq)


def offset_us(sec, frac):
    """秒の小数部を [-0.5, 0.5) 秒に丸め、µs で返す。"""
    f = frac / 1e9
    return (f - 1 if f >= 0.5 else f) * 1e6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--a", default="pps0")
    p.add_argument("--b", default="pps1")
    p.add_argument("--edge", default="clear")
    p.add_argument("--duration", type=float, default=3600)
    args = p.parse_args()

    print("time_utc,offset_a_us,offset_b_us,delay_us", flush=True)
    last_a = last_b = None
    end = time.time() + args.duration
    while time.time() < end:
        sa, fa, qa = read(args.a, args.edge)
        sb, fb, qb = read(args.b, args.edge)
        # 両方が新しいパルスを記録し、同じ秒のパルスだと分かるときだけ出力する
        if qa != last_a and qb != last_b:
            # 浮動小数では ns の桁が落ちるので整数で差を取る
            diff_ns = (sa - sb) * 1_000_000_000 + (fa - fb)
            if abs(diff_ns) < 500_000_000:
                now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                print(f"{now},{offset_us(sa, fa):.3f},{offset_us(sb, fb):.3f},"
                      f"{diff_ns / 1000:.3f}", flush=True)
                last_a, last_b = qa, qb
        time.sleep(0.1)


if __name__ == "__main__":
    main()
