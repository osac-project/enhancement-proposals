# Testplan — OSAC-4730

The PRD has no formal FR/NFR identifiers. This plan uses PRD-1 through PRD-4
for the four requirement groups. All cases are planned and not run.

## Overview

- Feature: OSAC-4730 — OSAC Version Information Display
- Total test cases: 17
- Requirements covered: 4 of 4
- Interface changes covered: 4 of 4

Global preconditions are a deployed fulfillment-service, a test database,
component-specific OAuth client identities (reusing existing clients only when
their permissions are narrowed to one component), provider-admin and tenant
identities, and a UI test identity. Kubernetes ServiceAccounts are not used as
fulfillment identities. Cases use real authentication at component and E2E
tiers; unit cases use controlled identities and storage fakes.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-PRD1-01 | Registered component inclusion and optional omission | IC-1 | critical |
| TC-PRD1-02 | Missing display value is unavailable | IC-1 | high |
| TC-PRD2-01 | Public Get and protected List | IC-1 | critical |
| TC-PRD2-02 | Default provider-admin permission | IC-1 | high |
| TC-PRD2-03 | Tenant disclosure boundary | IC-1 | critical |
| TC-PRD3-01 | CLI local and server-backed output | IC-2 | critical |
| TC-PRD3-02 | UI surface-specific versions | IC-3 | high |
| TC-PRD3-03 | Deployed UI registration projection | IC-3 | high |
| TC-PRD4-01 | Component registration persistence | IC-4 | high |
| TC-PRD4-02 | Hotfix registration replaces old value | IC-4 | high |
| TC-PRD4-03 | CLI connectivity failure preserves local version | IC-2 | medium |
| TC-PRD4-04 | Invalid registration handling | IC-1, IC-4 | medium |
| TC-PRD4-05 | Registration identity authorization | IC-1, IC-4 | critical |
| TC-PRD4-06 | Expired registration recovery | IC-1, IC-4 | high |
| TC-PRD4-07 | UI connectivity failure preserves local version | IC-3 | medium |
| TC-PRD2-04 | Protected fields absent from raw REST response | IC-1 | critical |
| TC-PRD2-05 | Public API compatibility response | IC-1 | high |

## PRD-1: Deployment-derived inventory

### TC-PRD1-01: Registered entries and optional omission

Interface Change: IC-1. Priority: critical. Automation: automated.

Steps: (1) Start fulfillment-service, osac-operator, osac-metering, and
osac-aap with valid component identities and call private Versions.Create for
each one. (2) Create
bare-metal-fulfillment-operator, then call Version.List as a Cloud Provider
Admin with List permission. (3) Stop the optional components and wait for their
leases to expire. (4) Deploy osac-csi-driver separately and repeat Version.List.

Expected: The response contains the OSAC release and fulfillment-service
values, plus each live registered component. Expired optional registrations
are omitted. The response contains no osac-csi-driver entry in either state.
CaaS, VMaaS, BMaaS, and MaaS are not component entries.

### TC-PRD1-02: Missing display value

Interface Change: IC-1. Priority: high. Automation: automated.

Steps: Submit a valid private Versions.Create request for a deployed component
with an empty version and a revision, then call Version.List as a List-authorized provider
identity.

Expected: The component remains present with version exactly unavailable.
The service does not substitute the API version, OSAC release, or image tag.

## PRD-2: Access-controlled API data

### TC-PRD2-01: Public Get and protected List

Interface Change: IC-1. Priority: critical. Automation: automated.

Steps: (1) Call public Versions.Get with object ID `api` without credentials.
(2) Call public Versions.List without credentials. (3) Call private
Versions.List with a tenant identity. (4) Call private Versions.List with a
provider identity granted List.

Expected: Public Get and List return HTTP 200/gRPC OK and only the built-in
`api` object. Private List returns HTTP 403/gRPC PermissionDenied without List
and returns the OSAC release and current component registrations with List.

### TC-PRD2-02: Default provider-admin permission

