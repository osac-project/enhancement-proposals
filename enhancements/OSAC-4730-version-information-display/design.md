---
title: version-information-display
authors:
  - CrystalChun
creation-date: 2026-12-08
last-updated: 2026-12-14
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-4730
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-3046-per-service-enablement"
  - "/enhancements/OSAC-3058-configurable-named-roles"
---

# OSAC Version Information Display

This design reports current OSAC component versions through one `Versions` gRPC
service. The service has public and private API projections. Public `Get` and
`List` expose only the built-in `api` object; private `List` exposes the
authorized inventory, and private `Create`/`Update` accept component reports.

The first increment reports versions. It does not verify release provenance or
component signatures. Signed SBOM or image evidence can be added in a separate
feature.

## High-Level Design

A component reads its local build version and source revision from its existing
build metadata. When it starts, and periodically while it runs, it registers
with fulfillment-service. A registration contains the component name,
workload reference, instance ID, display version, source revision, image
digest when known, and an expiration time. A heartbeat refreshes the
registration. A hotfix registers its new version and replaces the previous
registration for that component and workload; no release-wide payload needs to
be regenerated.

Registration and lease refresh use the standard `Create` and `Update` methods
on the private `Versions` gRPC service. The same service provides `Get` and
`List`. Components use the private gRPC endpoint and their OAuth client
identity.

The `api` object is created and maintained by fulfillment-service. Its fixed
object ID is `api`, and its version field contains the supported API contract
version. It is not a component registration. The public projection applies an
internal `id == "api"` restriction to every `List` request, in addition to any
client filter, so callers cannot use a filter to reveal other objects.

Fulfillment-service stores registrations in its existing persistent database.
Only the assigned component identity may register a component. The service
projects non-expired registrations into Version.List.

A registration is current only while its heartbeat lease is valid. Expired
registrations are removed from the current projection, so a stopped or
replaced workload is not reported as running. A component that is running but
cannot register is not reported as current; this is an explicit operational
limitation of this increment.

### Definitions

- API contract version: The public API version, such as v1.
- Built-in API object: The service-owned `Version` object with fixed ID `api`
  that represents the supported API contract version.
- OSAC release version: The product release value built into
  fulfillment-service.
- Component registration: The latest lease-backed report from one running
  component instance.
- Registration identity: A component-specific OAuth client-credentials
  identity authorized to write only that component's registration.
- Current inventory: The non-expired registrations at request time. It is
  not version history and cannot reconstruct an earlier incident state.
- Registration evidence: Version, revision, image digest, workload
  reference, instance ID, and heartbeat timestamps.

### Guard Rails

1. A component identity can register only its assigned component name.
2. Private Versions.List returns only non-expired registrations and never
   treats an expired registration as running.
3. A missing display value remains an unavailable field on a live
   registration; an absent optional component has no registration and is
   omitted.
4. The public Versions.Get and Versions.List methods are available without
   authorization and return only the built-in `api` object.
5. Registration requests contain no credentials or tokens in stored fields.
6. The backend enforces authorization before returning protected inventory.
7. This increment does not claim that a version or image digest is signed or
   that it matches a release artifact.

## API and Access Changes

| Interface | Request and response | Access and status contract |
|---|---|---|
| Public Versions.Get | Standard get request with the fixed `api` object ID; response contains that version object | No authentication required; any other ID returns 404/NotFound |
| Public Versions.List | Standard list request (`offset`, `limit`, `filter`, `order`); response contains standard `size`, `total`, and `items`, limited to the built-in `api` object | No authentication required; the service applies the `api` restriction before evaluating the client filter |
| Private Versions.List | Standard list request; response contains standard `size`, `total`, and authorized current version objects | Requires the version service List permission; denial is 403/PermissionDenied |
| Private Versions.Create | Standard create request containing one component version object; response contains the created object | Private authenticated method; wrong component identity is 403/PermissionDenied, invalid fields are 400/InvalidArgument |
| Private Versions.Update | Standard update request containing the component version object, `update_mask`, and optional `lock`; refreshes the lease and current values | Private authenticated method; stale locked updates return 409/Aborted |
| Private Versions.Delete | Standard delete request used by the service for registration cleanup; component clients do not call it | Private method; authorization follows the service policy |
| CLI osac version [--server-url] | Local CLI version; with a server, Version.Get and authorized Version.List | Local value remains available without a server |
| UI About/version view | Local UI version plus Version.Get and authorized Version.List | Local value remains available when the API is unavailable |

The registration object follows the normal API object shape. A component uses
private `Versions.Create` for its initial registration and private
`Versions.Update` to refresh its lease or replace its current values. These
writes are private, idempotent, and authorized by component identity. Public
`Create`, `Update`, and `Delete` methods are not exposed and return
`Unimplemented` if called through the public projection. The private service
also follows the standard `Delete` and private `Signal` method conventions;
they are not used as the lease heartbeat. Private-only methods and fields are
marked with the existing CleanAPI annotations.

Every authorized private Versions.List response includes a live osac-ui
registration when the UI registers. The CLI may omit that entry because it
already displays its local UI version. A caller without private List access can
use the public Versions.Get/List projection for the built-in API object and
still sees local client versions, but no protected component entries.

