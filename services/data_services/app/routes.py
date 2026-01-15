from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from libs.data_services_domain.service import ingest_rss_feed
from libs.schemas.ingest import IngestResultOut, RssFeedIn

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return "# HELP data_services_requests_total Total requests\n# TYPE data_services_requests_total counter\ndata_services_requests_total 1"


@router.post("/ingest/rss-json", response_model=IngestResultOut)
def ingest_rss_json(feed: RssFeedIn):
    result = ingest_rss_feed(feed)
    return result
