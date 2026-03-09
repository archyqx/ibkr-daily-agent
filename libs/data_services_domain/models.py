from __future__ import annotations

from dataclasses import dataclass, field

from libs.schemas import Event, Evidence

ParsedItem = tuple[Event, list[Evidence]]


@dataclass
class IngestResult:
    events_inserted: int = 0
    events_duplicated: int = 0
    evidence_inserted: int = 0
    evidence_linked: int = 0
    evidence_skipped: int = 0
    errors: list[str] = field(default_factory=list)

    def merge(self, other: IngestResult) -> None:
        self.events_inserted += other.events_inserted
        self.events_duplicated += other.events_duplicated
        self.evidence_inserted += other.evidence_inserted
        self.evidence_linked += other.evidence_linked
        self.evidence_skipped += other.evidence_skipped
        self.errors.extend(other.errors)
