"""The visitor's IP when the site is behind our own Cloudflare Worker (infra/edge_worker.js, the free way to serve ahilallevas.com from a server
next to the database). Pure; no queries.

The header is only believed when the request really comes from Cloudflare (its published ranges) AND from a Worker of our own zone (`CF-Worker`, which
Cloudflare writes on every subrequest). It feeds the limits per IP and nothing else: never a permission."""
import ipaddress
from urllib.parse import urlsplit

# https://www.cloudflare.com/ips-v4 and /ips-v6, read on 2026-12-26
RANGES = tuple(ipaddress.ip_network(r) for r in (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22", "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20",
    "188.114.96.0/20", "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13", "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22",
    "2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32", "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32"))


def _ip(text: str):
    try:
        return ipaddress.ip_address(text.strip())
    except ValueError:
        return None


def visitor_ip(peer: str, headers, base_url: str) -> str | None:
    """The visitor's IP, or None when the request did not come through our Worker (then the caller keeps `peer`)."""
    address = _ip(peer)
    zone = (urlsplit(base_url).hostname or "").lower()
    if address is None or not zone or headers.get("cf-worker", "").strip().lower() != zone:
        return None
    if not any(address.version == r.version and address in r for r in RANGES):
        return None
    visitor = _ip(headers.get("cf-connecting-ip", ""))
    return str(visitor) if visitor else None
