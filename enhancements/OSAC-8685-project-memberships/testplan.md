# Testplan — OSAC-8685

## Overview

- **Feature:** OSAC-8685 — Migrate Project Memberships to the Fulfillment Service Database
- **Total test cases:** 18
- **Requirements covered:** 7 of 7 behavior groups
- **Interface changes covered:** 6 of 6

The PRD has no formal FR/NFR identifiers. This plan assigns FR-1 through FR-7
to its seven in-scope behavior groups for traceability.

## Execution Coverage Matrix

All rows are proposed implementation evidence; execution status is therefore
`planned`. The listed owner is the execution owner for that canonical tier;
related DEV stories may also include local unit or integration tests. Commands
are representative and must be finalized against the component harness when
implementation lands.

| Case | ICs | Canonical tier / owner | Boundary and suite | Procedure / working directory | Prerequisites | Dependencies |
|---|---|---|---|---|---|---|
| TC-FR1-01 | IC-2, IC-3 | Component integration / Story 1.01 [DEV] | Public API boundary: deployed Fulfillment `SUITE=fulfillment` | Proposed from repository root: `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`; proposed Tenant Admin token `admin-a` creates the membership, then tenant-user token `user-a` exercises `ProjectMemberships/Create`, `Projects/Get`, resource `Get`, and REST GETs | Disposable Kind, current images/manifests, deployed PostgreSQL and Fulfillment; proposed `admin-a`/`user-a` fixtures | Real PostgreSQL and public API |
| TC-FR1-02 | IC-5 | E2E / Story 2.04 [QE] | UI/CLI boundary: deployed UI and generic CLI | Browser cwd: N/A because this is a manual deployed-browser journey. Open project `alpha`, submit legacy `spec.role=VIEWER`, then create/list/update/delete and record `metadata.project`, displayed `MEMBER`, and response status. CLI cwd `fulfillment-service`: run proposed `osac create -f membership.yaml`, `osac get projectmemberships`, `osac get projectmemberships <id> -o yaml`, `osac edit projectmembership <id>`, and `osac delete projectmemberships <id>`; compare each result with public `ProjectMemberships/*` | Public API, UI proxy, tenant-admin session; proposed CLI path | Real UI/API; proposed CLI path; no project-group claims |
| TC-FR1-03 | IC-2, IC-3 | Component integration / Story 1.01 [DEV] | Descendant visibility: deployed Fulfillment `SUITE=fulfillment` | Proposed installer command above; Tenant Admin token `admin-a` grants `user-a` `MEMBER` on `alpha`, creates child `alpha.child`, and creates `resource-a`; unchanged tenant-user token `user-a` then calls `Projects/List`, `Projects/Get`, and resource `Get/List` | Disposable Kind, current images/manifests, proposed `admin-a`/`user-a` fixtures, parent/child fixtures | Real PostgreSQL, hierarchy filter, and public API |
| TC-FR2-01 | IC-2, IC-3 | Component integration / Story 1.01 [DEV] | Proposed `fulfillment-service/it/it_project_membership_replicas_test.go`, helper `dialFulfillmentPod` | Tenant Admin token `admin-a` creates `MEMBER`; unchanged tenant-user token `user-a` calls `Projects/List/Get` and resource `List/Get` through each pod | Disposable Kind, current images/manifests, two ready gRPC pods, proposed `admin-a`/`user-a` fixtures | Real PostgreSQL and both replicas; proposed in-cluster TLS dial helper |
| TC-FR2-02 | IC-2 | Component integration / Story 1.01 [DEV] | Proposed `fulfillment-service/it/it_project_membership_replicas_test.go`, helper `dialFulfillmentPod` | Tenant Admin token `admin-a` updates `user-a` from `MEMBER` to `MANAGER`; unchanged `user-a` token calls `Projects/Update` through each pod | Disposable Kind, current images/manifests, two ready gRPC pods, proposed `admin-a`/`user-a` fixtures | Real PostgreSQL and both replicas; proposed in-cluster TLS dial helper |
| TC-FR2-03 | IC-2, IC-3 | Component integration / Story 1.01 [DEV] | Proposed `fulfillment-service/it/it_project_membership_replicas_test.go`, helper `dialFulfillmentPod` | With active `user-a` membership, unchanged token first confirms access. Tenant Admin token `admin-a` then deletes the membership and leaves its finalizer so deletion stays pending; the same token calls project/resource `Get/List` through each pod | Disposable Kind, current images/manifests, two ready gRPC pods, proposed `admin-a`/`user-a` fixtures | Real PostgreSQL and both replicas; proposed in-cluster TLS dial helper |
| TC-FR2-04 | IC-2, IC-3 | Component integration / Story 1.01 [DEV] | Visibility index: `fulfillment-service/internal/servers` | From cwd `fulfillment-service`, proposed `ginkgo run --focus "100000 membership visibility index" internal/servers`; seed 100,000 memberships for `tenant-a`, run the tenant/user/project visibility query with `EXPLAIN (ANALYZE, BUFFERS)`, and assert an index scan using migration 180's index | PostgreSQL with proposed scale fixture | Real PostgreSQL and query planner |
| TC-FR3-01 | IC-1, IC-2 | Component integration / Story 1.03 [DEV] | Proto/API boundary: private proto and server suites | Proposed `go test ./internal/auth/... ./internal/servers/...` from `fulfillment-service`, plus `make -C proto lint` from the repository root; exercise role aliases and networking Update boundaries | Generated bindings and role fixtures | Real protobuf mapping and API |
| TC-FR4-01 | IC-2, IC-4 | Component integration / Story 2.02 [DEV] | Proposed `fulfillment-service/it/it_project_lifecycle_test.go`, controller-enabled Fulfillment deployment | Use the controller-enabled setup below; create project with user token `user-a`, poll activation, then project and membership CRUD. For failure run, helper reads DB credentials from the Kind Secret, `kubectl exec`s PostgreSQL, creates trigger `osac_fail_creator_membership` on `project_membership_subjects` for `tenant-a` and the new project, and raises `P0001` only for `user-a`; remove trigger in `defer`, retry reconciliation, and verify rows | Disposable Kind, current images/manifests, proposed `admin-a`/`user-a` fixtures, DB Secret access, proposed trigger helper and project controller | Real PostgreSQL/controller; proposed SQL failure seam |
| TC-FR4-02 | IC-2 | Unit / Story 1.01 [DEV] | Auth evaluator: proposed `fulfillment-service/internal/auth/*_test.go` | From cwd `fulfillment-service`, proposed `go test ./internal/auth/... -run 'Test.*(TenantAdmin|CloudProviderAdmin|Manager)'`; exercise operations inside and outside tenant boundaries | Proposed two-tenant and named-role fixtures | Mocked token roles; real evaluator |
| TC-FR5-01 | IC-2, IC-6 | Component integration / Story 1.01 [DEV] | Proposed `fulfillment-service/it/it_project_membership_authorization_test.go`, deployed Fulfillment `SUITE=fulfillment` | From repository root, proposed `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`; Tenant Admin token `admin-a` removes `user-a`'s row, then `user-a`'s unchanged token calls `Projects/Get` for `tenant-a/alpha` and asserts exact `PermissionDenied` | Proposed `it/` fixture with no membership row; deployed PostgreSQL, Keycloak, and proposed `admin-a`/`user-a` fixtures | Real deployed Fulfillment, PostgreSQL, tokens, and API |
| TC-FR5-02 | IC-6 | Unit / Story 1.01 [DEV] | Auth evaluator: proposed `fulfillment-service/internal/auth/*_test.go` | From cwd `fulfillment-service`, proposed `go test ./internal/auth/... -run 'Test.*LookupFailure'`; inject the proposed fake `MembershipResolver`/DAO seam, call `Projects/Get`, assert `Unavailable`, recover it, and retry | Proposed recoverable lookup seam | Mocked resolver failure plus real evaluator |
| TC-FR5-03 | IC-2 | Component integration / Story 1.01 [DEV] | Membership uniqueness: `fulfillment-service/internal/servers` | From cwd `fulfillment-service`, proposed `ginkgo run --focus "duplicate membership" internal/servers`; create `tenant-a/alpha/user-a` membership, attempt a second one, then query both membership and subject rows | Proposed PostgreSQL transaction fixture | Real PostgreSQL and server transaction |
| TC-FR6-01 | IC-2, IC-3 | E2E / Story 3.03 [QE] | Claim independence: proposed `tests/e2e/projects/test_project_membership_e2e.py` | From repository root, run `uv run pytest tests/e2e/projects/test_project_membership_e2e.py`; use proposed `jwt_grpc_tenant1_admin` plus `jwt_grpc_tenant1`, `jwt_grpc_tenant2`, and project lifecycle fixtures; parameterize claims and database states for `tenant-a/alpha` and `alpha.child` | Deployed Kind, Keycloak, PostgreSQL, JWT fixtures, active/revoked memberships, proposed admin-token fixture, `OSAC_KEYCLOAK_URL`, `OSAC_KEYCLOAK_ADMIN_PASSWORD`, and `OSAC_JWT_PASSWORD` | Real token validation, PostgreSQL, and API; claims are real token inputs |
| TC-FR7-01 | IC-4 | Component integration / Story 3.01 [DEV] | Proposed `fulfillment-service/it/it_project_group_cutover_test.go` | From cwd `fulfillment-service`, proposed `ginkgo run --focus "project group cutover" ./it/it_project_group_cutover_test.go`; use the controller-enabled setup below, enable admin events, snapshot events, create/delete project, then query post-snapshot `/groups` events and assert zero | Disposable Kind, current images/manifests, deployed PostgreSQL and project controller, passed pre-cutover matrix, proposed Keycloak audit configuration | Real deployed Fulfillment/PostgreSQL/controller; proposed Keycloak audit capture; no provider |
| TC-FR7-02 | IC-5 | E2E / Story 3.03 [QE] | UI/CLI cutover gate: deployed UI and CLI | Browser cwd: N/A because this is a manual deployed-browser journey. Open project `alpha`, submit `VIEWER`, and record request/response/status and project filter for create/list/update/delete. CLI cwd `fulfillment-service`: run proposed `osac create -f membership.yaml`, `osac get projectmemberships`, `osac get projectmemberships <id> -o yaml`, `osac edit projectmembership <id>`, and `osac delete projectmemberships <id>` with no project-group claim; compare with public API results | Deployed Kind with current UI, API, and CLI images; UI login as Tenant Admin; CLI login as Tenant Admin and Tenant User; `FULFILLMENT_API_URL`, `OSAC_JWT_PASSWORD`, and no project-group claim; cutover remains gated | Real UI/API/CLI; proposed CLI procedure |
| TC-FR7-03 | IC-4 | Component integration / Story 3.01 [DEV] | Proposed `fulfillment-service/it/it_project_recovery_test.go` | From cwd `fulfillment-service`, proposed `ginkgo run --focus "project deletion recovery" ./it/it_project_recovery_test.go`; use the controller-enabled setup below, delete `tenant-a/alpha`, interrupt the named project-controller pod, wait for replacement, then poll `ProjectMemberships/List` and `Projects/Get` | Disposable Kind, current images/manifests, synchronization enabled, controller Deployment | Real deployed Fulfillment/PostgreSQL/Kubernetes; no provider |
| TC-FR7-04 | IC-2, IC-3 | Component integration / Story 1.01 [DEV] | Proposed `fulfillment-service/it/it_events_watch_membership_test.go`, deployed Fulfillment `SUITE=fulfillment` | From repository root, proposed installer command; Tenant Admin `admin-a` grants `user-a` `MEMBER`; open `Events/Watch` for `alpha` with `user-a` token; revoke with `admin-a`, create a project event, and assert stream termination | Disposable Kind, two replicas, proposed admin/user fixtures, event fixture | Real PostgreSQL, API, and stream; proposed event generator |

