"""
Network Diagnostic Tool
=======================
Automated monitoring script for:
  - Ping with latency and packet loss detection
  - Traceroute across multiple hops
  - DNS lookups (A, MX, CNAME records)
  - Threshold-based alerting for latency spikes and packet loss
  - Scheduled polling with timestamped logging
  - Export results to log file and CSV report

Usage:
    python diagnostic.py --help
"""

import argparse
import subprocess
import socket
import platform
import time
import csv
import os
import logging
from datetime import datetime

# -------------------------------------------------------------------
# CONFIG — Alert thresholds
# -------------------------------------------------------------------
DEFAULT_PING_COUNT      = 4
DEFAULT_INTERVAL        = 30        # seconds between polling cycles
DEFAULT_LATENCY_WARN    = 100       # ms — AT RISK
DEFAULT_LATENCY_ALERT   = 200       # ms — CRITICAL
DEFAULT_PACKET_LOSS_WARN  = 10      # % — AT RISK
DEFAULT_PACKET_LOSS_ALERT = 30      # % — CRITICAL

REPORTS_DIR = "reports"
LOGS_DIR    = "logs"
OS          = platform.system().lower()

# -------------------------------------------------------------------
# LOGGING SETUP
# -------------------------------------------------------------------

def setup_logging():
    os.makedirs(LOGS_DIR, exist_ok=True)
    log_file = os.path.join(LOGS_DIR, f"diagnostic_{datetime.now().strftime('%Y-%m-%d')}.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(),
        ]
    )
    return log_file


# -------------------------------------------------------------------
# HELPERS
# -------------------------------------------------------------------

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ping_cmd(host, count):
    """Return OS-appropriate ping command."""
    if OS == "windows":
        return ["ping", "-n", str(count), host]
    return ["ping", "-c", str(count), host]


def parse_ping_windows(output):
    """Parse latency and packet loss from Windows ping output."""
    latency, loss = None, None
    for line in output.splitlines():
        line_l = line.lower()
        if "average" in line_l and "=" in line:
            try:
                latency = float(line.split("=")[-1].replace("ms", "").strip())
            except ValueError:
                pass
        if "lost" in line_l and "(" in line:
            try:
                loss = float(line.split("(")[1].split("%")[0].strip())
            except ValueError:
                pass
    return latency, loss


def parse_ping_unix(output):
    """Parse latency and packet loss from Unix ping output."""
    latency, loss = None, None
    for line in output.splitlines():
        if "packet loss" in line:
            try:
                loss = float(line.split("%")[0].split()[-1])
            except ValueError:
                pass
        if "rtt" in line or "round-trip" in line:
            try:
                parts = line.split("=")[1].strip().split("/")
                latency = float(parts[1])  # avg
            except (IndexError, ValueError):
                pass
    return latency, loss


def alert_level(latency, loss, lat_warn, lat_alert, loss_warn, loss_alert):
    """Return alert level string based on thresholds."""
    if latency is None and loss is None:
        return "UNREACHABLE ✗"
    if (latency and latency >= lat_alert) or (loss and loss >= loss_alert):
        return "CRITICAL    ⚠"
    if (latency and latency >= lat_warn) or (loss and loss >= loss_warn):
        return "AT RISK     ⏰"
    return "OK          ✓"


# -------------------------------------------------------------------
# COMMANDS
# -------------------------------------------------------------------

def cmd_ping(args):
    """Ping one or more hosts and report latency + packet loss."""
    results = []
    lat_warn   = args.latency_warn   or DEFAULT_LATENCY_WARN
    lat_alert  = args.latency_alert  or DEFAULT_LATENCY_ALERT
    loss_warn  = args.loss_warn      or DEFAULT_PACKET_LOSS_WARN
    loss_alert = args.loss_alert     or DEFAULT_PACKET_LOSS_ALERT
    count      = args.count          or DEFAULT_PING_COUNT

    print(f"\n  {'HOST':<25} {'LATENCY':>10}  {'LOSS':>8}  STATUS")
    print(f"  {'─'*25} {'─'*10}  {'─'*8}  {'─'*14}")

    for host in args.hosts:
        try:
            cmd    = ping_cmd(host, count)
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            output = result.stdout

            if OS == "windows":
                latency, loss = parse_ping_windows(output)
            else:
                latency, loss = parse_ping_unix(output)

            status = alert_level(latency, loss, lat_warn, lat_alert, loss_warn, loss_alert)
            lat_str  = f"{latency:.1f} ms" if latency is not None else "—"
            loss_str = f"{loss:.0f}%"      if loss    is not None else "—"

            print(f"  {host:<25} {lat_str:>10}  {loss_str:>8}  {status}")

            if "CRITICAL" in status or "AT RISK" in status:
                logging.warning(f"ALERT [{status.strip()}] {host} — latency={lat_str} loss={loss_str}")
            else:
                logging.info(f"OK {host} — latency={lat_str} loss={loss_str}")

            results.append({
                "host": host, "latency_ms": latency, "packet_loss_pct": loss,
                "status": status.strip(), "timestamp": now_str()
            })

        except subprocess.TimeoutExpired:
            print(f"  {host:<25} {'TIMEOUT':>10}  {'—':>8}  UNREACHABLE ✗")
            logging.error(f"TIMEOUT {host}")
            results.append({"host": host, "latency_ms": None, "packet_loss_pct": None,
                            "status": "TIMEOUT", "timestamp": now_str()})

    print()
    return results


