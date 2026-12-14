# Testplan — OSAC-4661

## Overview

- **Feature:** OSAC-4661 — Adopt an existing OpenShift Virtualization VM in place.
- **Baseline:** This plan tests the adoption behavior described in the [design](design.md) and [PRD](prd.md). The test headings group unnumbered PRD clauses.
- **Total test cases:** 50 scenarios (18 TC IDs; parameter rows count individually).
- **Requirements with planned cases:** 7 of 8. DOC is documentation-only.
- **Interface changes with planned cases:** 4 of 4. Planned coverage is not executed evidence. No adoption suite or qualifying deployment has been demonstrated.

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-REF-01 | Concurrent claim and lost-response recovery | IC-1 | critical |
| TC-REF-02 | Duplicate Create preserves ComputeInstance visibility | IC-1 | high |
| TC-AUTH-01 | Adoption role checks | IC-1 | critical |
| TC-AUTH-02 | Operator reads and writes without requester OpenShift access | IC-3 | critical |
| TC-SAFE-01 | Automatic apply uses current checks only | IC-2 | critical |
| TC-SAFE-02 | Recover interrupted pre-commit stop | IC-3 | critical |
| TC-SAFE-03 | Unsafe power restoration leaves VM halted | IC-2 | high |
| TC-SAFE-04 | Adoption resumes with the same boot Volume and ComputeInstance | IC-3 | high |
| TC-SAFE-05 | Apply or undo a required resize on the original VM | IC-3 | critical |
| TC-COMPAT-01 | Refuse incompatible source or environment | IC-1 | critical |
| TC-COMPAT-02 | Policy holds through qualified handoff | IC-3 | critical |
| TC-DAY2-01 | Adopted and OSAC-created VMs use the same lifecycle | IC-4 | high |
| TC-DAY2-02 | Attached disk protected; authorized teardown follows native policy | IC-4 | critical |
| TC-DAY2-03 | Console handshake cannot open a replacement VM | IC-4 | critical |
| TC-DAY2-04 | AAP updates only the verified VM | IC-4 | critical |
| TC-LIMITS-01 | Adoption can exceed quota | IC-3 | critical |
| TC-LIMITS-02 | Meter only the handed-off workload once | IC-4 | high |
| TC-PILOT-01 | Qualify one real guest and backing disk | IC-4 | critical |

## Test Cases

### REF: Verified reference, duplicate prevention and lost-response recovery

##### Shared Preconditions

- Fulfillment API and PostgreSQL run with two requesters. Fixture pins a source with an eligible authoritative snapshot and UID; no physical provider is exercised here.

#### TC-REF-01: Concurrent claim and lost-response recovery

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

##### Steps

1. Send two Create calls at the same time for the same VM UID. Drop the successful response and hold handoff until both calls finish.
2. List adoption requests by VM UID. Use the returned ID to Get status. Finish handoff and list the tenant’s ComputeInstances.
3. After handoff, submit an adoption for a different VM UID in another tenant. The source fixture reports a different PVC and PV but the same verified backend disk ID as the first VM. All other eligibility checks pass.

##### Expected Results

- One Create starts adoption. The other returns `ALREADY_EXISTS`. List finds one request for that VM, Get reports its status, and handoff produces one ComputeInstance.
- Fulfillment refuses the second adoption as a duplicate. It does not hand off another ComputeInstance or register another boot Volume. The original ComputeInstance and Volume are unchanged.

#### TC-REF-02: Duplicate Create preserves ComputeInstance visibility

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

**Steps:** Use the same source VM fixture in two separate runs. In both, submit adoption as a Cloud Provider Admin and supply the VM’s UID.

- In the first run, an OSAC-created ComputeInstance is visible through normal Get and links to the VM by cluster, namespace, and name. The link does not store the VM’s UID.
- In the second run, another adoption is already underway. Normal Get hides its unfinished ComputeInstance.

