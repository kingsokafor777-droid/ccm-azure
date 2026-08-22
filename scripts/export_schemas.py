"""Export stable JSON Schema documents for ccm-azure public v1 contracts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ccm_azure.models import CollectionBundle, NormalizedCollection, NormalizedFact, SourceSnapshot

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ROOT = ROOT / "schemas" / "v1"
MODELS: dict[str, type[Any]] = {
    "collection-bundle": CollectionBundle,
    "normalized-collection": NormalizedCollection,
    "normalized-fact": NormalizedFact,
    "source-snapshot": SourceSnapshot,
}


def main() -> None:
    SCHEMA_ROOT.mkdir(parents=True, exist_ok=True)
    for name, model in MODELS.items():
        schema = json.dumps(
            model.model_json_schema(),
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        (SCHEMA_ROOT / f"{name}.schema.json").write_text(schema + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