Interface Change: IC-1. Priority: high. Automation: automated.

Steps: Call Version.List using the default Cloud Provider Admin and Cloud
Infrastructure Admin roles, then using a non-admin role without an explicit
grant.

Expected: Both provider-admin roles receive the inventory. The non-admin
caller receives PermissionDenied. A separately assigned List grant permits
the operation.

### TC-PRD2-03: Tenant disclosure boundary

Interface Change: IC-1. Priority: critical. Automation: automated.

Steps: Call public Versions.Get and Versions.List from Tenant Admin and Tenant User
identities. Open the UI with each identity and run the CLI with the same
server URL.

Expected: Tenant callers receive only the built-in `api` object through public
Get/List and retain local client values. They cannot receive OSAC release or
protected component registrations through private List, UI, CLI, or raw REST.

### TC-PRD2-04: Raw REST response

Interface Change: IC-1. Priority: critical. Automation: automated.

Steps: Send public GET requests for Versions.Get (`id=api`) and Versions.List,
then send the private Versions.List request as a caller without List permission.

Expected: Public responses contain only the built-in `api` object. Private List
returns 403 and no protected fields in the response body. Client-side filtering
is not required for security.

### TC-PRD2-05: Public compatibility response

Interface Change: IC-1. Priority: high. Automation: automated.

Steps: Call public Versions.Get with `id=api` anonymously and as an
authenticated tenant user. Call public Versions.List with a filter that would
match a component if the server did not apply its built-in restriction.

Expected: Both Get calls return the same built-in `api` object. List returns
only that object despite the client filter and no component, workload,
revision, or image fields.

## PRD-3: Client surfaces

### TC-PRD3-01: CLI local and server-backed versions

Interface Change: IC-2. Priority: critical. Automation: automated.

Steps: (1) Run osac version without a server URL. (2) Run it with a reachable
server as a List-authorized provider. (3) Repeat without List permission.

Expected: The offline command prints the embedded CLI version. Reachable
server output still includes the local CLI version, adds api_version, and adds
protected values only for the List-authorized caller. The CLI may omit the
osac-ui registration because it shows its own local UI value.

### TC-PRD3-02: UI surface versions

Interface Change: IC-3. Priority: high. Automation: automated.

Steps: Open the About/version view as a List-authorized provider and as a user
without List permission.

Expected: The UI shows its local UI version and public API version for both
users. Only the authorized user sees OSAC release and protected registrations.
The UI never displays the CLI version.

### TC-PRD3-03: Deployed UI registration

Interface Change: IC-3. Priority: high. Automation: automated.

Steps: Register osac-ui with a version, open the deployed UI as a List-authorized
user, then repeat without List permission. Register osac-ui without a display
version and repeat the authorized case.

Expected: The authorized UI shows osac-ui with its version, or unavailable
when the live registration has no version. The user without List still sees
local UI and API values but no protected registration.

## PRD-4: Automatic updates and resilience

### TC-PRD4-01: Registration persistence

Interface Change: IC-4. Priority: high. Automation: automated.

Steps: Call private Versions.Create for a component, restart fulfillment-service, and call Version.List
after the service is ready.

Expected: The current unexpired registration remains available after restart.
A duplicate registration from the same instance is idempotent.

### TC-PRD4-02: Hotfix replacement

Interface Change: IC-4. Priority: high. Automation: automated.

Steps: Call Versions.Create for operator version 1.2.3 with image digest A. Call Versions.Update for a hotfix
instance with version 1.2.4 and digest B using the same component/workload
identity. Call Version.List during and after the transition.

Expected: The new registration becomes current without changing other component
registrations. The old value is not reported as the running value after its
lease expires or is explicitly replaced. No release-wide payload is rebuilt.

### TC-PRD4-03: CLI connectivity failure

Interface Change: IC-2. Priority: medium. Automation: automated.

Steps: Run osac version with an unreachable server URL.

Expected: The command retains the local CLI version and does not fabricate
server or component values.

