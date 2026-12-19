---
title: project-memberships
authors:
  - CrystalChun
creation-date: 2026-12-14
last-updated: 2026-12-14
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8685
prd: "prd.md"
see-also: []
---

# Migrate Project Memberships to the Fulfillment Service Database

Fulfillment evaluates project authorization and visibility from PostgreSQL
project-membership rows. The authorization interceptor loads membership role
data with the request target and combines it with named-role permissions and
tenant scope. Project and membership controllers stop using Keycloak project
groups as project decision state while preserving Keycloak authentication and
tenant identity. Existing APIs and client request formats remain, with
`VIEWER` accepted as a `MEMBER` alias during transition.

## High-Level Design

The authentication interceptor validates the token, extracts user and tenant,
and reads target and membership in one database transaction. The evaluator uses
stored membership, never group claims. DAO visibility uses the same table and
the `(tenant, project, user)` and `(tenant, user, project)` access paths.

```mermaid
flowchart LR
  T[Valid Keycloak token] --> I[Auth interceptor]
  I --> D[(PostgreSQL memberships)]
  I --> E[Role evaluator]
  D --> E
  E --> S[Public/private API]
  D --> V[DAO visibility filter]
  V --> S
  C[Project controllers] --> D
```

Keycloak remains the authentication boundary. PostgreSQL is authoritative for
project relationships and filtering. Controllers write creator and membership
objects. Group synchronization is removed only after the consumer gate.

The rollout has two modes. `dual` is the default and keeps project-group
synchronization running while authorization reads PostgreSQL. After the
consumer gate passes, set `database`, which keeps the PostgreSQL path and stops
new group synchronization. A failed gate leaves `dual` enabled.

### Database contract

The authoritative tables are `project_memberships` and
`project_membership_subjects`. The former has generic columns `id`, `name`,
`tenant`, `project` (`ltree`), `data` (JSONB), `version`, creator, timestamps,
finalizers, labels, and annotations. Role is `data.spec.role`. Users are
`data.spec.users[]`. Archived and deletion-pending rows are not authorization sources.
`project_membership_subjects` has `tenant text`, `project text`, `user text`,
and `membership text` (foreign key to `project_memberships.id` with cascade).
Its primary key is `(tenant, project, user)`, enforcing one effective
membership per user and project. Add visibility index
`project_membership_subjects_by_user_project (tenant, user, project)` in new
migration 180. The primary key remains the direct authorization lookup for
`(tenant, project, user)`.
For target `p`, the resolver joins subjects to memberships and requires `tenant=$tenant AND user=$user AND project::ltree @> p::ltree AND m.deletion_timestamp = 'epoch'`. The stored project is an ancestor.
Tenant equality is mandatory. Visibility uses the same active-row join. Migration 180 adds a GiST expression index on `project::ltree`; btree serves tenant/user lists.

Migration 67 establishes tables. Migration 69 adds the project column.
Migrations 79 and 80 evolve materialization to the current project column and `users[]`. New 180 adds both indexes.
It verifies them with `EXPLAIN` for tenant/user/project. The row-level trigger `materialize_project_membership_subjects` replaces subject rows and rejects duplicates.
The membership DAO owns the transaction. Trigger failure rolls back the write. Authorization reads committed rows.
### Definitions

Membership is a tenant, project, user, and role relationship. `MEMBER` (formerly
`VIEWER`) grants supported resource operations. `MANAGER` also manages the project and members
on its assigned project. Inherited `MANAGER` access permits descendant resource
access, but not descendant project or membership administration.
Committed PostgreSQL data is authoritative.

### Guard Rails

