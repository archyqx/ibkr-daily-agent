from __future__ import annotations

import hashlib
import re
from typing import Optional
from urllib.parse import urlparse


def normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title or "").strip().lower()


def normalize_url(url: Optional[str]) -> str:
    if not url:
        return ""
    parsed = urlparse(url.strip())
    normalized = parsed._replace(fragment="", query=parsed.query or "").geturl()
    return normalized.lower()


def build_dedup_key(title: str, canonical_url: Optional[str], published_at: Optional[str], source_name: Optional[str]) -> str:
    parts = [
        normalize_title(title),
        normalize_url(canonical_url),
        (published_at or "").strip().lower(),
        (source_name or "").strip().lower(),
    ]
    joined = "|".join(parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()
