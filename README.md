# Network Diagnostic Tool

A command-line network monitoring and diagnostics tool built with Python. Automates ping, traceroute, and DNS lookups across multiple hosts with threshold-based alerting for latency spikes and packet loss — designed to replicate L1 network triage workflows used in IT support and NOC environments.

## Features

- **Ping monitoring** — latency and packet loss detection across multiple hosts simultaneously
- **Threshold-based alerting** — configurable warn/critical thresholds for latency (ms) and packet loss (%)
- **Traceroute** — hop-by-hop path analysis to identify where failures occur
- **DNS lookup** — hostname resolution checks with failure detection
- **Continuous monitoring** — scheduled polling at configurable intervals with Ctrl+C to stop
- **Full diagnostic** — runs ping + DNS + traceroute in one command with a summary
- **Persistent logging** — timestamped logs saved to `logs/` folder per day
- **CSV reports** — monitor results auto-exported to `reports/` for handoff and analysis
- **Cross-platform** — works on Windows, macOS, and Linux

## Alert Thresholds (default)

| Metric | AT RISK | CRITICAL |
|--------|---------|----------|
| Latency | ≥ 100ms | ≥ 200ms |
| Packet Loss | ≥ 10% | ≥ 30% |

All thresholds are fully configurable via CLI flags.

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/network-diagnostic-tool.git
cd network-diagnostic-tool
python diagnostic.py --help
```

No external dependencies — uses Python standard library only.

## Usage

```bash
# Ping one or more hosts
python diagnostic.py ping google.com 8.8.8.8 1.1.1.1

# Ping with custom thresholds
python diagnostic.py ping google.com --latency-warn 50 --latency-alert 150 --loss-warn 5

# DNS lookup
python diagnostic.py dns google.com github.com

# Traceroute
python diagnostic.py traceroute google.com

# Continuous monitoring (polls every 30s by default)
python diagnostic.py monitor google.com 8.8.8.8 --interval 60

# Full diagnostic — ping + DNS + traceroute in one shot
python diagnostic.py full google.com github.com 8.8.8.8
```

## Sample Output

```
  HOST                      LATENCY    LOSS    STATUS
  ─────────────────────────────────────────────────────────
  google.com                  12.4 ms      0%  OK          ✓
  8.8.8.8                    198.3 ms      0%  AT RISK     ⏰
  1.1.1.1                       —         —    UNREACHABLE ✗
```

## Log Output

Logs are saved daily to `logs/diagnostic_YYYY-MM-DD.log`:

```
2025-10-15 09:00:01  INFO     OK google.com — latency=12.4ms loss=0%
2025-10-15 09:00:02  WARNING  ALERT [AT RISK] 8.8.8.8 — latency=198.3ms loss=0%
2025-10-15 09:00:03  ERROR    TIMEOUT 1.1.1.1
```

## Project Structure

```
network-diagnostic-tool/
├── diagnostic.py     # Main application
├── requirements.txt  # No external dependencies
├── logs/             # Daily log files (auto-created)
└── reports/          # CSV monitor exports (auto-created)
```

## Tech Stack

- **Python 3.10+**
- **subprocess** — runs ping, traceroute, tracert
- **socket** — DNS resolution
- **logging** — structured timestamped log output
- **csv** — report export
- **argparse** — CLI interface
- **platform** — cross-platform OS detection (Windows/Unix command switching)

## Skills Demonstrated

- L1 network triage automation (ping, traceroute, DNS)
- Threshold-based alerting and incident detection
- Cross-platform CLI tool design
- Structured logging for audit trails and handoff
- Scheduled polling and continuous monitoring
- CSV reporting pipeline for NOC/support teams
