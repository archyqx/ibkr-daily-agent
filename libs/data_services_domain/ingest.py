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

#libs/data_services_domain/ingest.py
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

    target_event_id, created = _upsert_event(parsed, result, repo=repo)
    result.event_ids.append(target_event_id)
    evidence_id = _process_evidence(parsed.evidences, target_event_id, result, repo=repo)
    # items_out requires context from caller; set via parsed metadata? caller passes via parsed.event.raw_ref and canonical_url stored on event
    canonical_url = parsed.event.canonical_url or ""
    input_url = parsed.event.raw_ref or ""
    result.items_out.append({
        "input_url": str(input_url) if input_url is not None else "",
        "canonical_url": str(canonical_url) if canonical_url is not None else "",
        "dedup_key": parsed.event.dedup_key,
        "event_id": target_event_id,
        "evidence_id": evidence_id,
        "event_created": created,
    })
    return result


def _upsert_event(parsed: ParsedResult, result: IngestResult, repo=None) -> tuple[UUID, bool]:
    repo_upsert_event = repo.upsert_event if repo else upsert_event
    repo_query_events = repo.query_events if repo else query_events
    # check duplicate by dedup_key
    existing = repo_query_events({"dedup_key": parsed.event.dedup_key})
    if existing:
        result.events_duplicated += 1
        return existing[0]["event_id"], False

    inserted = repo_upsert_event(parsed.event)
    if inserted:
        result.events_inserted += 1
        return parsed.event.event_id, True

    # if insert failed, fallback to existing record with same dedup if present
    existing = repo_query_events({"dedup_key": parsed.event.dedup_key})
    if existing:
        result.events_duplicated += 1
        return existing[0]["event_id"], False
    raise IngestError("Event insert failed without duplicate present")


def _process_evidence(evidences: Iterable[Evidence], event_id: UUID, result: IngestResult, repo=None) -> UUID:
    repo_upsert_evidence = repo.upsert_evidence if repo else upsert_evidence
    repo_link = repo.link_event_evidence if repo else link_event_evidence
    evidence_id_used: UUID = evidences[0].evidence_id  # assume at least one checked above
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
        evidence_id_used = ev_to_store.evidence_id
    return evidence_id_used
