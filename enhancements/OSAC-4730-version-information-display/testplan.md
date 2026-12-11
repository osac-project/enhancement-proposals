# Testplan — OSAC-4730

The PRD has no formal FR/NFR identifiers. This plan uses `PRD-1` through
`PRD-4` as local traceability labels for its four in-scope requirement groups.

## Overview

- **Feature:** OSAC-4730 — OSAC Version Information Display
- **Total test cases:** 17
- **Requirements covered:** 4 of 4
- **Interface changes covered:** 4 of 4

**Global Preconditions:** Unless a case states otherwise, use a deployed
fulfillment-service with a valid signed inventory fixture, a Kubernetes test
namespace, and prepared Cloud Provider Admin, Cloud Infrastructure Admin,
Tenant Admin, Tenant User, and UI identities. A planned case is marked `not
run`; no case in this document claims execution success.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-PRD1-01 | Deployment inventory inclusion and omission | IC-1 | critical |
| TC-PRD1-02 | Missing version displays `unavailable` | IC-1 | high |
| TC-PRD2-01 | Public API response and protected inventory | IC-1 | critical |
| TC-PRD2-02 | Default platform administrator role grant | IC-1 | high |
| TC-PRD2-03 | Tenant disclosure | IC-1 | critical |
| TC-PRD3-01 | CLI local and server-backed output | IC-2 | critical |
| TC-PRD3-02 | UI surface-specific versions | IC-3 | high |
| TC-PRD3-03 | Deployed UI version projection | IC-3 | high |
| TC-PRD4-01 | Release-to-ConfigMap propagation | IC-4 | high |
| TC-PRD4-02 | Redeployment refreshes values | IC-4 | high |
| TC-PRD4-03 | CLI connectivity failure preserves local version | IC-2 | medium |
| TC-PRD4-04 | Malformed metadata handling | IC-1, IC-4 | medium |
| TC-PRD4-05 | Inventory signature and RBAC integrity | IC-1, IC-4 | critical |
| TC-PRD4-06 | Missing or deleted inventory recovery | IC-1, IC-4 | high |
| TC-PRD4-07 | UI connectivity failure preserves local version | IC-3 | medium |
| TC-PRD2-04 | Protected entries absent from raw REST response | IC-1 | critical |
| TC-PRD2-05 | Public API compatibility response | IC-1 | high |

## PRD-1: Deployment-derived inventory

**Common Preconditions:** The test environment has a fulfillment-service
deployment, a signed inventory fixture, provider-admin and tenant identities,
and a UI identity. Unless a case says otherwise, the inventory contains the
required service and the selected optional workloads. API assertions use the
gRPC/REST status shown in the expected result; UI and CLI assertions use the
rendered output and process exit status. Proposed test locations and commands
are identified in the coverage matrix below.

**Shared Preconditions:** Installer values define fulfillment-service, a
subset of optional components, and enabled service tiers. The service tiers
are used to determine dependent component deployment; they are not version
entries.

#### TC-PRD1-01: Include deployed entries and omit absent entries

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** 1. Deploy fulfillment-service, osac-operator, osac-metering, and
osac-aap, with bare-metal-fulfillment-operator enabled; verify the metering
workload reference is `<namespace>/Deployment/<helm-release>-osac-metering`;
then call
`Version.List` as a Cloud Provider Admin with `List` permission
→ 2. Deploy the CSI driver separately and repeat the same request → 3. Call
`Version.List` as an authenticated UI user with `List` permission → 4. Run
`osac version --server-url <reachable-url>` with the same
authorization → 5. Disable osac-aap and bare-metal-fulfillment-operator and
repeat the API and CLI requests.

**Expected:** The response always contains the OSAC release version and the
required `fulfillment-service` entry. It contains an entry for every in-scope
component workload that is deployed, including `osac-operator`, `osac-metering`,
`osac-aap`, and `bare-metal-fulfillment-operator`, with its build version and
source revision SHA when supplied. Optional `osac-aap`,
`bare-metal-fulfillment-operator`, and separately
deployed component entries are omitted when their workloads are not deployed.
Both authorized API/UI responses contain the deployed `osac-ui` entry, showing
`unavailable` when its version is missing. The CLI presentation excludes it.
The local UI version remains a
separate client-local value. After step 5, disabled optional components are
omitted; while deployed, each is present even when its version is unavailable.
Neither response contains an `osac-csi-driver` or tenant-cluster CSI entry,
whether the separately deployed CSI driver is absent or present.
If a listed deployed component has no version, its entry remains present
with `unavailable` rather than being omitted.
It does not create a separate version entry for CaaS, VMaaS, BMaaS, or MaaS.

