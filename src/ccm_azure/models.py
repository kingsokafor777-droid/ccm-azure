"""Strict versioned contracts for offline Azure snapshots and normalized collection facts."""

from __future__ import annotations

import re
from collections.abc import Mapping
from enum import Enum
from typing import Annotated, Any, Final, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from .canonical import CanonicalizationError, canonical_json, require_digest, sha256_digest

AZURE_SCHEMA_VERSION: Final = "ccm.azure/v1"
GUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
SEMVER_PATTERN = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
UTC_TIMESTAMP_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$")
SENSITIVE_KEYS = frozenset(
    {
        "accesskey",
        "accesskeyid",
        "accesstoken",
        "bearertoken",
        "clientsecret",
        "connectionstring",
        "privatekey",
        "sas",
        "sastoken",
        "secret",
        "secretvalue",
        "storageaccountkey",
    }
)

StableId = Annotated[str, StringConstraints(pattern=ID_PATTERN.pattern)]
Guid = Annotated[str, StringConstraints(pattern=GUID_PATTERN.pattern)]
NonEmpty = Annotated[str, StringConstraints(min_length=1, max_length=4096)]
SemanticVersion = Annotated[str, StringConstraints(pattern=SEMVER_PATTERN.pattern)]
UTCDateTime = Annotated[str, StringConstraints(pattern=UTC_TIMESTAMP_PATTERN.pattern)]


