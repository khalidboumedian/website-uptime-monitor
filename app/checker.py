import ipaddress
import socket
import time
from datetime import datetime, timezone
from urllib.parse import urlparse
import requests


def is_safe_url(url: str) -> bool:
    """Blockiert interne/private IP-Adressen (SSRF-Schutz)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False

    try:
        addr_info = socket.getaddrinfo(parsed.hostname, None)
        for entry in addr_info:
            ip = ipaddress.ip_address(entry[4][0])
            if (
                ip.is_private
                or ip.is_loopback
                or ip.is_link_local
                or ip.is_multicast
                or ip.is_reserved
            ):
                return False
        return True
    except socket.gaierror:
        return False


def check_website(url: str) -> dict:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if not is_safe_url(url):
        return {
            "url": url,
            "status": "DOWN",
            "status_code": "BLOCKED",
            "response_time": 0,
            "timestamp": timestamp,
        }

    start = time.perf_counter()
    try:
        response = requests.get(url, timeout=5)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        is_up = 200 <= response.status_code < 400
        return {
            "url": url,
            "status": "UP" if is_up else "DOWN",
            "status_code": str(response.status_code),
            "response_time": elapsed_ms,
            "timestamp": timestamp,
        }
    except requests.RequestException:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return {
            "url": url,
            "status": "DOWN",
            "status_code": "ERROR",
            "response_time": elapsed_ms,
            "timestamp": timestamp,
        }
