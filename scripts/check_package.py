"""Verify ccm-azure wheel contents include public code and exclude development artifacts."""

from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
WHEELS = sorted((ROOT / "dist").glob("ccm_azure-*.whl"))


def main() -> None:
    if len(WHEELS) != 1:
        raise SystemExit("expected exactly one ccm-azure wheel")
    with ZipFile(WHEELS[0]) as archive:
        contents = set(archive.namelist())
    required = {
        "ccm_azure/__init__.py",
        "ccm_azure/canonical.py",
        "ccm_azure/cli.py",
        "ccm_azure/models.py",
        "ccm_azure/normalizer.py",
    }
    missing = sorted(required - contents)
    prohibited_prefixes = ("tests/", "fixtures/", ".github/")
    prohibited = sorted(item for item in contents if item.startswith(prohibited_prefixes))
    if missing or prohibited:
        message = f"wheel content validation failed: missing={missing}, prohibited={prohibited}"
        raise SystemExit(message)
    print(f"VALID wheel={WHEELS[0].name} files={len(contents)}")


if __name__ == "__main__":
    main()
