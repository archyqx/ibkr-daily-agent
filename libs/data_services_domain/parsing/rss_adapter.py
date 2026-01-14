from __future__ import annotations

from typing import List

from libs.data_services_domain.parsing.base import SourceAdapter


class RSSAdapter(SourceAdapter):
    name = "rss_adapter"

    def fetch(self) -> List[dict]:
        # Placeholder: to be implemented with httpx/feeds
        return []

    def parse(self, raw_items: List[dict]) -> List[tuple]:
        # Placeholder: reuse JsonAdapter logic once fetch is implemented
        return []