The matrix is a planning contract: implementation must replace each `Proposed`
procedure with the repository's accepted harness invocation and record the
resulting execution status and owner ticket in release evidence.

TC-FR4-01, TC-FR7-01, and TC-FR7-03 use a proposed controller-enabled setup,
not `SUITE=fulfillment`, whose values set `service.controller.sync=false`.
From the repository root, run
`make -C osac-installer install-infra PLATFORM=kind PROFILE=dev NS=osac`, then
`make -C osac-installer install-osac PLATFORM=kind PROFILE=dev NS=osac EXTRA_HELM_ARGS="--set service.controller.sync=true"`.
Verify the project-controller Deployment is ready. Run each proposed test from
`fulfillment-service` and record the controller pod name. This path is proposed
until the installer owner confirms the image and controller prerequisites.
No follow-up Jira issue or owner is assigned for this proposed harness path.

For every deployed component-integration row, use a disposable Kind
environment populated with current images and manifests. The installer command
deploys PostgreSQL and one gRPC server. Before TC-FR2-01/02/03, run
`kubectl -n osac scale deployment fulfillment-grpc-server --replicas=2` and
`kubectl -n osac rollout status deployment/fulfillment-grpc-server`. Assert
`status.readyReplicas=2`. The proposed `dialFulfillmentPod` helper runs
`kubectl -n osac get pods -l app=fulfillment-grpc-server -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.podIP}{"\n"}{end}'`,
then runs `kubectl -n osac port-forward pod/<pod-name> 18001:8001` and
`kubectl -n osac port-forward pod/<pod-name> 18002:8001` for the two pods. It loads the
deployed CA, client certificate, and key from the Fulfillment TLS secret, dials
`127.0.0.1:<local-port>` with gRPC TLS, and records the pod name. Each case
passes only when the same operation succeeds through both forwarded ports.
Run all three cases from `fulfillment-service` with proposed command
`ginkgo run --focus "project membership replica" ./it/it_project_membership_replicas_test.go`.
The command is shared execution evidence for TC-FR2-01, TC-FR2-02, and
TC-FR2-03; each row retains its own operation assertions.

