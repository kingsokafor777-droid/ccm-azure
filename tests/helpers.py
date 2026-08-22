from __future__ import annotations

from ccm_azure import (
    AzureObservationSource,
    AzureScope,
    CollectionBundle,
    CollectionState,
    SourceSnapshot,
)

TENANT_ID = "11111111-1111-4111-8111-111111111111"
SUBSCRIPTION_ID = "22222222-2222-4222-8222-222222222222"
OBSERVED_AT = "2026-08-21T17:42:00Z"


def snapshot(
    source: AzureObservationSource = AzureObservationSource.RESOURCE_GRAPH,
    *,
    scope: AzureScope = AzureScope.SUBSCRIPTION,
    location: str | None = None,
    state: CollectionState = CollectionState.COMPLETE,
    page_count: int = 1,
    reason: str | None = None,
    payload: dict[str, object] | None = None,
) -> SourceSnapshot:
    records = {
        "data": [
            {
                "id": (
                    "/subscriptions/22222222-2222-4222-8222-222222222222"
                    "/resourceGroups/rg-platform-prod/providers/Microsoft.Storage/storageAccounts/evidenceacct"
                )
            }
        ]
    }
    return SourceSnapshot(
        source=source,
        tenant_id=TENANT_ID,
        scope=scope,
        subscription_id=SUBSCRIPTION_ID,
        location=location,
        observed_at=OBSERVED_AT,
        api_version="2026-08-21",
        collection_state=state,
        page_count=page_count,
        status_reason=reason,
        payload=payload if payload is not None else records,
    )


def sealed_snapshot(
    source: AzureObservationSource = AzureObservationSource.RESOURCE_GRAPH,
    **kwargs: object,
) -> SourceSnapshot:
    return snapshot(source, **kwargs).seal()


def bundle(*snapshots: SourceSnapshot) -> CollectionBundle:
    return CollectionBundle(
        collection_id="azure_baseline",
        tenant_id=TENANT_ID,
        subscription_id=SUBSCRIPTION_ID,
        collector_version="1.0.0",
        collected_at=OBSERVED_AT,
        expected_sources=tuple(item.source for item in snapshots),
        snapshots=snapshots,
    )