**Expected:** The first Create returns `ALREADY_EXISTS` because the VM is already managed. The second returns `ALREADY_EXISTS` because an adoption request already exists. It does not expose the unfinished ComputeInstance. Neither call starts operator inspection.

### AUTH: OSAC authorization and operator access

#### TC-AUTH-01: Adoption role checks (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

##### Steps

1. For each caller in the table, use private Create to submit adoption for an existing tenant and a project in that tenant. Check the response and whether the request reaches operator inspection.
2. Use private List with the source VM UID, then private Get with the adoption ID. Try both as the requester, a different Cloud Provider Admin, a tenant caller, and the requester after losing the built-in role. Verify public gRPC and REST expose none of these operations.

##### Expected Results

| Caller | Expected result |
|---|---|
| Tenant Admin | `PERMISSION_DENIED`; no adoption request ID or CI. |
| Tenant User | `PERMISSION_DENIED`; no adoption request ID or CI. |
| Cloud Provider Admin with the built-in `cloud-provider-admin` role and no separate tenant or project assignment | Create returns an adoption request ID. The request reaches operator inspection. |

Denied Create requests disclose no source or destination details and do not reach inspection. List returns the matching request and Get returns its status only for callers with the built-in `cloud-provider-admin` role. Other callers receive no request details.

#### TC-AUTH-02: Operator reads and writes without requester OpenShift access (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

##### Preconditions

- Use Fulfillment, the installed operator and real OpenShift RBAC. Use a Cloud Provider Admin with the built-in `cloud-provider-admin` role but no direct access to the source in OpenShift. Pin an eligible VM and its dependencies by identity.

##### Steps

1. Submit the request using only OSAC login. Apply the operator permission change at the phase in the table. Verify the workload API calls run as the operator and no workload write or new network attachment occurs during inspection.
2. Verify that inspection writes results to the hub `ComputeInstanceAdoption` status and that Fulfillment shows the matching result in the CLI. Verify that inspection does not change the source, publish a ComputeInstance or Volume, or enable normal VM management. If inspection passes, let it progress without another API write. Check the decision, source state, and published records.

##### Expected Results

| Operator permission | Expected result |
|---|---|
| All required permissions in place | Operator verifies the source and reports facts. It repeats the reads and applies required changes without another admin action. Fulfillment commits the verified VM and disk without requester OpenShift access. |
| Deny the required VM read before inspection | `WORKLOAD_ACCESS_DENIED`; report **Cannot adopt**, with no source change or published records. |
| Deny a required PVC or PV read after inspection but before apply | `WORKLOAD_ACCESS_DENIED`; the previous check is insufficient. No source change or published records; do not reveal denied content. |
| Deny the required VM patch after inspection | `WORKLOAD_ACCESS_DENIED`; no handoff or published records. Undo any changes already made by this attempt where safe and report recovery status. |

### SAFE: Automatic progress, preservation and recovery

##### Shared Preconditions

- Disposable running VM or fixture VM/VMI at the stated tier, valid pinned UID, preserved boot identity, a safe target namespace, and a Cloud Provider Admin with the built-in `cloud-provider-admin` role. Store the observed power intent and policy before the attempt.

#### TC-SAFE-01: Automatic apply uses current checks only (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | critical | automated |

##### Steps

1. Submit adoption for a supported `InstanceType` change that needs a graceful stop. Pause after read-only checks, apply the condition in the table and let the request continue. Use only Get after Create. Observe status and provider calls.

##### Expected Results

| Condition after checks | Expected result |
|---|---|
| All facts remain valid | Status shows the required changes. OSAC starts the work without another admin action. |
| Late result from a superseded internal check | Ignore the stale result. No writes or stop based on it. Continue only after current checks pass. |
| Target Subnet is no longer ready for the source namespace | Report why adoption cannot proceed; no network or VM change. |
| Selected tier now resolves to a different class | Report `STORAGE_CLASS_MISMATCH`; no sizing write, stop, Volume or ComputeInstance. |

