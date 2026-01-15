from __future__ import annotations

from libs import db


class RepoAdapter:
    def upsert_event(self, event):
        return db.upsert_event(event)

    def upsert_evidence(self, evidence):
        return db.upsert_evidence(evidence)

    def query_events(self, filters):
        return db.query_events(filters)

    def link_event_evidence(self, event_id, evidence_id, link_id=None):
        return db.link_event_evidence(event_id, evidence_id, link_id)


def get_repo():
    return RepoAdapter()