### TC-PRD4-04: Invalid registration

Interface Changes: IC-1, IC-4. Priority: medium. Automation: automated.

Steps: Submit registrations with an empty component name, invalid lease,
malformed workload reference, and fields exceeding their limits.

Expected: Each request returns HTTP 400/gRPC InvalidArgument, stores nothing,
and does not change the current registration. Unknown component identifiers
are rejected rather than silently mapped to another component.

### TC-PRD4-05: Registration identity authorization

Interface Changes: IC-1, IC-4. Priority: critical. Automation: automated.

Steps: Authenticate with the osac-operator OAuth client and attempt to
register osac-metering. Repeat with the correct osac-metering OAuth client.
Attempt to modify another instance's record and attempt registration without a
fulfillment OAuth credential.

Expected: Cross-component, cross-instance, and unauthenticated writes return
HTTP 403/gRPC PermissionDenied. The correct component identity can create or
refresh only its own registration. No credentials are written to the
registration record or logs.

### TC-PRD4-06: Expired registration recovery

Interface Changes: IC-1, IC-4. Priority: high. Automation: automated.

Steps: Register a component with a short lease. Stop heartbeats and call
Version.List after expiration. Restart the component and register again.

Expected: The expired component is absent from the current projection and no
stale version is reported. After a valid new registration, the component
reappears with its new current values. Version.Get and the local client values
remain available throughout.

### TC-PRD4-07: UI connectivity failure

Interface Change: IC-3. Priority: medium. Automation: automated.

Steps: Isolate the API, open the UI About/version view, and inspect the fields.

Expected: The local UI version remains visible. The UI does not fabricate API or
component values.

## Coverage and execution matrix

| Cases | Boundary and owner | Tier | Proposed command and working directory | Real versus faked | Status |
|---|---|---|---|---|---|
| TC-PRD1-01, TC-PRD1-02 | Fulfillment API and registered projection, [DEV] | Component integration | make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment; repo root | API, DB, auth, and registration calls real; fixtures controlled | Planned, not run |
| TC-PRD2-01 through TC-PRD2-05 | API handlers and auth, [DEV] | Unit | ginkgo run --timeout 10m internal/servers internal/auth internal/version; cwd fulfillment-service | Handlers and auth real; storage and identities faked | Planned, not run |
| TC-PRD2-01 through TC-PRD2-05 | Deployed API authorization, [DEV] | Component integration | make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment; repo root | API, auth, DB, and REST gateway real | Planned, not run |
| TC-PRD3-01, TC-PRD4-03 | CLI output and fallback, [DEV] | Unit | ginkgo run --timeout 10m internal/cmd/cli/version; cwd fulfillment-service | CLI real; transport faked or unreachable | Planned, not run |
| TC-PRD3-02, TC-PRD4-07 | UI rendering and fallback, [DEV] | Unit | pnpm --filter @osac/app-frontend run test -- <proposed-test-file>; cwd osac-ui | React real; transport faked | Planned, not run |
| TC-PRD3-03 | Deployed UI journey, [QE] | E2E | pnpm --filter @osac/playwright exec playwright test --project=chromium <proposed-test-file>; cwd osac-ui/apps/playwright | Browser, UI, API, auth real | Planned, not run |
| TC-PRD4-01, TC-PRD4-04, TC-PRD4-05, TC-PRD4-06 | Registration persistence and authorization, [DEV] | Component integration | make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment; repo root | API, database, auth, and lease processing real | Planned, not run |
| TC-PRD4-02, TC-PRD4-06 | Startup, hotfix, and lease behavior, [QE] | E2E | uv run pytest -n 0 tests/e2e/references/test_version_information.py; repo root | Installer, selected workloads, API, auth, and registrations real | Planned, not run |

### Summary metrics

| Metric | Count |
|---|---:|
| Test cases | 17 |
| Critical / high / medium | 6 / 8 / 3 |
| Automated | 17 |
| Planned, not run | 17 |
| E2E cases | 2 |
