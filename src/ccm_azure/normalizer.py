"""Pure normalization of sealed Azure source snapshots into provenance-bound resource facts."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from .canonical import stable_identifier
from .models import (
    AzureObservationSource,
    CollectionBundle,
    CollectionReadiness,
    CollectionState,
    NormalizedCollection,
    NormalizedFact,
    SourceCoverage,
    SourceSnapshot,
)

RECORD_KEYS: Final[dict[AzureObservationSource, str]] = {
    AzureObservationSource.RESOURCE_GRAPH: "data",
    AzureObservationSource.STORAGE_ACCOUNTS: "value",
    AzureObservationSource.STORAGE_ENCRYPTION: "value",
    AzureObservationSource.VIRTUAL_NETWORKS: "value",
    AzureObservationSource.NETWORK_SECURITY_GROUPS: "value",
    AzureObservationSource.PUBLIC_IP_ADDRESSES: "value",
    AzureObservationSource.PRIVATE_ENDPOINTS: "value",
    AzureObservationSource.ACTIVITY_LOG: "value",
    AzureObservationSource.DIAGNOSTIC_SETTINGS: "value",
    AzureObservationSource.KEY_VAULTS: "value",
}

RESOURCE_KINDS: Final[dict[AzureObservationSource, str]] = {
    AzureObservationSource.RESOURCE_GRAPH: "azure_resource",
    AzureObservationSource.STORAGE_ACCOUNTS: "azure_storage_account",
    AzureObservationSource.STORAGE_ENCRYPTION: "azure_storage_encryption",
    AzureObservationSource.VIRTUAL_NETWORKS: "azure_virtual_network",
    AzureObservationSource.NETWORK_SECURITY_GROUPS: "azure_network_security_group",
    AzureObservationSource.PUBLIC_IP_ADDRESSES: "azure_public_ip_address",
    AzureObservationSource.PRIVATE_ENDPOINTS: "azure_private_endpoint",
    AzureObservationSource.ACTIVITY_LOG: "azure_activity_log_summary",
    AzureObservationSource.DIAGNOSTIC_SETTINGS: "azure_diagnostic_setting",
    AzureObservationSource.KEY_VAULTS: "azure_key_vault",
}

IDENTIFIER_KEYS: Final[dict[AzureObservationSource, tuple[str, ...]]] = {
    AzureObservationSource.RESOURCE_GRAPH: ("id",),
    AzureObservationSource.STORAGE_ACCOUNTS: ("id",),
    AzureObservationSource.STORAGE_ENCRYPTION: ("id", "resourceId"),
    AzureObservationSource.VIRTUAL_NETWORKS: ("id",),
    AzureObservationSource.NETWORK_SECURITY_GROUPS: ("id",),
    AzureObservationSource.PUBLIC_IP_ADDRESSES: ("id",),
    AzureObservationSource.PRIVATE_ENDPOINTS: ("id",),
    AzureObservationSource.ACTIVITY_LOG: ("resourceId", "id"),
    AzureObservationSource.DIAGNOSTIC_SETTINGS: ("resourceId", "id"),
    AzureObservationSource.KEY_VAULTS: ("id",),
}


class NormalizationError(ValueError):
    """Raised when an Azure source snapshot cannot be normalized safely and deterministically."""


def _records(snapshot: SourceSnapshot) -> tuple[Mapping[str, Any], ...]:
    key = RECORD_KEYS[snapshot.source]
    raw = snapshot.payload.get(key, [])
    if not isinstance(raw, list):
        raise NormalizationError(f"{snapshot.source.value} payload field '{key}' must be an array")
    if any(not isinstance(item, Mapping) for item in raw):
        raise NormalizationError(f"{snapshot.source.value} payload records must be objects")
    return tuple(raw)


def _resource_id(snapshot: SourceSnapshot, record: Mapping[str, Any]) -> str:
    for key in IDENTIFIER_KEYS[snapshot.source]:
        value = record.get(key)
        if isinstance(value, str) and value:
            return value
    identifiers = IDENTIFIER_KEYS[snapshot.source]
    message = f"{snapshot.source.value} record lacks one of {identifiers} identifiers"
    raise NormalizationError(message)


def _normalize_snapshot(snapshot: SourceSnapshot) -> tuple[NormalizedFact, ...]:
    if not snapshot.verify_integrity() or snapshot.content_hash is None:
        raise NormalizationError(f"{snapshot.source.value} snapshot hash does not verify")
    facts: list[NormalizedFact] = []
    for position, record in enumerate(_records(snapshot)):
        resource_id = _resource_id(snapshot, record)
        fact_id = stable_identifier(
            "azurefact",
            {
                "source": snapshot.source.value,
                "snapshot_hash": snapshot.content_hash,
                "resource_id": resource_id,
                "position": position,
            },
        )
        facts.append(
            NormalizedFact(
                fact_id=fact_id,
                resource_id=resource_id,
                resource_kind=RESOURCE_KINDS[snapshot.source],
                tenant_id=snapshot.tenant_id,
                subscription_id=snapshot.subscription_id,
                resource_group=snapshot.resource_group,
                location=snapshot.location,
                source=snapshot.source,
                source_snapshot_hash=snapshot.content_hash,
                attributes=dict(record),
            ).seal()
        )
    return tuple(facts)


def normalize_bundle(bundle: CollectionBundle) -> NormalizedCollection:
    """Normalize a verified Azure bundle without network, mutation, or clock access."""
    if not bundle.verify_integrity() or bundle.content_hash is None:
        raise NormalizationError("collection bundle hash does not verify")
    coverage = tuple(
        SourceCoverage(
            source=snapshot.source,
            scope=snapshot.scope,
            subscription_id=snapshot.subscription_id,
            resource_group=snapshot.resource_group,
            location=snapshot.location,
            collection_state=snapshot.collection_state,
            source_hash=snapshot.content_hash or "",
            status_reason=snapshot.status_reason,
        )
        for snapshot in bundle.snapshots
    )
    readiness = (
        CollectionReadiness.READY
        if all(item.collection_state == CollectionState.COMPLETE for item in coverage)
        else CollectionReadiness.DEGRADED
    )
    facts = tuple(fact for snapshot in bundle.snapshots for fact in _normalize_snapshot(snapshot))
    return NormalizedCollection(
        collection_id=bundle.collection_id,
        tenant_id=bundle.tenant_id,
        subscription_id=bundle.subscription_id,
        collected_at=bundle.collected_at,
        source_bundle_hash=bundle.content_hash,
        readiness=readiness,
        coverage=coverage,
        facts=facts,
    ).seal()
