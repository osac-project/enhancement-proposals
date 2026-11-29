---
title: platform-managed-secret-scopes
authors:
  - htayrie@redhat.com
creation-date: 2026-11-26
last-updated: 2026-11-29
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-5308
prd:
  - prd.md
---

# Platform-managed Secret scopes

## Summary

Give each regular tenant a platform-only `system` project so its Secrets stay tenant-owned and visible only to authorized platform identities. Use the existing Secret API and Vault store. [PRD](prd.md)

## Motivation

The built-in `system` tenant keeps Secrets private to the platform. Provider admins also need private Secrets that belong to a specific tenant so OSAC can find, use, and remove them with that tenant.

### Goals

- Let provider admins manage platform-only Secrets by owner through the private API, CLI, and console.
- Let authorized controllers use each Secret for its owner. Remove those Secrets before tenant deletion completes.

### Non-Goals

- StorageBackend credentials and hub kubeconfig integrations are follow-up work.

## Proposal

Fulfillment provisions a top-level `system` project for each regular tenant. The provisioner sets the server-owned `admin.osac.openshift.io/platform-owned: "true"` annotation at creation, and Fulfillment preserves it for the life of the project. A pre-existing project with that name keeps its visibility and blocks activation for its tenant until the conflict is resolved. The reserved project holds Vault-backed Secrets of all supported types in 0.6.

### Workflow Description

A Cloud Provider Admin puts an opaque Secret named `vast-east` in `acme/system`. In the CaaS storage follow-up, the selected tier refers to `vast-east` in project `system`. The authorized controller looks it up under Acme. A tenant-facing resource can show **Configured** with the reference details removed.

### Interface Changes

The existing fields and RPCs support the new scope. Requirement IDs come from the [clarification log](clarifications.md).

| ID | Behavior | Requirements |
| --- | --- | --- |
| IC-1 | The platform creates the reserved project. Existing private Secrets CRUD and exact tenant/project filters work for authorized identities. Tenant project and Secret lists, totals, and direct access hide its contents. | R1.Q1, R1.Q2, R1.Q3, R1.Q5 |
| IC-2 | An authorized controller resolves a full reference by project and name under the tenant of the consuming resource. | R1.Q2 |
| IC-3 | The public API and Watch hide the project and its contents. References to protected objects retain an empty message. Public metadata updates preserve the stored reference. | R1.Q2, R1.Q3 |
| IC-4 | Tenant deletion waits for `system` project cleanup and removal of its Vault data. | R1.Q4 |
| IC-5 | Private CLI sessions select the tenant and `system` project and use the existing Secret commands. | R1.Q3, R1.Q5 |
| IC-6 | The provider-admin console selects the tenant and `system` project and uses the private Secrets client. Tenant views render an empty protected reference as **Configured** where shown. | R1.Q3, R1.Q5 |
| IC-7 | Vault-backed Secrets use the regular tenant's KV mount and the existing `system/<name>` key path. The mount is accessible only to platform identities authorized for its values and key names. | R1.Q3, R1.Q4 |

### Implementation Details/Notes/Constraints

- **Visibility.** Use the stored Project annotation to identify the reserved project. Extend the existing project checks to hide it and its contents, including from tenant admins and managed service accounts. Apply the checks before List totals and on direct reads, writes, reference lookups, and events. Controllers need an explicit grant. [Current visibility rules](https://github.com/osac-project/osac/blob/6c883aa9f/fulfillment-service/internal/auth/default_tenancy_logic.go#L113-L129)
- **References.** A field that accepts a protected reference uses a full reference. For a resource outside `system`, its local references still resolve within its own project. Resolve the full reference in the owning tenant's `system` project and check the returned tenant and project before fetching the Secret by ID. Only authorized platform writers can set that reference or change where the credential is sent. Public responses and Watch redact the identifiers, and empty reference messages preserve stored references on public updates. [Reference rules](https://github.com/osac-project/osac/blob/6c883aa9f/fulfillment-service/docs/API.md#object-references)
- **Storage and cleanup.** Use the current Vault path and the existing project and tenant cleanup. Enable the feature where the tenant mount is platform-only and Fulfillment manages the tenant Vault namespace. Reject protected writes once tenant deletion starts. Keep deletion pending until project cleanup and namespace removal succeed, including after a timed-out write. [Vault store](https://github.com/osac-project/osac/blob/6c883aa9f/fulfillment-service/internal/vault/vault_secret_store.go#L312-L330), [Tenant cleanup](https://github.com/osac-project/osac/blob/6c883aa9f/fulfillment-service/internal/controllers/tenant/tenant_reconciler_function.go#L640-L680)

### RBAC / Tenancy

Existing type-specific restrictions still apply.

| Scope | Create, update, delete | List and read | Set or resolve a reference |
| --- | --- | --- | --- |
| Tenant-managed | Tenant/project policy | Tenant/project policy | Existing field and resource policy |
| Shared | Authorized platform identities | Shared metadata policy. Values restricted to authorized platform identities. | Existing shared defaults and allowed consumers |
| Platform-global | Authorized platform identities | Authorized platform identities | Authorized platform writers and controllers on eligible fields |
| Tenant-associated platform-managed | Provider admin or explicitly authorized controller | Same actors, by owner and `system` project | Authorized writer for the owner. Authorized controller resolves for the same owner. |

### Risks and Mitigations

Filter resource lists on their redacted public fields so reference filters cannot reveal hidden names or counts. A hidden project shares its tenant's Vault mount, so platform-only Vault access is a deployment prerequisite.

### Drawbacks

Protected Secrets live in one project per tenant. Resources in other projects use a full reference to reach them.

## Alternatives

| Alternative | Trade-off |
| --- | --- |
| Private flag on each Secret | Keeps Secrets in their ordinary projects and requires Secret-specific authorization and scope handling. |

## Open Questions

- **Timed-out Vault writes.** Confirm that deleting the tenant's Vault namespace prevents a write that timed out from leaving data behind. Keep the tenant pending until that guarantee holds. Core owns the check.

## Test Plan

See the [test plan](testplan.md) for project isolation, controller access, public redaction, all three admin interfaces, and tenant cleanup.

## Graduation Criteria

Pass the deployed authorization, admin, and offboarding checks. Publish the four-scope permission matrix and admin workflow.

## Rollout

Upgrade all serving Fulfillment replicas and controllers with the visibility rules before creating the hidden projects. Before reverting to a version that lacks those rules, remove protected references and hidden project data.

---

## Provenance

Authored: revise @ design 0.15.0 - 760cf64, workspace main @ f0a8211
Phases: draft, revise, revise, revise, revise, revise, revise, revise, revise, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"f0a8211","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
