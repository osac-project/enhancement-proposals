# Delegated tenant context for Cloud Provider Admins

| Field | Value |
|-------|-------|
| Author(s) | Daniel Erez |
| Jira | [OSAC-7125](https://redhat.atlassian.net/browse/OSAC-7125) |
| Date | 2026-11-22 |
| Target milestone | 0.6 |

## Problem Statement

Cloud Provider Admins need to support tenants using their own credentials, with
records showing who did what. OSAC does not yet provide an explicit, auditable
tenant-context workflow across API, CLI, and UI. This feature adds that workflow
using existing roles and permissions, without adding new tenant operations.

## In Scope

- **Choose tenant:** Choose which tenant requests apply to through API, CLI, and UI. Clearly show
  the selected tenant in CLI and UI. The provider UI is planned separately.
- **Grant/revoke access:** Use existing roles and permissions to grant and revoke a Cloud Provider Admin's
  access to projects in each tenant. Selecting a tenant does not grant access.
  Admins supporting the same tenant share the permitted actions. Grant changes
  apply on the next request without a new login.
- **Enforce permissions:** Allow requests only when the admin's current permissions
  authorize them in the selected tenant, preserving existing project restrictions.
  This covers listing, viewing, creating, updating and deleting VMs, volumes, clusters
  and bare metal instances. VM updates include power requests. Reject references to
  another tenant’s private resources while allowing eligible shared resources.
- **Keep identity and audit:** Preserve the Cloud Provider Admin's identity. Record the original admin, target
  tenant, and action in the audit log. Authorized provider staff can see which admin acted.
  Tenants see the action and outcome under “Cloud Provider Admin,” even when filtering by actor.
- **Switch correctly:** Ensure tenant data and existing permission checks reflect the selected tenant
  after switching, without changing the saved login or tenant.
- **Test:** Add automated tests for allowed and denied requests, tenant isolation,
  revocation, context switching, and audit attribution. Use existing VMaaS
  operations where needed.
- **Document:** Document how to grant access and use tenant context through API, CLI, and UI.

## Out of Scope

- Acting as a tenant user or using their credentials.
- Accessing tenants or performing actions without explicit permissions.
- Redesigning authorization already covered by OSAC-6936.
- Adding new workload operations or delegating administrative access.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to choose which tenant my requests apply to
  through the API, CLI, or UI so that I can support that tenant using my own
  identity and granted permissions.
- As a Cloud Provider Admin, I want OSAC to reject tenant B’s private disk
  image when I create a VM for tenant A so I cannot mix their resources.

### Tenant Admin

- As a Tenant Admin, I want Cloud Provider Admins to act in my tenant only with
  explicitly granted permissions so that my tenant's resources stay protected.
- As a Tenant Admin, I want to see which actions a Cloud Provider Admin performed
  in my tenant, without seeing the individual admin's identity, so that I can
  distinguish provider activity from tenant activity.

## Dependencies

- **[OSAC-6936](https://redhat.atlassian.net/browse/OSAC-6936):** provides the
  tenant-scoped permissions and revocation this feature builds on.
- **[OSAC-3058 design](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-3058-configurable-named-roles/design.md):**
  the accepted authorization model to follow, not an implementation blocker.
- **[OSAC-63](https://redhat.atlassian.net/browse/OSAC-63):** provides audit
  records identifying the admin, tenant, action and outcome. Without audit
  capture, only reads are available. Delivery failures do not change the
  result of an authorized request.
- **[OSAC-6837](https://redhat.atlassian.net/browse/OSAC-6837):** related
  provider-admin sign-in work. Existing supported authentication can be used
  during development; its full IdP configuration workflow is not required.

---

## Provenance

Authored: draft @ prd 0.11.5 - ceab343, workspace codex/OSAC-7873-cel-exists @ 343345bae
Final: revise @ prd 0.13.1 - 65f7773, workspace codex/osac-9658-delegated-integration-tests @ 5ccf2e4e6

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"65f7773","source_repo":"5ccf2e4e6","source_repo_branch":"codex/osac-9658-delegated-integration-tests","commits_behind_main":0,"commits_ahead_main":944,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