class StrictModel(BaseModel):
    """Shared fail-closed configuration for all public Azure collection contracts."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class AzureScope(str, Enum):
    TENANT = "tenant"
    MANAGEMENT_GROUP = "management_group"
    SUBSCRIPTION = "subscription"
    RESOURCE_GROUP = "resource_group"
    REGIONAL = "regional"


class CollectionState(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    UNAVAILABLE = "unavailable"
    ERROR = "error"


class CollectionReadiness(str, Enum):
    READY = "ready"
    DEGRADED = "degraded"


class AzureObservationSource(str, Enum):
    RESOURCE_GRAPH = "resource_graph"
    STORAGE_ACCOUNTS = "storage_accounts"
    STORAGE_ENCRYPTION = "storage_encryption"
    VIRTUAL_NETWORKS = "virtual_networks"
    NETWORK_SECURITY_GROUPS = "network_security_groups"
    PUBLIC_IP_ADDRESSES = "public_ip_addresses"
    PRIVATE_ENDPOINTS = "private_endpoints"
    ACTIVITY_LOG = "activity_log"
    DIAGNOSTIC_SETTINGS = "diagnostic_settings"
    KEY_VAULTS = "key_vaults"


def _assert_safe_payload(value: Any) -> None:
    try:
        canonical_json(value)
    except CanonicalizationError as exc:
        raise ValueError(str(exc)) from exc
    if isinstance(value, Mapping):
        for key, child in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", key.lower()) if isinstance(key, str) else ""
            if normalized in SENSITIVE_KEYS:
                message = f"sensitive key '{key}' is forbidden in Azure snapshots and facts"
                raise ValueError(message)
            _assert_safe_payload(child)
    elif isinstance(value, list):
        for child in value:
            _assert_safe_payload(child)


class SourceSnapshot(StrictModel):
    """One self-sealing caller-supplied Azure response with explicit collection boundaries."""

    schema_version: Literal["ccm.azure/v1"] = AZURE_SCHEMA_VERSION
    source: AzureObservationSource
    tenant_id: Guid
    scope: AzureScope
    subscription_id: Guid | None = None
    management_group_id: str | None = Field(default=None, min_length=1, max_length=256)
    resource_group: str | None = Field(default=None, min_length=1, max_length=256)
    location: str | None = Field(default=None, min_length=1, max_length=128)
    observed_at: UTCDateTime
    api_version: NonEmpty
    collection_state: CollectionState
    page_count: int = Field(ge=0, le=100_000)
    next_page_present: bool = False
    status_reason: str | None = Field(default=None, min_length=1, max_length=512)
    payload: dict[str, Any] = Field(json_schema_extra={"additionalProperties": True})
    content_hash: str | None = None

    @field_validator("payload")
    @classmethod
    def _validate_payload(cls, value: dict[str, Any]) -> dict[str, Any]:
        _assert_safe_payload(value)
        return value

    @field_validator("content_hash")
    @classmethod
    def _validate_hash(cls, value: str | None) -> str | None:
        return None if value is None else require_digest(value)

    @model_validator(mode="after")
    def _validate_scope_and_status(self) -> SourceSnapshot:
        non_tenant_scope = (self.subscription_id, self.resource_group, self.location)
        if self.scope == AzureScope.TENANT:
            if any(value is not None for value in non_tenant_scope):
                message = (
                    "tenant snapshots cannot declare subscription, resource group, or location"
                )
                raise ValueError(message)
        elif self.scope == AzureScope.MANAGEMENT_GROUP:
            if self.management_group_id is None:
                raise ValueError("management-group snapshots require management_group_id")
            if any(value is not None for value in non_tenant_scope):
                message = (
                    "management-group snapshots cannot declare subscription, group, or location"
                )
                raise ValueError(message)
        elif self.scope == AzureScope.SUBSCRIPTION:
            if self.subscription_id is None:
                raise ValueError("subscription snapshots require subscription_id")
            if self.resource_group is not None or self.location is not None:
                raise ValueError("subscription snapshots cannot declare resource group or location")
        elif self.scope == AzureScope.RESOURCE_GROUP:
            if self.subscription_id is None or self.resource_group is None:
                message = "resource-group snapshots require subscription_id and resource_group"
                raise ValueError(message)
            if self.location is not None:
                raise ValueError("resource-group snapshots cannot declare location")
        elif self.subscription_id is None or self.location is None:
            raise ValueError("regional snapshots require subscription_id and location")
        if self.collection_state == CollectionState.COMPLETE:
            if self.next_page_present or self.status_reason is not None:
                raise ValueError("complete snapshots cannot report a next page or status reason")
        elif self.status_reason is None:
            raise ValueError("non-complete snapshots require a status reason")
        if self.collection_state == CollectionState.PARTIAL and self.page_count == 0:
            raise ValueError("partial snapshots require one or more observed pages")
        return self

    def hash_projection(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude={"content_hash"}, exclude_none=True)

    def seal(self) -> SourceSnapshot:
        return self.model_copy(update={"content_hash": sha256_digest(self.hash_projection())})

    def verify_integrity(self) -> bool:
        return self.content_hash is not None and self.content_hash == sha256_digest(
            self.hash_projection()
        )


class CollectionBundle(StrictModel):
    """A subscription-scoped collection unit with exact expected source coverage."""

    schema_version: Literal["ccm.azure/v1"] = AZURE_SCHEMA_VERSION
    collection_id: StableId
    tenant_id: Guid
    subscription_id: Guid
    collector_version: SemanticVersion
    collected_at: UTCDateTime
    expected_sources: tuple[AzureObservationSource, ...]
    snapshots: tuple[SourceSnapshot, ...]
    content_hash: str | None = None

    @field_validator("content_hash")
    @classmethod
    def _validate_hash(cls, value: str | None) -> str | None:
        return None if value is None else require_digest(value)

    @model_validator(mode="after")
    def _validate_snapshot_coverage(self) -> CollectionBundle:
        if not self.expected_sources:
            raise ValueError("a collection bundle requires one or more expected sources")
        expected = tuple(source.value for source in self.expected_sources)
        observed = tuple(snapshot.source.value for snapshot in self.snapshots)
        if len(set(expected)) != len(expected):
            raise ValueError("expected sources must not repeat")
        if len(set(observed)) != len(observed):
            raise ValueError("bundle snapshots must not repeat a source")
        if set(expected) != set(observed):
            raise ValueError("bundle snapshots must exactly match expected source coverage")
        if any(snapshot.tenant_id != self.tenant_id for snapshot in self.snapshots):
            raise ValueError("all snapshots must belong to the bundle tenant")
        if any(
            snapshot.subscription_id not in {None, self.subscription_id}
            for snapshot in self.snapshots
        ):
            raise ValueError("snapshots must belong to the bundle subscription or be tenant scoped")
        return self

    def hash_projection(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude={"content_hash"}, exclude_none=True)

    def seal(self) -> CollectionBundle:
        if not all(snapshot.verify_integrity() for snapshot in self.snapshots):
            raise ValueError("every bundle snapshot must be sealed and integrity-valid")
        return self.model_copy(update={"content_hash": sha256_digest(self.hash_projection())})

    def verify_integrity(self) -> bool:
        return self.content_hash is not None and self.content_hash == sha256_digest(
            self.hash_projection()
        )


class SourceCoverage(StrictModel):
    source: AzureObservationSource
    scope: AzureScope
    subscription_id: Guid | None = None
    resource_group: str | None = Field(default=None, min_length=1, max_length=256)
    location: str | None = Field(default=None, min_length=1, max_length=128)
    collection_state: CollectionState
    source_hash: str
    status_reason: str | None = Field(default=None, min_length=1, max_length=512)

    @field_validator("source_hash")
    @classmethod
    def _validate_source_hash(cls, value: str) -> str:
        return require_digest(value)


class NormalizedFact(StrictModel):
    """One provenance-bound resource fact, never a control result or compliance conclusion."""

    schema_version: Literal["ccm.azure/v1"] = AZURE_SCHEMA_VERSION
    fact_id: StableId
    resource_id: NonEmpty
    resource_kind: StableId
    tenant_id: Guid
    subscription_id: Guid | None = None
    resource_group: str | None = Field(default=None, min_length=1, max_length=256)
    location: str | None = Field(default=None, min_length=1, max_length=128)
    source: AzureObservationSource
    source_snapshot_hash: str
    attributes: dict[str, Any] = Field(json_schema_extra={"additionalProperties": True})
    content_hash: str | None = None

    @field_validator("source_snapshot_hash", "content_hash")
    @classmethod
    def _validate_hashes(cls, value: str | None) -> str | None:
        return None if value is None else require_digest(value)

    @field_validator("attributes")
    @classmethod
    def _validate_attributes(cls, value: dict[str, Any]) -> dict[str, Any]:
        _assert_safe_payload(value)
        return value

    def hash_projection(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude={"content_hash"}, exclude_none=True)

    def seal(self) -> NormalizedFact:
        return self.model_copy(update={"content_hash": sha256_digest(self.hash_projection())})

    def verify_integrity(self) -> bool:
        return self.content_hash is not None and self.content_hash == sha256_digest(
            self.hash_projection()
        )


class NormalizedCollection(StrictModel):
    """Offline Azure output with explicit coverage and deterministic collection integrity."""

    schema_version: Literal["ccm.azure/v1"] = AZURE_SCHEMA_VERSION
    collection_id: StableId
    tenant_id: Guid
    subscription_id: Guid
    collected_at: UTCDateTime
    source_bundle_hash: str
    readiness: CollectionReadiness
    coverage: tuple[SourceCoverage, ...]
    facts: tuple[NormalizedFact, ...]
    content_hash: str | None = None

    @field_validator("source_bundle_hash", "content_hash")
    @classmethod
    def _validate_hashes(cls, value: str | None) -> str | None:
        return None if value is None else require_digest(value)

    @model_validator(mode="after")
    def _validate_readiness(self) -> NormalizedCollection:
        all_complete = all(
            item.collection_state == CollectionState.COMPLETE for item in self.coverage
        )
        if (self.readiness == CollectionReadiness.READY) != all_complete:
            raise ValueError("readiness must exactly reflect source coverage completeness")
        return self

    def hash_projection(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude={"content_hash"}, exclude_none=True)

    def seal(self) -> NormalizedCollection:
        return self.model_copy(update={"content_hash": sha256_digest(self.hash_projection())})

    def verify_integrity(self) -> bool:
        return self.content_hash is not None and self.content_hash == sha256_digest(
            self.hash_projection()
        )
