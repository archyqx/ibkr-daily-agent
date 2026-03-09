from __future__ import annotations

from libs.data_services_domain.parsing.base import SourceAdapter


class HTMLAdapterStub(SourceAdapter):
    name = "html_adapter_stub"

    def fetch(self) -> list[dict]:
        raise NotImplementedError("HTML adapter not implemented; requires scraper integration.")

    def parse(self, raw_items: list[dict]) -> list[tuple]:
        raise NotImplementedError("HTML adapter parse not implemented.")
