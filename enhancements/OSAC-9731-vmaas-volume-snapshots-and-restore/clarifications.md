# Clarification Log — OSAC-9731

## Status

- **Rounds completed** — 2
- **Open gaps** — 0
- **Exit criteria met** — Yes

## Round 1 — VMaaS disk recovery

### R1.Q1 — VM state and data verification

Should the 0.7 acceptance test snapshot a disk attached to a running VM, and what data must be present on the replacement disk?

#### Answer

Validate the snapshot while the VM is running. Write and flush known data before taking the snapshot. Provision a replacement disk and read it back to verify that it contains the captured data.

#### Impact

The VMaaS acceptance test exercises snapshot creation for an attached disk in use and verifies the contents of a volume provisioned from that snapshot.

#### Decision (D1)

On a VMaaS workload cluster, write and flush known data to an OSAC CSI-backed disk attached to a running VM. Create a Kubernetes `VolumeSnapshot` of the disk, provision a replacement disk from it, and verify that the replacement contains the captured data.

---

### R1.Q2 — Disk restore and whole-VM restore

What does restore mean in this Feature, and where are VM power-state requirements for whole-VM restore defined?

#### Answer

This Feature delivers the disk snapshot side. Restoring a disk means provisioning a replacement disk from the snapshot. Whole-VM restore is owned by [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55).

#### Impact

The PRD describes a storage prerequisite that OSAC-55 can use for whole-VM snapshot and restore. The Private Volume API and Volume Operator Epic owns backend-specific operations, and the CSI Epic owns the Kubernetes-facing disk workflow.

#### Decision (D2)

OSAC-9731 delivers disk snapshots and provisioning replacement disks from snapshots. OSAC-55 owns whole-VM orchestration, including VM power-state requirements for whole-VM restore.

## Round 2 — Snapshot lifecycle

### R2.Q1 — Snapshot failure reporting and deletion

Should 0.7 include explicit acceptance criteria for snapshot failure reporting and deletion?

#### Answer

Yes. This Feature includes failure reporting and volume snapshot deletion.

#### Impact

Add separate acceptance checks for observing a failed disk snapshot through Kubernetes and deleting a volume snapshot according to its snapshot class policy. The successful recovery test covers snapshot readiness by provisioning the replacement disk from the completed snapshot. Failure reporting lets [OSAC-55](https://redhat.atlassian.net/browse/OSAC-55) surface disk snapshot failures in a whole-VM workflow. Deletion gives it a way to clean up backing volume snapshots according to policy.

#### Decision (D3)

OSAC-9731 includes Kubernetes-visible volume snapshot failure reporting and deletion that honors the snapshot class policy. Cover both behaviors in the 0.7 acceptance criteria.
