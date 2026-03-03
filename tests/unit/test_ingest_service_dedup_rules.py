from uuid import uuid4

from libs.data_services_domain.contracts import IngestResult
from libs.data_services_domain.service import ingest_rss_feed
from libs.schemas.ingest import RssFeedIn, RssItemIn


def test_dedup_prefers_guid(monkeypatch):
    captured = {}

    def fake_ingest_parsed(parsed, now_ts, repo=None):
        captured["dedup_key"] = parsed.event.dedup_key
        return IngestResult(events_inserted=1, evidence_inserted=1, evidence_linked=1)

    monkeypatch.setattr(
        "libs.data_services_domain.service.ingest_parsed", fake_ingest_parsed
    )

    feed = RssFeedIn(
        items=[
            RssItemIn(
                guid="GUID-1",
                id=None,
                title="Title A",
                url="https://example.com/a",
                source_name="src",
                source_type="media",
            )
        ]
    )
    ingest_rss_feed(feed)
    key_guid = captured["dedup_key"]

    feed2 = RssFeedIn(
        items=[
            RssItemIn(
                guid="GUID-1",
                id=None,
                title="Different",
                url="https://example.com/b",
                source_name="src",
                source_type="media",
            )
        ]
    )
    ingest_rss_feed(feed2)
    key_guid_repeat = captured["dedup_key"]

    assert key_guid == key_guid_repeat
