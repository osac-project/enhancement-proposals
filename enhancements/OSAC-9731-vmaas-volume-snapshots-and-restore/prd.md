# Enable OSAC volume snapshots and restore for VMaaS

| Field | Value |
|-------|-------|
| Author(s) | Tzif |
| Jira | [OSAC-9731](https://redhat.atlassian.net/browse/OSAC-9731) |
| Date | 2026-12-30 |

## Problem Statement

Today, when a Kubernetes `VolumeSnapshot` references an OSAC CSI-backed VM
disk on a VMaaS workload cluster, OSAC cannot register and track the snapshot
or fulfill the request on the storage backend. The OSAC CSI driver also
lacks support for provisioning a replacement disk from that snapshot.
These gaps prevent workloads from recovering a disk's point-in-time contents.

## In Scope

OSAC 0.7 extends the OSAC CSI driver, Fulfillment's private Volume API, and
the OSAC Volume Operator to fulfill two storage requests on VMaaS workload
clusters. Each starts with a Kubernetes resource already present on the
cluster. [User]

- **Snapshot** — A `VolumeSnapshot` references the persistent volume claim
  (PVC) of an OSAC CSI-backed VM disk. OSAC registers the snapshot and
  requests point-in-time capture on the storage backend, including when
  the disk is attached to a running VM. [Clarify: R1.Q1] [User]
- **Recovery** — A new PVC references a ready `VolumeSnapshot` as its data
  source. OSAC provisions a replacement disk from that snapshot.
  [Clarify: R1.Q2] [User]

The backend must support both operations. To keep the 0.7 proof of concept
minimal, OSAC requires the `Delete` policy on the snapshot class. This
avoids a separate workflow for managing snapshots after deletion of the
Kubernetes `VolumeSnapshot`. [User]

OSAC manages each volume snapshot as a distinct storage resource and is the
source of truth for its lifecycle and status. After the source PVC is
deleted, a ready snapshot must remain usable to provision a replacement
volume as long as the corresponding `VolumeSnapshot` exists. This supports
in-place restore workflows that delete the original PVC before creating
its replacement. Deleting the `VolumeSnapshot` removes the underlying
storage snapshot. [User]

Volume snapshots inherit the source volume's tenant and project. Only
authorized users and services within that scope can view, use, or delete
them. Deleting the source PVC leaves the snapshot's tenant and project
unchanged. [User]

## Out of Scope

- Workflows that submit the `VolumeSnapshot` or replacement PVC to the
  workload cluster. This Feature adds no tenant actions or permissions to
  initiate VM or volume snapshots or restores. [User]
- Whole-VM orchestration, including VM power state, PVC name reuse during
  restore, and cleanup of VM snapshots when a ComputeInstance is deleted.
  [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55) [Clarify: R1.Q2]
- Standalone volume snapshot workflows through the OSAC public API and
  console. [OSAC-48](https://redhat.atlassian.net/browse/OSAC-48)
- Snapshots and recovery for Realm-backed Pure FlashBlade volumes.
  [OSAC-2117](../OSAC-2117-pure-storage-flashblade/design.md#volumesnapshotclass-creation) [User]
- The `Retain` deletion policy and recovery from retained snapshots after
  the Kubernetes `VolumeSnapshot` is deleted. OSAC will decide whether to
  support `Retain` as part of its future snapshot retention policy. [User]
- Volume expansion and UI work.

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want OSAC to automatically register
  and manage every `VolumeSnapshot` for a supported OSAC CSI-backed VM disk
  on a VMaaS workload cluster so that I can track its lifecycle in OSAC.
  [User]
- As a Cloud Infrastructure Admin, I want the OSAC CSI driver to report
  snapshot readiness and failure reasons from OSAC to Kubernetes so that
  I can tell when recovery is possible and diagnose failures.
  [Clarify: R2.Q1] [User]
- As a Cloud Infrastructure Admin, I want OSAC to provision a volume when
  a new PVC references a ready snapshot so that the workload recovers the
  disk contents captured at that point in time. [Clarify: R1.Q2] [User]
- As a Cloud Infrastructure Admin, I want deleting a `VolumeSnapshot` to
  remove the corresponding OSAC and backend snapshots so that obsolete
  recovery points stop consuming storage. [Clarify: R2.Q1] [User]

**Success criteria on a VMaaS workload cluster**

- **Recovery** — The test runs independently of whole-VM restore. It writes
  and flushes known data A to an OSAC CSI-backed disk attached to a running
  VM, then supplies a `VolumeSnapshot` for the disk's PVC while the VM keeps
  running. Verify that OSAC automatically registers the snapshot. Once OSAC
  reports it as ready, overwrite A with different data B on the source disk.
  Flush the write and read back B from the source. The test then supplies
  a new PVC that references the `VolumeSnapshot` as its data source. Verify
  that OSAC provisions a replacement disk and that the same location on it
  contains A and excludes B. [Clarify: R1.Q1] [User]
- **Failure reporting** — If snapshot creation fails, OSAC records and reports
  the failure and its cause. [Clarify: R2.Q1] [User]
- **Status propagation** — The OSAC CSI driver communicates snapshot status
  to Kubernetes. The corresponding `VolumeSnapshot` reflects the readiness
  or failure reported by OSAC, including the reason for a failure.
  [Clarify: R2.Q1] [User]
- **Recovery after source PVC deletion** — Repeat the recovery check through
  verification of B on the source disk. Record the OSAC snapshot ID, detach
  the disk, and delete the source PVC. Leave the `VolumeSnapshot` in place.
  Once PVC deletion completes, verify that OSAC still reports the same
  snapshot ID as ready. Then provision a replacement disk with a new PVC
  that references that `VolumeSnapshot`. Verify that the same location on
  the replacement disk contains A and excludes B. [User]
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
- [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55) will use these
  storage operations for whole-VM snapshots and restores. KubeVirt will
  rely on OSAC to report readiness and failures and to clean up deleted
  snapshots. [User]

---

## Provenance

Authored: revise @ prd 0.13.1 - 65f7773, workspace OSAC-9185-vmaas-disk-registration @ 7e81224f9
Phases: draft, revise, revise, revise, revise, respond, respond, respond, respond, respond, revise, revise, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"65f7773","source_repo":"7e81224f9","source_repo_branch":"OSAC-9185-vmaas-disk-registration","commits_behind_main":0,"commits_ahead_main":897,"main_ref":"main","phases":["draft","revise","revise","revise","revise","respond","respond","respond","respond","respond","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
