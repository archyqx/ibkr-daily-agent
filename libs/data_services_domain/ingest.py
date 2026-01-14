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


def ingest_parsed(parsed: ParsedResult, now_ts: datetime) -> IngestResult:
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

    target_event_id = _upsert_event(parsed, result)
    _process_evidence(parsed.evidences, target_event_id, result)
    return result


def _upsert_event(parsed: ParsedResult, result: IngestResult) -> UUID:
    # check duplicate by dedup_key
    existing = query_events({"dedup_key": parsed.event.dedup_key})
    if existing:
        result.events_duplicated += 1
        return existing[0]["event_id"]

    inserted = upsert_event(parsed.event)
    if inserted:
        result.events_inserted += 1
        return parsed.event.event_id

    # if insert failed, fallback to existing record with same dedup if present
    existing = query_events({"dedup_key": parsed.event.dedup_key})
    if existing:
        result.events_duplicated += 1
        return existing[0]["event_id"]
    raise IngestError("Event insert failed without duplicate present")


def _process_evidence(evidences: Iterable[Evidence], event_id: UUID, result: IngestResult) -> None:
    for ev in evidences:
        ev_to_store = ev.model_copy(update={"event_id": event_id})
        inserted = upsert_evidence(ev_to_store)
        if inserted:
            result.evidence_inserted += 1
        else:
            result.evidence_skipped += 1
        link_event_evidence(event_id, ev_to_store.evidence_id)
        result.evidence_linked += 1