#### TC-PRD1-02: Report unavailable for a present entry without a version

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** Render a deployed component entry without a version and call
`Version.List`.

**Expected:** The component entry exists and its version is exactly
`unavailable`; its revision is also unavailable when no build metadata exists.
The test does not require a revision SHA because current component builds do
not consistently stamp one.

## PRD-2: Access-controlled API and deployed component versions

#### TC-PRD2-01: Return public API version and authorized deployed component entries

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** 1. Call `Version.Get` without credentials and assert gRPC `OK` or
HTTP `200` with only the API contract version → 2. Call `Version.List` without
the `List` permission and assert gRPC `PermissionDenied` or HTTP `403` → 3.
Call `Version.List` as a Cloud Provider Admin with `List` permission and assert
gRPC `OK` or HTTP `200` with the OSAC release and authorized deployed entries.

**Expected:** Any caller can call `Version.Get` and receives only the API
contract version. A caller without the version service's `List` permission is
denied `Version.List`; a caller with the permission receives the OSAC release
version and deployed component entries. The authorized response includes
`osac-ui`, including `unavailable` when needed.

#### TC-PRD2-02: Existing platform administrator role receives the version service's `List` permission

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** 1. Authenticate as Cloud Provider Admin and call `Version.List` →
2. Authenticate as Cloud Infrastructure Admin and call `Version.List`.

**Expected:** Cloud Provider Admin and Cloud Infrastructure Admin test users
receive gRPC `OK` or HTTP `200` and deployed component entries without a
separately assigned ad hoc permission.

#### TC-PRD2-03: Tenant caller receives no deployed component entries

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** 1. Authenticate as Tenant Admin and call `Version.Get` and
`Version.List` → 2. Authenticate as Tenant User and repeat both calls.

**Expected:** Tenant Admin and Tenant User can call `Version.Get` and receive
HTTP `200` or gRPC `OK` for the API contract version, but receive HTTP `403` or
gRPC `PermissionDenied` from `Version.List` and therefore cannot
receive the OSAC release version or deployed component entries. The same
`Version.Get` response is available without tenant authentication.

#### TC-PRD2-04: REST response does not leak protected entries

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

**Steps:** Send an authenticated REST/Connect request to `Version.List` as a
caller without `List` permission and inspect the status and response body.

**Expected:** An unauthorized REST/Connect request to `Version.List` is denied
with HTTP `403` or gRPC `PermissionDenied` before any API contract version,
deployed component name, build version, or revision SHA is returned, including
fulfillment-service.

#### TC-PRD2-05: Public API compatibility response

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** Call `Version.Get` without authentication, then call it as a tenant
user.

**Expected:** Both calls succeed and return the supported API contract version.
Neither response contains the OSAC release version, deployed component names,
component build versions, or revision SHAs. The unauthenticated operation does
not grant access to `Version.List`.

## PRD-3: Client surfaces

#### TC-PRD3-01: CLI combines local and authorized server versions

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

**Steps:** 1. Run `osac version` without `--server-url` and assert exit code `0`
and the embedded CLI version → 2. Run `osac version --server-url <reachable-url>`
as a caller with `List` permission and assert exit code `0`, the API contract
version, OSAC release, and authorized entries → 3. Repeat with a caller without
`List` permission and assert the protected inventory request is denied.

**Expected:** `osac version` without a server URL prints the embedded CLI
version; with a server URL it calls `Version.Get` to add the API contract
version. Only a caller with the `List` permission also receives the OSAC
release version and deployed component entries from `Version.List`; the
deployed `osac-ui` entry is excluded from the CLI response.

#### TC-PRD3-02: UI displays only permitted surface versions

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | high | automated |

**Steps:** 1. Authenticate as a UI user with the version service's `List`
permission and request `Version.List` → 2. Request the same inventory as an
API client and run the CLI presentation → 3. Repeat the UI request with a UI
user who lacks the `List` permission.

**Expected:** The About/version view displays the API contract version and
local UI version when UI build metadata is available; it omits the local UI
version when the UI is not deployed or versioned. For an authenticated UI user,
it also displays the deployed `osac-ui` entry when the UI workload is deployed,
using `unavailable` when its version is missing. A List-authorized API caller
receives the same deployed `osac-ui` entry. The CLI may omit it from its
presentation. The OSAC release and other
deployed component entries appear only for a permitted user. The `osac-ui`
entry is present in the authorized API response, and no CLI entry appears in
the UI. An unauthenticated caller or UI user
without the `List` permission is denied only `Version.List`; `Version.Get`
still returns the API contract version and the local UI version remains visible,
but the deployed `osac-ui` entry is not shown.