#### TC-SAFE-02: Recover interrupted pre-commit stop

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

##### Steps

1. Submit adoption requiring a graceful stop and a network change. After changing the network settings, fail the next adoption action and restart the process before its acknowledgment is recorded.
2. Release the failure once verified identity, old policy and disk ownership are intact. Read recovery status, VM/VMI and boot reference; submit a new request after cleanup.

##### Expected Results

- No ComputeInstance or boot Volume is available through the OSAC API, and normal VM management stays off. The original VM UID and disk reference remain. Rollback restores the original interfaces, network settings, and power, and removes only changes made by this request. A new request after cleanup can reach preflight without duplicate stop/delete. With a replacement UID instead of the original, no prior write is replayed to the new object; use TC-SAFE-03 or TC-DAY2-03 for the distinct recovery/stream boundaries.

#### TC-SAFE-03: Unsafe power restoration leaves VM halted

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

##### Steps

1. Submit adoption requiring a stop. After the VM is halted, change the disposable fixture so neither the planned network nor the prior network can be verified for a safe restart.
2. Read status and attempt to start a new adoption before repair; then repair the old configuration and verify the owner can resume recovery.

##### Expected Results

- Status reports `RECOVERY_REQUIRED` and blocked restoration with a readable reason. No automatic restart, no public CI or Volume, and no move to another Subnet or removal of the existing VM/disk. A second request is refused until repair and claim release.

#### TC-SAFE-04: Adoption resumes with the same boot Volume and ComputeInstance

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | high | automated |

##### Steps

1. Adopt a running VM with a matching `InstanceType` and a boot disk not yet managed by OSAC. Pause after Fulfillment saves the boot `Volume` but before it links it to the `ComputeInstance`. Check the request status and record the Volume ID, ComputeInstance ID, and hub UID. As a tenant with normal project access, try Get, List, Update, a power change, Delete, and console access.
2. Restart Fulfillment and the operator. Let adoption resume without another Create. Use private Get with the adoption ID to check progress and the final result. Compare the saved IDs, VM UID, PVC/PV, and CSI handle.

##### Expected Results

- Before handoff, Get returns `NOT_FOUND`, List omits the instance from results and totals, and normal operations and console access are refused. No billing or disk reclaim starts. After handoff, the same ComputeInstance is visible and links to the same boot Volume at the selected tier.
- Resuming adoption does not create a duplicate attachment, repeat or undo adoption changes, or provision a VM or disk. Get reports current progress or the saved result without fabricating job history or marking later user changes applied. Console remains unavailable until OSAC verifies the saved links and observes the original VM running.

#### TC-SAFE-05: Apply or undo a required resize on the original VM (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

##### Steps

1. Record VM UID, VMI ownership if running, boot disk and network identities, and the original effective and configured size. Select a supported different type and submit the request.
2. Let the required stop (if any) and size change take effect. Apply `{handoff outcome}`, then read operation status, VM/VMI and public ComputeInstances.
3. After handoff, start the VM through OSAC. As soon as the VMI reports its IP, probe the guest from an allowed source and a denied source. Repeat after `NetworkReady=True`.

##### Expected Results

| Handoff outcome | Expected result |
|---|---|
| Allow verified restart and commit | The owned VMI runs at the selected size before commit. One ComputeInstance reports the selected type. VM UID and boot disk are unchanged; the original VM is connected to the target OSAC network. No AAP VM provisioning job runs. |
| Fail before commit after the size patch but before restart, with safe recovery still possible | OSAC restores original sizing, network configuration and power on the original VM. The boot disk is unchanged. No public ComputeInstance or provisioning job. Claim releases only after verified cleanup. |
| Source was already stopped; network policy is prepared | The original VM stays stopped with the selected size and network settings. The handed-off ComputeInstance points to that VM and Volume and reports `NetworkReady=False`. No VMI starts and no compute usage is emitted. On first start, the VM reports its new IP and reaches `NetworkReady=True`. Denied probes do not reach the guest once probing starts. Allowed probes reach the guest once the network is ready. This test does not verify traffic before the VMI reports its IP. If no probe ran before `NetworkReady=True`, record post-readiness coverage only. |
| Source was already stopped; network policy could not be prepared | Report why adoption cannot proceed. Do not start the VM or publish a ComputeInstance. |