1. Authorization reads committed, non-deletion-pending PostgreSQL state for every project-scoped request. It does not cache membership or use project claims.
2. A missing membership denies access. A lookup failure returns retryable `Unavailable` and never grants access.
3. Tenant-admin access still requires the existing tenant and named-role checks but does not require project membership within that tenant.
4. The `(tenant, project, user)` database key remains unique, so one user has one effective membership per project.
5. Membership writes and materialized subject rows commit atomically through the database trigger.
6. Project creation creates the creator's `MANAGER` membership before project access becomes active.
7. Project deletion removes membership objects before removing the project finalizer. Retries remain idempotent.
8. Cloud Provider Admin access continues to use existing named-role permissions and tenant scope. Project memberships and claims never broaden it.
9. A membership on `alpha` grants access and visibility to `alpha.child` and deeper descendants through the hierarchy rules.
10. A `MANAGER` on `alpha` may administer memberships on `alpha` only. It may not administer memberships on `alpha.child` or other descendants.
11. `Events.Watch` rechecks committed membership before each event. Revocation closes the stream with `PermissionDenied` and emits no later event.
## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 ProjectMembership protobuf enum | Add `MEMBER` at value 1 and retain `VIEWER` as an alias. Regenerate public protos and bindings. | Existing callers and Tenant Admins retain membership API access. |
| IC-2/3 Projects | Resolve membership for `List`/`Get` and project discovery. | `MEMBER`: List/Get. Exact-project `MANAGER`: full Projects CRUD. Inherited `MANAGER`: List/Get only. |
| IC-2 ProjectMemberships | Resolve membership for membership `List`/`Get`/`Create`/`Update`/`Delete`. | Exact-project `MANAGER`: full membership CRUD. Inherited `MANAGER`: denied for descendant memberships. `MEMBER`: denied. |
| IC-2/3 ComputeInstances | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Update/Delete. |
| IC-2/3 SecurityGroups | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Update/Delete. |
| IC-2/3 Subnets | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Delete. Update is `Unimplemented`; the spec is immutable. |
| IC-2/3 VirtualNetworks | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Delete. Update is `Unimplemented`; the spec is immutable. |
| IC-2/3 ExternalIPs | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Delete. Update is `Unimplemented`; the spec is immutable. |
| IC-2/3 NATGateways | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Delete. Update is `Unimplemented`; the spec is immutable. |
| IC-2/3 StorageBackends | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Update/Delete. |
| IC-2/3 Hubs | Apply the common resolver to all resource methods. | `MEMBER` and `MANAGER`: List/Get/Create/Update/Delete. |
| IC-2/3 Events.Watch | Recheck PostgreSQL membership before each project event. Close a revoked stream. | `MEMBER` and `MANAGER`: events for visible projects. Revoked users: `PermissionDenied`. |
| IC-4 Project lifecycle controllers | Create the creator membership and honor `dual`/`database` synchronization mode. | Controllers use their existing identity. User permissions remain API-controlled. |
| IC-5 UI and generic CLI workflows | Preserve existing payloads, routes, filters, and generic resource commands. | Existing caller permissions apply. |
| IC-6 Authorization errors | Return `PermissionDenied` for absent membership and `Unavailable` for membership lookup failure. | No caller receives access during a lookup failure. |
These rows are the complete project-scoped public gRPC and REST boundary.
Catalog, tenant, identity, capabilities, versions, health, and JWK services
keep their existing authorization because they are not project-scoped.
For every project-scoped row, Tenant Admin has full access within the home tenant without membership. Cloud Provider Admin remains limited to existing named-role permissions within its tenant.
The editable private proto uses this exact enum contract before ordered generation of public protos and bindings:

```proto
enum ProjectMembershipRole {
  option allow_alias = true;

  PROJECT_MEMBERSHIP_ROLE_UNSPECIFIED = 0;
  PROJECT_MEMBERSHIP_ROLE_MEMBER = 1;
  PROJECT_MEMBERSHIP_ROLE_VIEWER = 1 [deprecated = true];
  PROJECT_MEMBERSHIP_ROLE_MANAGER = 2;
}
```
`MEMBER` is declared first. It is the canonical protobuf-JSON/REST name.
`VIEWER` remains an accepted value-1 request alias. Binary clients use 1.
Roll out regenerated private/public Go bindings first. Update `osac-ui/libs/types`, `ProjectMembership/utils.ts`, and `CreatePage/values.ts`.
Update the generic CLI from public descriptors. Emit canonical `MEMBER` only after consumers pass the gate. Keep `dual` and groups until then.

## Observability

Add Prometheus counters
`fulfillment_authorization_membership_decisions_total` (`result`, `role`) and
`fulfillment_authorization_membership_lookup_failures_total` (`method`, `role`).
Alert when
`increase(fulfillment_authorization_membership_lookup_failures_total[5m]) > 0`
with `for: 5m`. The five-minute range is the increase window; the `for` value
requires that condition to remain true before alerting. It clears after five
minutes without a new failure. Log lookup
failures with tenant, project, method, and a redacted subject identifier. Do
not log tokens, group claims, or user credentials.
Bound labels are `result={allow,deny,lookup_error}`,
`role={member,manager,tenant_admin,cloud_provider_admin,none}`, and
`method={get,list,create,update,delete}`.
## Security

Token validation and tenant isolation remain. Claims cannot grant access.
Stored tenant/project metadata and named-role checks bound Cloud Provider Admin
requests. Membership cannot grant cross-tenant access. Public responses redact
private status fields.
## Technical risks and mitigations

| Risk | Mitigation |
|---|---|
| Stale subjects grant revoked access | Join active memberships using the epoch sentinel; test pending deletion. |
| Consumer rejects canonical `MEMBER` | Regenerate bindings and require the dual-mode consumer gate. |
| Visibility query degrades at scale | Use migration 180 indexes and verify the 100,000-row query plan. |
| Controller cutover regresses lifecycle | Validate with controller sync enabled; retain `dual` on failure. |
## Scale

