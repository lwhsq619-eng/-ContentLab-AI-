class MockLLMProvider:
    """A transparent template provider; inferred positioning is separated from facts."""

    name = "mock-template-demo"
    timeout_seconds = 10

    def analyze_and_write_product_page(self, verified_facts: dict, source_notes: list[str]) -> dict:
        name = str(verified_facts.get("name", "Product"))
        points = list(verified_facts.get("selling_points", []))
        specifications = str(verified_facts.get("specifications", ""))
        price = str(verified_facts.get("price", ""))
        sections = [
            {"type": "hero", "title": name, "body": " ".join(points) if points else name},
            {"type": "benefits", "title": "Product highlights", "body": " · ".join(points) if points else "Add verified product benefits."},
            {"type": "specifications", "title": "Specifications", "body": specifications or "Specifications were not provided."},
        ]
        return {
            "mode": "demo",
            "provider": self.name,
            "title": f"{name} | Product details",
            "description": " ".join(points) if points else f"Product information for {name}.",
            "price": price,
            "product_facts": verified_facts,
            "positioning": "Positioning needs confirmation from product and audience research.",
            "target_audience": "Target audience needs confirmation from the merchant.",
            "selling_points": points,
            "inferences": ["The positioning and audience notes are hypotheses, not verified product facts."],
            "source_notes": source_notes,
            "sections": sections,
            "notice": "DEMO MODE: deterministic template output; no external LLM was called.",
        }
