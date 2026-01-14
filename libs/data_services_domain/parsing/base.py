from __future__ import annotations

from typing import List, Protocol

from libs.data_services_domain.contracts import ParsedResult


class SourceAdapter(Protocol):
    name: str

    def fetch(self) -> List[dict]: ...

    def parse(self, raw_items: List[dict]) -> List[ParsedResult]: ...
