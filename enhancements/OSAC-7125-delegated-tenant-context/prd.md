# Delegated tenant context for Cloud Provider Admins

| Field | Value |
|-------|-------|
| Author(s) | Daniel Erez |
| Jira | [OSAC-7125](https://redhat.atlassian.net/browse/OSAC-7125) |
| Date | 2026-11-22 |
| Target milestone | 0.6 |

## Problem Statement

Cloud Provider Admins can already select a tenant and manage its workloads
using their provider permissions. Selecting a tenant does not limit those
permissions. An admin helping tenant A can accidentally choose tenant B’s
private disk image or change a VM outside the project they support.

## In Scope

This increment lets an admin use delegated permissions instead of their
broader provider permissions. A Tenant Admin grants access to one project.
A Cloud Provider Admin lists its VMs, then retries after revocation. The
provider can audit both the successful list and the denial.

- **Choose tenant:** Select one tenant per API or CLI request. Show the target in the CLI.
- **Grant/revoke access:** Each admin has their own project grants. Admins
  supporting the same tenant share the permitted actions. Changes apply on the next request.
- **Enforce permissions:** The same project limits apply to existing reads
  and writes for VMs (VMaaS), volumes (Storage), clusters (CaaS) and bare
  metal instances (BMaaS). Admins can list, view, create, update or
  delete as granted. VM updates include power requests. Reject references
  to another tenant’s private resources while allowing eligible shared resources.
- **Keep identity and audit:** Record the admin, tenant, action and outcome.
  Only authorized provider staff can identify the individual, even through filters.
- **Switch correctly:** Switching changes visible resources and permissions,
  not the saved login or tenant.

## Out of Scope

- Provider UI selection, target display and UI guidance are a follow-up.
- Acting as a tenant user or using their credentials.
- Accessing tenants or performing actions without explicit permissions.
- Redesigning authorization already covered by OSAC-6936.
- Adding new workload operations or delegating administrative access.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to list a tenant’s VMs with my own
  login so I can troubleshoot without access to unrelated projects.
- As a Cloud Provider Admin, I want OSAC to reject tenant B’s private disk
  image when I create a VM for tenant A so I cannot mix their resources.

### Tenant Admin

- As a Tenant Admin, I want Cloud Provider Admins to act in my tenant only with
  explicitly granted permissions so that my tenant's resources stay protected.
- As a Tenant Admin, I want to see the action and outcome under “Cloud Provider Admin”
  so I can distinguish provider activity without seeing individual identities.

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

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"65f7773","source_repo":"5ccf2e4e6","source_repo_branch":"codex/osac-9658-delegated-integration-tests","commits_behind_main":0,"commits_ahead_main":944,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
