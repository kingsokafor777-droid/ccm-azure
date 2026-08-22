from __future__ import annotations

import pytest
from pydantic import ValidationError

from ccm_azure import (
    AzureObservationSource,
    AzureScope,
    CollectionBundle,
    CollectionReadiness,
    CollectionState,
    NormalizedCollection,
    SourceCoverage,
    SourceSnapshot,
)

from .helpers import OBSERVED_AT, SUBSCRIPTION_ID, TENANT_ID, bundle, sealed_snapshot, snapshot


def test_snapshot_scope_status_payload_and_integrity_rules() -> None:
    with pytest.raises(ValidationError):
        snapshot(scope=AzureScope.REGIONAL)
    with pytest.raises(ValidationError):
        SourceSnapshot(
            source=AzureObservationSource.RESOURCE_GRAPH,
            tenant_id=TENANT_ID,
            scope=AzureScope.TENANT,
            subscription_id=SUBSCRIPTION_ID,
            observed_at=OBSERVED_AT,
            api_version="2026-08-21",
            collection_state=CollectionState.COMPLETE,
            page_count=1,
            payload={"data": []},
        )
    with pytest.raises(ValidationError):
        snapshot(state=CollectionState.COMPLETE, reason="unexpected")
    with pytest.raises(ValidationError):
        snapshot(state=CollectionState.PARTIAL, page_count=0, reason="pagination interrupted")
    with pytest.raises(ValidationError):
        snapshot(payload={"data": [], "ClientSecret": "forbidden"})
    with pytest.raises(ValidationError):
        snapshot(payload={"data": [], "score": 1.5})
    unavailable = snapshot(
        state=CollectionState.UNAVAILABLE,
        page_count=0,
        reason="read role not assigned",
    ).seal()
    assert unavailable.verify_integrity()
    assert not unavailable.model_copy(update={"api_version": "changed"}).verify_integrity()


def test_all_azure_scope_boundaries_and_noncomplete_reason_are_strict() -> None:
    tenant = SourceSnapshot(
        source=AzureObservationSource.RESOURCE_GRAPH,
        tenant_id=TENANT_ID,
        scope=AzureScope.TENANT,
        observed_at=OBSERVED_AT,
        api_version="2026-08-21",
        collection_state=CollectionState.COMPLETE,
        page_count=1,
        payload={"data": []},
    )
    assert tenant.scope == AzureScope.TENANT
    with pytest.raises(ValidationError):
        SourceSnapshot(
            source=AzureObservationSource.RESOURCE_GRAPH,
            tenant_id=TENANT_ID,
            scope=AzureScope.MANAGEMENT_GROUP,
            observed_at=OBSERVED_AT,
            api_version="2026-08-21",
            collection_state=CollectionState.COMPLETE,
            page_count=1,
            payload={"data": []},
        )
    with pytest.raises(ValidationError):
        SourceSnapshot(
            source=AzureObservationSource.RESOURCE_GRAPH,
            tenant_id=TENANT_ID,
            scope=AzureScope.MANAGEMENT_GROUP,
            management_group_id="mg-platform",
            subscription_id=SUBSCRIPTION_ID,
            observed_at=OBSERVED_AT,
            api_version="2026-08-21",
            collection_state=CollectionState.COMPLETE,
            page_count=1,
            payload={"data": []},
        )
    with pytest.raises(ValidationError):
        SourceSnapshot(
            source=AzureObservationSource.RESOURCE_GRAPH,
            tenant_id=TENANT_ID,
            scope=AzureScope.SUBSCRIPTION,
            observed_at=OBSERVED_AT,
            api_version="2026-08-21",
            collection_state=CollectionState.COMPLETE,
            page_count=1,
            payload={"data": []},
        )
    with pytest.raises(ValidationError):
        snapshot(scope=AzureScope.SUBSCRIPTION, location="eastus")
    with pytest.raises(ValidationError):
        snapshot(scope=AzureScope.RESOURCE_GROUP)
    with pytest.raises(ValidationError):
        SourceSnapshot(
            source=AzureObservationSource.RESOURCE_GRAPH,
            tenant_id=TENANT_ID,
            scope=AzureScope.RESOURCE_GROUP,
            subscription_id=SUBSCRIPTION_ID,
            resource_group="rg-platform-prod",
            location="eastus",
            observed_at=OBSERVED_AT,
            api_version="2026-08-21",
            collection_state=CollectionState.COMPLETE,
            page_count=1,
            payload={"data": []},
        )
    with pytest.raises(ValidationError):
        snapshot(state=CollectionState.ERROR)


def test_bundle_requires_exact_tenant_subscription_source_coverage_and_sealed_snapshots() -> None:
    with pytest.raises(ValueError):
        bundle(snapshot()).seal()
    first = sealed_snapshot()
    with pytest.raises(ValidationError):
        CollectionBundle(
            collection_id="duplicate_sources",
            tenant_id=TENANT_ID,
            subscription_id=SUBSCRIPTION_ID,
            collector_version="1.0.0",
            collected_at=OBSERVED_AT,
            expected_sources=(AzureObservationSource.RESOURCE_GRAPH,),
            snapshots=(first, first),
        )
    wrong_tenant = sealed_snapshot().model_copy(
        update={"tenant_id": "33333333-3333-4333-8333-333333333333"}
    )
    with pytest.raises(ValidationError):
        bundle(wrong_tenant)
    wrong_subscription = sealed_snapshot().model_copy(
        update={"subscription_id": "33333333-3333-4333-8333-333333333333"}
    )
    with pytest.raises(ValidationError):
        bundle(wrong_subscription)
    with pytest.raises(ValidationError):
        CollectionBundle(
            collection_id="empty_sources",
            tenant_id=TENANT_ID,
            subscription_id=SUBSCRIPTION_ID,
            collector_version="1.0.0",
            collected_at=OBSERVED_AT,
            expected_sources=(),
            snapshots=(),
        )
    sealed = bundle(first).seal()
    assert sealed.verify_integrity()
    assert not sealed.model_copy(update={"collection_id": "changed_id"}).verify_integrity()


def test_normalized_collection_readiness_exactly_matches_coverage() -> None:
    coverage = SourceCoverage(
        source=AzureObservationSource.RESOURCE_GRAPH,
        scope=AzureScope.SUBSCRIPTION,
        subscription_id=SUBSCRIPTION_ID,
        collection_state=CollectionState.COMPLETE,
        source_hash="sha256:" + ("0" * 64),
    )
    with pytest.raises(ValidationError):
        NormalizedCollection(
            collection_id="azure_baseline",
            tenant_id=TENANT_ID,
            subscription_id=SUBSCRIPTION_ID,
            collected_at=OBSERVED_AT,
            source_bundle_hash="sha256:" + ("1" * 64),
            readiness=CollectionReadiness.DEGRADED,
            coverage=(coverage,),
            facts=(),
        )