Private Versions.List returns a successful response when registrations are
missing. It includes the independently sourced OSAC release and
fulfillment-service values and omits components without a current registration.
A live registration with a missing value uses unavailable. Missing private List
permission is PermissionDenied; malformed private Create/Update input is
InvalidArgument.

## Interface Changes

- IC-1: Versions.Get/List public projection, private inventory projection, and access rules.
- IC-2: Server-backed CLI version output with local fallback.
- IC-3: UI version view with local and authorized values.
- IC-4: Private Versions.Create/Update registration, lease, persistence, and expiry.

## Observability

Count registration failures, authorization failures, and lease expirations;
logs include only component name and request ID.

## Security

The existing authorization interceptor protects private Versions.List. Cloud
Provider Admin and Cloud Infrastructure Admin receive this permission by
default; other non-admin users do not unless an administrator grants it.

All registering components use the same fulfillment-service authentication
pattern: an OAuth client-credentials token from the configured issuer. The
server maps each client identity to one canonical component name and rejects
writes for any other component.

The installer supplies each component's issuer, endpoint, CA bundle, and
client ID/secret through the component chart's existing Secret references.
The `osac-operator` OAuth path can be reused if its permissions are narrowed
to registration. AAP must use a dedicated least-privilege client rather than
its cluster-admin `osac-sa`. Metering and bare-metal need new fulfillment
client configuration. UI registration, if enabled, runs from the server-side
UI proxy using its backend client, never from browser code. The installer may
provision credentials but does not own component leases.

Transport authentication, authorization, and database access control protect
the path, but do not prove that a value came from a signed release.

Signature verification, signed SPDX SBOMs, cosign policy, key rotation, and
post-quantum algorithm selection are outside this increment. A follow-up can
accept a signed SBOM or image attestation as optional registration evidence and
report its verification status without changing the basic version projection.

## Scale

The registration set is small and bounded. Heartbeats update one current
record per component instance; Version.List reads the database only.

## Upgrade and Compatibility

Existing clients can continue using Version.Get. New response fields are
additive. A component upgrade or hotfix becomes visible after its new instance
registers and its old lease expires or is replaced. No release-wide inventory
regeneration is required.

## Deployment

The installer supplies each registering component with the fulfillment-service
endpoint, issuer, CA bundle, and component-specific OAuth credentials. Existing
private-API credentials may be reused only when the identity-to-component
authorization rule remains least-privilege; otherwise the installer provisions
a dedicated client and Secret. Components register during startup and refresh
their lease periodically. Fulfillment-service persists registrations in its
database.

## Implementation

- New: Version object, private Versions gRPC Create/Update methods, protected
  Get/List projection, and client registration calls.
- Changed: Version protobufs, authorization catalog, component startup
  configuration, installer credential distribution, CLI/UI calls, and
  documentation.
- Unchanged: Component-local build metadata and the public Version.Get
  contract.

### Failure Handling and Recovery

| Failure | Behavior and recovery | User-visible result |
|---|---|---|
| Component cannot register | Retry with bounded backoff | Its current entry is absent; no stale value is reported |
| Heartbeat expires | Mark the registration expired and remove it from the projection | The component is no longer shown as running |
| Hotfix or upgrade | New instance registers its new values | The new version is shown without regenerating other components |
| Missing display value | Keep the live registration with unavailable | Authorized users see the component and unavailable value |
| Missing List permission | Deny before returning protected data | Public API and local client values remain available |
| Unreachable API | Retry after recovery | Local CLI/UI values remain available |

### Gotchas

- A registration is a report from a running component, not verified release
  provenance.
- Current inventory is not historical inventory.
- A component that lacks a fulfillment OAuth identity cannot participate until
  the installer and its chart provide one, or an approved registration adapter
  is provided.
- Registration leases must be longer than normal startup and restart jitter,
  but short enough to remove stopped workloads promptly.

## Validation Strategy

Unit tests cover registration validation, identity-to-component authorization,
idempotent updates, lease expiry, projection, and client formatting.
Fulfillment integration tests cover database persistence and permission
boundaries. tests/e2e/ covers component startup, hotfix replacement, and
lease expiry. A deployed UI case covers protected and local values.

## Alternatives

- Signed payload or signed SPDX/cosign evidence in this increment: Deferred.
  It is useful for release provenance but does not by itself report a hotfix
  that is currently running.
- Compile the full inventory into fulfillment-service: Rejected because
  deployments and hotfixes can change after the service is built.
- ConfigMap inventory: Rejected for this increment because it is a
  deployment snapshot, requires replacement/version management, and does not
  naturally reflect component startup or hotfix registration.
- Registry lookup: Rejected because it adds runtime coupling and does not
  establish that the image is running.

## Tech debt management

The signature/evidence feature is a separate follow-up. Historical version
reconstruction and drift detection after lease expiry are also out of scope.

## Open questions

- Which existing OAuth clients can be narrowed safely, and which components
  require dedicated clients or adapters?

---

## Provenance

Authored: draft @ design 0.16.0 - 5e62d34 (dirty), workspace fix-project-auth @ d49cf6a92
Final: revise @ design 0.17.0 - 88d2544 (dirty), workspace main @ a80a1cb84

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544 (dirty)","source_repo":"a80a1cb84","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit","manual-edit","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
