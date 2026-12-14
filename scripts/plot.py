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
    ("3-chrony-nmea", "(3) chrony + UBX"),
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
    """NTP と UBX のコンテナが同時に時計を合わせたときの 1 時間。"""
    t, off, _ = load("8-fight-ntp-nmea")
    x = [(v - t[0]).total_seconds() / 60 for v in t]
    fig, ax = plt.subplots(figsize=(10, 3.2))
    ax.plot(x, off, color=SERIES, linewidth=1.0)
    ax.axhline(0, color=MUTED, linewidth=0.8)
    ax.set_xlabel("経過時間（分）")
    ax.set_ylabel("ズレ（ms）")
    ax.set_title("NTP と UBX の 2 コンテナが同時に時計を合わせた", color=TEXT, loc="left")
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


def ruler_delay():
    """FT232H と COM で同じパルスを記録した時刻の差と、秒ごとの間隔の関係。"""
    rows = list(csv.DictReader(open(DATA / "11-ruler-delay.csv")))
    t = [datetime.strptime(r["time_utc"], "%Y-%m-%dT%H:%M:%SZ") for r in rows]
    d = [float(r["delay_us"]) for r in rows]
    a = [float(r["offset_a_us"]) for r in rows]
    b = [float(r["offset_b_us"]) for r in rows]
    # 監視でモデム状態を読んで再開した直後の記録は、遅れて記録されるので除く
    ok = [abs(v) < 1000 for v in d]
    dd = [v for v, o in zip(d, ok) if o]
    ia, ib = [], []
    for i in range(len(rows) - 1):
        if ok[i] and ok[i + 1] and (t[i + 1] - t[i]).total_seconds() < 1.5:
            ia.append(a[i + 1] - a[i])
            ib.append(b[i + 1] - b[i])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    ax1.hist(dd, bins=range(-140, 110, 5), color=SERIES, edgecolor="white", linewidth=0.5)
    ax1.set_xlabel("FT232H の時刻 - COM の時刻（µs）")
    ax1.set_ylabel("回数")
    ax1.set_title(f"同じパルスの記録時刻の差（中央値 {statistics.median(dd):.1f} µs）",
                  color=TEXT, loc="left", fontsize=10)
    ax2.scatter(ib, ia, s=8, color=SERIES, alpha=0.4, linewidths=0)
    ax2.set_xlabel("COM のパルス間隔と 1 秒の差（µs）")
    ax2.set_ylabel("FT232H のパルス間隔と 1 秒の差（µs）")
    ax2.set_title("2 つのばらつきはそろって動く", color=TEXT, loc="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "ruler-delay.png", dpi=150)


def second_half(label):
    """後半 30 分を、後半の始まりからの分と ms の組で返す。"""
    t, off, _ = load(label)
    half = len(off) // 2
    return [(v - t[half]).total_seconds() / 60 for v in t[half:]], off[half:]


def load_jitter():
    """負荷なしと全コア負荷で、パルス間隔のばらつきを比べる（中央値を引いて周波数の誤差を除く）。"""
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
    for ax, (label, title) in zip(axes, [("9-free-freq0", "負荷なし"), ("12-load-none", "全コア負荷")]):
        _, _, jit = load(label)
        jit = [v for v in jit if abs(v) < 1000]
        med = statistics.median(jit)
        d = [v - med for v in jit]
        ax.hist(d, bins=range(-300, 305, 10), color=SERIES, edgecolor="white", linewidth=0.5)
        ax.set_title(f"{title}（標準偏差 {statistics.pstdev(d):.0f} µs）", color=TEXT, loc="left", fontsize=10)
        ax.set_xlabel("パルス間隔の、中央値との差（µs）")
    axes[0].set_ylabel("回数")
    fig.tight_layout()
    fig.savefig(OUT / "load-jitter.png", dpi=150)


def load_sync():
    """NTP と PPS の後半 30 分を、負荷なしと全コア負荷で並べる。"""
    pairs = [("NTP", "2-chrony-ntp", "13-load-ntp"), ("PPS", "4-chrony-pps", "14-load-pps")]
    fig, axes = plt.subplots(2, 2, figsize=(10, 5.6), sharex=True, sharey="row")
    for row, (name, quiet, busy) in enumerate(pairs):
        for col, (label, cond) in enumerate([(quiet, "負荷なし"), (busy, "全コア負荷")]):
            x, y = second_half(label)
            ax = axes[row][col]
            ax.plot(x, y, color=SERIES, linewidth=1.0)
            ax.axhline(0, color=MUTED, linewidth=0.8)
            ax.set_title(f"{name}、{cond}（標準偏差 {statistics.pstdev(y):.3f} ms）",
                         color=TEXT, loc="left", fontsize=10)
        axes[row][0].set_ylabel("ズレ（ms）")
    for ax in axes[1]:
        ax.set_xlabel("後半の経過時間（分）")
    fig.tight_layout()
    fig.savefig(OUT / "load-sync.png", dpi=150)


def ntp_distance():
    """距離の違う NTP サーバーと同期したときの、後半 30 分のズレ。"""
    runs = [("15-ntp-tokyo", "東京（NICT）"), ("16-ntp-us", "米国（NIST）"), ("17-ntp-de", "ドイツ（PTB）")]
    fig, axes = plt.subplots(3, 1, figsize=(10, 6.4), sharex=True, sharey=True)
    for ax, (label, title) in zip(axes, runs):
        x, y = second_half(label)
        ax.plot(x, y, color=SERIES, linewidth=1.0)
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_title(f"{title}（平均 {statistics.mean(y):+.2f} ms、標準偏差 {statistics.pstdev(y):.2f} ms）",
                     color=TEXT, loc="left", fontsize=10)
        ax.set_ylabel("ズレ（ms）")
    axes[-1].set_xlabel("後半の経過時間（分）")
    fig.tight_layout()
    fig.savefig(OUT / "ntp-distance.png", dpi=150)


def container_read():
    """コンテナの中で時計を読むまでの遅れを、負荷なしと全コア負荷で比べる。"""
    def wakeups(labels):
        out = []
        for label in labels:
            out += [float(r["wakeup_us"]) for r in csv.DictReader(open(DATA / f"{label}-container-clock.csv"))]
        return out
    sets = [("負荷なし", wakeups(["15-ntp-tokyo", "16-ntp-us", "17-ntp-de"])),
            ("全コア負荷", wakeups(["13-load"]))]
    bins = [10 * 1.15 ** i for i in range(60)]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharex=True)
    for ax, (title, w) in zip(axes, sets):
        ax.hist(w, bins=bins, color=SERIES, edgecolor="white", linewidth=0.5)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{title}（中央値 {statistics.median(w):.0f} µs、最大 {max(w) / 1000:.1f} ms）",
                     color=TEXT, loc="left", fontsize=10)
        ax.set_xlabel("PPS の記録から時計を読むまで（µs）")
    axes[0].set_ylabel("回数")
    fig.tight_layout()
    fig.savefig(OUT / "container-read.png", dpi=150)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    timeline()
    zoom("2-chrony-ntp", "(2) chrony + NTP", "zoom-ntp.png")
    zoom("3-chrony-nmea", "(3) chrony + UBX", "zoom-nmea.png")
    zoom("5-chrony-nmea-cal", "(3') chrony + UBX（25 ms 補正）", "zoom-nmea-cal.png")
    zoom("4-chrony-pps", "(4) chrony + PPS", "zoom-pps.png")
    jitter()
    holdover()
    fight()
    freqcal()
    ruler_delay()
    load_jitter()
    load_sync()
    ntp_distance()
    container_read()


if __name__ == "__main__":
    main()
