from __future__ import annotations

import json
from pathlib import Path

import pytest

from ccm_azure import (
    AzureObservationSource,
    AzureScope,
    CollectionBundle,
    CollectionReadiness,
    CollectionState,
    SourceSnapshot,
    normalize_bundle,
    sha256_digest,
)
from ccm_azure.normalizer import NormalizationError

from .helpers import bundle, sealed_snapshot

ROOT = Path(__file__).resolve().parents[1]


def test_normalizer_produces_provenance_bound_ready_facts_from_fixture_bundle() -> None:
    source = json.loads(
        (ROOT / "fixtures" / "subscription-snapshot.bundle.json").read_text(encoding="utf-8")
    )
    collection = normalize_bundle(CollectionBundle.model_validate_json(json.dumps(source)))
    assert collection.readiness == CollectionReadiness.READY
    assert len(collection.coverage) == 10
    assert len(collection.facts) == 10
    assert collection.verify_integrity()
    assert all(fact.verify_integrity() for fact in collection.facts)
    assert all(fact.source_snapshot_hash.startswith("sha256:") for fact in collection.facts)


def test_normalizer_preserves_degraded_coverage_and_rejects_malformed_records() -> None:
    partial = sealed_snapshot(
        AzureObservationSource.RESOURCE_GRAPH,
        state=CollectionState.PARTIAL,
        reason="next page unavailable",
    )
    degraded = normalize_bundle(bundle(partial).seal())
    assert degraded.readiness == CollectionReadiness.DEGRADED
    bad_records = SourceSnapshot(
        source=AzureObservationSource.NETWORK_SECURITY_GROUPS,
        tenant_id="11111111-1111-4111-8111-111111111111",
        scope=AzureScope.REGIONAL,
        subscription_id="22222222-2222-4222-8222-222222222222",
        location="eastus",
        observed_at="2026-08-21T17:42:00Z",
        api_version="2026-08-21",
        collection_state=CollectionState.COMPLETE,
        page_count=1,
        payload={"value": "not-an-array"},
    ).seal()
    with pytest.raises(NormalizationError):
        normalize_bundle(bundle(bad_records).seal())
    non_object_records = SourceSnapshot(
        source=AzureObservationSource.NETWORK_SECURITY_GROUPS,
        tenant_id="11111111-1111-4111-8111-111111111111",
        scope=AzureScope.REGIONAL,
        subscription_id="22222222-2222-4222-8222-222222222222",
        location="eastus",
        observed_at="2026-08-21T17:42:00Z",
        api_version="2026-08-21",
        collection_state=CollectionState.COMPLETE,
        page_count=1,
        payload={"value": ["not-an-object"]},
    ).seal()
    with pytest.raises(NormalizationError):
        normalize_bundle(bundle(non_object_records).seal())
    missing_id = SourceSnapshot(
        source=AzureObservationSource.VIRTUAL_NETWORKS,
        tenant_id="11111111-1111-4111-8111-111111111111",
        scope=AzureScope.REGIONAL,
        subscription_id="22222222-2222-4222-8222-222222222222",
        location="eastus",
        observed_at="2026-08-21T17:42:00Z",
        api_version="2026-08-21",
        collection_state=CollectionState.COMPLETE,
        page_count=1,
        payload={"value": [{}]},
    ).seal()
    with pytest.raises(NormalizationError):
        normalize_bundle(bundle(missing_id).seal())


def test_normalizer_rejects_tampered_bundle_and_source_snapshot() -> None:
    source = sealed_snapshot()
    tampered_source = source.model_copy(update={"payload": {"data": []}})
    tampered_bundle = bundle(tampered_source).model_copy(
        update={"content_hash": "sha256:" + ("0" * 64)}
    )
    with pytest.raises(NormalizationError):
        normalize_bundle(tampered_bundle)
    forged_bundle = bundle(tampered_source)
    forged_bundle = forged_bundle.model_copy(
        update={"content_hash": sha256_digest(forged_bundle.hash_projection())}
    )
    with pytest.raises(NormalizationError):
        normalize_bundle(forged_bundle)
