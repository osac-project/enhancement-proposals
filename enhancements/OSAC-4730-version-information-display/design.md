---
title: version-information-display
authors:
  - CrystalChun
creation-date: 2026-12-08
last-updated: 2026-12-10
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-4730
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-3046-per-service-enablement"
  - "/enhancements/OSAC-3058-configurable-named-roles"
---

# OSAC Version Information Display

The release pipeline builds the OSAC release version into fulfillment-service.
The installer creates a signed, immutable inventory for the components selected
for this deployment. Fulfillment-service verifies that inventory and serves it
through `Version.List`; `Version.Get` serves only the public API contract
version. The UI and CLI use these operations without exposing protected data to
callers that lack the version service's `List` permission.

## High-Level Design

The release/installer pipeline combines release-resolved component values with
installer-selected workloads, renders canonical UTF-8 JSON, signs those exact
bytes, and names the ConfigMap with their SHA-256 digest. Helm passes the
already-signed bytes unchanged. Fulfillment-service verifies the signature and
name digest before using the inventory; a new release gets a new name and never
edits the old object.

The ConfigMap stores `payload.json` and `signature.json`. The payload is
`{schema_version: 1, osac_release_version: string,
components: [{name, workload_ref, image_repository, image_digest, version,
revision}]}`. Keys are sorted, component arrays are name-sorted, and there is
no insignificant whitespace. `workload_ref` is the exact namespace/kind/name
of the selected workload. The envelope is `{algorithm: "Ed25519", key_id,
payload_sha256, signature_base64}`; the signature is over the exact payload
bytes, and `payload_sha256` must equal those bytes and the ConfigMap name.

The inventory includes deployed `fulfillment-service`, `osac-operator`,
`osac-aap`, `osac-metering`, and optional `bare-metal-fulfillment-operator`.
The stable display identifier is `osac-metering`; its chart workload reference
is `<namespace>/Deployment/<helm-release>-osac-metering`, resolved from the
rendered release. Missing values are `unavailable`; absent or disabled optional
workloads are omitted. CaaS, VMaaS, BMaaS, and MaaS are selection inputs, not
entries. Separately installed `osac-csi-driver` is excluded.

### Definitions

- **API contract version**: The public API version, such as `v1`.
- **OSAC release version**: The product release value built into
  fulfillment-service.
- **Inventory**: Signed deployment-specific JSON listing selected runtime
  components and their build values.
- **Running inventory**: The promotion-time snapshot whose selected workloads
  and API pods passed rollout checks; it is not a later live drift probe.

### Guard Rails

1. `Version.List` never returns inventory data until the signature and digest
   checks pass.
2. Required or deployed components remain visible as `unavailable` when a
   display value is missing; absent optional components are omitted.
3. Authorization denies `Version.List` before protected data is returned.
4. `Version.Get` returns only the API contract version and is available to any
   caller, including unauthenticated callers.
5. The inventory contains no credentials, tokens, or tenant-specific data.
6. A failed partial rollout does not promote v2; `Version.List` keeps the last
   running inventory, which may be temporarily stale for workloads that moved
   ahead.
7. Unknown component keys are ignored; known selected components remain
   present with `unavailable` when their display value is missing.

## API and Access Changes

| Interface | Request and response | Access and status contract |
|---|---|---|
| `Version.Get` / `/api/fulfillment/v1/version` | Empty request; response `{api_version: string}` | `200`/gRPC `OK` for all callers; no authentication required |
| `Version.List` / `/api/fulfillment/v1/versions` | Standard list request; response `{api_version: string, osac_release_version: string, inventory_status: enum, components: [{name, version, revision}]}` | Requires the version service's `List` permission; success is `200`/`OK`, denial is `403`/`PermissionDenied` |
| CLI `osac version [--server-url]` | Local CLI version; with a server, `Version.Get` plus authorized `Version.List` | Local value is always available; server inventory follows `List` |
| UI About/version view | Local UI version plus `Version.Get` and authorized `Version.List` | Local value follows UI metadata; deployed entries follow `List` |

Every authorized `Version.List` response includes the deployed `osac-ui` entry
when that workload exists, with `unavailable` when its version is missing. The
CLI may omit that entry from its presentation because it already displays its
local UI version. A UI user without `List` is denied only `Version.List`;
`Version.Get` still returns `api_version`, and the UI still shows its local UI
version.

