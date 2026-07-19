# wifimon

A lightweight WiFi connectivity monitor for Raspberry Pi Zero W. Periodically checks connection status, signal strength, and internet latency, persisting metrics to CSV.

## Setup

```bash
pip3 install -r requirements.txt
```

## Usage

```bash
python3 wifimon.py                    # uses config.yaml in current directory
python3 wifimon.py -c /path/to/config.yaml
```

### systemd service

```bash
sudo cp wifimon.service /etc/systemd/system/
# Edit the service file to match your install path and user
sudo systemctl daemon-reload
sudo systemctl enable --now wifimon
```

## Configuration

Edit `config.yaml`:

| Key | Default | Description |
|---|---|---|
| `interval_seconds` | `60` | Seconds between each check |
| `ping_target` | `8.8.8.8` | Host to ping for latency/loss |
| `ping_count` | `3` | Number of ICMP packets per check |
| `csv_file` | `metrics.csv` | Output CSV path |
| `log_file` | `wifimon.log` | Log file path |
| `log_level` | `INFO` | Python log level (`DEBUG`, `INFO`, `WARNING`) |

## Metrics CSV

Columns: `timestamp, connected, ssid, rssi_dbm, ping_avg_ms, ping_min_ms, ping_max_ms, packet_loss_pct`

```bash
# Pretty-print
column -t -s, metrics.csv | less -S

# Filter disconnections
grep ',0,' metrics.csv
```

## Logs

```bash
journalctl -u wifimon -f     # if running as systemd service
tail -f wifimon.log          # direct log file
```
