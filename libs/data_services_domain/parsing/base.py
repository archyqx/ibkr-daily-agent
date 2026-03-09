from __future__ import annotations

from typing import Protocol

from libs.data_services_domain.contracts import ParsedResult


class SourceAdapter(Protocol):
    name: str

    def fetch(self) -> list[dict]: ...

    def parse(self, raw_items: list[dict]) -> list[ParsedResult]: ...