For `Version.List`, `inventory_status` is `available` or `unavailable`.
Missing, malformed, or invalidly signed inventory is still a successful,
authorized response: it contains the independently sourced OSAC release and
`fulfillment-service` entry, marks the inventory unavailable, and contains no
other deployed entries. The named failure codes are `PermissionDenied` for
missing permission and `InvalidArgument` for an invalid request; an invalid
inventory is not exposed as a component error.

The CLI keeps its local version and adds server values when authorized. The UI
keeps its local version and adds server values. Both use the same promotion-time
snapshot and do not claim to detect later drift. User-facing API/CLI/UI
documentation will describe these surfaces and the protected/public boundary.

## Observability

Count and log inventory schema, digest, and signature failures with request IDs.
Do not log inventory bytes, credentials, or complete tokens.

## Security

The existing authorization interceptor enforces
`{service: "osac.public.version", methods: ["List"]}`. Cloud Provider Admin
and Cloud Infrastructure Admin receive this permission by default; other
non-admin users do not unless an administrator grants it.

The inventory uses the detached Ed25519 envelope above. Fulfillment-service
looks up `key_id` in its trusted public-key bundle, verifies the signature and
payload digest, and rejects unknown algorithms or keys. Rotation adds a new key
before using it and removes the old key only after its inventories are gone. A
compromised cluster-admin, image, public key, or signer is outside this boundary.

The ConfigMap is immutable and mounted read-only. The runtime service account
cannot update, patch, or delete it. The digest in its name is calculated from
the exact canonical bytes that are signed.

## Scale

The inventory is small and bounded. Requests read verified mounted data and do
not query a registry or database; no cache is required.

## Upgrade and Compatibility

Existing clients can continue using `Version.Get`. New fields are additive.
The API contract value is independent of the OSAC release value. During an
upgrade, the old running inventory remains served until selected workloads and
new API pods pass the promotion checks.

## Deployment

The umbrella chart mounts the content-addressed ConfigMap through an optional
volume. For each signed `workload_ref`, the installer reads the Kubernetes
workload's current observed generation and ready pods, then reads each
container's status `imageID` (the resolved digest, not its tag) from the API.
It requires the digest and repository to equal the signed identity, and checks
the signed display version when present. Missing or mismatched identity,
generation, or readiness blocks promotion and leaves the last running inventory
mounted. Only after all checks pass does Helm update the API Deployment and
wait for pods that verify the new inventory.

## Implementation

- **New:** Version handlers/protobufs, build-time values, inventory
  parser/verifier, UI view, CLI server mode, and installer rendering.
- **Changed:** Authorization, API registration, release values, chart reference,
  and client calls. No database, CRD, AAP, or reconciliation changes.

### Failure Handling and Recovery

| Failure | Behavior and recovery | User-visible result |
|---|---|---|
| Missing, malformed, or invalid inventory | Keep the optional mount; recreate a signed object and promote it after rollout checks | Authorized `List` returns release, fulfillment-service, `inventory_status: unavailable`, and no other component entries |
| Failed partial rollout | Do not promote v2; retry or restore workload consistency | The last running inventory remains visible and may be stale |
| Missing `List` permission | Deny before the handler returns protected data | `Version.Get` and local client versions remain available; `Version.List` is `403`/`PermissionDenied` |
| Unreachable API | Retry after recovery | Local CLI/UI version remains available |

### Gotchas

- A component version describes the workload identity verified at promotion;
  the inventory is not a live per-workload drift check after promotion.
- An existing ConfigMap is never edited. The Deployment reference changes to
  the new digest-named object during promotion.
- Registry labels are build provenance only; runtime does not query a registry.

## Validation Strategy

Unit tests cover schema, canonicalization, signatures, authorization, and
client formatting. Fulfillment integration tests cover mounts, RBAC, malformed
data, and recovery. `tests/e2e/` covers real workload rollout/promotion and a
QE-owned Playwright case covers deployed UI behavior; details are in
`testplan.md`.

## Alternatives

- **Compile the full inventory into fulfillment-service:** Rejected because
  installer selection and component releases can change independently.
- **Read OCI labels or query every component:** Rejected because neither proves
  what is running and both add runtime dependencies.
- **Use only ConfigMap RBAC and immutability:** Rejected because signatures
  also detect changes by privileged cluster actors.

## Tech debt management

None. Historical incident-time reconstruction is explicitly outside this
increment and is not needed to implement the current snapshot.

## Open questions

None.