### COMPAT: Existing disk, network and profile eligibility

#### TC-COMPAT-01: Refuse incompatible source or environment (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | critical | automated |

##### Steps

1. Submit adoption with `{one invalid fact}` and observe returned status and any provider actions, including manager feedback where applicable. Other fixture facts meet eligibility.

##### Expected Results

| One invalid fact | Expected result |
|---|---|
| VM UID at the supplied name differs from requester UID | `SOURCE_IDENTITY_CHANGED`; never prepares or writes to the replacement. |
| The VM has a second persistent disk | `FAILED_PRECONDITION`. No changes to the VM or its disks. |
| Boot mapping ends at an inventory-only Volume record | `FAILED_PRECONDITION` for unsupported storage; do not take over a disk already recorded by OSAC. |
| Request omits `StorageTier` | `INVALID_ARGUMENT`; no claim or source mutation. |
| Selected tier resolves to no `StorageClass` on the target | `FAILED_PRECONDITION`; report the missing mapping without selecting a default. |
| Selected tier resolves to more than one class on the target | `FAILED_PRECONDITION`; report the ambiguous mapping without picking a class. |
| Boot PVC class differs from the resolved class, though the CSI driver is the same | `STORAGE_CLASS_MISMATCH`; report expected and actual class to the authorized caller. No relabel, rebind, provisioning or disk copy. |
| Boot PVC class matches but its bound PV class differs | `STORAGE_CLASS_MISMATCH`; do not pass the class check from the PVC alone. No disk change or public records. |
| Both classes match but another VM references the same disk | `FAILED_PRECONDITION`; class match alone does not qualify the disk. No new Volume or disk change. |
| Request omits `Subnet` | `INVALID_ARGUMENT`; do not infer or default a Subnet. No attachment or VM change. |
| Selected Subnet's namespace differs from the VM's, even though another Subnet matches | `FAILED_PRECONDITION`; no fallback, move, attachment or source change. |
| Selected Subnet is not ready or does not support VMs | `FAILED_PRECONDITION`; no attachment or source change. |
| Native Kubernetes manager returns a different namespace | `FAILED_PRECONDITION`; do not move or patch the VM or publish a ComputeInstance. Clean up only attachment state created by this request. |
| Request omits `SecurityGroups` | `INVALID_ARGUMENT`; do not apply tenant defaults. |
| A selected group belongs to another `VirtualNetwork` | `INVALID_ARGUMENT`; do not bind the group or expose other tenant details. |
| Selected groups cannot preserve required access and isolation | `FAILED_PRECONDITION`; no network or VM change. |
| Request omits `InstanceType` | `INVALID_ARGUMENT`; no new claim, sizing write, stop or CI. |
| Selected `InstanceType` requires a GPU configuration change | `FAILED_PRECONDITION` for unsupported resize; no sizing write, stop or CI. |
| Deployment cannot account for adopted resources or protect a Volume in use | `FAILED_PRECONDITION` naming missing capability; no admissible plan or CI. |

#### TC-COMPAT-02: Policy holds through qualified handoff

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

##### Preconditions

- One running disposable VM in the selected Subnet's namespace, with two or more interfaces on other networks. The VM is not managed by OSAC and does not need a resize.

##### Steps

1. Record the VM UID, boot disk, and network settings. Adopt the VM onto the selected Subnet with the selected SecurityGroups. Probe allowed and denied traffic, including traffic from another tenant, through setup and handoff.

##### Expected Results

