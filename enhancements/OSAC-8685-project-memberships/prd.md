# Migrate Project Memberships to the Fulfillment Service Database

| Field       | Value   |
|-------------|---------|
| Author(s)   | CrystalChun |
| Jira        | https://redhat.atlassian.net/browse/OSAC-8685 |
| Date        | 2026-12-04 |

## 1. Problem Statement

Project access currently depends on project group information carried in the user’s authentication token. Because tokens remain valid after membership changes, newly granted users can remain blocked and revoked users can retain access until they sign in again. This affects tenant administrators and tenant users across the API, REST, UI, and CLI workflows. The result is stale authorization and visibility decisions, with a risk of access not matching the membership changes approved by an administrator.

## 2. Goals and Non-Goals

### 2.1 Goals

- Users see project access changes on the next project-scoped request after a membership grant or revocation is saved, without refreshing or signing in again.
- Users can access project resources and sub-projects according to their approved membership, while project and membership administration remains controlled.
- All identified project-membership consumers use the same authoritative membership state, and existing UI and CLI request formats continue to work.
- Tenant boundaries, named-role permissions, and administrative access remain enforced.

### 2.2 Non-Goals

- Replacing Keycloak authentication or changing tenant membership.
- Changing named-role semantics, migrating named-role grants, or adding project permission types.
- Redesigning the UI or changing existing UI and CLI request formats.
- Providing an upgrade migration or upgrade conflict-recovery workflow for deployments where an upgrade path is unavailable. [Clarify: R1.Q3]

## 3. Requirements

### 3.1 Functional Requirements

- **FR-1:** Tenant administrators must be able to create, update, and revoke project memberships through the existing supported API, REST, UI, and generic CLI workflows. Changes must use the authoritative membership state. [Clarify: R1.Q1]
- **FR-2:** The project membership role currently named `VIEWER` must be named `MEMBER`. During the transition, requests using `VIEWER` must be accepted as an alias for `MEMBER` so existing clients continue to work. A member must be able to see the project, its resources, and its sub-projects, and perform full CRUD operations on resources in the project. [Clarify: R1.Q2] [User]
- **FR-3:** A member must not be able to manage the project or project memberships. [Clarify: R1.Q2]
- **FR-4:** A project manager must have all member permissions and must additionally be able to perform full CRUD operations on the project and its project memberships. [Clarify: R1.Q2]
- **FR-5:** A tenant administrator must have full visibility and management of projects and resources within the tenant. [Clarify: R1.Q2]
- **FR-6:** The system must evaluate project visibility, project authorization, and resource filtering from the authoritative membership state. Stale or absent project claims must not grant or remove project access. [Jira: OSAC-8685]
- **FR-7:** The project creator must receive the `MANAGER` membership during project creation and must be able to manage the project and its project memberships. Users must be able to use the project according to their saved membership and role. [Jira: OSAC-8685] [User]
- **FR-8:** Existing UI and generic CLI workflows must continue to work with their current request formats while using the updated membership behavior. [Clarify: R1.Q1]
- **FR-9:** Project membership must remain separate from required named-role permissions. Membership alone must not replace named-role permissions required for an operation. [Jira: OSAC-8685]
- **FR-10:** Tenant administrators authorized under FR-5 must be able to access and manage projects in their own tenant without project membership, while tenant isolation and named-role checks remain enforced. For other users, when authoritative membership is absent, the system must deny project access. When a temporary service or dependency failure prevents membership resolution, the system must deny access and return a retryable error. [Clarify: R1.Q2] [Clarify: R1.Q4]

### 3.2 Non-Functional Requirements

- **NFR-1:** After a membership grant, role change, or revocation commits, the next project-scoped request must use the new membership decision, including when requests are served by different Fulfillment replicas. [Jira: OSAC-8685]
- **NFR-2:** Membership decisions must preserve tenant isolation and must not widen access during the change. [Jira: OSAC-8685]
- **NFR-3:** A valid authentication token must remain sufficient for the user to observe a committed membership change; the user must not need to refresh the token, re-authenticate, or sign in again. [Jira: OSAC-8685]
- **NFR-4:** All identified consumers must be successfully validated before project-specific Keycloak synchronization and project claim dependencies are considered retired. [Clarify: R1.Q5]

## 4. Acceptance Criteria

- [ ] A tenant administrator creates, changes, and revokes a project membership through each supported user-facing workflow, and the resulting access matches the saved membership on the next project-scoped request.
- [ ] A member can view the project, its resources, and sub-projects and can create, read, update, and delete resources in the project.
- [ ] A member cannot update or delete the project and cannot create, update, or delete project memberships.
- [ ] A manager can perform all member actions and can create, read, update, and delete the project and its project memberships.
- [ ] A tenant administrator can view and manage projects and resources within the tenant.
- [ ] An existing valid token observes a grant, role change, and revocation without refresh, re-login, or token replacement.
- [ ] A stale or absent project claim does not grant project access and does not block access that is allowed by authoritative membership.
- [ ] For users whose access requires project membership, a missing authoritative membership produces a fail-closed authorization denial; tenant administrators authorized under FR-5 retain access within their own tenant without project membership.
- [ ] A temporary failure that prevents authoritative membership resolution produces a retryable error while access remains denied.
- [ ] The project creator receives the `MANAGER` membership during project creation and can manage the project and its project memberships.
- [ ] A request using the legacy `VIEWER` role is accepted as the `MEMBER` role during the transition, while existing UI and generic CLI request formats continue to work.
- [ ] Validation succeeds for all identified API/REST, UI, generic CLI, controller, visibility/filtering, and authorization consumers before project-specific Keycloak synchronization and project claim dependencies are retired.
- [ ] Tenant isolation and named-role permissions remain enforced for member, manager, and tenant-administrator workflows.

## 5. Dependencies

- Fulfillment service public API and REST workflows.
- The Fulfillment service’s authoritative membership data and project authorization behavior.
- The web UI and generic CLI consumers of project and project-membership workflows.
- Project creation, membership-change, and project-deletion workflows that currently participate in project membership behavior.
- Keycloak authentication and tenant membership remain available and unchanged.
- Named-role permissions remain available and continue to govern operations that require them.

## 6. Risks

### 6.1 Expanded member permissions may unintentionally widen access

- **Owner:** Fulfillment/Core team
- **Mitigation:** Validate the member, manager, tenant-administrator, tenant-isolation, and named-role permission matrix across all identified consumers before retiring the existing project-group dependencies.

### 6.2 A consumer may continue using stale project-group information

- **Owner:** Fulfillment/Core team
- **Mitigation:** Validate API/REST, UI, generic CLI, controller, visibility/filtering, and authorization consumers and confirm that committed changes take effect on the next project-scoped request.

## 7. Open Questions

None.

---

## Provenance

Authored: commit @ prd 0.12.0 - 5e62d34 (dirty), workspace prd/OSAC-8685 @ e2fd940
Final: respond @ prd 0.12.0 - 5e62d34 (dirty), workspace prd/OSAC-8685 @ 4adedff

> Context changed between commit and respond.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.12.0","ai_workflows":"5e62d34 (dirty)","source_repo":"4adedff","source_repo_branch":"prd/OSAC-8685","commits_behind_main":0,"commits_ahead_main":1,"main_ref":"main","phases":["commit","commit","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":true} -->
