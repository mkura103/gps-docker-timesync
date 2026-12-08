#!/usr/bin/env python3
"""カーネルの時計の周波数補正を固定値にし、PLL による自動補正を止める。

CAP_SYS_TIME が要る。例:
  docker run --rm --cap-add SYS_TIME -v "$PWD/scripts:/scripts:ro" \
    python:3.12-slim python /scripts/set_clock_freq.py -0.43
"""

import ctypes
import ctypes.util
import sys

# linux/timex.h の定数
ADJ_OFFSET = 0x0001
ADJ_FREQUENCY = 0x0002
ADJ_STATUS = 0x0010
ADJ_TICK = 0x4000
STA_PLL = 0x0001
STA_UNSYNC = 0x0040


class Timex(ctypes.Structure):
    _fields_ = [
        ("modes", ctypes.c_uint), ("offset", ctypes.c_long),
        ("freq", ctypes.c_long), ("maxerror", ctypes.c_long),
        ("esterror", ctypes.c_long), ("status", ctypes.c_int),
        ("constant", ctypes.c_long), ("precision", ctypes.c_long),
        ("tolerance", ctypes.c_long), ("tv_sec", ctypes.c_long),
        ("tv_usec", ctypes.c_long), ("tick", ctypes.c_long),
        ("pad", ctypes.c_long * 20),
    ]


def call(lib, **kw):
    t = Timex(**kw)
    if lib.adjtimex(ctypes.byref(t)) < 0:
        sys.exit(f"adjtimex 失敗: {kw}")
    return t


def main():
    ppm = float(sys.argv[1])
    lib = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    # PLL を有効にした状態で残りの補正量を 0 にし、周波数と tick を設定する
    call(lib, modes=ADJ_STATUS | ADJ_FREQUENCY | ADJ_OFFSET | ADJ_TICK,
         status=STA_PLL, freq=int(ppm * 65536), offset=0, tick=10000)
    # PLL を止め、以後は固定の周波数補正だけで進ませる
    call(lib, modes=ADJ_STATUS, status=STA_UNSYNC)
    t = call(lib, modes=0)
    print(f"tick={t.tick} freq={t.freq / 65536:.3f}ppm status=0x{t.status:x}")


if __name__ == "__main__":
    main()