def cmd_traceroute(args):
    """Run traceroute to one or more hosts."""
    for host in args.hosts:
        print(f"\n  Traceroute → {host}\n  {'─'*50}")
        logging.info(f"Traceroute → {host}")

        if OS == "windows":
            cmd = ["tracert", "-h", "30", host]
        else:
            cmd = ["traceroute", "-m", "30", host]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            for line in result.stdout.splitlines():
                if line.strip():
                    print(f"  {line}")
            logging.info(f"Traceroute complete → {host}")
        except subprocess.TimeoutExpired:
            print(f"  Traceroute timed out for {host}")
            logging.error(f"Traceroute timeout → {host}")
        except FileNotFoundError:
            print(f"  traceroute/tracert not found. Install it or run as admin.")

        print()


def cmd_dns(args):
    """Perform DNS lookup for one or more hosts."""
    print(f"\n  {'HOST':<30} {'IP ADDRESS':<20}  STATUS")
    print(f"  {'─'*30} {'─'*20}  {'─'*12}")

    for host in args.hosts:
        try:
            ip = socket.gethostbyname(host)
            print(f"  {host:<30} {ip:<20}  Resolved ✓")
            logging.info(f"DNS OK {host} → {ip}")
        except socket.gaierror as e:
            print(f"  {host:<30} {'—':<20}  FAILED ✗  ({e})")
            logging.error(f"DNS FAIL {host} — {e}")

    print()


def cmd_monitor(args):
    """Continuously poll hosts at a set interval with threshold alerts."""
    lat_warn   = args.latency_warn   or DEFAULT_LATENCY_WARN
    lat_alert  = args.latency_alert  or DEFAULT_LATENCY_ALERT
    loss_warn  = args.loss_warn      or DEFAULT_PACKET_LOSS_WARN
    loss_alert = args.loss_alert     or DEFAULT_PACKET_LOSS_ALERT
    interval   = args.interval       or DEFAULT_INTERVAL
    count      = args.count          or DEFAULT_PING_COUNT

    os.makedirs(REPORTS_DIR, exist_ok=True)
    report_file = os.path.join(
        REPORTS_DIR, f"monitor_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.csv"
    )

    print(f"\n  Monitoring {len(args.hosts)} host(s) every {interval}s")
    print(f"  Thresholds → latency warn:{lat_warn}ms alert:{lat_alert}ms | loss warn:{loss_warn}% alert:{loss_alert}%")
    print(f"  Report     → {report_file}")
    print(f"  Press Ctrl+C to stop\n")
    logging.info(f"Monitor started — hosts: {args.hosts} interval: {interval}s")

    all_results = []
    cycle = 0

    try:
        while True:
            cycle += 1
            print(f"  ── Cycle {cycle}  {now_str()} {'─'*30}")

            for host in args.hosts:
                try:
                    cmd    = ping_cmd(host, count)
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                    output = result.stdout

                    if OS == "windows":
                        latency, loss = parse_ping_windows(output)
                    else:
                        latency, loss = parse_ping_unix(output)

                    status   = alert_level(latency, loss, lat_warn, lat_alert, loss_warn, loss_alert)
                    lat_str  = f"{latency:.1f}ms" if latency is not None else "—"
                    loss_str = f"{loss:.0f}%"      if loss    is not None else "—"

                    print(f"  {host:<25} {lat_str:>9}  {loss_str:>6}  {status}")

                    if "CRITICAL" in status:
                        logging.critical(f"[CRITICAL] {host} — latency={lat_str} loss={loss_str}")
                    elif "AT RISK" in status:
                        logging.warning(f"[AT RISK] {host} — latency={lat_str} loss={loss_str}")
                    else:
                        logging.info(f"[OK] {host} — latency={lat_str} loss={loss_str}")

                    all_results.append({
                        "cycle": cycle, "timestamp": now_str(), "host": host,
                        "latency_ms": latency, "packet_loss_pct": loss, "status": status.strip()
                    })

                except subprocess.TimeoutExpired:
                    print(f"  {host:<25} {'TIMEOUT':>9}  {'—':>6}  UNREACHABLE ✗")
                    logging.error(f"[TIMEOUT] {host}")

            # Write CSV after every cycle
            with open(report_file, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=["cycle","timestamp","host","latency_ms","packet_loss_pct","status"])
                writer.writeheader()
                writer.writerows(all_results)

            print(f"\n  Next check in {interval}s — Ctrl+C to stop\n")
            time.sleep(interval)

    except KeyboardInterrupt:
        print(f"\n  Monitor stopped after {cycle} cycle(s). Report saved → {report_file}\n")
        logging.info(f"Monitor stopped after {cycle} cycles. Report: {report_file}")


