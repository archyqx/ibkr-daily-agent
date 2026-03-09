from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import UUID

from libs.schemas import Event, Evidence


class SkipReason(str, Enum):
    DUPLICATE_EVENT = "duplicate_event"
    MISSING_EVIDENCE = "missing_evidence"
    MISSING_DOMAIN = "missing_domain"
    MISSING_TIER = "missing_tier"
    INVALID_DATA = "invalid_data"


@dataclass
class RawItem:
    source_name: str
    payload: dict[str, object]
    guid: str | None = None
    item_id: str | None = None


@dataclass
class ParsedResult:
    event: Event
    evidences: list[Evidence]


@dataclass
class IngestResult:
    events_inserted: int = 0
    events_duplicated: int = 0
    evidence_inserted: int = 0
    evidence_linked: int = 0
    evidence_skipped: int = 0
    skipped: list[SkipReason] = field(default_factory=list)
    errors: list[UUID] = field(default_factory=list)
    event_ids: list[UUID] = field(default_factory=list)
    evidence_ids: list[UUID] = field(default_factory=list)
    # ✅ 改这里：domain 只存 dict
    items_out: list[dict[str, Any]] = field(default_factory=list)

    def add_skip(self, reason: SkipReason) -> None:
        self.skipped.append(reason)