## Unit Coverage Matrix

These are unit-level evidence slices of the 18 behavioral cases, not additional
test cases. Unit evidence belongs to [DEV] stories under the shared ownership
rule. Story 2.03 [UI] supplies the UI change; Story 2.01 [DEV] owns this unit
evidence.

| Behavioral cases | ICs | Tier / owner | Proposed suite and command | Inputs / assertions | Status / unresolved item |
|---|---|---|---|---|---|
| TC-FR3-01 | IC-1, IC-2 | Unit / Story 1.03 [DEV] | `fulfillment-service/internal/auth/authorization_evaluator_test.go` and proposed `proto/private/osac/private/v1/project_membership_type_test.go`; proposed `go test ./internal/auth/... ./internal/servers/...`; cwd `fulfillment-service` (proto mapping from repo root) | Send gRPC `ProjectMemberships/Create` with `MEMBER` and `VIEWER`, inspect numeric value 1, and assert REST/JSON emits `MEMBER` | Planned; proposed files and command are implementation deliverables |
| TC-FR5-01 | IC-2, IC-6 | Unit / Story 1.01 [DEV] | `fulfillment-service/internal/auth/*_test.go`; proposed `go test ./internal/auth/...`; cwd `fulfillment-service` | Missing row produces `PermissionDenied` and no subject/data access | Planned; no unresolved owner |
| TC-FR5-02 | IC-6 | Unit / Story 1.01 [DEV] | `fulfillment-service/internal/auth/*_test.go`; proposed `go test ./internal/auth/...`; cwd `fulfillment-service` | Inject a fake `MembershipResolver`/DAO lookup that returns a database error; assert `Unavailable` and fail-closed result | Planned; fake resolver, real evaluator |
| TC-FR4-02 | IC-2 | Unit / Story 1.01 [DEV] | `fulfillment-service/internal/auth/*_test.go`; proposed `go test ./internal/auth/...`; cwd `fulfillment-service` | Tenant and named-role scope for Manager, Tenant Admin, and Cloud Provider Admin; parent Manager membership CRUD allowed, descendant membership CRUD denied | Planned; no unresolved owner |
| TC-FR1-02, TC-FR7-02 | IC-5 | Unit / Story 2.01 [DEV] | Proposed `osac-ui/libs/ui-components/src/components/ProjectMembership/ProjectMembershipTable.test.tsx`; `pnpm --filter @osac/app-frontend run test ProjectMembershipTable.test.tsx`; cwd `osac-ui` | Use `createMockConnectTransport` through `ApiProvider` to return legacy `VIEWER`; assert normalization/display as `MEMBER` while preserving the project filter | Planned; mocked Connect transport, no live API |

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-FR1-01 | Public and REST consumers use stored membership | IC-2, IC-3 | critical |
| TC-FR1-02 | UI and CLI retain existing membership workflows | IC-5 | high |
| TC-FR1-03 | Member sees descendant projects and resources | IC-2, IC-3 | critical |
| TC-FR2-01 | Grant takes effect with the same token | IC-2, IC-3 | critical |
| TC-FR2-02 | Role change takes effect with the same token | IC-2 | critical |
| TC-FR2-03 | Revocation denies access while deletion is pending | IC-2, IC-3 | critical |
| TC-FR2-04 | Visibility query uses migration 180 index at scale | IC-2, IC-3 | high |
| TC-FR3-01 | MEMBER and VIEWER alias preserve member permissions | IC-1, IC-2 | critical |
| TC-FR4-01 | Creator receives manager access | IC-2, IC-4 | high |
| TC-FR4-02 | Manager, Tenant Admin, and Cloud Provider Admin permissions remain distinct | IC-2 | critical |
| TC-FR5-01 | Missing membership fails closed | IC-2, IC-6 | high |
| TC-FR5-02 | Lookup failure returns retryable Unavailable | IC-6 | high |
| TC-FR5-03 | Duplicate membership rejects atomically | IC-2 | high |
| TC-FR6-01 | Stale and absent claims do not change database access | IC-2, IC-3 | critical |
| TC-FR7-01 | Project lifecycle works without project groups | IC-4 | high |
| TC-FR7-02 | Generic CLI and UI work without project claims | IC-5 | high |
| TC-FR7-03 | Project deletion recovers after controller restart | IC-4 | high |
| TC-FR7-04 | Open event stream loses access after membership revocation | IC-2, IC-3 | critical |

