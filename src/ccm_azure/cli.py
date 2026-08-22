"""Local-only validation and normalization CLI for sealed ccm-azure snapshot bundles."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from .models import CollectionBundle
from .normalizer import NormalizationError, normalize_bundle

T = TypeVar("T", bound=BaseModel)


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read valid JSON from {path}") from exc


def _validate(model: type[T], source: Any) -> T:
    try:
        return model.model_validate_json(json.dumps(source))
    except ValidationError as exc:
        raise ValueError(exc.json()) from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ccm-azure",
        description=(
            "Validate and normalize sealed caller-supplied Azure posture snapshots offline."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser(
        "validate-bundle",
        help="Validate one sealed Azure collection bundle.",
    )
    validate.add_argument("bundle", type=Path)
    normalize = commands.add_parser(
        "normalize",
        help="Normalize one sealed Azure collection bundle.",
    )
    normalize.add_argument("bundle", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        bundle = _validate(CollectionBundle, _load_json(args.bundle))
        if not bundle.verify_integrity():
            raise ValueError("collection bundle hash does not verify")
        if args.command == "validate-bundle":
            payload: dict[str, Any] = {
                "valid": True,
                "collection_id": bundle.collection_id,
                "integrity_valid": True,
            }
        else:
            collection = normalize_bundle(bundle)
            payload = {"valid": True, "collection": collection.model_dump(mode="json")}
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        return 0
    except (NormalizationError, ValueError) as exc:
        error = {"valid": False, "error": str(exc)}
        print(json.dumps(error, sort_keys=True, separators=(",", ":")))
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
