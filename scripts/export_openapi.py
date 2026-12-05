"""Export the OpenAPI schema to docs/openapi.json (source of truth for the API contract)."""

from __future__ import annotations

import json
from pathlib import Path

from citerag.api import create_app
from citerag.settings import Settings


def main() -> None:
    settings = Settings(
        auth_required=False,
        embedding_provider="fake",
        reranker_provider="identity",
        generator_provider="fake",
    )
    app = create_app(settings)
    destination = Path("docs/openapi.json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"wrote {destination}")


if __name__ == "__main__":
    main()
