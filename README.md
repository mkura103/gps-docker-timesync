# gps-docker-timesync

Docker コンテナの時刻のズレを、GNSS の PPS 信号をものさしにして測る。あわせて、コンテナから時刻を合わせる方式（NTP、GNSS の UBX、GNSS の PPS）を比べる。

結果と考察は [article/README.md](article/README.md) にまとめた。

## 目的

- PPS を使い、システム時計のズレを ±0.2 ms 程度の精度で測る
- 同期なし、NTP、UBX、PPS で、ズレがどれだけ違うかを比べる
- 時刻同期の仕組み（gpsd と chrony）がコンテナの中だけで完結することを確かめる

コンテナはホストのカーネル時計を共有する。そのため、コンテナの中で時計を合わせると、ホストと他のコンテナの時計も変わる。

## 構成

```
u-blox NEO-M9N --USB--> /dev/ttyACM0 (UBX)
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
| `chrony/ntp-tokyo.conf`、`ntp-us.conf`、`ntp-de.conf` | 東京、米国、ドイツの NTP サーバーを 1 台だけ参照する |
| `chrony/nmea.conf` | GNSS の時刻メッセージ（gpsd の SHM 0）だけを参照する。受信機は UBX を出す（名前は NMEA の頃のまま） |
| `chrony/nmea-cal.conf` | `nmea.conf` の時刻メッセージの遅れ（25 ms）を差し引いたもの |
| `chrony/pps.conf` | 時刻メッセージで秒の番号、PPS で秒の頭を合わせる |
| `entrypoint.sh` | 方式に応じて gpsd と chronyd を起動する |
| `compose.yaml` | `timesync`（profile `sync`）と `ruler` の定義 |
| `scripts/pps_offset.py` | PPS とシステム時計のズレを CSV で出力する |
| `scripts/run_experiment.sh` | 指定した方式で時計を合わせ、ズレを決めた時間だけ記録する |
| `scripts/run_freqcal.sh` | 周波数補正 0 と、補正を固定値で入れた状態を続けて記録する |
| `scripts/set_clock_freq.py` | カーネルの周波数補正を固定値にし、自動補正を止める（`CAP_SYS_TIME` が要る） |
| `scripts/drift_ppm.py` | CSV からズレの傾きを ppm で求める |
| `scripts/temp_log.py` | マザーボードと CPU の温度を CSV に記録する |
| `scripts/run_load.sh` | 全コアに負荷をかけたまま、同期なし、NTP、PPS を続けて記録する |
| `scripts/run_ntp_distance.sh` | 距離の違う NTP サーバー 3 つと順に同期し、ズレを記録する |
| `scripts/pps_container_clock.py` | コンテナの中で PPS を待ち、届いた直後に読んだ時計のズレを CSV で出力する |
| `scripts/clock_compare.py` | `CLOCK_REALTIME` と `CLOCK_MONOTONIC` の差を出力する（ホストとコンテナの比較用） |
| `scripts/pps_compare.py` | 2 つの PPS（FT232H と COM）の記録時刻の差を CSV で出力する |
| `scripts/com_watchdog.py` | COM の PPS の記録が止まったら、モデム状態を読んで再開させる |
| `scripts/plot.py` | `data/` の CSV から記事用のグラフを作る |
| `scripts/check.sh` | GNSS の受信状態と chrony の状態を表示する |

環境変数は次のとおり。

| 変数 | 既定値 | 説明 |
|------|--------|------|
| `SYNC_MODE` | `nmea` | `ntp`、`ntp-tokyo`、`ntp-us`、`ntp-de`、`nmea`、`nmea-cal`、`pps` のどれか |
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

負荷の実験と NTP サーバーの距離の実験は、1 つの方式あたりの秒数を指定する。どちらも timesyncd は先に止めておく。負荷の実験は COM の PPS（`/dev/pps1`）も使う。

```bash
scripts/run_load.sh 3600
scripts/run_ntp_distance.sh 3600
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
