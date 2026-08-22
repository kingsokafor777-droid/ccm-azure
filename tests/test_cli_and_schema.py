from __future__ import annotations

import json
from pathlib import Path

from ccm_azure.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_cli_validates_and_normalizes_a_sealed_bundle(capsys: object) -> None:
    bundle = ROOT / "fixtures" / "subscription-snapshot.bundle.json"
    assert main(["validate-bundle", str(bundle)]) == 0
    assert json.loads(capsys.readouterr().out)["integrity_valid"] is True  # type: ignore[attr-defined]
    assert main(["normalize", str(bundle)]) == 0
    output = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert output["collection"]["readiness"] == "ready"
    assert len(output["collection"]["facts"]) == 10


def test_cli_rejects_malformed_and_unsealed_bundles(capsys: object, tmp_path: Path) -> None:
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{", encoding="utf-8")
    assert main(["validate-bundle", str(malformed)]) == 2
    assert json.loads(capsys.readouterr().out)["valid"] is False  # type: ignore[attr-defined]
    unsealed = tmp_path / "unsealed.json"
    unsealed.write_text("{}", encoding="utf-8")
    assert main(["normalize", str(unsealed)]) == 2
    assert json.loads(capsys.readouterr().out)["valid"] is False  # type: ignore[attr-defined]
    schemas = ROOT / "schemas" / "v1"
    assert {item.name for item in schemas.glob("*.schema.json")} == {
        "collection-bundle.schema.json",
        "normalized-collection.schema.json",
        "normalized-fact.schema.json",
        "source-snapshot.schema.json",
    }
