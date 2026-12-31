# Testplan — OSAC-9178

## Overview

- **Feature:** OSAC-9178 — Volume attachment management (design:
  `vmaas-vast-attach-detach`)
- **Total test cases:** 32
- **Requirements covered:** 14 of 14 (all PRD user stories)
- **Interface changes covered:** 6 of 6
- **Counting:** the index lists 27 test cases. Four are parameterized (TC-USTU1-01, TC-USTA2-01, TC-USTA3-01, TC-USCIA3-01) and expand to 32 executed cases.

Requirements are the PRD user stories: US-TU-1…5 (Tenant User), US-TA-1…3
(Tenant Admin), US-CIA-1…5 (Cloud Infrastructure Admin), US-CPA-1 (Cloud
Provider Admin). Interface changes are the design's IC-1…IC-6. Most cases
run end to end on a deployed VMaaS workload cluster with a real VAST block
tier. CLaaS workloads take the same path but are not validated in this
increment. Binding-level assertions use `VolumeAttachments.Get` — the volume
record carries no attachment data.

## Validation Index

- [Acceptance scenarios](#test-case-index)
- [Qualification gates](#qualification-gates) — environment and evidence prerequisites
- [Validation grounding](#validation-grounding) — per-tier owners, suites and commands

## Validation Grounding

| Tier | Cases | Owner | Suite and command | Directory | Dependencies | Status |
|---|---|---|---|---|---|---|
| Unit, fulfillment | TC-USTA2-01, TC-USTA2-02, TC-USTA3-01, TC-GRAIL-01 through TC-GRAIL-05 (binding validation, OPA, guard rails) | fulfillment-service team | `ginkgo run --timeout 10m internal/...` (focused suites) | `fulfillment-service/` | fakes | proposed |
| Unit, operator | TC-USCIA1-01 (controller and feedback projection) | osac-operator team | `make test` (envtest) | `osac-operator/` | envtest hub | proposed |
| Contract, CSI | TC-USTU1-02, TC-USTU1-03, TC-USTU4-02 (volumeContext transport, publish idempotency, missing-node unpublish) | osac-csi-driver team | `make test` (CSI sanity) | `osac-csi-driver/` | fake vendor, fulfillment stub | proposed |
| E2E, deployed | TC-USTU1-01 through TC-USCPA1-01 (all remaining cases) | Storage QE team | `pytest tests/e2e/storage/test_volume_attachments.py -v` (proposed file) | `tests/e2e/` | real Fulfillment, real CSI, real VAST array | proposed |

The E2E file is proposed: the existing `tests/e2e/storage/` suites cover provisioning but not the CSI-to-mounted-workload attach path, so this plan adds `test_volume_attachments.py` to that directory. Prerequisites for the deployed tier are QG-02 and QG-03. No case uses a faked storage backend.

## Test Case Index

| ID | Scenario | IC | Priority |
|----|----------|----|----------|
| TC-USTU1-01 | VM with VAST-backed boot or data disk attaches through Fulfillment (parameterized) | IC-4 | critical |
| TC-USTU1-02 | Repeated publish for the same volume and node is idempotent | IC-1 | high |
| TC-USTU1-03 | CreateVolume stores tenant and project in the volumeContext | IC-4 | high |
| TC-USTU2-01 | Data written in the VM survives stop/start | IC-4 | critical |
| TC-USTU3-01 | Stopping the VM unpublishes without data loss | IC-4 | critical |
| TC-USTU4-01 | Deleting the VM leaves no binding behind | IC-4 | critical |
| TC-USTU4-02 | Unpublish proceeds when the node is gone | IC-1 | medium |
| TC-USTU5-01 | Explicit disk deletion after unpublish cleans the backing volume | IC-6 | critical |
| TC-USTU5-02 | Volume deletion while a binding is live is rejected | IC-6 | high |
| TC-USTA1-01 | Normal VM workflow uses the VAST tier without extra configuration | IC-4 | medium |
| TC-USTA2-01 | Cross-tenant or cross-project publish is refused (parameterized) | IC-1 | critical |
| TC-USTA2-02 | Publish to a foreign node is refused | IC-1 | critical |
| TC-USTA3-01 | Attachment permissions: reads inherit, mutations driver-only (parameterized) | IC-1 | high |
| TC-USCIA1-01 | Attach is coordinated through the hub binding | IC-2 | critical |
| TC-USCIA1-02 | Attach works with the vendor endpoint map removed | IC-5 | medium |
| TC-USCIA2-01 | Induced failure surfaces on the binding, the caller and the VM | IC-1, IC-3 | high |
| TC-USCIA2-02 | Binding state transitions are watchable | IC-3 | medium |
| TC-USCIA2-03 | Induced detach failure surfaces on the binding and VM | IC-1, IC-3 | high |
| TC-USCIA3-01 | Full flow works in both deployment topologies (parameterized) | IC-4 | critical |
| TC-USCIA4-01 | Transient failures retry automatically and complete | IC-1 | high |
| TC-USCIA5-01 | A second driver-role caller gets identical behavior | IC-1 | medium |
| TC-USCPA1-01 | CSP-managed tenant storage flow is unchanged | — | high |
| TC-GRAIL-01 | Single-writer uniqueness: second Create on different node rejected | IC-1 | critical |
| TC-GRAIL-02 | Concurrent Create vs volume Delete serialized by row lock | IC-1, IC-6 | critical |
| TC-GRAIL-03 | Same-binding idempotency: duplicate Create returns current state | IC-1 | high |
| TC-GRAIL-04 | Binding survives fulfillment restart | IC-1 | high |
| TC-GRAIL-05 | FAILED re-enters in-progress state on retry | IC-1 | medium |

## Test Cases

### US-TU-1: VM attaches VAST-backed disks when it starts, and each disk provisions exactly once

##### Shared Preconditions

- One deployed VMaaS workload cluster with a real VAST block tier, with the
  OSAC CSI driver and backend components installed
- A tenant with a configured VAST block storage tier
- NVMe driver and `nvme-cli` on all workload-cluster nodes

#### TC-USTU1-01: VM with VAST-backed boot or data disk attaches through Fulfillment (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | critical | automated |

**Steps:** 1. Create a VM with a VAST-backed disk of the parameterized type → 2. Wait for Running → 3. Read the binding with `VolumeAttachments.Get`
**Expected:**

| Parameter | Expected Result |
|-----------|-----------------|
| boot disk | VM boots and runs. The binding for the volume and node reports READY. Exactly one volume record exists for the disk key. |
| data disk | VM runs with the disk attached. The same binding assertions hold. |

#### TC-USTU1-02: Repeated publish for the same volume and node is idempotent

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Steps:** 1. Call `VolumeAttachments.Create` twice for the same volume and node with the same capability → 2. List the bindings for the volume
**Expected:** The second Create returns the binding's current state with no error. The list shows exactly one live binding for the volume.

#### TC-USTU1-03: CreateVolume stores tenant and project in the volumeContext

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. Call CreateVolume with a StorageClass carrying tenant and project
**Expected:** The response's volumeContext contains `osac.tenant` and `osac.project` with the correct values.

### US-TU-2: VM can write to and read from an attached VAST-backed disk

#### TC-USTU2-01: Data written in the VM survives stop/start

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | critical | automated |

**Steps:** 1. Write a marker file to the VAST-backed disk inside the running VM → 2. Stop and start the VM → 3. Read the marker file
**Expected:** The content read in step 3 matches what was written in step 1.

### US-TU-3: Stopping the VM unpublishes without data loss

#### TC-USTU3-01: Stopping the VM unpublishes without data loss

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | critical | automated |

**Steps:** 1. Stop the VM → 2. List the bindings for the volume → 3. Restart the VM and read the marker file
**Expected:** After step 2, no live binding remains for the volume. After step 3, a new binding reaches READY and the data is intact.

### US-TU-4: Deleting the VM unpublishes, and attachment state never outlives the VM

#### TC-USTU4-01: Deleting the VM leaves no binding behind

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | critical | automated |

**Steps:** 1. Delete the VM → 2. Wait for teardown → 3. List the bindings for the volume
**Expected:** No live binding remains, and no binding events arrive after teardown completes.

#### TC-USTU4-02: Unpublish proceeds when the node is gone

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | medium | automated |

**Steps:** 1. Remove the node (or simulate its removal) while a binding is live → 2. Call `VolumeAttachments.Delete` for the binding
**Expected:** The call succeeds and the binding is archived. Target absence does not block unpublish.

### US-TU-5: Explicitly deleting a disk cleans up its backing volume

#### TC-USTU5-01: Explicit disk deletion after unpublish cleans the backing volume

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | critical | automated |

**Steps:** 1. Unpublish the disk (stop or delete the VM) → 2. Delete the volume → 3. Check the VAST array
**Expected:** The volume record reaches DELETED. No backing volume with the volume's vendor ID remains on the array.

#### TC-USTU5-02: Volume deletion while a binding is live is rejected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | high | automated |

**Steps:** 1. With the VM running and the binding live, delete the volume
**Expected:** The delete fails with `FailedPrecondition` naming the binding. The volume and its data remain intact.

### US-TA-1: Workloads use the tenant's VAST tier through the normal VM workflow

#### TC-USTA1-01: Normal VM workflow uses the VAST tier without extra configuration

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | medium | automated |

**Steps:** 1. Create a VM from a catalog item or template whose disks reference the tenant's VAST block tier, with no storage-specific steps → 2. Wait for Running
**Expected:** The VM runs with all disks attached through Fulfillment. No operator action or non-standard configuration was required.

### US-TA-2: Attach and detach honor tenant and project ownership

#### TC-USTA2-01: Cross-tenant or cross-project publish is refused (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Steps:** 1. Using tenant A's identity, call `VolumeAttachments.Create` targeting the parameterized target
**Expected:**

| Parameter | Expected Result |
|-----------|-----------------|
| a volume of tenant B | `NotFound`. Tenant B's volume keeps no new binding. |
| a volume of tenant A in another project | `PermissionDenied`. No binding is created. |

#### TC-USTA2-02: Publish to a foreign node is refused

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Steps:** 1. Using tenant A's driver identity, call `VolumeAttachments.Create` naming a node that belongs to tenant B
**Expected:** The call is refused with `NotFound`. No binding is created.

### US-TA-3: Attach and detach follow volume permissions

#### TC-USTA3-01: Attachment permissions: reads inherit, mutations driver-only (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Steps:** 1. Call the binding operations with each parameterized identity
**Expected:**

| Parameter | Expected Result |
|-----------|-----------------|
| an identity that can read the volume | Get and List return the bindings. |
| the CSI driver's identity | Create and Delete proceed. |
| another identity authorized on the tenant's volumes, without the driver role | Create and Delete are refused. |

### US-CIA-1: Attach/detach is coordinated through the hub control plane

#### TC-USCIA1-01: Attach is coordinated through the hub binding

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Steps:** 1. Start a VM with a VAST-backed disk → 2. During attach, read the hub `VolumeAttachment` CR → 3. After attach, read it again
**Expected:** The CR named for the volume and node exists with the tenant annotation, progressing PENDING → ATTACHING → READY. The operator, not the driver, performed the vendor publish (no direct vendor connection from the workload cluster).

#### TC-USCIA1-02: Attach works with the vendor endpoint map removed

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | medium | automated |

**Steps:** 1. Deploy the driver with no vendor endpoint map and the explicit csi-attacher timeout → 2. Start a VM with a VAST-backed disk
**Expected:** The attach succeeds through the Fulfillment path. The driver never attempts a direct vendor-controller connection.

### US-CIA-2: Failures are recorded on the attachment and reach the caller and the VM workflow

#### TC-USCIA2-01: Induced failure surfaces on the binding, the caller and the VM

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-3 | high | automated |

**Steps:** 1. Make the vendor controller unreachable → 2. Start a VM with a VAST-backed disk → 3. Read the binding, the driver's result and the VM storage status → 4. Restore the vendor
**Expected:** The binding reports FAILED with a structured reason. The driver's poll returns the failure, so external-attacher records it and the VM's storage status shows it. The attach attempt appears in the same log stream as volume operations. After step 4, the retry converges the binding to READY.

#### TC-USCIA2-02: Binding state transitions are watchable

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | medium | automated |

**Steps:** 1. Watch the fulfillment event stream filtered to `volume_attachment` events (existing events API) → 2. Attach and then detach a disk
**Expected:** Events for the PENDING, ATTACHING, READY and DELETING transitions arrive on the stream while the operations run.

#### TC-USCIA2-03: Induced detach failure surfaces on the binding and VM

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-3 | high | automated |

**Steps:** 1. Start a VM with a VAST-backed disk (attach succeeds) → 2. Make the vendor controller unreachable → 3. Stop the VM → 4. Read the binding, the driver's result and the VM storage status → 5. Restore the vendor
**Expected:** The binding stays in FAILED with a structured reason during step 4. The driver's poll returns the failure and the VM storage status shows it. After step 5, the retry converges the binding to archived.

### US-CIA-3: Same attach/detach behavior in both deployment topologies

#### TC-USCIA3-01: Full flow works in both deployment topologies (parameterized)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | critical | automated |

**Steps:** 1. Deploy the driver on the parameterized topology → 2. Run the cycle of TC-USTU1-01, TC-USTU2-01, TC-USTU3-01 and TC-USTU4-01
**Expected:**

| Parameter | Expected Result |
|-----------|-----------------|
| hub-hosted (hub is the workload cluster) | Every step passes with the same observable results. |
| remote workload cluster | Every step passes with the same observable results. No co-location assumption is exercised. |

### US-CIA-4: Attach and detach complete or report failure within a bounded time

#### TC-USCIA4-01: Transient failures retry automatically and complete

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Steps:** 1. Make the vendor controller unreachable → 2. Start a VM → 3. Restore the vendor without any manual intervention
**Expected:** The binding moves FAILED → ATTACHING → READY through automatic retries with backoff, converging within the suite's attach timeout of 10 minutes. No operator action is needed.

### US-CIA-5: Attach and detach behave identically for any authorized caller

#### TC-USCIA5-01: A second driver-role caller gets identical behavior

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | medium | automated |

**Steps:** 1. Perform Create, Get and Delete on a binding using a second identity carrying the CSI driver's role
**Expected:** Every operation behaves identically to the driver's calls: same validation, same error codes, same state transitions.

### US-CPA-1: CSP-managed tenants' existing storage path keeps working unchanged

#### TC-USCPA1-01: CSP-managed tenant storage flow is unchanged

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | high | automated |

##### Additional Preconditions

- A CSP-managed tenant whose DataVolumes do not pass through the OSAC CSI
  driver (registration by the VMaaS controller)

**Steps:** 1. Provision, attach, detach and clean up a disk for a CSP-managed tenant VM through the existing flow → 2. Compare with the pre-change baseline
**Expected:** Every step completes with the same outcomes as the baseline. No binding records are created for these disks.

### Guard-Rail Unit Cases (TC-GRAIL-01 through TC-GRAIL-05)

These unit cases prove the Guard Rails hold. They run in the fulfillment-service
unit tier with fakes, before any deployed validation.

#### TC-GRAIL-01: Single-writer uniqueness (Guard Rail 1)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

**Steps:** 1. Create two bindings for the same single-writer volume on different nodes
**Expected:** The second Create is rejected with `FailedPrecondition`. The first binding is unaffected.

#### TC-GRAIL-02: Concurrent Create versus volume Delete (Guard Rail 9)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-6 | critical | automated |

**Steps:** 1. Start a Create and a Volumes.Delete for the same volume concurrently
**Expected:** The shared volume-row lock serializes them. Either the binding is created before the delete (delete is rejected), or the delete completes first (Create gets `NotFound`).

#### TC-GRAIL-03: Same-binding idempotency (Guard Rail 2)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Steps:** 1. Call Create twice for the same (volume, node) with the same capability
**Expected:** The second call returns the current binding state. Only one binding exists.

#### TC-GRAIL-04: Binding survives restart (Guard Rail 6)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

**Steps:** 1. Create a binding in PENDING state → 2. Simulate a fulfillment restart → 3. Read the binding
**Expected:** The binding row persists with its state. The reconciler resumes projection.

#### TC-GRAIL-05: FAILED re-enters the in-progress state (Guard Rail 8)

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | medium | automated |

**Steps:** 1. Force a binding into FAILED → 2. Trigger a retry
**Expected:** The binding transitions FAILED → ATTACHING (or DELETING), and the retry proceeds with backoff.

## Qualification Gates

| ID | Requirements | Interfaces | Required evidence and acceptance criterion | Owner |
|----|--------------|------------|--------------------------------------------|-------|
| QG-01 | US-TU-1…US-CIA-5, US-CPA-1 | IC-1…IC-6 | The E2E suite passes on one deployed VMaaS workload cluster with a real VAST block tier, in both topologies. The run report shows all critical and high cases green. | Storage QE team |
| QG-02 | All E2E cases | — | VAST block tier preconfiguration complete: tenant with block storage enabled, view exposing the NVMe subsystem, VIP pool in the same tenant, storage-class parameters set. | Cloud Infrastructure Admin |
| QG-03 | All E2E cases | — | Every workload-cluster node has the NVMe driver and `nvme-cli` and storage-network reachability to the VAST cluster. | Infrastructure team |

## Gaps

### Requirement Coverage Gaps

All PRD requirements have test cases. US-CPA-1 exercises no new interface
(`—`): it is a non-interference requirement verified by regression on the
existing CSP-managed path.

### Interface Change Coverage Gaps

All interface changes are exercised by test cases.

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 32 |
| Critical | 14 |
| High | 12 |
| Medium | 6 |
| Low | 0 |
| Automated | 32 |
| Manual | 0 |
| Requirements with test cases | 14 / 14 |
| Interface changes with test cases | 6 / 6 |
