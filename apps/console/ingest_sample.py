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
    result = ingest_rss_feed(feed, repo=None)  # repo resolved in ingest layer via db funcs
    logger.info(f"ingest complete run_id={result.run_id} events_inserted={result.events_inserted} evidence_inserted={result.evidence_inserted}")
    print(f"run_id={result.run_id} events_inserted={result.events_inserted} events_skipped={result.events_skipped} evidence_inserted={result.evidence_inserted} links_created={result.links_created}")


if __name__ == "__main__":
    main()
