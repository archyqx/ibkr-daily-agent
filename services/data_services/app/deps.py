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

    def get_event_by_id(self, event_id):
        return db.get_event_by_id(event_id)

    def list_events(self, filters, limit, cursor=None, order="desc"):
        return db.list_events(filters, limit, cursor, order)

    def get_evidence_by_id(self, evidence_id):
        return db.get_evidence_by_id(evidence_id)

    def list_evidence(self, filters, limit, cursor=None, order="desc"):
        return db.list_evidence(filters, limit, cursor, order)

    def list_evidence_for_event(self, event_id, limit, cursor=None, order="desc"):
        return db.list_evidence_for_event(event_id, limit, cursor, order)

    def list_events_for_ticker(self, ticker, limit, cursor=None, order="desc"):
        return db.list_events_for_ticker(ticker, limit, cursor, order)


def get_repo():
    return RepoAdapter()