Each project request adds one indexed lookup. The resolver uses the primary key
for `(tenant, project, user)`. Visibility uses migration 180's
`(tenant, user, project)` index. Assume 100,000 memberships per tenant and
verify an index scan. Database I/O is the first expected bottleneck.

## Upgrade and Compatibility

This is pre-release. There is no upgrade or rollback workflow. `MEMBER` is the
canonical name at value 1. `VIEWER` remains an accepted value-1 request alias.
## Deployment

The Helm value `service.projectAuthorizationMode` renders as `PROJECT_AUTHZ_MODE`. Fulfillment DEV deploys `dual`.
QE owns evidence. UI and CLI owners sign compatibility. The release owner approves the gate.
The dual-mode set is TC-FR1-01/02/03, TC-FR2-01/02/03/04, TC-FR3-01,
TC-FR4-01/02, TC-FR5-01/02/03, TC-FR6-01, and TC-FR7-02/03/04.
TC-FR7-01 is excluded until the database-mode cutover smoke. Run the set in a
disposable validation deployment, then switch to `database` and run TC-FR7-01.
Approve production only when all 18 unique cases pass across both phases. A
failure blocks the change; keep `dual` and open a defect.
### Persona workflow

Tenant Admins grant or revoke membership through UI, CLI, or API. Tenant Users
use Keycloak tokens for project access. Controllers create creator MANAGER rows.
Cloud Provider Admins retain named-role and tenant limits.
## Implementation

- **New:** A PostgreSQL-backed membership resolver in `fulfillment-service/internal/auth` and migration 180 indexes.
- **Changed:** Authorization and DAO filtering use membership rows. Reconcilers honor `dual` and `database` modes.
- **Changed:** Private proto role naming and generated public APIs change. Seeded permissions and test fixtures change.
- **Consumer ownership:** Proto owns contracts. Fulfillment owns auth, servers, controllers, and CLI. UI owns bindings and ProjectMembership components.
- The authorized UI binding process updates the pinned baseline before canonical responses.
- All consumers accept `MEMBER` and legacy `VIEWER` requests. Responses use canonical `MEMBER`.
- **Documentation:** Update public API and user guidance for `MEMBER` and `VIEWER`. Include REST and JSON examples.
- **Removed:** Project-specific group creation, user group reconciliation, and project-group deletion from the supported lifecycle.
### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| No membership row | Authorization denies the project operation. | Grant or restore membership through the existing API. | `PermissionDenied`. |
| PostgreSQL membership lookup fails | The request fails closed without evaluating project access. | Client retries after the database or service recovers. | Retryable `Unavailable`. |
| Membership write commits but controller work fails | Database authorization uses the committed membership. Controller reconciliation retries independently. | Reconcile resumes after restart. | Access follows the saved membership. Status shows controller failure when applicable. |
| Creator `MANAGER` membership cannot be written | Activation remains pending. The controller retries idempotently. | Restore database/service availability. Reconciliation retries. | The creator sees an inactive project. Administration remains denied. |
| Project deletion is interrupted | Membership deletion and finalizer processing retry. | Controller resumes idempotently. | Project remains deleting until cleanup finishes. |
## Validation Strategy

Unit tests cover role mapping, aliases, missing rows, lookup errors, tenant
boundaries, duplicate rollback, and claim independence. Integration tests cover
same-token changes, descendants, the index plan, and deletion retries. UI and
E2E cases are listed in `testplan.md`.
## Alternatives

- **Keep Keycloak claims:** Rejected because tokens retain stale project state.
- **Query Keycloak per request:** Rejected because it adds credentials, latency, and a second write authority.
- **Add OPA or Zanzibar:** Rejected because this migration does not require another authorization boundary.
## Tech debt management

| Exclusion or deferred item | Tracking | Reason |
|---|---|---|
| Existing named-role semantics | PRD / OSAC-8685 | This migration changes project membership only. |
| Upgrade and rollback workflow | Pre-release scope | No upgrade workflow is needed before release. |
| Cross-service consistency beyond committed reads | OSAC-8685 | The PRD does not require a global consistency protocol. |
| New authorization engine | OSAC-8685 | PostgreSQL in Fulfillment is sufficient for this scope. |
## Open questions

---

## Provenance

Authored: draft @ design 0.17.0 - 3bf4464 (dirty), workspace main @ a3031c16a
Final: revise @ design 0.18.0 - d3c21f0 (dirty), workspace release-0.5 @ f858b2f73 (232 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.18.0","ai_workflows":"d3c21f0 (dirty)","source_repo":"f858b2f73","source_repo_branch":"release-0.5","commits_behind_main":232,"commits_ahead_main":73,"main_ref":"main","phases":["draft","respond","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
