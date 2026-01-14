from __future__ import annotations

from urllib.parse import urlparse, urlunparse


def canonicalize_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path or "/"
    netloc = parsed.netloc.lower()
    scheme = parsed.scheme.lower() or "https"
    return urlunparse((scheme, netloc, path, "", "", ""))
