#!/usr/bin/env python3
"""コンテナの中で読んだ時計のズレを、PPS ごとに CSV で出力する。

PPS_FETCH で次のパルスを待ち、起こされた直後に clock_gettime(CLOCK_REALTIME) を読む。
アプリが実際に読む時刻のズレ（container_ms）と、カーネルが割り込みで記録した時刻の
ズレ（kernel_ms）を並べて出す。2 つの差（wakeup_us）は、起こされるまでの遅れである。
/dev/pps0 を読むので、コンテナにデバイスを渡す。例:
  docker run --rm --device /dev/pps0 -v "$PWD/scripts:/scripts:ro" \
    python:3.12-slim python /scripts/pps_container_clock.py --duration 3600
"""

import argparse
import fcntl
import os
import struct
import time
from datetime import datetime, timezone

# linux/pps.h: PPS_FETCH = _IOWR('p', 0xa4, struct pps_fdata *)
PPS_FETCH = 0xC00870A4
PPS_TIME_INVALID = 1
# struct pps_fdata = pps_kinfo（seq x2, assert, clear, mode）+ timeout
FDATA = struct.Struct("=II qiI qiI i 4x qiI")


def frac_ms(sec, nsec):
    """秒の小数部を [-0.5, 0.5) 秒に丸め、ms で返す。"""
    f = nsec / 1e9
    return (f - 1 if f >= 0.5 else f) * 1000


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--device", default="/dev/pps0")
    p.add_argument("--duration", type=float, default=3600)
    args = p.parse_args()

    fd = os.open(args.device, os.O_RDWR)
    print("time_utc,kernel_ms,container_ms,wakeup_us", flush=True)
    last = None
    end = time.time() + args.duration
    while time.time() < end:
        buf = bytearray(FDATA.pack(0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0))
        fcntl.ioctl(fd, PPS_FETCH, buf)
        # 起こされた直後に、コンテナから見た時計を読む
        now_ns = time.clock_gettime_ns(time.CLOCK_REALTIME)
        _, cseq, _, _, _, csec, cnsec, _, _, _, _, _ = FDATA.unpack(buf)
        # PPS の立ち上がりは clear 側に記録される。assert 側の起床は捨てる
        if cseq == last:
            continue
        last = cseq
        ksec_ns = csec * 1_000_000_000 + cnsec
        # 起床が 0.5 秒以上遅れたものは、別のパルスと取り違えるので捨てる
        if not 0 <= now_ns - ksec_ns < 500_000_000:
            continue
        stamp = datetime.fromtimestamp(now_ns / 1e9, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        print(f"{stamp},{frac_ms(csec, cnsec):.3f},"
              f"{frac_ms(now_ns // 1_000_000_000, now_ns % 1_000_000_000):.3f},"
              f"{(now_ns - ksec_ns) / 1000:.1f}", flush=True)


if __name__ == "__main__":
    main()
