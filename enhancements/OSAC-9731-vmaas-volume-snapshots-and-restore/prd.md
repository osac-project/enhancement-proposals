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
snapshots for OSAC CSI-backed VM disks, including disks attached to running
VMs on VMaaS workload clusters. [Clarify: R1.Q1] [User]

OSAC manages each volume snapshot as a distinct storage resource and is the
source of truth for its lifecycle and status. Deleting the source volume or
its ComputeInstance alone leaves a ready snapshot available for recovery.
If the whole-VM workflow deletes a `VolumeSnapshot` during cleanup, the
snapshot's deletion policy applies. [User]

## Out of Scope

- Whole-VM snapshot and restore orchestration, including VM power state and
  whether KubeVirt reuses the original persistent volume claim (PVC) names.
  [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55) [Clarify: R1.Q2]
- Standalone volume snapshot workflows through the OSAC public API and
  console. [OSAC-48](https://redhat.atlassian.net/browse/OSAC-48)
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

- As a Cloud Infrastructure Admin, I want snapshot deletion to honor the
  `VolumeSnapshotClass` deletion policy (`Delete` or `Retain`) I configure
  for the OSAC CSI driver so that I can control storage consumption and
  data retention. [Clarify: R2.Q1] [User]

**Success criteria on a VMaaS workload cluster**

- **Recovery** — OSAC reports when a snapshot of a disk attached to a running
  VM is ready to use. Data read from a replacement disk provisioned from that
  snapshot matches the known data written and flushed to the source disk
  before the snapshot. [Clarify: R1.Q1] [User]
- **Failure reporting** — If snapshot creation fails, OSAC records and reports
  the failure and its cause. [Clarify: R2.Q1] [User]
- **Status propagation** — The OSAC CSI driver communicates snapshot status
  to Kubernetes. The corresponding `VolumeSnapshot` reflects the readiness
  or failure reported by OSAC, including the reason for a failure.
  [Clarify: R2.Q1] [User]
- **Source deletion** — Repeat the recovery check in two separate cases.
  After the snapshot is ready, delete the detached source volume in one
  case and the ComputeInstance in the other. Leave the `VolumeSnapshot`
  in place. In each case, verify that OSAC still reports the same snapshot
  ID as ready and that a new disk provisioned from it contains the captured
  data. [User]
- **Snapshot deletion** — Create two snapshots using separate OSAC CSI
  `VolumeSnapshotClass` resources, one with `deletionPolicy` set to `Delete`
  and the other to `Retain`. For each snapshot, verify through Fulfillment’s
  private API that the OSAC snapshot is ready and record its ID. Delete
  the corresponding Kubernetes `VolumeSnapshot`. Once deletion completes,
  query the same ID again and independently check Kubernetes and the
  storage backend.
  [Clarify: R2.Q1] [User]
  - **`Delete`** — The API reports the OSAC snapshot as deleted or returns
    “not found” for that ID. The `VolumeSnapshotContent` and backend snapshot
    are gone.
  - **`Retain`** — The API returns the same OSAC snapshot, still ready for
    recovery. The `VolumeSnapshotContent` and the backend snapshot it
    references both remain.

## Dependencies

- A Cloud Infrastructure Admin provides the `VolumeSnapshotClass` for the
  OSAC CSI driver on the VMaaS workload cluster and sets its deletion
  policy. This Feature uses the existing class. [User]
- The storage backend must support snapshots of disks in use and provisioning
  new volumes from snapshots. [Clarify: R1.Q1]
- OSAC-Storage coordinates shared snapshot support with the CaaS effort.
  VMaaS requires its own workload-cluster recovery check.
  [OSAC-4589](https://redhat.atlassian.net/browse/OSAC-4589)
- In the whole-VM snapshot and restore workflow, KubeVirt requests disk
  snapshots, tracks readiness and failures, and uses the snapshots to
  provision replacement disks. It also relies on snapshot deletion for
  cleanup. [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55) [User]

---

## Provenance

Authored: respond @ prd 0.13.1 - 65f7773, workspace OSAC-9185-vmaas-disk-registration @ 7e81224f9
Phases: draft, revise, revise, revise, revise, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"65f7773","source_repo":"7e81224f9","source_repo_branch":"OSAC-9185-vmaas-disk-registration","commits_behind_main":0,"commits_ahead_main":897,"main_ref":"main","phases":["draft","revise","revise","revise","revise","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