## Test Cases

### FR-1: All supported consumers use authoritative membership state

##### Shared Preconditions

- Deploy the Fulfillment service with PostgreSQL and two service replicas.
- Create tenant `tenant-a`, parent project `alpha`, child project `alpha.child`,
  user `user-a`, and resource `resource-a` through the supported APIs.

#### TC-FR1-01: Public and REST consumers use stored membership

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3 | critical | automated |

**Steps:** 1. Using proposed Tenant Admin token `admin-a`, call public `ProjectMemberships/Create` for `tenant-a/alpha/user-a` with `MEMBER`. 2. Using tenant-user token `user-a`, call `Projects/Get` for `alpha` and `alpha.child`, and `resource-a` `Get` through gRPC. 3. Repeat with REST GET paths and the project filter.
**Expected:** Each permitted gRPC and REST call returns `OK`, `metadata.tenant=tenant-a`, the requested project name, and `resource-a` where applicable. The parent membership permits the child project and resource without a project-group claim.

#### TC-FR1-02: UI and CLI retain existing membership workflows

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | high | manual |

##### Steps

1. Open the deployed UI in a browser, select a fixed project ID, and open its
   ProjectMembership panel.
2. Submit a membership with legacy `spec.role=VIEWER`. Record the request
   payload, displayed role, returned role, and `metadata.project` filter. The UI
   must display the canonical `MEMBER` role.
