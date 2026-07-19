#!/usr/bin/env python3
"""WiFi connectivity monitor for Raspberry Pi Zero W."""

import argparse
import csv
import logging
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

CSV_HEADERS = [
    "timestamp", "connected", "ssid", "rssi_dbm",
    "ping_avg_ms", "ping_min_ms", "ping_max_ms", "packet_loss_pct",
]

logger = logging.getLogger("wifimon")

shutdown_requested = False


def handle_signal(signum, frame):
    global shutdown_requested
    logger.info("Received signal %s, shutting down...", signum)
    shutdown_requested = True


def load_config(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def get_ssid() -> str:
    try:
        result = subprocess.run(
            ["iwgetid", "-r"],
            capture_output=True, text=True, timeout=5,
        )
        return result.stdout.strip()
    except Exception as e:
        logger.warning("Failed to get SSID: %s", e)
        return ""


def get_signal_strength() -> int | None:
    try:
        result = subprocess.run(
            ["iwconfig", "wlan0"],
            capture_output=True, text=True, timeout=5,
        )
        match = re.search(r"Signal level=(-?\d+)", result.stdout)
        if match:
            return int(match.group(1))
    except Exception as e:
        logger.warning("Failed to get signal strength: %s", e)
    return None


def ping(target: str, count: int) -> dict | None:
    try:
        result = subprocess.run(
            ["ping", "-c", str(count), "-W", "2", target],
            capture_output=True, text=True, timeout=count * 5 + 5,
        )
        output = result.stdout

        loss_match = re.search(r"(\d+)% packet loss", output)
        packet_loss = float(loss_match.group(1)) if loss_match else 100.0

        rtt_match = re.search(
            r"rtt min/avg/max/mdev = [\d.]+/([\d.]+)/[\d.]+/[\d.]+", output
        )
        avg_rtt = float(rtt_match.group(1)) if rtt_match else None

        min_match = re.search(
            r"rtt min/avg/max/mdev = ([\d.]+)/", output
        )
        min_rtt = float(min_match.group(1)) if min_match else None

        max_match = re.search(
            r"rtt min/avg/max/mdev = [\d.]+/([\d.]+)/", output
        )
        max_rtt = float(max_match.group(1)) if max_match else None

        return {
            "ping_avg_ms": avg_rtt,
            "ping_min_ms": min_rtt,
            "ping_max_ms": max_rtt,
            "packet_loss_pct": packet_loss,
        }
    except Exception as e:
        logger.warning("Ping failed: %s", e)
        return None


def collect_metrics(config: dict) -> dict:
    timestamp = datetime.now(timezone.utc).isoformat()
    ssid = get_ssid()
    connected = bool(ssid)
    rssi = get_signal_strength() if connected else None
    ping_result = ping(config["ping_target"], config["ping_count"]) if connected else None

    row = {
        "timestamp": timestamp,
        "connected": int(connected),
        "ssid": ssid,
        "rssi_dbm": rssi if rssi is not None else "",
        "ping_avg_ms": ping_result["ping_avg_ms"] if ping_result else "",
        "ping_min_ms": ping_result["ping_min_ms"] if ping_result else "",
        "ping_max_ms": ping_result["ping_max_ms"] if ping_result else "",
        "packet_loss_pct": ping_result["packet_loss_pct"] if ping_result else "",
    }

    if not connected:
        logger.warning("WiFi disconnected at %s", timestamp)
    elif ping_result and ping_result["packet_loss_pct"] > 0:
        logger.warning(
            "Packet loss detected: %.1f%% at %s",
            ping_result["packet_loss_pct"], timestamp,
        )

    return row


def write_csv_row(csv_path: str, row: dict):
    file_exists = os.path.isfile(csv_path)
    with open(csv_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def setup_logging(log_file: str, log_level: str):
    level = getattr(logging, log_level.upper(), logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.setLevel(level)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


def main():
    parser = argparse.ArgumentParser(description="WiFi connectivity monitor")
    parser.add_argument(
        "-c", "--config", default="config.yaml",
        help="Path to config file (default: config.yaml)",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    setup_logging(config.get("log_file", "wifimon.log"), config.get("log_level", "INFO"))

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    logger.info(
        "wifimon started (interval=%ds, target=%s)",
        config["interval_seconds"], config["ping_target"],
    )

    csv_path = config.get("csv_file", "metrics.csv")

    while not shutdown_requested:
        row = collect_metrics(config)
        write_csv_row(csv_path, row)
        logger.info(
            "Metrics collected: connected=%s rssi=%s avg_ping=%s",
            row["connected"], row["rssi_dbm"] or "N/A",
            row["ping_avg_ms"] or "N/A",
        )

        for _ in range(config["interval_seconds"]):
            if shutdown_requested:
                break
            time.sleep(1)

    logger.info("wifimon stopped")


if __name__ == "__main__":
    main()