- The VM stops gracefully and restarts after network policy is in place. One OSAC interface replaces the original interfaces. The VM UID, namespace, and boot disk are unchanged.
- Allowed traffic works after setup. Denied traffic does not pass through the OSAC network during setup or after handoff. The same `NetworkAttachment` serves the ComputeInstance before and after handoff.

### DAY2: Native lifecycle, console and Volume behavior

##### Shared Preconditions

- Same-build native control and adopted VM with qualified OSAC/OpenShift identities, persistent backend and tenant network; record the documented supported native operations and teardown policy before running the case. Allow only test-owned disposable workloads.

#### TC-DAY2-01: Adopted and OSAC-created VMs use the same lifecycle

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

##### Steps

1. As authorized tenant, List/Get the adopted CI and the Volume bound to its original disk and update allowed metadata. Open serial and VNC using normal CLI/API and use a guest marker to distinguish the VM.
2. Stop, start, restart and change `instance_type` through the same APIs on both VMs; compare restart-required behavior, permissions and status. Cover all other supported operations in the same-release qualification matrix. Record which operator and AAP lifecycle tasks ran, whether the adopted boot resources were preserved, and whether any initial creation task ran.

##### Expected Results

- Normal resource permissions, metadata and recorded operation results match the native control; authorized reads show the same adopted Volume ID across operations and the original guest, both consoles open the intended guest, and unauthorized sessions expose neither endpoint nor bytes. The adopted `ComputeInstance` has no `DiskImage` reference, and its hub object has no image data. AAP completes power and resize operations without image or guest OS data. For the adopted VM, no initial provisioning task runs and no creation default is applied. Changes take effect with native readiness and conditions, while the VM UID, original boot disk and NIC remain and guest data survives.

#### TC-DAY2-02: Attached disk protected; authorized teardown follows native policy

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

##### Additional Preconditions

- Use an OSAC-created control with the same boot `StorageTier` as the adopted VM. Record that tier’s native reclaim policy before deletion.

##### Steps

1. Attempt direct authorized Volume Delete while its source VM references the disk, with both running and halted guest; inspect the Volume and backend.
2. Place a test-owned Secret with a name that native cleanup would look for but that does not belong to the adopted VM. Delete both ComputeInstances through the same API. Verify AAP deletes the adopted VM without image or guest OS data and without a prior provisioning job. Observe PVC/PV/backend per recorded native policy. If native VM deletion leaves a Volume that can be deleted through OSAC, delete the Volume for both VMs. Verify that the backing disks are kept or removed in the same way. Compare unrelated fixtures before and after.

##### Expected Results

- In-use Volume deletion is refused with the native documented error and leaves the Volume usable and data intact even while the VM is stopped. VM deletion only affects the pinned VM and authorized dependencies; retained or deleted disk matches the native control. Backend deletion, when intended, occurs only through the verified Kubernetes/CSI path, not a separate OSAC backend delete. No unrelated disk or Secret is affected, including the Secret whose name matches.

#### TC-DAY2-03: Console handshake cannot open a replacement VM

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

##### Steps

1. Obtain a normal session ticket for the adopted running VM. In an instrumented lab, pause one upstream handshake between point-of-action checks, replace the fixture instance under the old name with a new VM/guest UID, and resume. Issue a restart/delete attempt against the stale pinned binding afterward.
2. Establish controls: normal VMI restart under the same VM UID has a working console for a fresh ticket, and the replacement guest shows a different marker through an independent operator-authorized check.

##### Expected Results

- The old stream is rejected before any bytes or input pass; replacement marker never appears and replacement VM is never restarted or deleted. Legitimate VMI replacement of the same VM supports a fresh native session.

#### TC-DAY2-04: AAP updates only the verified VM (parameterized)

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

##### Steps