3. Create, update, list, and delete a membership.
4. From cwd `fulfillment-service`, run proposed `osac create -f membership.yaml`,
   `osac get projectmemberships`, `osac get projectmemberships <id> -o yaml`,
   `osac edit projectmembership <id>`, and `osac delete projectmemberships <id>`.
5. Read each result through the public API and compare the project-scoped list
   with the selected project.

##### Expected Results

- Existing routes, payloads, filters, and the listed CLI commands complete without format changes.
- The public API shows each committed create, update, and delete result.
- The UI list contains only memberships for the selected project; no unrelated
  project membership is displayed.

#### TC-FR1-03: Member sees descendant projects and resources

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3 | critical | automated |

**Steps:** Using Tenant Admin token `admin-a`, create a `MEMBER` row for
`user-a` on `tenant-a/alpha`, create child `alpha.child`, and create
`resource-a`. Using unchanged tenant-user token `user-a`, call `Projects/List`,
`Projects/Get(alpha.child)`, and `resource-a` `Get/List`.
**Expected:** The parent and child appear in visibility results. Child project
and resource calls return `OK`; a sibling project is omitted and returns
`PermissionDenied` on direct access.

### FR-2: Changes converge without token refresh

##### Shared Preconditions

- Use one valid token for a tenant user throughout each case.
- Use the two-pod target procedure in the execution matrix. Record each pod name.

