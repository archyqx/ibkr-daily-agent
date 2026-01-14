from __future__ import annotations

from typing import List

from libs.data_services_domain.parsing.base import SourceAdapter


class HTMLAdapterStub(SourceAdapter):
    name = "html_adapter_stub"

    def fetch(self) -> List[dict]:
        raise NotImplementedError("HTML adapter not implemented; requires scraper integration.")

    def parse(self, raw_items: List[dict]) -> List[tuple]:
        raise NotImplementedError("HTML adapter parse not implemented.")