1. Use the installed operator and real AAP to update an active adopted ComputeInstance. Hold the test job at the point of action, then apply the target change in the table and let it continue. Check the VM, VMI, boot PVC/PV and job result. For each changed target, retry using the original job inputs and verify the same refusal.

##### Expected Results

| Target at point of action | Expected result |
|---|---|
| Original VM and boot disk | Only requested fields change. No initial VM or boot disk creation tasks run. |
| Original VM gone | Report missing VM; no new VM or disk is created. |
| Same name, different VM UID | Refuse the action without touching the replacement VM or its disk. |
| Original VM, changed boot disk binding | Refuse the action without changing the VM or disk. |

### LIMITS: Quota, accounting and handoff

#### TC-LIMITS-01: Adoption can exceed quota

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

##### Steps

1. Enable native quota with `global.quota.enabled=true`. Set the tenant and project quotas below the VM's compute usage and boot disk capacity. Record `QuotaUsage` and submit adoption. Fail setup before handoff and check usage after cleanup.
2. After cleanup, submit adoption again without raising the quota. Check `QuotaUsage` after handoff. Submit an otherwise valid create that would increase usage in the over-quota scope.

##### Expected Results

- The failed attempt leaves usage unchanged. Adoption succeeds on retry, and recorded usage exceeds quota. OSAC counts the VM and original boot disk once each. The normal create returns `FAILED_PRECONDITION` with reason `QUOTA_EXCEEDED`.

#### TC-LIMITS-02: Meter only the handed-off workload once

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

##### Steps

1. Capture tenant billing output before adoption; the source is not yet counted as an OSAC Volume. Submit adoption requiring a supported resize and hold the operation before the new size is observed, through an observed native billing round. Allow verification and handoff. Resend the same handoff feedback and observe the next complete billing rounds. Stop and delete via normal CI methods.
2. Compare event/resource attribution and intervals against the native workload over the same meter revision; observe cessation after stop/delete.

##### Expected Results

- No compute usage before handoff. Observed Running at the selected size after handoff starts one compute stream with the selected type and no duplicate interval after repeated feedback. One Volume stream begins at handoff for the verified existing backend disk, without duplicate intervals after repeated feedback. Native stop/delete terminates intervals according to the configured meter; check the next two complete rounds, not wall-clock sleep alone.

### PILOT: Qualify one candidate combination against the PRD

#### TC-PILOT-01: Qualify one real guest and backing disk

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | manual |

##### Steps

1. Record the actual deployable OSAC image/chart/AAP, OpenShift/KubeVirt/OVN and CSI/backend versions, network/auth profile, guest OS/boot configuration and authorized owners. Migrate a disposable VM into the selected `Subnet`’s namespace on the hub cluster, onto the class native VMaaS uses for the chosen tenant and tier. Verify migration is complete, the VM is not yet connected to the OSAC network, the source disk has no OSAC record, and the migration tool no longer controls the destination VM or disk. Record the VM UID, PVC/PV identity and classes, backend disk identity, guest hostname and an on-disk checksum.
2. Submit adoption with the selected Subnet and storage tier through the OSAC CLI or API. Check progress and the result without sending a second request to approve it. No OpenShift login or token from the admin. Verify the other deployed cases on the same combination, capturing observations and operator permission denials without credentials. Compare physical IDs and I/O before and after; run destructive teardown last.

##### Expected Results

- One ComputeInstance refers to the same VM UID and one new OSAC Volume manages the unchanged physical disk. Data and machine identity match, and backend inventory shows no new allocation or copy during adoption. The linked native lifecycle, safe delete, quota/accounting and network acceptance rows pass on that combination with real dependencies. A missing capability or failed deployed check leaves the combination unqualified.

## Boundary and Execution Evidence

All paths and commands below are from the repository root unless the row says otherwise. Existing harnesses must be extended as marked; **do not run destructive E2E on an unqualified/shared cluster**. Unit, Envtest, component-integration and Contract rows are DEV-owned; deployed cross-component E2E rows are QE-owned. See [OSAC integration policy](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md). No rows below have executed adoption evidence.