#### TC-FR2-01: Grant takes effect with the same token

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3 | critical | automated |

**Steps:** 1. Using Tenant Admin token `admin-a`, call `ProjectMemberships/Create` with `MEMBER`. 2. Use unchanged tenant-user token `user-a` to call `Projects/List`, `Projects/Get`, and the resource `List`/`Get` through replica A and replica B.
**Expected:** After the membership commit, each replica returns `OK`, includes the project in list results, and returns the expected resource metadata.

#### TC-FR2-02: Role change takes effect with the same token

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

**Steps:** 1. Using Tenant Admin token `admin-a`, call `ProjectMemberships/Update` to change `user-a` from `MEMBER` to `MANAGER`. 2. Use unchanged tenant-user token `user-a` to call `Projects/Update` through both replicas.
**Expected:** Each update returns `OK` after the membership commit, with the updated project resource version and no reauthentication.

#### TC-FR2-03: Revocation denies access while deletion is pending

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3 | critical | automated |

**Steps:** 1. With the active membership, use unchanged tenant-user token `user-a` to call project/resource `Get` and `List` through both replicas. 2. Using Tenant Admin token `admin-a`, call `ProjectMemberships/Delete` for `user-a` and retain its finalizer so `deletion_timestamp` remains set. 3. Wait for the revoke transaction to commit and confirm the row is still deletion-pending. 4. Use the same `user-a` token to repeat project/resource `Get` and `List` through both replicas.
**Expected:** Active-row calls return `OK` and include the project. After revoke commit, each `Get` returns `PermissionDenied` without a response object, and each `List` omits the project and resources, even if a stale subject row remains. The assertion occurs before finalizer cleanup.

#### TC-FR2-04: Visibility query uses migration 180 index at scale

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3 | high | automated |

**Steps:** Seed 100,000 membership rows for `tenant-a` using the PostgreSQL
scale fixture. Run the visibility query for `user-a` with
`EXPLAIN (ANALYZE, BUFFERS)`.
**Expected:** The plan uses migration 180's
`project_membership_subjects_by_user_project` index. It returns the correct
projects.

### FR-3: MEMBER and VIEWER compatibility preserve role behavior

#### TC-FR3-01: MEMBER and VIEWER alias preserve member permissions (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1, IC-2 | critical | automated |

##### Steps

1. Create a membership with `{role}`.
2. Create, read, and delete a resource. Replace SecurityGroup rules with
   `Update`. Attempt `Update` on Subnet, VirtualNetwork, ExternalIP, and
   NATGateway.
3. Attempt project and membership administration.

##### Expected Results

| Role input | Expected result |
|---|---|
| `MEMBER` | Supported resource operations succeed. SecurityGroup rule replacement succeeds. Networking Update returns gRPC `Unimplemented` (REST 501). Project and membership administration returns `PermissionDenied`. |
| `VIEWER` | The request is accepted as `MEMBER` with the same results. |

For both inputs, binary responses carry numeric enum value 1 and protobuf-JSON
and REST responses use the canonical `MEMBER` name. This is the expected alias
serialization contract for legacy clients.

### FR-4: Manager, creator, and Tenant Admin permissions remain distinct

#### TC-FR4-01: Creator receives manager access

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-4 | high | automated |

**Steps:** 1. Create a project as a regular tenant user. 2. Poll `Projects/Get` until activation. 3. Use the creator's unchanged token to call `Projects/Update` and membership Create/Delete. 4. In a second run, install a proposed test-only PostgreSQL trigger on `project_membership_subjects` that raises `P0001` for the creator's insert. 5. Create another project and assert the membership write fails. 6. Remove the trigger, retry reconciliation, and query membership and subject rows.
**Expected:** The successful project activates only after a `MANAGER` membership commit, and the creator's calls return `OK`. During injection, activation remains pending, `Projects/Get` returns gRPC `PermissionDenied` (REST 403), and no partial membership exists. After recovery, one `MANAGER` row and one subject row exist, and the creator's project and membership calls return `OK`.

