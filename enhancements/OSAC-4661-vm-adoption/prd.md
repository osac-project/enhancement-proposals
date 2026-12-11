# Adopt Existing OpenShift Virtualization VMs

| Field | Value |
|---|---|
| Author(s) | Marc Sluiter |
| Jira | [OSAC-4661](https://redhat.atlassian.net/browse/OSAC-4661) |
| Date | 2026-11-13 |

## Problem Statement

OSAC VMaaS lets tenants provision and manage new VMs, but does not provide a supported way to bring an existing OpenShift Virtualization VM under OSAC management. To use OSAC today, a tenant must provision a replacement VM and may need to move its data, disrupting the workload.

**VM adoption** brings an eligible existing VM under OSAC management as a ComputeInstance without recreating it or copying its disk.

## In Scope

- VMaaS in OSAC 0.6: adopt one existing OpenShift Virtualization VM whose only persistent disk is its boot disk. The VM must already be in the selected Subnet's namespace, regardless of how it was created. [Clarify: R8.Q1] [Clarify: R10.Q1] [User]
- Only Cloud Provider Admins authorized for the target tenant and project may request adoption. OSAC uses its installed OpenShift access. The requester supplies no OpenShift credentials and needs no personal OpenShift permissions. [Clarify: R13.Q1] [User]
- One OSAC network attachment replaces the source settings in place. The number of source interfaces does not limit eligibility. Storage changes are limited to managing the original boot disk as a full OSAC Volume in the supported configuration. [User]
- Adoption may put the tenant or project over quota. At handoff, OSAC counts the VM and its boot disk toward quota. Normal quota rules apply after handoff. [User]
- Document adoption eligibility, the CLI/API workflow, and recovery. [Clarify: R3.Q1]

## Out of Scope

- Migrating VMs or preparing a destination, installing or registering clusters, and discovering fleets of existing VMs. No direct reads of OpenShift Virtualization resources through the OSAC CLI or API.
- New networking features, general storage import, new UI workflows, and automatic mapping of source labels. [Clarify: R1.Q2] [Clarify: R7.Q1] [User]

Bringing existing clusters under OSAC management and automatic source-label mapping remain broader OSAC-4661 requirements until delivered or explicitly assigned. [Clarify: R1.Q1] [Clarify: R7.Q1]

## User Stories

### Cloud Provider Admin

- As an authorized Cloud Provider Admin, I want to submit an adoption request through the OSAC CLI or API so that the tenant can manage the same VM, with its machine identity, applications, and data intact. I supply the VM's namespace, name, and UID, and select the tenant, project, an existing Subnet, one or more SecurityGroups, an InstanceType, and a boot StorageTier. Adoption starts on submission. [Clarify: R1.Q2] [Clarify: R13.Q1] [User]
- As an authorized Cloud Provider Admin, I want OSAC to verify the VM and boot disk before changing either so that it does not take over the wrong workload. OSAC refuses adoption if it cannot verify the VM, lacks required OpenShift access, or the VM already has a ComputeInstance. It reports that the VM is already managed only when I can see that ComputeInstance. [Clarify: R9.Q2] [Clarify: R13.Q1] [User]
- As an authorized Cloud Provider Admin, I want to check progress and see the result through the CLI or API so that I know when the VM is ready to manage or what to fix. OSAC reports why adoption failed and what needs recovery. [Clarify: R3.Q1] [Clarify: R4.Q4] [User]
- As an authorized Cloud Provider Admin, I want to retry safely so that a lost response or concurrent request does not adopt the same VM or boot disk twice. [Clarify: R9.Q2] [User]
- As an authorized Cloud Provider Admin, I want OSAC to preserve the VM's prior power state when safe so that adoption minimizes downtime. OSAC resizes CPU or memory in place if needed. OSAC does not start a VM that was already stopped when adoption began. If OSAC needs to stop a running VM during adoption, it stops it gracefully, never by force, and restarts it when safe. If OSAC cannot restore the prior power state, it reports why. [Clarify: R7.Q3] [Clarify: R8.Q4] [Clarify: R9.Q3] [Clarify: R13.Q1] [User]

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want traffic on the OSAC network to follow the selected SecurityGroups during and after adoption so that other tenants stay isolated. OSAC refuses adoption if it cannot enforce the selected policies. [Clarify: R3.Q3] [User]
- As a Cloud Infrastructure Admin, I want OSAC to manage the original boot disk without copying it or allocating a replacement so that adoption preserves the workload's data. OSAC refuses adoption if it cannot preserve the disk or provide the required VM and Volume operations. [Clarify: R7.Q2] [User]

### Tenant Admin / Tenant User

- As an authorized Tenant Admin or Tenant User, I want to list and inspect the adopted ComputeInstance and its boot Volume so that I can find my organization's existing workload through OSAC. I cannot see or manage the ComputeInstance until adoption succeeds. [User]
- As an authorized Tenant Admin or Tenant User, I want to open the adopted VM's console so that I can access its guest without switching to OpenShift Virtualization. [Clarify: R4.Q2]
- As an authorized Tenant Admin or Tenant User, I want to manage the VM and boot Volume like other VMaaS VMs and their boot Volumes in the same OSAC release so that I do not need a separate workflow. This includes normal metadata behavior and authorized deletion. If the VM was already stopped when adoption began, networking finishes on its first normal start after adoption, as it does for a VM created stopped. [Clarify: R7.Q1] [Clarify: R8.Q2] [Clarify: R10.Q3] [User]

## Assumptions

- Cloud Provider Admins authorized for the target tenant and project are trusted to authorize adoption, including later management and deletion under normal tenant permissions. [Clarify: R13.Q1] [User]
- The authorized Cloud Provider Admin's submission authorizes OSAC to take over the VM and its data when adoption succeeds. No separate agreement from the existing owner is required. The existing owner remains responsible until adoption succeeds. If adoption fails, OSAC must not delete the original VM or disk. Both remain with that owner. [Clarify: R5.Q1] [Clarify: R5.Q4] [User]
- After adoption succeeds, the VM is managed only through OSAC. Users and other management tools must not change it outside OSAC; OSAC cannot prevent such changes. [Clarify: R7.Q4] [Clarify: R12.Q1]
- The tenant is not deleted during the MVP. This assumption does not waive tenant isolation or existing data-safety protections. [Clarify: R9.Q4]

## Dependencies

- **Pilot qualification:** Record one VM operating system, OSAC and OpenShift versions, network, and storage backend. Use a disposable VM to verify that the same VM and boot disk become a ComputeInstance and a full OSAC Volume without a rebuild or copy. Verify supported VM and Volume operations, console access, and isolation on the selected network. Verify that adoption leaves a stopped VM stopped and that networking finishes on its first normal start. Only the tested combination qualifies. [Clarify: R4.Q3] [Clarify: R6.Q1] [Clarify: R7.Q2] [Clarify: R8.Q2] [User]
- **Recovery:** The existing owner coordinates repair of a partial adoption with an authorized OSAC administrator; the requester receives status and can escalate. [Clarify: R6.Q3]

---

## Provenance

Authored: draft @ prd 0.11.5 - cd88680, workspace slintes/OSAC-4661 @ 6d1dae702 (86 behind origin/main)
Final: revise @ prd 0.13.0 - 88d2544, workspace slintes/OSAC-4661 @ 641925b97 (21 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"641925b97","source_repo_branch":"slintes/OSAC-4661","commits_behind_main":21,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond","revise","manual-edit","revise","revise","revise","respond","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
