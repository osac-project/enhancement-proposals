# Pure Storage FlashBlade File Storage (NFS) Provider for OSAC

| Field       | Value   |
|-------------|---------|
| Author(s)   | Danni Shi |
| Jira        | [OSAC-2117](https://redhat.atlassian.net/browse/OSAC-2117), [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683) |
| Date        | 2026-07-21 |

## Problem Statement

OSAC supports only VAST as a file storage backend. Datacenters running Pure Storage FlashBlade hardware cannot provision tenant-isolated NFS storage through OSAC, forcing manual configuration outside the platform. Without FlashBlade support, OSAC cannot offer self-service file storage in Pure-equipped datacenters, limiting its viability as a multi-provider sovereign cloud platform.

## In Scope

- Pure FlashBlade as a file storage (NFS) provider for CaaS and VMaaS services
- Automated tenant onboarding: per-tenant isolated NFS storage provisioned automatically during tenant creation, including storage tier selection and tenant-isolated access controls
- Automated tenant offboarding cleans up tenant storage resources.
- Before storage onboarding, an authorized Cloud Provider Admin records the pre-assigned FlashBlade realm, its realm-scoped token, and the required endpoint configuration for a tenant and backend. The admin uses the shared SecretsService workflow. Tiers on that backend share the assignment.
- If the assignment is missing, incomplete, or mismatched, OSAC blocks Pure storage provisioning before contacting FlashBlade and reports how the admin can correct it. Trusted platform automation retrieves the token when provisioning runs. Launch inputs, job history, provisioning responses, status, and logs omit the value. SecretsService access follows the shared policy.
- Persistent storage delivered through osac-csi-driver — the vendor CSI controller runs on the hub cluster and only the vendor node plugin runs on the tenant cluster
- Tenant-facing UI: Pure-backed StorageClasses visible to tenants in the console on their provisioned clusters
- Pure-backed StorageClasses provisioned as OSAC StorageClasses with the tier pointing at Pure, discoverable through the same channels as existing storage providers
- ComputeInstance (VMaaS) workloads can consume Pure-backed storage for boot and additional disks using tenant-resolved StorageClasses
- E2E test for tenant onboarding with a Pure file storage tier
- Administrator documentation covers realm assignment and network prerequisites. User documentation covers consuming Pure-backed storage.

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

- As a Cloud Provider Admin, I want to record an assigned realm and its scoped configuration before onboarding, so that all Pure NFS tiers on that backend provision within the tenant’s assigned realm.

- As a Cloud Provider Admin, I want to see why Pure storage onboarding is blocked and correct the assignment, so that I can retry without exposing credentials or leaving partial FlashBlade resources.

### Tenant Admin / Tenant User

- As a Tenant Admin or Tenant User, I want Pure-backed StorageClasses to appear automatically on my provisioned clusters using the same resolution as existing storage providers, so that I can create PVCs for NFS workloads without special configuration.
- As a Tenant Admin or Tenant User, I want to select from available storage tiers when creating persistent volumes, so that I can choose the performance and capacity characteristics appropriate for my workload.
- As a Tenant Admin or Tenant User, I want ComputeInstances to use Pure-backed storage for boot and additional disks when a Pure storage tier is configured, so that my VMs have persistent storage without special configuration.

## Assumptions

- Datacenter administrators pre-create FlashBlade realms with capacity and network constraints before assigning them to tenants.
- Workload clusters that consume Pure storage have network connectivity to both the FlashBlade management API and the NFS data network. This connectivity is established outside OSAC by datacenter and Pure administrators.
- Coordination between OSAC administrators and Pure Storage administrators is required for initial setup — Realm creation, network configuration, and credential provisioning happen outside OSAC.
- The realm lifecycle after tenant offboarding is tracked separately in [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560).
- VM and cluster workloads use their existing storage provisioning paths.

## Dependencies

- **Pure Storage administrators:** Must pre-create FlashBlade Realms, configure network connectivity between workload clusters and FlashBlade, and provide credentials before OSAC can provision Pure storage.
- **osac-csi-driver:** Pure storage integration must go through osac-csi-driver, which deploys the vendor CSI controller on the hub cluster and the vendor node plugin on the tenant cluster.
- **Compatible Pure FlashBlade AAP collection version:** Required for NFS storage automation during tenant onboarding.

---

## Provenance

Authored: revise @ prd 0.13.0 - 49da173, workspace main @ 789b85485
Final: revise @ prd 0.13.0 - 88d2544, workspace main @ 845f56531

> Context changed between revise and revise.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"845f56531","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":true} -->
