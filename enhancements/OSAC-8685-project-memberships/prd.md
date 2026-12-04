# Migrate Project Memberships to the Fulfillment Service Database

| Field       | Value   |
|-------------|---------|
| Author(s)   | CrystalChun |
| Jira        | https://redhat.atlassian.net/browse/OSAC-8685 |
| Date        | 2026-12-04 |

## Problem Statement

Fulfillment currently relies on project group claims carried in the user’s authentication token for project authorization. Existing tokens do not reflect later membership changes: newly granted users can remain blocked, and revoked users can retain access while stale state persists.

Without this change, authorization and visibility decisions can remain stale and fail to match the membership decisions approved by a Tenant Admin. Project access flows also depend on asynchronous external membership synchronization, which adds ongoing maintenance burden and operational complexity.

## In Scope

- All supported project-membership consumers use Fulfillment’s authoritative membership state, including the public API/REST workflows, project visibility and resource filtering, project-scoped authorization, project creation and deletion, membership changes and deletion reconciliation, the web UI, and generic CLI resource operations. Existing UI and CLI request formats continue to work. [Clarify: R1.Q1]
- Tenant Admins can create, update, and revoke project memberships through the existing supported workflows. Project-scoped authorization converges across Fulfillment services to the saved membership state without requiring users to refresh their token, re-authenticate, or sign in again. During propagation across scaled services, an individual request may be evaluated using prior state, but no service may continue authorizing revoked access after it has observed the revocation. [Clarify: R1.Q1] [User]
- The project membership role currently named `VIEWER` is renamed to `MEMBER`. During the transition, requests using `VIEWER` are accepted as an alias for `MEMBER` so existing clients continue to work. Members can see the project, its resources, and its sub-projects and can perform full CRUD operations on resources in the project. Members cannot manage the project or project memberships. [Clarify: R1.Q2] [User]
- Managers have all member permissions and can additionally perform full CRUD operations on the project and its project memberships. The project creator receives the `MANAGER` membership during project creation. [Clarify: R1.Q2] [User]
- Tenant Admins have full visibility and management of projects and resources within their own tenant without requiring project membership. Tenant boundaries and named-role permissions remain enforced, and project membership does not replace named-role permissions required for an operation. [Clarify: R1.Q2] [Jira: OSAC-8685]
- For requests whose access requires project membership, missing authoritative membership produces a fail-closed authorization denial. A temporary service or dependency failure that prevents membership resolution denies access and returns a retryable error. [Clarify: R1.Q4]
- Project visibility, project authorization, and resource filtering use authoritative membership state. Stale or absent project claims do not grant or remove project access. [Jira: OSAC-8685]
- All identified consumers are successfully validated before project-specific Keycloak synchronization and project claim dependencies are considered retired. [Clarify: R1.Q5]

## Out of Scope

- Replacing Keycloak authentication or changing tenant membership.
- Changing named-role semantics, migrating named-role grants, or adding project permission types.
- Redesigning the UI or changing existing UI and CLI request formats.
- Providing an upgrade migration, upgrade conflict-precedence rule, or upgrade recovery workflow because an upgrade path is unavailable when this feature is delivered. [Clarify: R1.Q3]

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want tenant boundaries and named-role permissions preserved while project membership changes so that project and resource access remains isolated and correctly authorized.

### Cloud Infrastructure Admin

This persona is not directly affected: no new infrastructure or provisioning workflow is introduced.

### Tenant Admin

- As a Tenant Admin, I want project membership grants, role changes, and revocations to take effect after they are saved so that access reflects the decisions I approve.
- As a Tenant Admin, I want full visibility and management of projects and resources in my tenant without requiring project membership so that I can administer tenant projects.
- As a Tenant Admin, I want the project creator to receive `MANAGER` membership so that the creator can manage the project and its memberships.

### Tenant User

- As a Tenant User with `MEMBER` membership, I want to view the project, its resources, and sub-projects and manage resources in the project so that I can use the project without managing its administration.
- As a Tenant User with `MANAGER` membership, I want all member permissions plus project and project-membership management so that I can administer my project.
- As a Tenant User, I want project access changes to converge across the services handling my requests without refreshing my token or signing in again.

## Dependencies

- Fulfillment service public API and REST workflows.
- The Fulfillment service’s authoritative membership data and project authorization behavior.
- The web UI and generic CLI consumers of project and project-membership workflows.
- Project creation, membership-change, and project-deletion workflows that currently participate in project membership behavior.
- Keycloak authentication and tenant membership remain available and unchanged.
- Named-role permissions remain available and continue to govern operations that require them.

---

## Provenance

Authored: draft @ prd 0.12.0 - 29c032b, workspace main @ 0d088cf38
Final: respond @ prd 0.12.0 - 5e62d34 (dirty), workspace provider-idp @ d09825b9e

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.12.0","ai_workflows":"5e62d34 (dirty)","source_repo":"d09825b9e","source_repo_branch":"provider-idp","commits_behind_main":0,"commits_ahead_main":4,"main_ref":"main","phases":["draft","revise","revise","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
