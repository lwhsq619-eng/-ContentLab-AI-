from typing import Protocol


class LLMProvider(Protocol):
    name: str
    timeout_seconds: int

    def analyze_and_write_product_page(self, verified_facts: dict, source_notes: list[str]) -> dict:
        ...
