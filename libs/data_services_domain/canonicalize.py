from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

TRACKING_PREFIXES = ("utm_",)
TRACKING_KEYS = {"gclid", "fbclid", "ref", "spm"}


def canonicalize_url(url: str) -> str:
    if not url:
        return ""

    raw = url.strip()
    try:
        parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    except Exception:
        return ""

    if not parsed.hostname or any(ch.isspace() for ch in parsed.hostname):
        return ""

    path = parsed.path or "/"
    # Normalize trailing slash: treat "/a/b" and "/a/b/" as same canonical URL
    # Keep root path "/" intact.
    if path != "/":
        path = path.rstrip("/")
        if not path:
            path = "/"
    scheme = parsed.scheme.lower() or "https"
    hostname = parsed.hostname.lower() if parsed.hostname else ""
    port = parsed.port
    try:
        default_port = (scheme == "https" and port == 443) or (scheme == "http" and port == 80)
    except Exception:
        default_port = False
    if port and not default_port:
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
    try:
        parsed = urlparse(url)
        return (parsed.hostname or "").lower()
    except Exception:
        return ""
