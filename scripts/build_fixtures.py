"""Build sealed synthetic Azure snapshot and normalization fixtures without Azure access."""

from __future__ import annotations

import json
from pathlib import Path

from ccm_azure.models import (
    AzureObservationSource,
    AzureScope,
    CollectionBundle,
    CollectionState,
    SourceSnapshot,
)
from ccm_azure.normalizer import normalize_bundle

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
TENANT_ID = "11111111-1111-4111-8111-111111111111"
SUBSCRIPTION_ID = "22222222-2222-4222-8222-222222222222"
OBSERVED_AT = "2026-08-21T17:42:00Z"
LOCATION = "eastus"
RESOURCE_GROUP = "rg-platform-prod"


def snapshot(
    source: AzureObservationSource,
    scope: AzureScope,
    payload: dict[str, object],
    *,
    location: str | None = None,
) -> SourceSnapshot:
    return SourceSnapshot(
        source=source,
        tenant_id=TENANT_ID,
        scope=scope,
        subscription_id=SUBSCRIPTION_ID,
        resource_group=RESOURCE_GROUP if scope == AzureScope.RESOURCE_GROUP else None,
        location=location,
        observed_at=OBSERVED_AT,
        api_version="2026-08-21",
        collection_state=CollectionState.COMPLETE,
        page_count=1,
        payload=payload,
    ).seal()


def dump(name: str, payload: object) -> None:
    (FIXTURES / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    FIXTURES.mkdir(exist_ok=True)
    storage_id = (
        "/subscriptions/22222222-2222-4222-8222-222222222222/resourceGroups/rg-platform-prod"
        "/providers/Microsoft.Storage/storageAccounts/evidenceacct"
    )
    vnet_id = (
        "/subscriptions/22222222-2222-4222-8222-222222222222/resourceGroups/rg-platform-prod"
        "/providers/Microsoft.Network/virtualNetworks/platform-vnet"
    )
    key_vault_id = (
        "/subscriptions/22222222-2222-4222-8222-222222222222/resourceGroups/rg-platform-prod"
        "/providers/Microsoft.KeyVault/vaults/platform-vault"
    )
    nsg_id = vnet_id.replace("virtualNetworks/platform-vnet", "networkSecurityGroups/app-nsg")
    public_ip_id = vnet_id.replace("virtualNetworks/platform-vnet", "publicIPAddresses/app-ip")
    private_endpoint_id = vnet_id.replace(
        "virtualNetworks/platform-vnet",
        "privateEndpoints/storage-pe",
    )
    snapshots = (
        snapshot(
            AzureObservationSource.RESOURCE_GRAPH,
            AzureScope.SUBSCRIPTION,
            {
                "data": [
                    {
                        "id": storage_id,
                        "location": LOCATION,
                        "name": "evidenceacct",
                        "resourceGroup": RESOURCE_GROUP,
                        "type": "microsoft.storage/storageaccounts",
                    }
                ]
            },
        ),
        snapshot(
            AzureObservationSource.STORAGE_ACCOUNTS,
            AzureScope.SUBSCRIPTION,
            {
                "value": [
                    {
                        "id": storage_id,
                        "kind": "StorageV2",
                        "name": "evidenceacct",
                        "properties": {
                            "allowBlobPublicAccess": False,
                            "minimumTlsVersion": "TLS1_2",
                            "publicNetworkAccess": "Disabled",
                        },
                    }
                ]
            },
        ),
        snapshot(
            AzureObservationSource.STORAGE_ENCRYPTION,
            AzureScope.SUBSCRIPTION,
            {
                "value": [
                    {
                        "id": storage_id,
                        "properties": {
                            "encryption": {
                                "keySource": "Microsoft.Storage",
                                "requireInfrastructureEncryption": True,
                            }
                        },
                    }
                ]
            },
        ),
        snapshot(
            AzureObservationSource.VIRTUAL_NETWORKS,
            AzureScope.REGIONAL,
            {"value": [{"id": vnet_id, "name": "platform-vnet", "properties": {"subnets": []}}]},
            location=LOCATION,
        ),
        snapshot(
            AzureObservationSource.NETWORK_SECURITY_GROUPS,
            AzureScope.REGIONAL,
            {
                "value": [
                    {
                        "id": nsg_id,
                        "name": "app-nsg",
                        "properties": {"securityRules": []},
                    }
                ]
            },
            location=LOCATION,
        ),
        snapshot(
            AzureObservationSource.PUBLIC_IP_ADDRESSES,
            AzureScope.REGIONAL,
            {
                "value": [
                    {
                        "id": public_ip_id,
                        "name": "app-ip",
                        "properties": {"publicIPAllocationMethod": "Static"},
                    }
                ]
            },
            location=LOCATION,
        ),
        snapshot(
            AzureObservationSource.PRIVATE_ENDPOINTS,
            AzureScope.REGIONAL,
            {
                "value": [
                    {
                        "id": private_endpoint_id,
                        "name": "storage-pe",
                        "properties": {"privateLinkServiceConnections": []},
                    }
                ]
            },
            location=LOCATION,
        ),
        snapshot(
            AzureObservationSource.ACTIVITY_LOG,
            AzureScope.SUBSCRIPTION,
            {
                "value": [
                    {
                        "category": {"value": "Administrative"},
                        "eventTimestamp": OBSERVED_AT,
                        "operationName": {"value": "Microsoft.Storage/storageAccounts/write"},
                        "resourceId": storage_id,
                    }
                ]
            },
        ),
        snapshot(
            AzureObservationSource.DIAGNOSTIC_SETTINGS,
            AzureScope.SUBSCRIPTION,
            {
                "value": [
                    {
                        "name": "activity-log-export",
                        "properties": {"workspaceId": "/subscriptions/example/workspaces/platform"},
                        "resourceId": storage_id,
                    }
                ]
            },
        ),
        snapshot(
            AzureObservationSource.KEY_VAULTS,
            AzureScope.REGIONAL,
            {
                "value": [
                    {
                        "id": key_vault_id,
                        "name": "platform-vault",
                        "properties": {
                            "enablePurgeProtection": True,
                            "enableRbacAuthorization": True,
                            "publicNetworkAccess": "Disabled",
                        },
                    }
                ]
            },
            location=LOCATION,
        ),
    )
    bundle = CollectionBundle(
        collection_id="azure_baseline",
        tenant_id=TENANT_ID,
        subscription_id=SUBSCRIPTION_ID,
        collector_version="1.0.0",
        collected_at=OBSERVED_AT,
        expected_sources=tuple(item.source for item in snapshots),
        snapshots=snapshots,
    ).seal()
    collection = normalize_bundle(bundle)
    dump("subscription-snapshot.bundle.json", bundle.model_dump(mode="json"))
    dump("subscription-normalized.collection.json", collection.model_dump(mode="json"))


if __name__ == "__main__":
    main()
