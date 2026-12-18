# Pure Storage FlashBlade File Storage (NFS) Provider for OSAC

| Field       | Value   |
|-------------|---------|
| Author(s)   | Danni Shi |
| Jira        | [OSAC-2117](https://redhat.atlassian.net/browse/OSAC-2117), [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683) |
| Date        | 2026-07-21 |

## Problem Statement

Pure FlashBlade NFS support is being delivered in OSAC 0.6 for CLaaS and VMaaS. This PRD covers the full Pure NFS feature and its 0.7 transition. The 0.7 change replaces dynamic Realm pooling with Cloud Provider Admin-managed Realm and credential assignments per tenant/backend, while preserving both runtime paths.

## In Scope

- Pure FlashBlade NFS for CLaaS and VMaaS, including tenant onboarding, storage tier use and offboarding. Existing 0.6 capabilities remain part of the feature.
- OSAC 0.7 replaces dynamic Realm pooling with a Cloud Provider Admin-managed Realm and credential assignment for each tenant/backend. [User]
- Stretch goal: Refresh the CLaaS runtime token after a SecretsService assignment update. This is not a 0.7 release gate; no issue tracks it yet. Related: [OSAC-6222](https://redhat.atlassian.net/browse/OSAC-6222) covers StorageBackend change triggers, not SecretsService updates. [User]
- Administrator guidance for Realm assignment and network prerequisites. User guidance for finding and using Pure storage.

## Out of Scope

- Pure FlashBlade S3/object storage — object storage requires COSI; separate feature
- Pure FlashArray block storage — not deployed in current datacenter configurations
- RDMA / GPUDirect Storage validation — separate effort
- Keycloak-to-Pure RBAC mapping — separate effort
- SafeMode snapshots and immutable storage — separate effort
- BMaaS and MaaS services
- Dedicated admin UI for realm assignment or storage backend registration.
- Shared Realm pool management and creating or destroying FlashBlade Realms through OSAC.
- Automatic checks that prevent one Realm from being assigned to multiple tenants are out of scope for 0.7. The Cloud Provider Admin is responsible for assigning each Realm to only one tenant/backend at a time. No follow-up issue is currently tracked. [User]
- Changing the existing VMaaS PX-CSI credential source or creating a tenant-scoped PX-CSI Secret from the assignment is separate work.
- Replacing the current assignment access with tenant-scoped SecretsService permissions is separate Core work. See [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308) and [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415).
- Provider-side Realm cleanup or token revocation after offboarding is outside this increment. Tracking needs rehoming: [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560) remains a New task under closed [OSAC-5015](https://redhat.atlassian.net/browse/OSAC-5015). [User]

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to prepare FlashBlade Realms and issue Realm-scoped credentials, so that tenant storage can be provisioned with access limited to the assigned Realm.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to register a Pure FlashBlade array as a storage backend and define storage tiers with Pure as the provider, so that tenant onboarding provisions NFS file storage from the correct backend.

- As a Cloud Provider Admin, I want tenant onboarding to automatically provision isolated NFS storage on Pure FlashBlade, so that tenants receive file storage without manual configuration.

- As a Cloud Provider Admin, I want tenant offboarding to clean up tenant storage resources, so that tenant data is not left behind before a Realm is assigned again.

- As a Cloud Provider Admin, I want to assign a Realm and credential to each tenant/backend, so that Pure tiers use the intended Realm without sharing its data or credentials with another tenant. I own creating and deleting the assignments, and only authorized platform identities can read the credential. [User]

- As a Cloud Provider Admin, I want an actionable error when the assignment is missing or invalid, so that I can correct it and see storage become ready on retry. Blocked attempts leave FlashBlade resources intact and keep credentials private.

### Tenant Admin / Tenant User

- As a Tenant Admin or Tenant User, I want Pure-backed StorageClasses to appear in the Console and on my provisioned clusters using the same resolution as existing storage providers, so that I can find and create PVCs for NFS workloads without special configuration.
- As a Tenant Admin or Tenant User, I want to select from available storage tiers when creating persistent volumes, so that I can choose the performance and capacity characteristics appropriate for my workload.
- As a Tenant Admin or Tenant User, I want ComputeInstances to use Pure-backed storage for boot and additional disks when a Pure storage tier is configured, so that my VMs have persistent storage without special configuration.

## Assumptions

- Pure administrators prepare each Realm, capacity, network access, and a Realm-scoped token before onboarding.
- Workload clusters that consume Pure storage have network connectivity to both the FlashBlade management API and the NFS data network. This connectivity is established outside OSAC by datacenter and Pure administrators.
- The Cloud Provider Admin keeps assignment deletion in the existing offboarding sequence. Deleting the assignment alone does not trigger OSAC teardown. [User]

## Dependencies

- Pure administrators provide the Realm-scoped token and working network paths before the Cloud Provider Admin creates the SecretsService assignment.
- The 0.7 assignment transition depends on the existing Pure NFS paths for CLaaS and VMaaS being available in the target release.

---

## Provenance

Authored: revise @ prd 0.13.0 - 49da173, workspace main @ 789b85485
Final: revise @ prd 0.13.1 - aa334df, workspace main @ cb24d415c (56 behind origin/main)

> Context changed between revise and revise.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"aa334df","source_repo":"cb24d415c","source_repo_branch":"main","commits_behind_main":56,"commits_ahead_main":0,"main_ref":"main","phases":["revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":true} -->
