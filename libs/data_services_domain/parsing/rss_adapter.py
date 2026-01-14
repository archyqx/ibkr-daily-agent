from __future__ import annotations

from datetime import datetime, timezone
from typing import List
from uuid import NAMESPACE_URL, uuid4, uuid5

from libs.data_services_domain.canonicalize import canonicalize_url, get_domain_from_url
from libs.data_services_domain.contracts import ParsedResult
from libs.data_services_domain.dedup import build_dedup_key, normalize_title
from libs.data_services_domain.parsing.base import SourceAdapter
from libs.data_services_domain.credibility import infer_cred_tier
from libs.schemas import Event, Evidence


class RSSAdapter(SourceAdapter):
    name = "rss_adapter"

    def __init__(self, source_name: str = "rss"):
        self.source_name = source_name

    def fetch(self) -> List[dict]:
        # Placeholder: external fetch disabled by default
        return []

    def parse(self, raw_items: List[dict]) -> List[ParsedResult]:
        """
        Expects items shaped like:
        {"title": "...", "link": "...", "published": "...", "summary": "...", "tickers": [...], "source_type": "..."}
        """
        parsed: List[ParsedResult] = []
        for item in raw_items:
            title = item.get("title", "")
            url = item.get("link", "")
            canonical_url = canonicalize_url(url) if url else None
            published_at = self._parse_dt(item.get("published"))
            event_time = published_at or datetime.now(timezone.utc)
            ingested_at = datetime.now(timezone.utc)
            dedup_key = build_dedup_key(
                title,
                canonical_url,
                item.get("published"),
                item.get("source_name", self.source_name),
                guid=item.get("guid"),
                item_id=item.get("id"),
            )

            event = Event(
                event_id=uuid4(),
                event_time=event_time,
                ingested_at=ingested_at,
                title=title,
                summary=item.get("summary"),
                content_text=item.get("summary"),
                language=item.get("language"),
                country=item.get("country"),
                tickers=item.get("tickers", []) or [],
                asset_class=item.get("asset_class", "stock"),
                event_type=item.get("event_type", "other"),
                severity=int(item.get("severity", 50)),
                dedup_key=dedup_key,
                canonical_url=canonical_url,
                source_primary=item.get("source_name", self.source_name),
                raw_ref=url,
            )
            domain = ""
            try:
                domain = canonical_url.split("/")[2] if canonical_url else ""
            except Exception:
                domain = ""
            if not domain and url:
                domain = get_domain_from_url(url)

            content_hash = uuid5(NAMESPACE_URL, f"{normalize_title(title)}|{canonical_url or url}").hex
            tier, _ = infer_cred_tier(domain=domain, source_name=item.get("source_name", self.source_name), source_type=item.get("source_type", "media"))
            evidence = Evidence(
                evidence_id=uuid5(NAMESPACE_URL, content_hash),
                event_id=event.event_id,
                source_name=item.get("source_name", self.source_name),
                source_type=item.get("source_type", "media"),
                cred_tier=tier,
                url=url,
                url_canonical=canonical_url,
                domain=domain,
                title=title,
                snippet=item.get("summary"),
                published_at=published_at,
                retrieved_at=ingested_at,
                content_hash=content_hash,
                http_status=None,
                etag=None,
                last_modified=None,
                quote_spans=None,
            )
            parsed.append(ParsedResult(event=event, evidences=[evidence]))
        return parsed

    @staticmethod
    def _parse_dt(dt_str):
        if not dt_str:
            return None
        try:
            if dt_str.endswith("Z"):
                dt_str = dt_str.replace("Z", "+00:00")
            return datetime.fromisoformat(dt_str)
        except Exception:
            return None
