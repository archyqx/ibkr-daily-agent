from __future__ import annotations

from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4

from libs.data_services_domain.canonicalize import canonicalize_url, get_domain_from_url
from libs.data_services_domain.credibility import infer_cred_tier
from libs.data_services_domain.dedup import build_dedup_key
from libs.data_services_domain.ingest import ingest_parsed
from libs.data_services_domain.contracts import ParsedResult
from libs.schemas.ingest import IngestResultOut, RssFeedIn
from libs.schemas import Event, Evidence
from libs.logging_utils import get_logger

logger = get_logger(__name__, service="data_services")


class RepoProtocol(Protocol):
    def upsert_event(self, event: Event) -> bool: ...
    def upsert_evidence(self, evidence: Evidence) -> bool: ...
    def query_events(self, filters: dict): ...
    def link_event_evidence(self, event_id, evidence_id, link_id=None): ...


def ingest_rss_feed(feed: RssFeedIn, *, repo: RepoProtocol | None = None) -> IngestResultOut:
    run_id = uuid4()
    # now_ts = datetime.now(timezone.utc)
    total_events_inserted = 0
    total_events_skipped = 0
    total_evidence_inserted = 0
    total_links = 0
    now_ts = datetime.now(timezone.utc)
    

    if not feed.items:
        logger.info("RSS feed has no items", extra={"source": getattr(feed, "source_name", None), "run_id": str(run_id)})

    for item in feed.items:
        chosen_ts = item.published_at or now_ts

        url = str(item.url)
        canonical_url = canonicalize_url(url)
        domain = get_domain_from_url(canonical_url or url)
        tier, _ = infer_cred_tier(domain=domain, source_name=item.source_name, source_type=item.source_type)
        dedup_key = build_dedup_key(
            title=item.title,
            canonical_url=canonical_url,
            published_at=item.published_at,
            source_name=item.source_name,
            guid=item.guid,
            item_id=item.id,
        )
        event = Event(
            event_id=uuid4(),
            event_time=chosen_ts,
            occurred_at=chosen_ts,
            ingested_at=now_ts,
            title=item.title,
            summary=item.snippet,
            content_text=item.snippet,
            language=None,
            country=None,
            tickers=item.tickers,
            asset_class="stock",
            event_type=item.event_type or "other",
            severity=50,
            dedup_key=dedup_key,
            canonical_url=canonical_url,
            source_primary=item.source_name,
            raw_ref=url,
        )
        evidence = Evidence(
            evidence_id=uuid4(),
            event_id=event.event_id,
            source_name=item.source_name,
            source_type=item.source_type,
            cred_tier=tier,
            url=url,
            url_canonical=canonical_url,
            domain=domain,
            title=item.title,
            snippet=item.snippet,
            published_at=chosen_ts,
            retrieved_at=now_ts,
            ingested_at=now_ts,
            content_hash=dedup_key,
            http_status=None,
            etag=None,
            last_modified=None,
            quote_spans=item.raw,
        )

        parsed = ParsedResult(event=event, evidences=[evidence])
        res = ingest_parsed(parsed, now_ts)
        total_events_inserted += res.events_inserted
        total_events_skipped += res.events_duplicated
        total_evidence_inserted += res.evidence_inserted
        total_links += res.evidence_linked

    return IngestResultOut(
        run_id=run_id,
        events_inserted=total_events_inserted,
        events_skipped=total_events_skipped,
        evidence_inserted=total_evidence_inserted,
        links_created=total_links,
    )
