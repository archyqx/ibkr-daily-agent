from __future__ import annotations

from uuid import uuid4

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse

from libs.data_services_domain.service import ingest_rss_feed
from libs.schemas.ingest import IngestResultOut, RssFeedIn
from services.data_services.app.deps import get_repo
from services.data_services.app.schemas import (
    EventEvidenceOut,
    EventListOut,
    EventOut,
    EvidenceListOut,
    EvidenceOut,
)
from services.data_services.app.utils import decode_cursor, encode_cursor

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/healthz")
def healthz():
    return {"status": "ok"}


@router.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return "# HELP data_services_requests_total Total requests\n# TYPE data_services_requests_total counter\ndata_services_requests_total 1"


@router.post("/ingest/rss-json", response_model=IngestResultOut)
def ingest_rss_json(feed: RssFeedIn, repo=Depends(get_repo)):
    result = ingest_rss_feed(feed, repo=repo)
    return result


def _limit(lim: int) -> int:
    return min(max(lim, 1), 200)


def _order(order: str) -> str:
    return "asc" if order.lower() == "asc" else "desc"


@router.get("/events/{event_id}", response_model=EventOut)
def get_event(event_id: UUID, repo=Depends(get_repo)):
    row = repo.get_event_by_id(event_id)
    if not row:
        raise HTTPException(status_code=404, detail="event not found")
    return EventOut(**row)


@router.get("/events", response_model=EventListOut)
def list_events(
    ticker: str | None = None,
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    limit: int = 50,
    cursor: str | None = None,
    order: str = "desc",
    repo=Depends(get_repo),
):
    filters = {}
    if ticker:
        filters["ticker"] = ticker
    if from_:
        filters["start_time"] = from_
    if to:
        filters["end_time"] = to
    cur_decoded = decode_cursor(cursor)
    rows, next_cursor = repo.list_events(filters, _limit(limit), cur_decoded, _order(order))
    next_cursor = encode_cursor(rows[-1]["event_time"], rows[-1]["event_id"]) if rows and len(rows) == _limit(limit) else None
    return EventListOut(items=[EventOut(**r) for r in rows], next_cursor=next_cursor)


@router.get("/events/{event_id}/evidence", response_model=EvidenceListOut)
def list_event_evidence(
    event_id: UUID,
    limit: int = 50,
    cursor: str | None = None,
    order: str = "desc",
    repo=Depends(get_repo),
):
    cur_decoded = decode_cursor(cursor)
    rows, next_cursor = repo.list_evidence_for_event(event_id, _limit(limit), cur_decoded, _order(order))
    next_cursor = (
        encode_cursor(rows[-1]["retrieved_at"], rows[-1]["evidence_id"]) if rows and len(rows) == _limit(limit) else None
    )
    return EvidenceListOut(items=[EvidenceOut(**{k: v for k, v in r.items() if k != "link_id"}) for r in rows], next_cursor=next_cursor)


@router.get("/evidence/{evidence_id}", response_model=EvidenceOut)
def get_evidence(evidence_id: UUID, repo=Depends(get_repo)):
    row = repo.get_evidence_by_id(evidence_id)
    if not row:
        raise HTTPException(status_code=404, detail="evidence not found")
    return EvidenceOut(**row)


@router.get("/evidence", response_model=EvidenceListOut)
def list_evidence(
    url: str | None = None,
    canonical_url: str | None = Query(None, alias="canonical_url"),
    content_hash: str | None = None,
    source: str | None = None,
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    limit: int = 50,
    cursor: str | None = None,
    order: str = "desc",
    repo=Depends(get_repo),
):
    filters = {}
    if url:
        filters["url"] = url
    if canonical_url:
        filters["url_canonical"] = canonical_url
    if content_hash:
        filters["content_hash"] = content_hash
    if source:
        filters["source_name"] = source
    if from_:
        filters["start_time"] = from_
    if to:
        filters["end_time"] = to
    cur_decoded = decode_cursor(cursor)
    rows, next_cursor = repo.list_evidence(filters, _limit(limit), cur_decoded, _order(order))
    next_cursor = (
        encode_cursor(rows[-1]["retrieved_at"], rows[-1]["evidence_id"]) if rows and len(rows) == _limit(limit) else None
    )
    return EvidenceListOut(items=[EvidenceOut(**r) for r in rows], next_cursor=next_cursor)


@router.get("/tickers/{ticker}/events", response_model=EventListOut)
def list_events_for_ticker(
    ticker: str,
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    limit: int = 50,
    cursor: str | None = None,
    order: str = "desc",
    include_evidence: bool = False,
    repo=Depends(get_repo),
):
    cur_decoded = decode_cursor(cursor)
    rows, next_cursor = repo.list_events_for_ticker(ticker, _limit(limit), cur_decoded, _order(order))
    next_cursor = encode_cursor(rows[-1]["event_time"], rows[-1]["event_id"]) if rows and len(rows) == _limit(limit) else None
    return EventListOut(items=[EventOut(**r) for r in rows], next_cursor=next_cursor)
