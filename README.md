# ccm-azure

`ccm-azure` converts caller-supplied, read-only Azure source snapshots into deterministic normalized facts and explicit collection coverage. It supports Resource Graph, storage/encryption, virtual network, network security group, public IP, private endpoint, Monitor/Activity Log, diagnostic-setting, and Key Vault source surfaces without Azure SDK, credential, database, network, clock, or mutation dependencies in its release package and tests.

> **Scope boundary:** ccm-azure normalizes submitted management-plane source facts. It does not authenticate to Azure, make live API calls, prove discovery completeness outside the submitted bundle, evaluate technical controls, certify compliance, issue remediation, or provide an audit opinion.

## Contract surface

| Contract | Responsibility |
|---|---|
| `SourceSnapshot` | Self-sealing Azure response with tenant/subscription scope, source version, collection completeness, pagination state, and sanitized payload. |
| `CollectionBundle` | Exact expected-source coverage for one tenant/subscription collection unit; every constituent snapshot must verify before bundle sealing. |
| `NormalizedFact` | Provenance-bound resource fact with resource identity, safe attributes, source snapshot hash, and content hash. |
| `NormalizedCollection` | Coverage-aware output whose `ready` state is permitted only when every expected submitted source is complete. |

Partial, unavailable, and error source states stay visible. They are neither a secure default nor a control pass.

## Local workflow

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -e .
python scripts/build_fixtures.py
python scripts/export_schemas.py
ruff check .
ruff format --check .
mypy src
pytest
ccm-azure validate-bundle fixtures/subscription-snapshot.bundle.json
ccm-azure normalize fixtures/subscription-snapshot.bundle.json
```

## Azure source boundary

Azure Resource Graph can query selected subscriptions but is not strongly consistent and is constrained by the caller’s read access. Azure Monitor Activity Log represents control-plane operations; it is not a replacement for resource data-plane logs. Azure Storage encrypts data at rest, and Key Vault is designed for sensitive keys/secrets/certificates; ccm-azure records only safe submitted configuration facts and never accepts their values. [1] [2] [3] [4]

See [docs/design.md](docs/design.md) for source, scope, integrity, and non-goal detail.

## Security

Report vulnerabilities privately through GitHub Security Advisories. Never submit Microsoft Entra credentials, bearer tokens, client secrets, certificates, Key Vault secret values, storage keys, SAS strings, connection strings, activity events, subscription exports, or customer configuration in public issues.

## License

Apache-2.0. See [LICENSE](LICENSE).

## References

[1] [Microsoft Learn, *What is Azure Resource Graph?*](https://learn.microsoft.com/en-us/azure/governance/resource-graph/overview)

[2] [Microsoft Learn, *Activity log in Azure Monitor*](https://learn.microsoft.com/en-us/azure/azure-monitor/essentials/activity-log)

[3] [Microsoft Learn, *Azure Storage encryption for data at rest*](https://learn.microsoft.com/en-us/azure/storage/common/storage-service-encryption)

[4] [Microsoft Learn, *About Azure Key Vault*](https://learn.microsoft.com/en-us/azure/key-vault/general/overview)
