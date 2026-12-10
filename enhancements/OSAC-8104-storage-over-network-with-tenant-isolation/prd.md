# Storage over Network with Tenant Isolation

| Field | Value |
|---|---|
| Author(s) | Yoni Bettan |
| Jira | [OSAC-8104](https://redhat.atlassian.net/browse/OSAC-8104) |
| Date | 2026-12-07 |

## Problem Statement

Tenants can already use network-attached storage where the provider has set up connectivity and the storage integration is available. The [phase-1 approach](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-5073-storage-networking/design.md#storage-paths) provides reachability but does not guarantee network-level tenant isolation: tenant workloads can share a path to storage endpoints, and VM disks can use connections from workers shared by several tenants. Providers cannot rely on the network to stop a tenant from reaching another tenant's storage, even where credentials and storage-side permissions protect the data.

## In Scope

- **OSAC 0.6:** One storage-network isolation capability for BMaaS, CaaS, and VMaaS on each of VAST Data, NetApp, and Pure Storage. All nine service/backend combinations must support the applicable use cases below and be verified in a deployed environment. The three backends can coexist in one deployment without weakening isolation. [Clarify: R2.Q6]
- A storage data connection must reach only the endpoints assigned to its tenant, whether the workload opens the connection itself or one is made on its behalf. This holds on shared compute, on shared storage arrays, and when tenants use identical IP ranges. Deleting a workload or tenant removes its storage network access without disrupting other workloads or tenants. [Clarify: R1.Q4]
- Tenant creation, onboarding, and workloads that do not depend on the affected storage proceed while the isolated path is not ready. Storage-dependent provisioning and access wait until that path is isolated and ready. [Clarify: R2.Q4]
- Tenant workloads cannot directly reach any storage management endpoint. OSAC operations on behalf of a tenant are limited to that tenant's storage. Isolating OSAC's own management traffic by tenant is best effort, depending on backend capability; a shared management endpoint is acceptable when tenant-specific endpoints are unavailable. [Clarify: R1.Q3] [Clarify: R2.Q5]
- Report network readiness and failure reasons alongside storage readiness in the existing interfaces, with distinct signals for storage setup and network isolation. [Clarify: R2.Q4]
- Avoiding known throughput and connection-capacity bottlenecks is a best-effort objective, not a release gate. [Clarify: R2.Q2]
- Installation, tenant, and fabric-manager guides explain prerequisites and how to verify and troubleshoot isolated storage connectivity.

## Out of Scope

- Storage endpoint preparation, storage backend assignment, and limits on how many backends storage can assign to a tenant. Changes to volume or share lifecycle, snapshots, QoS policy, and storage tiers are also out of scope. [Clarify: R1.Q2] [Clarify: R2.Q7]
- Storage access from a bare-metal host attached to two tenant networks. This excludes any second tenant-network attachment, storage-dedicated or not; BMaaS multi-NIC support is at an early stage (UC-5). [Clarify: R1.Q5]
- A new tenant-wide or standalone view for storage-network readiness. [Clarify: R2.Q4]
- New storage protocols, Fibre Channel zoning, InfiniBand, storage paths for GPU fabrics, and connections initiated by the storage system toward workloads.
- IPv6, dual-stack, and disconnected deployments.
- Storage-network isolation in deployments with OSAC provider networking disabled, where OSAC does not provision the network path. [Clarify: R3.Q1]
- Phase-1 connectivity documentation and validation. Tenants onboard directly into the isolated model, so there are no phase-1 tenants to migrate. [Clarify: R2.Q3]

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want isolated connectivity to become available automatically when the storage team makes a tenant's endpoints available, so that tenant onboarding does not require someone to configure the network for each tenant.
- As a Cloud Provider Admin, I want to check a tenant's storage-network readiness alongside storage readiness in the private Tenant API, so that I can distinguish a network issue from incomplete storage setup.
- As a Cloud Provider Admin, I want OSAC to manage storage for a VMaaS VM or CaaS cluster on the requesting tenant's behalf, so that those workloads can use managed storage without direct access to a storage management endpoint (UC-8, UC-9).

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to see whether an isolated storage path is ready, and why if it is not, where I already check tenant storage in the management-cluster CLI, so that I can troubleshoot without inspecting the fabric by hand.

### Tenant Admin

- As a Tenant Admin, I want to see whether the isolated path for a workload or volume in my tenant is ready, and why if it is not, so that I can distinguish a network issue from a storage setup problem. This appears wherever the resource already reports storage status, in the UI, CLI, or API as available, without exposing other tenants or provider-only diagnostics.

### Tenant User

- As a Tenant User, I want my VMaaS VM to receive a block-backed disk without the guest opening the disk's storage connection, so that the VM can use its disk even when workers are shared by several tenants (UC-1).
- As a Tenant User, I want to mount NFS from my VMaaS guest using my tenant's data endpoint, so that I can use my own shares over the tenant network (UC-2).
- As a Tenant User, I want two tenants' VMs on the same VMaaS cluster to each reach only their own tenant's NFS endpoint, so that isolation holds on shared compute (UC-3).
- As a Tenant User, I want to access my tenant's storage from a bare-metal host using its single tenant network attachment, so that I do not have to configure another network on the host. The protocol is configured by the storage team; NFS or an existing supported block-over-IP transport such as iSCSI or NVMe/TCP is used as already supported (UC-4).
- As a Tenant User, I want my CaaS pods to use block or NFS persistent volumes on clusters with bare-metal or VM workers, so that stateful workloads have storage on either worker type (UC-6).
- As a Tenant User, I want to mount my tenant's NFS share directly from a CaaS pod or a VM on my tenant network, so that I can use the share without requesting a persistent volume. The mount from a VM works just as it does from a bare-metal host, without requiring me to know how the VM is hosted (UC-7). [User]

## Dependencies

- **Storage team:** Makes endpoints available, provides tenant associations and tenant-scoped management access, and supplies the storage capabilities required for each service/backend combination. [Clarify: R1.Q2] [Clarify: R2.Q6] [Clarify: R2.Q7]
- **Provider networking:** The provider's network and workload integrations must support the required isolated paths to the storage endpoints. Basic storage reachability is a prerequisite, not the capability this feature adds. [Clarify: R1.Q1 follow-up]

---

## Provenance

Authored: commit @ prd 0.11.5 - 70405a6, workspace osac-7972-subnet-vlan-error @ c32bf4fe3
Final: respond @ prd 0.11.5 - 70405a6, workspace feat/OSAC-8855 @ c3c2e2958

> Context changed between commit and respond.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"70405a6","source_repo":"c3c2e2958","source_repo_branch":"feat/OSAC-8855","commits_behind_main":0,"commits_ahead_main":98,"main_ref":"main","phases":["commit","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":true} -->
