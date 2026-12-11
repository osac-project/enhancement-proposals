# Pure Storage FlashBlade File Storage (NFS) Provider for OSAC

| Field       | Value   |
|-------------|---------|
| Author(s)   | Danni Shi |
| Jira        | [OSAC-2117](https://redhat.atlassian.net/browse/OSAC-2117), [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683) |
| Date        | 2026-07-21 |

## Problem Statement

OSAC supports only VAST as a file storage backend. Datacenters running Pure Storage FlashBlade hardware cannot provision tenant-isolated NFS storage through OSAC, forcing manual configuration outside the platform. Without FlashBlade support, OSAC cannot offer self-service file storage in Pure-equipped datacenters, limiting its viability as a multi-provider sovereign cloud platform.

## In Scope

- Tenant-isolated Pure FlashBlade NFS for CaaS and VMaaS, from onboarding through offboarding, using admin-prepared Realm assignments.
- Administrator guidance for Realm assignment and network prerequisites. User guidance for finding and using Pure storage.

## Out of Scope

- Pure FlashBlade S3/object storage — object storage requires COSI; separate feature
- Pure FlashArray block storage — not deployed in current datacenter configurations
- RDMA / GPUDirect Storage validation — separate effort
- Keycloak-to-Pure RBAC mapping — separate effort
- SafeMode snapshots and immutable storage — separate effort
- BMaaS and MaaS services
- Dedicated admin UI for realm assignment or storage backend registration.
- Shared realm pool management and creation or deletion of FlashBlade realms through the onboarding workflow.
- Migration to each tenant's platform-only project and owner-checked AAP access follows the Core work and storage integration. [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308) · [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415)

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to prepare FlashBlade realms and issue realm-scoped credentials, so that tenant storage can be provisioned with access limited to the assigned realm.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to register a Pure FlashBlade array as a storage backend and define storage tiers with Pure as the provider, so that tenant onboarding provisions NFS file storage from the correct backend.

- As a Cloud Provider Admin, I want tenant onboarding to automatically provision isolated NFS storage on Pure FlashBlade, so that tenants receive file storage without manual configuration.

- As a Cloud Provider Admin, I want tenant offboarding to clean up tenant storage resources, so that tenant data or access state is cleared before any realm reuse.

- As a Cloud Provider Admin, I want to record one Realm assignment per tenant and backend before onboarding, so that all Pure NFS tiers on that backend use the tenant’s assigned Realm. Only authorized platform identities can access its credential.

- As a Cloud Provider Admin, I want an actionable error when the assignment is missing or invalid, so that I can correct it and see storage become ready on retry. Blocked attempts leave FlashBlade resources intact and keep credentials private.

### Tenant Admin / Tenant User

- As a Tenant Admin or Tenant User, I want Pure-backed StorageClasses to appear automatically on my provisioned clusters using the same resolution as existing storage providers, so that I can create PVCs for NFS workloads without special configuration.
- As a Tenant Admin or Tenant User, I want to select from available storage tiers when creating persistent volumes, so that I can choose the performance and capacity characteristics appropriate for my workload.
- As a Tenant Admin or Tenant User, I want ComputeInstances to use Pure-backed storage for boot and additional disks when a Pure storage tier is configured, so that my VMs have persistent storage without special configuration.

## Assumptions

- Datacenter administrators prepare FlashBlade Realms with capacity and network constraints and assign each Realm on an array to one tenant.
- Workload clusters that consume Pure storage have network connectivity to both the FlashBlade management API and the NFS data network. This connectivity is established outside OSAC by datacenter and Pure administrators.
- Coordination between OSAC administrators and Pure Storage administrators is required for initial setup — Realm creation, network configuration, and credential provisioning happen outside OSAC.
- The realm lifecycle after tenant offboarding is tracked separately in [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560).
- VM and cluster workloads use their existing storage provisioning paths.

## Dependencies

- Pure Storage administrators prepare Realms, network connectivity, and delegated credentials before OSAC provisions Pure storage.

---

## Provenance

Authored: revise @ prd 0.13.0 - 49da173, workspace main @ 789b85485
Final: revise @ prd 0.13.0 - 88d2544, workspace main @ 845f56531 (2 behind origin/main)

> Context changed between revise and revise.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"845f56531","source_repo_branch":"main","commits_behind_main":2,"commits_ahead_main":0,"main_ref":"main","phases":["revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":true} -->
