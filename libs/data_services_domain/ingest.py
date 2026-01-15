from __future__ import annotations

from datetime import datetime
from typing import Iterable, Tuple
from uuid import UUID

from libs.data_services_domain.contracts import IngestResult, ParsedResult, SkipReason
from libs.data_services_domain.errors import IngestError
from libs.db import link_event_evidence, query_events, upsert_evidence, upsert_event
from libs.logging_utils import get_logger
from libs.schemas import Evidence

logger = get_logger(__name__, service="data_services")


def ingest_parsed(parsed: ParsedResult, now_ts: datetime, repo=None) -> IngestResult:
    result = IngestResult()

    if not parsed.evidences:
        result.add_skip(SkipReason.MISSING_EVIDENCE)
        return result

    for ev in parsed.evidences:
        if not ev.domain:
            result.add_skip(SkipReason.MISSING_DOMAIN)
            return result
        if not ev.cred_tier:
            result.add_skip(SkipReason.MISSING_TIER)
            return result

    target_event_id = _upsert_event(parsed, result, repo=repo)
    result.event_ids.append(target_event_id)
    _process_evidence(parsed.evidences, target_event_id, result, repo=repo)
    return result


def _upsert_event(parsed: ParsedResult, result: IngestResult, repo=None) -> UUID:
    repo_upsert_event = repo.upsert_event if repo else upsert_event
    repo_query_events = repo.query_events if repo else query_events
    # check duplicate by dedup_key
    existing = repo_query_events({"dedup_key": parsed.event.dedup_key})
    if existing:
        result.events_duplicated += 1
        return existing[0]["event_id"]

    inserted = repo_upsert_event(parsed.event)
    if inserted:
        result.events_inserted += 1
        return parsed.event.event_id

    # if insert failed, fallback to existing record with same dedup if present
    existing = repo_query_events({"dedup_key": parsed.event.dedup_key})
    if existing:
        result.events_duplicated += 1
        return existing[0]["event_id"]
    raise IngestError("Event insert failed without duplicate present")


def _process_evidence(evidences: Iterable[Evidence], event_id: UUID, result: IngestResult, repo=None) -> None:
    repo_upsert_evidence = repo.upsert_evidence if repo else upsert_evidence
    repo_link = repo.link_event_evidence if repo else link_event_evidence
    for ev in evidences:
        ev_to_store = ev.model_copy(update={"event_id": event_id})
        inserted = repo_upsert_evidence(ev_to_store)
        if inserted:
            result.evidence_inserted += 1
        else:
            result.evidence_skipped += 1
        repo_link(event_id, ev_to_store.evidence_id)
        result.evidence_linked += 1
        result.evidence_ids.append(ev_to_store.evidence_id)
