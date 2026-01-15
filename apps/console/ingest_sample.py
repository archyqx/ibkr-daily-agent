from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from libs.data_services_domain.service import ingest_rss_feed
from libs.schemas.ingest import RssFeedIn
from libs.logging_utils import get_logger

logger = get_logger(__name__, service="ingest_sample")


def main() -> None:
    sample_path = Path("samples") / "rss_sample.json"
    payload = json.loads(sample_path.read_text(encoding="utf-8"))
    feed = RssFeedIn(items=payload)
    result = ingest_rss_feed(feed)
    logger.info(
        f"ingest complete run_id={result.run_id} events_inserted={result.events_inserted} evidence_inserted={result.evidence_inserted}"
    )
    sample_events = result.event_ids
    sample_evidence = result.evidence_ids
    print(
        f"run_id={result.run_id} events_inserted={result.events_inserted} events_skipped={result.events_skipped} evidence_inserted={result.evidence_inserted} links_created={result.links_created}"
    )
    if sample_events:
        print(f"sample event_ids: {', '.join(str(e) for e in sample_events)}")
    if sample_evidence:
        print(f"sample evidence_ids: {', '.join(str(e) for e in sample_evidence)}")
    if result.items_out:
        print(f"items_out count={len(result.items_out)}")


if __name__ == "__main__":
    main()
