#!/usr/bin/env python3
"""data/ の CSV から記事用のグラフを作る。"""

import csv
import statistics
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "article" / "images"

# 配色は 1 系列のみ。文字と軸は無彩色にする
SERIES = "#257de0"
TEXT = "#1f1f1f"
MUTED = "#6b6b6b"
GRID = "#e4e4e4"

plt.rcParams.update({
    "font.family": ["Noto Sans CJK JP", "sans-serif"],
    "font.size": 11,
    "axes.edgecolor": GRID,
    "axes.labelcolor": TEXT,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

# 連続実験の順番と見出し
RUNS = [
    ("1-none", "(1) 同期なし"),
    ("2-chrony-ntp", "(2) chrony + NTP"),
    ("3-chrony-nmea", "(3) chrony + NMEA"),
    ("4-chrony-pps", "(4) chrony + PPS"),
]


def load(label):
    rows = list(csv.DictReader(open(DATA / f"{label}.csv")))
    t = [datetime.strptime(r["time_utc"], "%Y-%m-%dT%H:%M:%SZ") for r in rows]
    off = [float(r["offset_ms"]) for r in rows]
    jit = [float(r["interval_error_us"]) for r in rows if r["interval_error_us"]]
    return t, off, jit


def timeline():
    """4 つの方式を続けて実行したときのズレの推移。"""
    fig, ax = plt.subplots(figsize=(10, 4.2))
    t0 = None
    for label, title in RUNS:
        t, off, _ = load(label)
        t0 = t0 or t[0]
        x = [(v - t0).total_seconds() / 60 for v in t]
        ax.plot(x, off, color=SERIES, linewidth=1.5)
        ax.axvline(x[0], color=MUTED, linewidth=0.8, linestyle="--")
        ax.text(x[0] + 2, 3.5, title, color=TEXT, fontsize=10)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xlabel("経過時間（分）")
    ax.set_ylabel("PPS に対するズレ（ms）")
    ax.set_title("システム時計のズレの推移（正: 進み、負: 遅れ）", color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "timeline.png", dpi=150)


def zoom(label, title, name):
    """1 つの方式の後半 30 分を拡大する。"""
    t, off, _ = load(label)
    half = len(off) // 2
    x = [(v - t[half]).total_seconds() / 60 for v in t[half:]]
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.plot(x, off[half:], color=SERIES, linewidth=1.2)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xlabel("後半 30 分の経過時間（分）")
    ax.set_ylabel("ズレ（ms）")
    ax.set_title(f"{title}: 後半 30 分", color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150)


def jitter():
    """ものさしのばらつき。同期なしのときのパルス間隔と 1 秒の差。"""
    _, _, jit = load("1-none")
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.hist(jit, bins=60, color=SERIES, edgecolor="white", linewidth=0.5)
    sd = statistics.pstdev(jit)
    ax.set_xlabel("パルス間隔と 1 秒の差（µs）")
    ax.set_ylabel("回数")
    ax.set_title(f"PPS の到着時刻のばらつき（標準偏差 {sd:.0f} µs、n={len(jit)}）",
                 color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "jitter.png", dpi=150)


def holdover():
    """PPS で合わせた 1 時間と、同期を止めた後の 1 時間を続けて描く。"""
    t, off, _ = load("6-chrony-pps")
    t2, off2, _ = load("7-holdover")
    x = [(v - t[0]).total_seconds() / 60 for v in t + t2]
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.plot(x, off + off2, color=SERIES, linewidth=1.2)
    stop = (t2[0] - t[0]).total_seconds() / 60
    ax.axvline(stop, color=MUTED, linewidth=0.8, linestyle="--")
    ax.text(stop + 2, 0.3, "同期コンテナを停止", color=TEXT, fontsize=10)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_ylim(-0.6, 0.6)
    ax.set_xlabel("経過時間（分）")
    ax.set_ylabel("ズレ（ms）")
    ax.set_title("PPS で 1 時間合わせた後、同期を止めた", color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "holdover.png", dpi=150)


def fight():
    """NTP と NMEA のコンテナが同時に時計を合わせたときの 1 時間。"""
    t, off, _ = load("8-fight-ntp-nmea")
    x = [(v - t[0]).total_seconds() / 60 for v in t]
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.plot(x, off, color=SERIES, linewidth=1.0)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xlabel("経過時間（分）")
    ax.set_ylabel("ズレ（ms）")
    ax.set_title("NTP と NMEA の 2 コンテナが同時に時計を合わせた", color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "fight.png", dpi=150)


def freqcal():
    """周波数補正 0 の 1 時間と、補正を固定値で入れた 6 時間を上下に並べる。"""
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.6))
    for ax, (label, title) in zip(axes, [
        ("9-free-freq0", "周波数補正 0（水晶そのもの）"),
        ("10-free-freqcal", "周波数補正 +46.18 ppm を固定"),
    ]):
        t, off, _ = load(label)
        x = [(v - t[0]).total_seconds() / 3600 for v in t]
        ax.plot(x, off, color=SERIES, linewidth=1.2)
        ax.set_xlabel("経過時間（時間）")
        ax.set_ylabel("ズレ（ms）")
        ax.set_title(title, color=TEXT, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "freqcal.png", dpi=150)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    timeline()
    zoom("2-chrony-ntp", "(2) chrony + NTP", "zoom-ntp.png")
    zoom("3-chrony-nmea", "(3) chrony + NMEA", "zoom-nmea.png")
    zoom("5-chrony-nmea-cal", "(3') chrony + NMEA（25 ms 補正）", "zoom-nmea-cal.png")
    zoom("4-chrony-pps", "(4) chrony + PPS", "zoom-pps.png")
    jitter()
    holdover()
    fight()
    freqcal()


if __name__ == "__main__":
    main()
