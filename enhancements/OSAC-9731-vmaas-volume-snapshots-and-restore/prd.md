# Enable OSAC volume snapshots and restore for VMaaS

| Field | Value |
|-------|-------|
| Author(s) | Tzif |
| Jira | [OSAC-9731](https://redhat.atlassian.net/browse/OSAC-9731) |
| Date | 2026-12-30 |

## Problem Statement

Tenants can use OSAC CSI-backed disks on VMaaS workload clusters. Today, they
lack an end-to-end way to capture a disk at a point in time and recover its
data on a replacement disk. If a change damages the data, the tenant cannot
recover the earlier contents through OSAC. Whole-VM recovery also depends on
this disk-level capability.

## In Scope

OSAC 0.7 covers volume snapshots and provisioning replacement disks from
snapshots for OSAC CSI-backed VM disks on VMaaS workload clusters. This
includes disks attached to running VMs. The backend must support both
operations, and the snapshot class must use the `Delete` policy.
[Clarify: R1.Q1] [User]

In the VMaaS workflow planned under
[OSAC-55](https://redhat.atlassian.net/browse/OSAC-55), Tenant Users request
a snapshot of their VM or restore it from a snapshot through the OSAC API,
CLI, or console. KubeVirt requests disk snapshots through Kubernetes
`VolumeSnapshot` resources and replacement disks through persistent volume
claims (PVCs) that reference those snapshots. Tenants need no direct access
to the workload cluster for either operation. [User]

OSAC manages each volume snapshot as a distinct storage resource and is the
source of truth for its lifecycle and status. Deleting the source volume or
its ComputeInstance alone leaves a ready snapshot available for recovery.
Deleting the Kubernetes `VolumeSnapshot`, including during whole-VM
cleanup, removes the underlying storage snapshot. [User]

Volume snapshots inherit the source volume's tenant and project. Only
authorized users and services within that scope can view, use, or delete
them. Snapshots retain this scope after the source volume or ComputeInstance
is deleted. [User]

## Out of Scope

- Whole-VM snapshot and restore orchestration, including VM power state and
  whether KubeVirt reuses the original PVC names.
  [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55) [Clarify: R1.Q2]
- Standalone volume snapshot workflows through the OSAC public API and
  console. [OSAC-48](https://redhat.atlassian.net/browse/OSAC-48)
- Snapshots and recovery for Realm-backed Pure FlashBlade volumes.
  [OSAC-2117](../OSAC-2117-pure-storage-flashblade/design.md#volumesnapshotclass-creation) [User]
- The `Retain` deletion policy and recovery from retained snapshots after
  the Kubernetes `VolumeSnapshot` is deleted. [User]
- Volume expansion and UI work.

## User Stories

### Tenant User / Cloud Infrastructure Admin

- As a Tenant User or Cloud Infrastructure Admin, I want to snapshot a disk
  while the VM keeps running so that I have a recovery point before making
  changes. [Clarify: R1.Q1]
- As a Tenant User or Cloud Infrastructure Admin, I want to know why a disk
  snapshot failed so that I can identify what to correct before retrying.
  [Clarify: R2.Q1]

### Tenant User

- As a Tenant User, I want to know when a disk snapshot is ready so that
  I can use it for recovery. [Clarify: R2.Q1]
- As a Tenant User, I want a replacement disk provisioned from a snapshot
  so that I can recover the data captured at that point in time. [Clarify: R1.Q2]
- As a Tenant User, I want to delete disk snapshots I no longer need so that
  I can keep only the recovery points I plan to use. [Clarify: R2.Q1]

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want deleting a `VolumeSnapshot` to
  remove the corresponding OSAC and backend snapshots so that obsolete
  recovery points stop consuming storage. [Clarify: R2.Q1] [User]

**Success criteria on a VMaaS workload cluster**

- **Recovery** — Test the storage path independently of whole-VM restore.
  Write and flush known data A to an OSAC CSI-backed disk attached to a
  running VM. Create a Kubernetes `VolumeSnapshot` of the disk's PVC while
  the VM keeps running. Once OSAC reports the snapshot as ready, overwrite
  A with different data B on the source disk. Flush the write and read back
  B from the source. Then create a new PVC that references the
  `VolumeSnapshot` as its data source. Verify that the same location on the
  replacement disk contains A and excludes B. [Clarify: R1.Q1] [User]
- **Failure reporting** — If snapshot creation fails, OSAC records and reports
  the failure and its cause. [Clarify: R2.Q1] [User]
- **Status propagation** — The OSAC CSI driver communicates snapshot status
  to Kubernetes. The corresponding `VolumeSnapshot` reflects the readiness
  or failure reported by OSAC, including the reason for a failure.
  [Clarify: R2.Q1] [User]
- **Source deletion** — Repeat the recovery check in two separate cases.
  After verifying B on the source and before creating the replacement PVC,
  detach and delete the source volume in one case and delete the
  ComputeInstance in the other. Leave the `VolumeSnapshot` in place. In
  each case, verify that OSAC still reports the same snapshot ID as ready.
  Provision the replacement disk from that snapshot and verify that the
  same location contains A and excludes B. [User]
- **Snapshot deletion** — Use an OSAC CSI `VolumeSnapshotClass` with
  `deletionPolicy` set to `Delete`. Verify through Fulfillment’s private API
  that the snapshot is ready and record its OSAC ID. Delete the Kubernetes
  `VolumeSnapshot`. Once deletion completes, verify that the API reports
  the same ID as deleted or returns “not found”. Independently verify
  that the `VolumeSnapshotContent` and backend snapshot are gone.
  [Clarify: R2.Q1] [User]

## Dependencies

- OSAC automatically provisions and manages a matching `VolumeSnapshotClass`
  with the `Delete` policy for supported storage tiers on VMaaS workload
  clusters. Snapshot class provisioning and cleanup follow the tenant
  storage lifecycle. [User]
- The storage backend must support snapshots of disks in use and provisioning
  new volumes from snapshots. [Clarify: R1.Q1]
- OSAC-Storage coordinates shared snapshot support with the CaaS effort.
  VMaaS requires its own workload-cluster recovery check.
  [OSAC-4589](https://redhat.atlassian.net/browse/OSAC-4589)
- KubeVirt relies on disk snapshot status to track readiness and failures
  and on snapshot deletion for whole-VM cleanup.
  [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55) [User]

---

## Provenance

Authored: respond @ prd 0.13.1 - 65f7773, workspace OSAC-9185-vmaas-disk-registration @ 7e81224f9
Phases: draft, revise, revise, revise, revise, respond, respond, respond, respond, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"65f7773","source_repo":"7e81224f9","source_repo_branch":"OSAC-9185-vmaas-disk-registration","commits_behind_main":0,"commits_ahead_main":897,"main_ref":"main","phases":["draft","revise","revise","revise","revise","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