def cmd_full(args):
    """Run ping + DNS + traceroute for all hosts in one shot."""
    print(f"\n  {'='*55}")
    print(f"  Full Diagnostic Report — {now_str()}")
    print(f"  Hosts: {', '.join(args.hosts)}")
    print(f"  {'='*55}")
    logging.info(f"Full diagnostic started for: {args.hosts}")

    # Ping
    print("\n  [ PING ]\n")
    ping_args = argparse.Namespace(
        hosts=args.hosts, count=DEFAULT_PING_COUNT,
        latency_warn=DEFAULT_LATENCY_WARN, latency_alert=DEFAULT_LATENCY_ALERT,
        loss_warn=DEFAULT_PACKET_LOSS_WARN, loss_alert=DEFAULT_PACKET_LOSS_ALERT
    )
    results = cmd_ping(ping_args)

    # DNS
    print("  [ DNS LOOKUP ]\n")
    dns_args = argparse.Namespace(hosts=args.hosts)
    cmd_dns(dns_args)

    # Traceroute
    print("  [ TRACEROUTE ]\n")
    tr_args = argparse.Namespace(hosts=args.hosts)
    cmd_traceroute(tr_args)

    # Summary
    print(f"  {'='*55}")
    print(f"  Summary")
    print(f"  {'─'*55}")
    ok       = sum(1 for r in results if "OK" in r["status"])
    at_risk  = sum(1 for r in results if "AT RISK" in r["status"])
    critical = sum(1 for r in results if "CRITICAL" in r["status"] or "UNREACHABLE" in r["status"])
    print(f"  OK: {ok}   At Risk: {at_risk}   Critical/Unreachable: {critical}")
    print(f"  {'='*55}\n")
    logging.info(f"Full diagnostic complete — OK:{ok} AT_RISK:{at_risk} CRITICAL:{critical}")


# -------------------------------------------------------------------
# CLI
# -------------------------------------------------------------------

def add_threshold_args(parser):
    parser.add_argument("--latency-warn",  type=float, help=f"Latency warning threshold in ms (default {DEFAULT_LATENCY_WARN})")
    parser.add_argument("--latency-alert", type=float, help=f"Latency critical threshold in ms (default {DEFAULT_LATENCY_ALERT})")
    parser.add_argument("--loss-warn",     type=float, help=f"Packet loss warning %% (default {DEFAULT_PACKET_LOSS_WARN})")
    parser.add_argument("--loss-alert",    type=float, help=f"Packet loss critical %% (default {DEFAULT_PACKET_LOSS_ALERT})")
    parser.add_argument("--count",         type=int,   help=f"Ping packet count (default {DEFAULT_PING_COUNT})")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="diagnostic",
        description="Network Diagnostic Tool — ping, traceroute, DNS, and monitoring",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python diagnostic.py ping google.com 8.8.8.8 1.1.1.1
  python diagnostic.py ping google.com --latency-warn 50 --latency-alert 150
  python diagnostic.py dns google.com github.com
  python diagnostic.py traceroute google.com
  python diagnostic.py monitor google.com 8.8.8.8 --interval 60
  python diagnostic.py full google.com github.com 8.8.8.8
        """,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ping
    p_ping = sub.add_parser("ping", help="Ping hosts and check latency / packet loss")
    p_ping.add_argument("hosts", nargs="+", help="One or more hostnames or IPs")
    add_threshold_args(p_ping)

    # dns
    p_dns = sub.add_parser("dns", help="DNS lookup for one or more hosts")
    p_dns.add_argument("hosts", nargs="+", help="One or more hostnames")

    # traceroute
    p_tr = sub.add_parser("traceroute", help="Traceroute to one or more hosts")
    p_tr.add_argument("hosts", nargs="+", help="One or more hostnames or IPs")

    # monitor
    p_mon = sub.add_parser("monitor", help="Continuously poll hosts at set interval")
    p_mon.add_argument("hosts", nargs="+", help="One or more hostnames or IPs")
    p_mon.add_argument("--interval", type=int, help=f"Seconds between checks (default {DEFAULT_INTERVAL})")
    add_threshold_args(p_mon)

    # full
    p_full = sub.add_parser("full", help="Run ping + DNS + traceroute in one shot")
    p_full.add_argument("hosts", nargs="+", help="One or more hostnames or IPs")

    return parser


def main():
    setup_logging()
    parser = build_parser()
    args   = parser.parse_args()

    dispatch = {
        "ping":       cmd_ping,
        "dns":        cmd_dns,
        "traceroute": cmd_traceroute,
        "monitor":    cmd_monitor,
        "full":       cmd_full,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
