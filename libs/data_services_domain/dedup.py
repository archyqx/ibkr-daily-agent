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


def build_dedup_key(
    title: str,
    canonical_url: Optional[str],
    published_at: Optional[str],
    source_name: Optional[str],
    guid: Optional[str] = None,
    item_id: Optional[str] = None,
) -> str:
    source = (source_name or "").strip().lower()
    if guid:
        joined = f"{source}|{guid.strip().lower()}"
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()
    if item_id:
        joined = f"{source}|{item_id.strip().lower()}"
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()

    normalized_url = normalize_url(canonical_url)
    if normalized_url:
        joined = f"{source}|{normalized_url}"
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()

    pub_bucket = (published_at or "unknown_date").strip().lower() or "unknown_date"
    joined = "|".join([source, normalize_title(title), pub_bucket])
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()