#### TC-PRD3-03: Deployed UI version projection

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | high | automated |

**Steps:** 1. Open the deployed UI as an authenticated user with `List`
permission and navigate to the About/version view → 2. Repeat as an
authenticated UI user without `List` permission → 3. Use the API and CLI.

**Expected:** The authorized browser view requests `Version.List` and shows the
API contract version, local UI version, and
deployed `osac-ui` entry, or `unavailable` when its version is missing. The UI
user without `List` receives `403` only for `Version.List`, still sees the API
contract version from `Version.Get` and the local UI version, and sees no
protected provider inventory. The authorized API response includes `osac-ui`,
the CLI may omit it from presentation, and the browser does not display the
CLI version.

## PRD-4: Automatic deployment updates and resilience

#### TC-PRD4-01: Release values reach the rendered inventory

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

**Steps:** 1. Resolve component version values and installer selections → 2.
Render the signed canonical inventory and its SHA-named ConfigMap → 3. Verify
the signature input bytes, digest, name, and selected components.

**Expected:** The trusted release pipeline injects the OSAC release version
into the fulfillment-service build. Separately, the installer pipeline combines
resolved component build versions and revisions with installer-selected
component and service-tier values before rendering the inventory. The resulting
canonical UTF-8 JSON, SHA-256 digest, ConfigMap name, signature, keys, and
values are consistent. The digest is computed over the exact bytes that are
signed, Helm does not change those bytes, and the selectors do not become
service-tier version entries.

#### TC-PRD4-02: Redeployment refreshes displayed versions

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

**Steps:** 1. Deploy deterministic v1 fixtures (`osac-operator=1.1.0`, image
digest `sha256:4e905e6cdb66b93a82af98192452988c7f6777e67b7b2fdfd67598301ea4d759`)
and a signed v1 inventory; wait for observed generations,
available replicas, matching image identities, and ready API pods; call
`Version.List` and record v1 → 2. Prepare deterministic signed v2 fixtures
(`osac-operator=1.2.3`, revision `abc1234`, image digest
`sha256:47a2ffbbef09f014aa4c06a143fffa94c5dbf76647c19d8f9fe30bdb5f7f563`) → 3.
Roll out every selected workload and poll for current observed generation,
required replicas, matching image identity, and ready API pods, bounded to five
minutes → 4. Promote the SHA-named v2 ConfigMap and poll new API pods until
they verify the signature and become ready → 5. Repeat with one selected
workload running a different image digest and poll for five minutes → 6.
Repeat with one selected workload held at v1 or made unready, and poll for five
minutes without promoting the v2 ConfigMap.

**Expected:** After preparing and signing the v2 inventory, the installer waits
for the selected component workloads to be ready and verifies their running
image or version against the signed values before promoting the inventory. It
then updates the SHA-named ConfigMap reference and rolls out API-serving pods.
The service reports the new build version and revision only after the component
rollout and a new API pod are ready with the verified inventory loaded. If the
v2 component rollout fails while v1 remains running, v2 is not promoted or
reported and `Version.List` continues to report the last running v1 inventory,
which may be stale for components that partially reached v2. An image mismatch
also blocks promotion and leaves that last running inventory mounted. When a
display version is missing but a
signed image identity matches the running workload, promotion succeeds and the
entry is `unavailable`; with neither identity, promotion is blocked. The
previous immutable ConfigMap is not edited.

#### TC-PRD4-03: CLI connectivity failure preserves local version

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | medium | automated |

**Steps:** Run `osac version --server-url <unreachable-url>` and inspect the
exit status and output.

**Expected:** With the server unreachable, CLI output still contains its local
version and does not fabricate deployed component entries.

#### TC-PRD4-04: Malformed metadata is bounded

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | medium | automated |

**Steps:** 1. Submit schema-invalid payload bytes with a valid signature → 2.
Submit a correctly signed payload whose `key_id` is absent from the trusted
key bundle → 3. Submit an inventory with an unknown component key → 4. Submit
a known component with a missing version → 5. Call `Version.List` for each
fixture.

**Expected:** Unknown component keys are ignored. Known in-scope components
that are expected or deployed remain present when their version or revision is
missing or invalid, and the affected value is `unavailable`. The schema-invalid
and unknown-key fixtures return `inventory_status: unavailable` with the
independently sourced OSAC release and `fulfillment-service` entry only. The
The unknown component is absent from the response. No fixture exposes unverified data or causes
a panic; structured warnings contain no credentials.