| Owner / tier | Behavior and cases | Harness / executable path | Real dependencies; doubles or omitted |
|---|---|---|---|
| Fulfillment DEV / Component integration | Private adoption API and request policy, durable claim, duplicate prevention, lost-response recovery, automatic progression and eligibility: REF/IC-1, AUTH/IC-1, SAFE/IC-2, COMPAT/IC-1; TC-REF-01/02, TC-AUTH-01, TC-SAFE-01, TC-COMPAT-01 | Extend `fulfillment-service/it/` with adoption specs; existing `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`. | Real Fulfillment, PostgreSQL and CLI/auth policy, Kind. Source identity/eligibility and operator fault responses are fixtures; no live KubeVirt, fabric, CSI, or vendor. |
| Fulfillment + Operator DEV / Contract | Read-only inspection, recheck before apply and guarded writes through the operator's installed identity: AUTH/IC-3; TC-AUTH-02 | Proposed adoption contract suite; no executable harness or named target yet. | Requires real Fulfillment, operator, workload OpenShift RBAC, and actual VM/PVC/PV reads and guarded writes. Fixtures do not establish installed permissions. |
| Operator DEV / Envtest | Guarded pre-commit mutation and recovery, actual UID/resourceVersion conflict behavior and effect replay: SAFE/IC-3 and IC-2; TC-SAFE-02/03/05 | Extend `osac-operator/internal/controller/` existing Envtest suite via `make -C osac-operator test`. | Real Kubernetes API/etcd and CRD writes, controlled VM/VMI state, Fulfillment commit and AAP/provider responses as doubles. Does not establish real guest power/restore. |
| Fulfillment + Operator DEV / Component integration | Adoption request feedback, no API visibility or normal VM management before handoff, and resume after restart with one bound hub ComputeInstance: SAFE/IC-3; TC-SAFE-04 | Extend existing `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=compute-storage`. | Real Fulfillment/PostgreSQL and installed operator/CRDs; recording AAP, Volume controller off, networking disabled, no real guest/backend. Not evidence of isolation, power or live console. |
| Operator and AAP DEV / Contract | Native network job inputs, matching the attachment to the verified VM, and safe setup and rollback before handoff: COMPAT/IC-3; TC-COMPAT-02 contract slice and TC-COMPAT-01 manager namespace result | Planned operator/AAP job-input assertions in compute-storage harness (requires enabled network fixtures); existing `make -C osac-aap test` component suite is a separate task-role baseline. Real AAP job/API exact runner unresolved ([OSAC-4843](https://redhat.atlassian.net/browse/OSAC-4843)). | Recording AAP covers only caller-to-job request assertions; role fixture invokes Ansible, not real AAP or Netris. Full contract requires production AAP and real Kubernetes/KubeVirt objects on the intended profile; don't substitute these fixtures for the provider boundary. |
| Fulfillment DEV / Component integration | Over-quota adoption, counted-once usage at handoff, and normal quota refusal afterward: LIMITS/IC-3; TC-LIMITS-01 | Extend `fulfillment-service/it/`, same Fulfillment installer target. It enables `global.quota.enabled=true`. | Real Fulfillment/PostgreSQL and native quota evaluator; source checks and operator effects use fixtures. |
| Operator + AAP DEV / Contract | Same VM update tasks with verified bindings and no initial provisioning fallback: DAY2/IC-4; TC-DAY2-04 | Proposed operator/AAP contract suite; no executable target yet. | Real operator, AAP jobs, and workload OpenShift/KubeVirt API with actual VM and boot disk objects. Recording AAP can show what was dispatched, not whether the job preserved the VM and disk. |
| VMaaS DEV / Contract | UID-bound console and day-2 target selection at provider handshake/action: DAY2/IC-4; TC-DAY2-03 | Held handshake and replacement fixture proposed against installed console proxies + real KubeVirt; current `make -C osac-operator integration-tests` covers installed Kind/proxy/RBAC only. Exact provider runner is unresolved. | Real console proxy and KubeVirt streaming handler needed, with staged timing injected only at the handshake. No fake WebSocket endpoint can establish selected guest identity. For held restart/delete test, use real Kubernetes API and VMI under pinned UID. |
| VMaaS/Storage QE / E2E | Verify resize and recovery on the same VM, normal VM+Volume lifecycle and authorized destructive teardown: SAFE/IC-3, DAY2/PILOT/IC-4; TC-SAFE-05 deployed slice, TC-DAY2-01/02, TC-PILOT-01 | Proposed `tests/e2e/vmaas/regression/test_compute_instance_adoption.py`. Reuse existing console, instance-type and storage-tier test patterns. Adoption runner blocked on build, lab, qualified backing and native matrix; no command currently executes these cases. `TC-PILOT-01` is manual; no repository working directory is required. | Real CLI/gRPC/REST as applicable, provider and tenant identities, Fulfillment DB, hub/operator/AAP, KubeVirt/CDI, CSI and vendor storage; independent backend inventory. No mocked completion or copied disk. Provider-boundary infrastructure gap [OSAC-4845](https://redhat.atlassian.net/browse/OSAC-4845). |
| Networking/VMaaS QE / E2E | Effect of handoff and rollback on live tenant isolation and power recovery: COMPAT/IC-3, SAFE/IC-2; TC-COMPAT-02, TC-SAFE-05 first-start traffic, and deployed SAFE evidence for TC-PILOT-01 | New adopted-VM cases proposed under `tests/e2e/networking/vmaas/`; native reference `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_networking.py` is not an adoption command. Exact candidate, replay/fault trigger and execution remain unresolved. | Real paired fabric/OVN policy/dataplane, operator/AAP, isolated tenant endpoints and guest traffic. Synthetic CUDN/Pod status cannot pass. |
| VMaaS/Metering QE / E2E | Published usage attribution and handoff behavior: LIMITS/IC-4; TC-LIMITS-02 | Extend `tests/e2e/vmaas/sanity/test_metering_billing.py` once the qualified adoption lab and echo adapter exist. The native file alone does not execute these cases. | Real Fulfillment facts, Kafka/metering + echo adapter, active guest and original backend Volume. Echo adapter is an observation sink, not evidence of downstream invoicing. |

## Gaps

### Requirement Coverage Gaps

- **DOC — documentation-only.** Deliver CLI/API recipes, accepted configuration/matrix, UID/reference source, required operator permissions, explicit Subnet and SecurityGroup selection, namespace mismatch, InstanceType and StorageTier selection, storage class mismatch, limit/identity refusal, possible resize or graceful stop on submission, network connection and restoration, prior-owner escalation and safe retry steps. Verify docs reflect linked behavior; no separate behavioral case.
- **Execution gaps (not unmapped requirements):** The deployed network setup, operator access, shared AAP lifecycle, and console handshake still need the tests listed above. No deployed run has verified the supported resize path and recovery on the same VM. Volume/Quota owners and Networking/QE/Operator/Console roles are identified by domain, not assigned. Existing AAP/CSI work is linked in the evidence table; no owning follow-up established for the adoption-specific harness. Do not count native-only runs or fixture rows as passed qualification.

### Interface Change Coverage Gaps

- IC-1 through IC-4 have planned cases. Operator access, real provider/console, quota and deployed adoption are not execution-ready; see the evidence table. Add same-release supported operation cases if the native control establishes additional behavior not yet enumerated. No deploy claim until the full parity matrix and all qualification gates close.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 50 |
| Critical | 45 |
| High | 5 |
| Medium | 0 |
| Low | 0 |
| Automated | 49 |
| Manual | 1 |
| Requirements with test cases | 7 / 8 |
| Interface changes with test cases | 4 / 4 |
