# Clarification Log — OSAC-8685

## Status

- Rounds completed: 1
- Open gaps: 0
- Exit criteria met: Yes

## Round 1 — Scope, compatibility, and failure behavior

### R1.Q1: Supported project-membership consumers

Which existing project-scoped workflows must use database-backed membership before project-specific Keycloak synchronization and claim dependencies can be retired? This includes determining whether existing UI and CLI request formats must continue working unchanged.

#### Answer

Repository research identified the following consumers of project-membership state:

- Fulfillment’s public Project and ProjectMembership API/REST workflows.
- Fulfillment’s project visibility and resource filtering.
- Project-scoped authorization.
- Project creation and deletion controller workflows.
- Membership change and deletion reconciliation.
- The web UI’s project-membership list, create, update, and delete workflows.
- The generic CLI resource operations for project memberships; no dedicated project-membership CLI command was found.

All currently supported consumers must use Fulfillment’s authoritative membership state. Existing UI and CLI request formats must continue to work unchanged; the compatibility change is that authorization and visibility no longer depend on stale Keycloak project-group claims.

#### Impact

The PRD must cover the public API/REST, UI, generic CLI, controllers, visibility/filtering, and authorization behavior as one migration scope. It must also define compatibility in terms of preserving existing client request formats and workflows while changing the source used for membership decisions.

#### Decision (D1)

All currently supported project-membership consumers must use Fulfillment’s authoritative membership state, while existing UI and CLI request formats continue to work unchanged.

---

### R1.Q2: Member and manager permissions

What exact access behavior must remain unchanged for project viewers, project managers, tenant administrators, and other administrative users? Should the current viewer/manager role definitions be preserved exactly?

#### Answer

During this migration, rename the project `VIEWER` role to `MEMBER` to make its purpose clearer. A project member can see the project itself, all resources in the project, and sub-projects, and can perform full CRUD operations on resources in the project. A project member cannot manage the project or manage project memberships. A project manager has the same permissions as a member and can additionally perform full CRUD operations on project memberships for their project and on the project itself. Tenant administrators have full visibility and management of projects and resources within their tenants.

#### Impact

The PRD must describe `MEMBER` as a resource-use role rather than a read-only role. The migration changes the existing viewer capability definition, including its name, resource visibility, sub-project visibility, and resource create/read/update/delete permissions. `MANAGER` includes all member permissions plus project and project-membership administration for the manager’s project. Tenant administrators retain full visibility and management across projects and resources in their tenants.

#### Decision (D2)

Rename `VIEWER` to `MEMBER`. Members can see the project, its resources, and sub-projects and have full CRUD over resources in the project, but cannot manage the project or project memberships. Managers have all member permissions and can additionally CRUD the project and its project memberships. Tenant administrators have full visibility and management of projects and resources within their tenants.

---

### R1.Q3: Upgrade and cutover conflicts

During upgrade, if existing Keycloak membership data conflicts with the Fulfillment database, which membership state should win, and how should operators review or recover from the conflict?

#### Answer

An upgrade path is not available when this feature is delivered, so upgrade conflict handling and upgrade recovery do not need to be addressed by this feature.

#### Impact

The PRD does not need to define an upgrade migration, conflict-precedence rule, or upgrade recovery workflow. This explicitly supersedes the source issue’s Definition of Done item requiring an upgrade and cutover path; the feature must still address the runtime migration away from Keycloak-backed project membership for the identified consumers.

#### Decision (D3)

Upgrade and upgrade-conflict handling are not part of this feature because an upgrade path is unavailable when the feature is delivered.

---

### R1.Q5: Completion evidence

What evidence is required before project-specific Keycloak synchronization and claim dependencies are considered retired?

#### Answer

Successful validation of all identified consumers is sufficient.

#### Impact

The PRD must define completion evidence as successful validation of the identified API/REST, UI, generic CLI, controller, visibility/filtering, and authorization consumers.

#### Decision (D4)

Retirement is considered validated when all identified consumers have been successfully validated.

---

### R1.Q4: Membership lookup failure behavior

When authoritative membership cannot be resolved, what should the user observe—for example, a denied request with a retryable error—or is fail-closed denial sufficient?

#### Answer

The outcome depends on why membership cannot be resolved. Tenant administrators authorized under D2 and FR-5 do not require project membership for access within their own tenant. For requests from users whose access requires project membership, if the authoritative membership does not exist, deny access as a normal fail-closed authorization result. If a temporary service or dependency outage prevents membership resolution for such a request, deny access for safety but return a retryable error so the client or operator knows the request may succeed after retrying.

#### Impact

The PRD must distinguish tenant-administrator access that does not require project membership from requests whose access requires membership. For the latter requests, a definitive lack of membership denies access, while only transient resolution failures are retryable and must be surfaced as temporary errors.

#### Decision (D5)

For requests whose access requires project membership, missing authoritative membership produces a fail-closed authorization denial. Temporary failures while resolving authoritative membership produce a retryable error while still denying access. Tenant administrators authorized under D2 and FR-5 retain access within their own tenant without project membership.

---

## Remaining Gaps

None.
