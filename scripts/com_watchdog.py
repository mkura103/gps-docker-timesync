#!/usr/bin/env python3
"""COM ポートの PPS が止まったら、モデム状態を読んで割り込みを戻す。

オンボード COM（8250）では、PPS の記録が数分おきに止まることがあった。
モデム状態（MSR）を読むと再開するので、記録が 2 秒以上更新されなければ読む。
/dev/ttyS0 を開く権限が要るので、コンテナから動かす。例:
  docker run --rm --device /dev/ttyS0 -v "$PWD/scripts:/scripts:ro" \
    python:3.12-slim python /scripts/com_watchdog.py --duration 3600
"""

import argparse
import fcntl
import os
import struct
import termios
import time
from datetime import datetime, timezone
from pathlib import Path


def seq(device):
    return (Path("/sys/class/pps") / device / "clear").read_text().strip().split("#")[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--device", default="pps1")
    p.add_argument("--tty", default="/dev/ttyS0")
    p.add_argument("--duration", type=float, default=3600)
    args = p.parse_args()

    fd = os.open(args.tty, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    last, changed = seq(args.device), time.time()
    end = time.time() + args.duration
    while time.time() < end:
        now = seq(args.device)
        if now != last:
            last, changed = now, time.time()
        elif time.time() - changed > 2:
            # MSR を読むと保留中のモデム状態の割り込みが解除される
            fcntl.ioctl(fd, termios.TIOCMGET, struct.pack("I", 0))
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            print(f"{stamp} MSR を読んだ（seq={now}）", flush=True)
            changed = time.time()
        time.sleep(0.2)


if __name__ == "__main__":
    main()
