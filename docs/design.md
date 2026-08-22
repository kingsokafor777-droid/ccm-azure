# ccm-azure collection and normalization contract

## Purpose and boundary

`ccm-azure` is the read-only Azure source adapter for the CCM program. It transforms caller-supplied Azure API and query snapshots into deterministic, normalized resource facts with explicit scope and collection coverage. It does not discover credentials, import Azure SDKs, call Azure, mutate resources, write a database, use a network client, or read a local clock. Its test suite consumes static sanitized JSON only.

A later opt-in runner may fetch the documented read-only source surfaces under a dedicated least-privilege identity, capture response pages as protected raw evidence, and pass them into this package. It must preserve subscription/management-group scope, continuation/page state, source API version, observed time supplied by the runner, and error boundaries. Live collection is not implemented in v1.

## Source surface and normalization

| Domain | Intended source surface | v1 normalized posture facts | Completeness boundary |
|---|---|---|---|
| Resource inventory | Azure Resource Graph query pages | resource ID/type, subscription, resource group, location, safe properties | Resource Graph is indexed and not strongly consistent; an inventory snapshot must preserve its scope, continuation, and time boundary. |
| Storage and encryption | Resource Graph / Storage management snapshots | storage account ID, public-network state, HTTPS minimum, encryption/key-source summaries | Account configuration does not prove object-level state; unknown source fields remain unknown. |
| Network | Resource Graph / ARM network snapshots | virtual network, network security group, subnet, public IP, and private-endpoint identifiers with supplied rule summaries | Each subscription and regional resource type is an independent source; no uncollected subscription is implied secure. |
| Monitor and Activity Log | Azure Monitor Activity Log pages and supplied diagnostic-setting snapshots | control-plane event scope/time window, diagnostic destination state, activity category summaries | Activity Log is control-plane data; data-plane resource logs require separate diagnostic configuration and must not be inferred. |
| Key Vault | Resource Graph / Key Vault management-plane snapshots | vault ID, network-access configuration, soft-delete/purge-protection state, SKU and diagnostic summary | Secret values, key material, certificates, and data-plane access records are excluded from v1 snapshots. |
| Encryption | Storage and Key Vault configuration snapshots | service-side encryption/key-source and customer-managed-key reference summaries | A configuration fact is not an encryption effectiveness claim and not a framework certification. |

## Collection invariants

Each snapshot declares the tenant ID, subscription ID, scope type, optional resource group/location, source name, source API version, collector version, caller-supplied observation time, page count, continuation state, explicit collection state, payload, and canonical content hash. A complete snapshot cannot advertise a next page or a status reason. A partial, unavailable, or error snapshot must have an explicit reason. Bundle coverage must exactly match its declared expected sources.

Normalized facts preserve source snapshot hash and source identity. They do not expose bearer tokens, client secrets, certificates, Key Vault secret values, storage-account keys, SAS strings, connection strings, raw activity-log events, or full policy documents. Missing, partial, unavailable, and error sources produce a degraded collection result, never a secure default, pass, audit opinion, or compliance conclusion.

> A ccm-azure fact is a normalized source observation. It is not a live assurance, a control result, an authorization decision, or a certification statement.

## Azure source observations

Azure Resource Graph supports resource exploration across selected subscriptions, requires at least read access to queried resources, and is not strongly consistent; it may therefore be partial at a chosen scope or time boundary. Azure Monitor’s Activity Log records management-plane operations but not resource data-plane operations by default; Activity Log retrieval is time-filtered and Azure retains entries for 90 days unless they are exported. Azure Storage service-side encryption is enabled for storage accounts, but the package still models the submitted configuration and key-source posture rather than making a compliance assertion. Azure Key Vault manages sensitive keys, secrets, and certificates; their values are intentionally outside this adapter’s allowed snapshot surface. [1] [2] [3] [4]

## Non-negotiable rules

1. No cloud SDK, token acquisition, device-code flow, managed-identity probe, Azure CLI invocation, HTTP client, live REST call, or mutation is allowed in v1 source or tests.
2. Subscription, management-group, resource-group, regional, and global boundaries must remain explicit. An empty response is not proof of broader coverage.
3. Every resource source declares `complete`, `partial`, `unavailable`, or `error`; non-complete coverage never becomes a silent success.
4. Raw evidence retention is owned by a protected evidence store in a later program component. Public fixtures must remain synthetic and sanitized.
5. The adapter normalizes resource facts only. `ccm-controls` owns deterministic technical evaluation, and no component copies framework text or claims conformance.

## References

[1] [Microsoft Learn, *What is Azure Resource Graph?*](https://learn.microsoft.com/en-us/azure/governance/resource-graph/overview)

[2] [Microsoft Learn, *Activity log in Azure Monitor*](https://learn.microsoft.com/en-us/azure/azure-monitor/essentials/activity-log)

[3] [Microsoft Learn, *Azure Storage encryption for data at rest*](https://learn.microsoft.com/en-us/azure/storage/common/storage-service-encryption)

[4] [Microsoft Learn, *About Azure Key Vault*](https://learn.microsoft.com/en-us/azure/key-vault/general/overview)