#### TC-PRD4-05: Inventory signature and RBAC integrity

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | critical | automated |

**Steps:** 1. With the fulfillment-service identity, attempt an update and
assert HTTP `403` or gRPC `PermissionDenied` → 2. Attempt a metadata-only
patch and assert the same authorization denial, not an immutability error → 3.
Attempt a delete and assert HTTP `403` or gRPC `PermissionDenied` → 4. Present
a modified payload with the original
signature to the service in an integration fixture → 5. Deploy a properly
signed content-versioned inventory through the installer identity.

**Expected:** The runtime identity cannot modify or remove the inventory; a
payload whose signature does not match its canonical contents is rejected and
produces no inventory-derived deployed component entries. Authorized callers
still receive the independently sourced OSAC release version and
fulfillment-service build version. A valid signed replacement is accepted only
through the release/installer path and is promoted only after the selected
component workloads are ready with matching image/version values. It appears
after the deployment rolls to its new digest-derived ConfigMap name. A content
or name digest mismatch is rejected, and the previous immutable ConfigMap
remains unchanged until cleanup. The service verifies signatures with the
trusted public key packaged for it.
Integrity warnings and metrics contain no credentials or full
payload contents.

#### TC-PRD4-06: Recover from a missing or deleted inventory

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-4 | high | automated |

**Steps:** 1. Start the service with a valid signed inventory → 2. Delete the
ConfigMap → 3. Create a replacement API-serving pod while the ConfigMap is
absent and call `Version.Get` and `Version.List` → 4. Recreate the signed
inventory through the installer path, update the Deployment volume reference,
and roll out new API-serving pods.

**Expected:** The ConfigMap volume is optional, so the replacement API-serving
pod starts while the ConfigMap is absent. While the inventory is missing,
the service continues to report the API contract version and, for an authorized
`Version.List` caller, the build-time OSAC release version and its local
fulfillment-service version. `Version.List` reports the deployed
component inventory as unavailable and returns only the independently sourced
`fulfillment-service` entry (with its build value), not fabricated entries for
unknown deployed workloads;
it does not expose unverified deployed component data. After the installer
recreates a valid signed inventory, confirms the selected component workloads
are ready with matching image/version values, updates the Deployment
reference, and the rollout reports the new pods ready, the service reports the
restored component versions and revisions from the new ConfigMap. The runtime
identity cannot recreate, update, or delete the ConfigMap.

#### TC-PRD4-07: UI connectivity failure preserves local version

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | medium | automated |

**Steps:** Stop or isolate the server, open the UI About/version view, and
inspect the rendered version fields.

**Expected:** With the server unreachable, the UI still displays its local UI
version and does not fabricate API contract or deployed component entries.

## Coverage and execution matrix

The matrix names the required tier, owner, boundary, proposed location, command,
prerequisites, dependency reality, and execution state. Proposed files and
commands are implementation work, not claims that those tests already exist.

