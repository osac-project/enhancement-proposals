# Pure Storage FlashBlade File Storage (NFS) Provider for OSAC

| Field       | Value   |
|-------------|---------|
| Author(s)   | Danni Shi |
| Jira        | [OSAC-2117](https://redhat.atlassian.net/browse/OSAC-2117), [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683) |
| Date        | 2026-07-21 |

## Problem Statement

Pure FlashBlade NFS support is being delivered in OSAC 0.6 through the existing CLaaS and VMaaS paths. Its Realm and credential setup does not yet use a SecretsService assignment for each tenant and backend. OSAC 0.7 replaces dynamic Realm checkout with those assignments while preserving both runtime paths.

## In Scope

- OSAC 0.7 replaces dynamic Realm pooling. The Cloud Provider Admin assigns a Realm and credential per tenant/backend for Pure NFS across existing CLaaS and VMaaS paths, from onboarding through offboarding. [User]
- Stretch goal: Refresh the CLaaS runtime token after an assignment update. This is not a 0.7 release gate. [OSAC-6222]
- Administrator guidance for Realm assignment and network prerequisites. User guidance for finding and using Pure storage.

## Out of Scope

- Pure FlashBlade S3/object storage — object storage requires COSI; separate feature
- Pure FlashArray block storage — not deployed in current datacenter configurations
- RDMA / GPUDirect Storage validation — separate effort
- Keycloak-to-Pure RBAC mapping — separate effort
- SafeMode snapshots and immutable storage — separate effort
- BMaaS and MaaS services
- Dedicated admin UI for realm assignment or storage backend registration.
- Shared Realm pool management and Realm creation or deletion through the onboarding workflow.
- Changing the existing VMaaS PX-CSI credential source or creating a tenant-scoped PX-CSI Secret from the assignment is separate work.
- Migration to each tenant's platform-only project and owner-checked AAP access follows the Core work and storage integration. [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308) · [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415)

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to prepare FlashBlade Realms and issue Realm-scoped credentials, so that tenant storage can be provisioned with access limited to the assigned Realm.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to register a Pure FlashBlade array as a storage backend and define storage tiers with Pure as the provider, so that tenant onboarding provisions NFS file storage from the correct backend.

- As a Cloud Provider Admin, I want tenant onboarding to automatically provision isolated NFS storage on Pure FlashBlade, so that tenants receive file storage without manual configuration.

- As a Cloud Provider Admin, I want tenant offboarding to clean up tenant storage resources, so that tenant data or access state is cleared before any Realm reuse.

- As a Cloud Provider Admin, I want to create a Realm and credential assignment for each tenant and backend in SecretsService, so that Pure tiers use the intended Realm and credential. I own creating and deleting these assignments. Only authorized platform identities can access the credential. [User]

- As a Cloud Provider Admin, I want an actionable error when the assignment is missing or invalid, so that I can correct it and see storage become ready on retry. Blocked attempts leave FlashBlade resources intact and keep credentials private.

### Tenant Admin / Tenant User

- As a Tenant Admin or Tenant User, I want Pure-backed StorageClasses to appear automatically on my provisioned clusters using the same resolution as existing storage providers, so that I can create PVCs for NFS workloads without special configuration.
- As a Tenant Admin or Tenant User, I want to select from available storage tiers when creating persistent volumes, so that I can choose the performance and capacity characteristics appropriate for my workload.
- As a Tenant Admin or Tenant User, I want ComputeInstances to use Pure-backed storage for boot and additional disks when a Pure storage tier is configured, so that my VMs have persistent storage without special configuration.

## Assumptions

- Pure administrators prepare each Realm, capacity, network access, and a Realm-scoped token before onboarding.
- Workload clusters that consume Pure storage have network connectivity to both the FlashBlade management API and the NFS data network. This connectivity is established outside OSAC by datacenter and Pure administrators.
- The Realm lifecycle after tenant offboarding is tracked separately in [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560).
- The Cloud Provider Admin keeps assignment deletion in its existing offboarding sequence. Deleting the assignment alone does not trigger OSAC teardown. [User]

## Dependencies

- Pure administrators provide the Realm-scoped token and working network paths before the Cloud Provider Admin creates the SecretsService assignment.

---

## Provenance

Authored: revise @ prd 0.13.0 - 49da173, workspace main @ 789b85485
Final: manual-edit [manual] @ prd 0.13.1 - 0e66d1b, workspace main @ cb24d415c (26 behind origin/main)

> Context changed between revise and manual-edit.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"0e66d1b","source_repo":"cb24d415c","source_repo_branch":"main","commits_behind_main":26,"commits_ahead_main":0,"main_ref":"main","phases":["revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":true} -->
