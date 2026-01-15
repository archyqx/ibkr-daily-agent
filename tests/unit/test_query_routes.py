from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from services.data_services.app.main import create_app
from services.data_services.app.deps import get_repo


class FakeRepo:
    """
    Fake repo must mimic the real RepoAdapter interface
    so unit tests remain meaningful as the real repo evolves.
    """

    def __init__(self):
        now = datetime.now(timezone.utc)
        self.event_id = uuid4()
        self.evidence_id = uuid4()

        self._events = [
            {
                "event_id": self.event_id,
                "event_time": now,
                "ingested_at": now,
                "title": "sample",
                "summary": None,
                "content_text": None,
                "tickers": ["ACME"],
                "asset_class": "stock",
                "event_type": "earnings",
                "severity": 50,
                "dedup_key": "dk",
                "canonical_url": "https://example.com",
                "source_primary": "src",
                "raw_ref": "https://example.com",
            }
        ]
        self._evidence = [
            {
                "evidence_id": self.evidence_id,
                "event_id": self.event_id,
                "source_name": "src",
                "source_type": "media",
                "cred_tier": "B",
                "url": "https://example.com",
                "url_canonical": "https://example.com",
                "domain": "example.com",
                "title": "sample",
                "snippet": None,
                "published_at": now,
                "retrieved_at": now,
                "content_hash": "hash",
            }
        ]

    # --- single item ---
    def get_event_by_id(self, event_id: UUID):
        return next((e for e in self._events if e["event_id"] == event_id), None)

    def get_evidence_by_id(self, evidence_id: UUID):
        return next((e for e in self._evidence if e["evidence_id"] == evidence_id), None)

    # --- list methods: return (items, next_cursor) to match typical cursor pagination ---
    def list_events(self, filters, limit: int, cursor=None, order="desc"):
        return (self._events[:limit], None)

    def list_events_for_ticker(self, ticker: str, limit: int, cursor=None, order="desc"):
        items = [e for e in self._events if ticker in e["tickers"]][:limit]
        return (items, None)

    def list_evidence(self, filters, limit: int, cursor=None, order="desc"):
        return (self._evidence[:limit], None)

    def list_evidence_for_event(self, event_id: UUID, limit: int, cursor=None, order="desc"):
        items = [dict(**e, link_id=None) for e in self._evidence if e["event_id"] == event_id][:limit]
        return (items, None)


@pytest.fixture()
def client():
    app = create_app()
    repo = FakeRepo()
    app.dependency_overrides[get_repo] = lambda: repo
    return TestClient(app)


def test_openapi_contains_query_routes(client: TestClient):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    data = resp.json()
    paths = data.get("paths", {})

    # route presence
    assert "/events" in paths
    assert "/events/{event_id}" in paths
    assert "/events/{event_id}/evidence" in paths
    assert "/evidence" in paths
    assert "/evidence/{evidence_id}" in paths
    assert "/tickers/{ticker}/events" in paths


def test_get_event_and_evidence_happy_path(client: TestClient):
    # list events
    ev_resp = client.get("/events")
    assert ev_resp.status_code == 200
    payload = ev_resp.json()
    assert "items" in payload and len(payload["items"]) >= 1

    event_id = payload["items"][0]["event_id"]

    # ensure event_id looks like uuid
    UUID(event_id)

    # get event
    single = client.get(f"/events/{event_id}")
    assert single.status_code == 200
    single_data = single.json()
    assert single_data["event_id"] == event_id

    # event evidence list
    evid_resp = client.get(f"/events/{event_id}/evidence")
    assert evid_resp.status_code == 200
    evid_payload = evid_resp.json()
    assert "items" in evid_payload and len(evid_payload["items"]) >= 1

    evidence_id = evid_payload["items"][0]["evidence_id"]
    UUID(evidence_id)

    # get evidence
    single_ev = client.get(f"/evidence/{evidence_id}")
    assert single_ev.status_code == 200
    single_ev_data = single_ev.json()
    assert single_ev_data["evidence_id"] == evidence_id


def test_404_behavior(client: TestClient):
    assert client.get(f"/events/{uuid4()}").status_code == 404
    assert client.get(f"/evidence/{uuid4()}").status_code == 404


# Optional: allow `python -m tests.unit.api.test_query_routes` to run pytest
if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
