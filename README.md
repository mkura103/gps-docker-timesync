# gps-docker-timesync

Docker コンテナの時刻のズレを、GPS の PPS 信号をものさしにして測る。あわせて、コンテナから時刻を合わせる方式（NTP、GPS の NMEA、GPS の PPS）を比べる。

結果と考察は [article/README.md](article/README.md) にまとめた。

## 目的

- PPS を使い、システム時計のズレを ±0.2 ms 程度の精度で測る
- 同期なし、NTP、NMEA、PPS で、ズレがどれだけ違うかを比べる
- 時刻同期の仕組み（gpsd と chrony）がコンテナの中だけで完結することを確かめる

コンテナはホストのカーネル時計を共有する。そのため、コンテナの中で時計を合わせると、ホストと他のコンテナの時計も変わる。

## 構成

```
u-blox NEO-M9N --USB--> /dev/ttyACM0 (NMEA)
      | PPS
      v
FT232H D6 (DCD#) --USB--> /dev/ttyUSB0 --ldattach--> /dev/pps0

timesync コンテナ: gpsd + chrony。SYNC_MODE で方式を選び、ホストの時計を合わせる
ruler コンテナ:    特権なし。/sys/class/pps/pps0/clear からズレを記録する
```

| ファイル | 役割 |
|---------|------|
| `Dockerfile` | gpsd、gpsd-clients、chrony を入れた Debian イメージ |
| `chrony/ntp.conf` | NTP サーバーだけを参照する |
| `chrony/nmea.conf` | GPS の NMEA（gpsd の SHM 0）だけを参照する |
| `chrony/nmea-cal.conf` | `nmea.conf` の NMEA の遅れ（25 ms）を差し引いたもの |
| `chrony/pps.conf` | NMEA で秒の番号、PPS で秒の頭を合わせる |
| `entrypoint.sh` | 方式に応じて gpsd と chronyd を起動する |
| `compose.yaml` | `timesync`（profile `sync`）と `ruler` の定義 |
| `scripts/pps_offset.py` | PPS とシステム時計のズレを CSV で出力する |
| `scripts/run_experiment.sh` | 指定した方式で時計を合わせ、ズレを決めた時間だけ記録する |
| `scripts/run_freqcal.sh` | 周波数補正 0 と、補正を固定値で入れた状態を続けて記録する |
| `scripts/set_clock_freq.py` | カーネルの周波数補正を固定値にし、自動補正を止める（`CAP_SYS_TIME` が要る） |
| `scripts/drift_ppm.py` | CSV からズレの傾きを ppm で求める |
| `scripts/temp_log.py` | マザーボードと CPU の温度を CSV に記録する |
| `scripts/plot.py` | `data/` の CSV から記事用のグラフを作る |
| `scripts/check.sh` | GPS の受信状態と chrony の状態を表示する |

環境変数は次のとおり。

| 変数 | 既定値 | 説明 |
|------|--------|------|
| `SYNC_MODE` | `nmea` | `ntp`、`nmea`、`nmea-cal`、`pps` のどれか |
| `CLOCK_CONTROL` | `1` | `1` で時計を合わせる。`0` でズレを測るだけ |
| `GPS_DEVICE` | `/dev/ttyACM0` | 受信機のデバイス |
| `LABEL` | `run` | ruler が書く CSV の名前（`data/<LABEL>.csv`） |
| `PPS_DELAY_US` | `0` | PPS が届くまでの遅れ。ズレから差し引く |

## 使い方

### 1. PPS を用意する

NEO-M9N の PPS を FT232H の D6 に、GND 同士をつなぐ。FT232H を挿してから、PPS 用の line discipline を割り当てる。

```bash
sudo ldattach pps /dev/ttyUSB0
```

`/dev/pps0` ができ、`/sys/class/pps/pps0/clear` の値が 1 秒ごとに増えれば準備できている。

### 2. ズレを測るだけ（時計は変えない）

```bash
LABEL=check docker compose up ruler
```

`data/check.csv` の `offset_ms` が、PPS に対するシステム時計のズレになる。正の値なら時計が進んでいる。

### 3. 方式を切り替えて時計を合わせる

ホストの時刻同期と競合するため、先に systemd-timesyncd を止める。

```bash
sudo systemctl stop systemd-timesyncd
```

方式とラベルと秒数を指定して記録する。この操作はホストの時計を変える。

```bash
scripts/run_experiment.sh 4-chrony-pps pps 3600
```

`none` を指定すると、時計を合わせずにズレだけを記録する。`ntp+nmea` のように `+` でつなぐと、方式ごとのコンテナを同時に動かす（時計の取り合いを再現する）。

周波数補正の実験は、補正なしと補正ありの秒数を指定する。timesyncd は先に止めておく。

```bash
scripts/run_freqcal.sh 3600 21600
```

### 4. グラフを作る

```bash
python3 scripts/plot.py
```

`article/images/` に PNG が出力される。

### 5. 片付け

```bash
docker compose --profile sync down
sudo systemctl start systemd-timesyncd
```

## 注意点

- chrony が PPS を読むと、記録する側（assert / clear）の設定を書き換える。chrony にも `clear` を使わせているのは、ruler の読む側と合わせるためである
- gpsd は、開いたシリアルポートに PPS 用の line discipline を自動で割り当てる（`/dev/pps1` ができる）。今回の測定には影響しない