| Cases | Component and boundary | Tier / owner | Suite or proposed location | Command, working directory, and prerequisites | Real versus faked | Status / follow-up |
|---|---|---|---|---|---|---|
| TC-PRD1-01, TC-PRD1-02 | Fulfillment version response, optional inclusion, and CSI exclusions | Component integration / [DEV] | Proposed `fulfillment-service/it/it_version_information_test.go` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`; repo root; Kind cluster, installer images, and separate CSI deployment fixtures | Real fulfillment-service, Kubernetes API, ConfigMap, installer charts; no provider backend; identity tokens are real test credentials | Planned, not run; implementation owner is OSAC-4730 [DEV] |
| TC-PRD2-01 through TC-PRD2-05 | Get/List handler and authorization contract | Unit / [DEV] | Proposed `fulfillment-service/internal/servers/version_server_test.go` and `internal/auth` tests | `ginkgo run --timeout 10m internal/servers internal/auth internal/version`; cwd `fulfillment-service`; generated identities and signed fixtures | Handler/auth dependencies mocked; no Kubernetes or external provider; not evidence of deployed authorization | Planned, not run |
| TC-PRD2-01 through TC-PRD2-05 | Deployed Get/List authorization and response boundary | Component integration / [DEV] | Proposed `fulfillment-service/it/it_version_information_test.go` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`; cwd repo root; Kind, deployed fulfillment-service, generated identities, and signed fixtures | API, auth, Kubernetes, and ConfigMap real; no external provider backend | Planned, not run |
| TC-PRD3-01 | CLI local/server output and denied inventory | Unit / [DEV] | Proposed `fulfillment-service/internal/cmd/cli/version` tests | `ginkgo run --timeout 10m internal/cmd/cli/version`; cwd `fulfillment-service`; fake Connect server and local binary metadata | CLI process and formatter real; Connect server and auth responses faked | Planned, not run |
| TC-PRD3-02, TC-PRD4-07 | UI selector, permission behavior, unavailable UI entry, and local fallback | Unit / [DEV] | Proposed app-frontend Vitest test near the About/version view | `pnpm --filter @osac/app-frontend run test -- <proposed-test-file>`; cwd `osac-ui`; pnpm dependencies and mock Connect transport | React rendering and selector handling real; Connect transport faked with `createMockConnectTransport`; not deployed-service evidence | Planned, not run |
| TC-PRD3-03 | Deployed UI selector, authorization, and rendered inventory | E2E / [QE] | Proposed `osac-ui/apps/e2e-tests/src/generic/version_information.spec.ts` | `pnpm --filter @osac/playwright exec playwright test --project=chromium ../../apps/e2e-tests/src/generic/version_information.spec.ts`; cwd `osac-ui/apps/playwright`; deployed UI/API proxy, browser auth setup, List and non-List identities | Real browser, UI, fulfillment API, auth, and deployed `osac-ui`; no mocked transport | Planned, not run; QE owns the persisted browser case under OSAC-4730 |
| TC-PRD4-01 | Release/installer canonical bytes, signature, digest, and ConfigMap naming | Contract / [DEV] | Proposed `fulfillment-service/internal/version` signing contract plus installer chart rendering | `go test ./internal/version -run 'TestCanonicalInventory\|TestInventorySignature'`; cwd `fulfillment-service`; test signing key and exact-byte fixtures. Supplemental: `make helm-validate` in `osac-installer` | Canonicalization and signature code real; key fixture and Helm render controlled; no runtime cluster | Planned, not run; implementation owner is OSAC-4730 [DEV] |
| TC-PRD4-02 | Selected workload rollout gate, promotion, and failed partial rollout | E2E / [QE] | Proposed `tests/e2e/references/test_version_information.py` | `uv run pytest -n 0 tests/e2e/references/test_version_information.py`; repo root; disposable full OSAC deployment, selected workloads/operators/AAP, provider-admin identity, installer access | Real installer, Kubernetes workloads, readiness, API, ConfigMaps, and auth; no simulated rollout | Planned, not run; QE owns the cross-component case under OSAC-4730 |
| TC-PRD4-06 | Missing ConfigMap recovery and independent fulfillment entry | Component integration / [DEV] | Proposed `fulfillment-service/it/it_version_information_test.go` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`; repo root; Kind, fulfillment/PostgreSQL, signed fixtures, and provider-admin identity | Real fulfillment API, ConfigMap mount, RBAC, and auth; selected workload rollout is not claimed here | Planned, not run; this suite does not prove cross-component rollout |
| TC-PRD4-03 | CLI server connectivity failure | Unit / [DEV] | Proposed CLI version test alongside TC-PRD3-01 | Same proposed `ginkgo run --timeout 10m internal/cmd/cli/version`; cwd `fulfillment-service`; unreachable loopback endpoint | CLI fallback real; network endpoint intentionally unreachable; no server | Planned, not run |
| TC-PRD4-04 | Malformed and unverified inventory handling | Unit / [DEV] | Proposed `fulfillment-service/internal/version` tests | `ginkgo run --timeout 10m internal/version`; cwd `fulfillment-service`; malformed JSON and signature fixtures | Parser/verifier real; filesystem and signing key fixtures controlled; no Kubernetes | Planned, not run |
| TC-PRD4-05 | Runtime update, metadata-only patch, delete authorization, signature tampering | Component integration / [DEV] | Proposed fulfillment deployed integration case in `fulfillment-service/it/` | `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`; repo root; Kind RBAC, immutable ConfigMap, service identity, signed fixtures | Real Kubernetes RBAC/API and fulfillment loader; test signing key and modified payload are controlled fixtures; no cluster-admin bypass | Planned, not run |

### Summary metrics

| Metric | Count |
|---|---:|
| Test cases | 17 |
| Critical / high / medium | 6 / 8 / 3 |
| Automated | 17 |
| Planned, not run | 17 |
| E2E cases | 2 |
| Unresolved boundaries | 0; the UI and selected-workload cases are proposed with named owners and commands |