#### TC-FR4-02: Manager, Tenant Admin, and Cloud Provider Admin permissions remain distinct

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

##### Steps

1. Using Tenant Admin token `admin-a`, create child `alpha.child` and its
   resource. Give `user-a` a `MANAGER` row on `tenant-a/alpha`. Confirm it can
   administer `alpha` and can `Projects/Get` and access resources in
   `alpha.child`, but child project Create/Update/Delete is denied. Confirm
   membership `Create/Get/Update/Delete` is allowed for `tenant-a/alpha`, but
   membership CRUD for `alpha.child` is denied.
2. Confirm a Tenant Admin can list, read, update, and delete projects in the home tenant without membership.
3. Confirm a Cloud Provider Admin request uses its existing named-role permission and tenant scope.
4. Attempt each operation in a different tenant without a named role that grants cross-tenant access.

##### Expected Results

- Managers receive `OK` for project Create/Get/Update/Delete on their exact
  project and descendant Get/resource access only.
- Inherited Manager project Create/Update/Delete returns gRPC `PermissionDenied`
  (REST 403) with no payload.
- The inherited Manager request for `ProjectMemberships/Create` on
  `alpha.child` returns gRPC `PermissionDenied` (REST 403) with no payload.
- Tenant Admins receive full home-tenant project access without membership.
- Cloud Provider Admin access is limited to the tenant and operations granted by existing named roles; project membership and claims do not broaden it.
- Cross-tenant gRPC operations return `PermissionDenied` with no project or membership object; REST-transcoded operations return HTTP 403 with no project or membership payload.

### FR-5: Membership failures fail closed

#### TC-FR5-01: Missing membership fails closed

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-6 | high | automated |

**Steps:** 1. Using Tenant Admin token `admin-a`, remove `user-a`'s membership
from `tenant-a/alpha`. 2. Using unchanged tenant-user token `user-a`, call
`Projects/Get` with `{id: "alpha"}`.
**Expected:** The RPC returns `PermissionDenied` and no project object.

#### TC-FR5-02: Lookup failure returns retryable Unavailable

| Interface Change | Priority | Automation |
|---|---|---|
| IC-6 | high | automated |

**Steps:** 1. Make the injected `MembershipResolver` return a database error.
2. Call `Projects/Get` with `{id: "alpha"}`.
**Expected:** The RPC returns `Unavailable` and no project object. Restore the
resolver and retry the same request. It returns `OK` after recovery.

#### TC-FR5-03: Duplicate membership rejects atomically

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

**Steps:** Create membership `m1` for `tenant-a/alpha/user-a`. Attempt a second
membership `m2` for the same composite key. Query the membership and subject
rows in the same test database after the failed request.
**Expected:** The second request returns gRPC `AlreadyExists` (REST 409) with
no object payload. `m2` and its subject row do not exist; `m1` and its original
subject row remain intact.

### FR-6: Project claims do not affect database authorization

#### TC-FR6-01: Stale and absent claims do not change database access (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3 | critical | automated |

**Steps:** 1. Create `tenant-a/alpha` and `alpha.child`. Use the proposed `issueProjectToken` fixture to call `POST /realms/<realm>/protocol/openid-connect/token` with the normal project-group mapper before granting `user-a` membership; retain this stale-omitted token. 2. Grant `MEMBER`, issue and retain a normal token containing `alpha`, revoke the row; retain this stale-included token. 3. With an active `MEMBER` row, issue a token using the proposed client scope that omits `project-groups`; retain this no-project-claim token. 4. For each table row, use the retained token, issue the listed RPCs, and repeat through both replicas using the same token.
**Expected Results:**

