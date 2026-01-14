from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

TRACKING_PREFIXES = ("utm_",)
TRACKING_KEYS = {"gclid", "fbclid", "ref", "spm"}


def canonicalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path or "/"
    scheme = parsed.scheme.lower() or "https"
    hostname = parsed.hostname.lower() if parsed.hostname else ""
    port = parsed.port
    if port and ((scheme == "https" and port != 443) or (scheme == "http" and port != 80)):
        netloc = f"{hostname}:{port}"
    else:
        netloc = hostname

    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    filtered = []
    for k, v in query_pairs:
        key_lower = k.lower()
        if key_lower.startswith(TRACKING_PREFIXES) or key_lower in TRACKING_KEYS:
            continue
        filtered.append((k, v))
    filtered.sort()
    query = urlencode(filtered, doseq=True)

    return urlunparse((scheme, netloc, path, "", query, ""))


def get_domain_from_url(url: str) -> str:
    parsed = urlparse(url)
    return (parsed.hostname or "").lower()