| Claim state | Database membership state | Exact requests and assertions |
|---|---|---|
| Stale claim omits the project | Active `MEMBER` row on `alpha` | `Projects/Get{id:"alpha"}` and `Projects/List{}` return gRPC `OK`; Get returns `alpha`, and List includes `alpha` and `alpha.child`. |
| Stale claim includes a revoked project | No row after revocation | `Projects/Get{id:"alpha"}` returns `PermissionDenied`; `Projects/List{}` returns `OK` and omits `alpha` and `alpha.child`. |
| No project claim | Active `MEMBER` row on `alpha` | `Projects/Get{id:"alpha"}` and `Projects/List{}` return `OK`; Get returns `alpha`, and List includes `alpha` and `alpha.child`. |
| No project claim | Active `MEMBER` row on `alpha`; target `alpha.child` | `Projects/Get{id:"alpha.child"}` and `Projects/List{}` return `OK`; Get returns `alpha.child`, and List includes the descendant. |

### FR-7: Project-group synchronization can be retired after validation

#### TC-FR7-01: Project lifecycle works without project groups

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

**Steps:** 1. Run the first 17 cases in the disposable validation deployment with `dual` active. 2. With a proposed Keycloak admin token, `POST /admin/realms/<realm>/events/config` with `adminEventsEnabled=true`, `adminEventsDetailsEnabled=true`, and `eventsListeners=["jboss-logging"]`. 3. Snapshot the current admin-event timestamp and event IDs. 4. Change the validation deployment to `database`. 5. Create a project and poll `Projects/Get` until active. 6. Call `Projects/Delete`, then poll `Projects/Get` and `ProjectMemberships/List`. 7. Query only admin events created after the snapshot with `resourcePath=groups`. 8. Restore the prior event configuration during cleanup.
**Expected:** The creator receives manager membership, project operations use database state, no post-snapshot `/groups` writes exist, memberships are removed, and project `Get` reaches `NotFound`.

#### TC-FR7-02: Generic CLI and UI work after claim retirement

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | high | manual |

##### Steps

1. With the cutover still gated, submit `spec.role=VIEWER` in the deployed UI
   and record the project filter, request payload, displayed role, and returned
   object. The UI must display `MEMBER`.
2. From cwd `fulfillment-service`, run the proposed `osac create`, `osac get`,
   `osac edit`, and `osac delete` commands for the same membership with a token
   that has no project group.
3. Compare UI/CLI results with `ProjectMemberships/Get` through the public API.

##### Expected Results

- Both journeys create, update, list, and delete memberships using the existing request formats.
- Neither journey requires project-group claims; record HTTP/gRPC status, returned role name, metadata project filter, and the evidence owner for the pre-retirement cutover gate.

#### TC-FR7-03: Membership deletion and project deletion recover after restart

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

##### Steps

1. Call `Projects/Delete` for `tenant-a/alpha` and wait for the project to
   report `Deleting`. Delete the named project-controller pod with
   `kubectl -n osac delete pod <project-controller-pod>` to interrupt
   reconciliation.
2. Wait for the controller Deployment to create a replacement pod, then poll
   the public API for the recovery assertions.

##### Expected Results

- The project remains unavailable to deleted members during cleanup.
- `ProjectMemberships/List` returns an empty result for the project after
  cleanup completes, and `Projects/Get` returns gRPC `NotFound` (REST 404).

#### TC-FR7-04: Open event stream loses access after membership revocation

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-3 | critical | automated |

**Steps:** Using Tenant Admin token `admin-a`, grant `user-a` `MEMBER` on
`tenant-a/alpha`. Open `Events/Watch` for `alpha` with `user-a`'s token and
confirm one pre-revocation event. Revoke the membership with `admin-a`. Create
another event and continue reading the open stream.
**Expected:** The stream emits no post-revocation event and closes with gRPC
`PermissionDenied` (REST-equivalent stream error). A Tenant Admin stream remains
authorized within the tenant. The test uses database membership only.

## Gaps

### Requirement Coverage Gaps

All seven PRD behavior groups have test cases.

### Interface Change Coverage Gaps

All six interface changes are exercised by test cases.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 18 |
| Critical | 9 |
| High | 9 |
| Medium | 0 |
| Low | 0 |
| Automated | 16 |
| Manual | 2 |
| Requirements with test cases | 7 / 7 |
| Interface changes with test cases | 6 / 6 |
