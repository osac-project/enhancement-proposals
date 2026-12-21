---
title: vm-configuration-status
authors:
  - clobrano
creation-date: 2026-11-17
last-updated: 2026-12-17
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7158
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-1027-computeinstance-phase-condition-expansion"
  - "/enhancements/OSAC-6008-expose-computeinstance-provisioning-failures/design.md"
  - "/enhancements/OSAC-1433-unified-networking/design.md"
  - "/enhancements/OSAC-1435-vmaas-networking/design.md"
---

# VM Configuration Operation Status

Today, ComputeInstance reports VM state and its external IP address. When known, `CONFIGURATION_APPLIED` says whether compute configuration is applied: yes or no. That value does not tell you which request is waiting, applying, retrying, or failed, or why. **Proposed change.** The operator reports progress from existing compute and External IP jobs without changing how they run, and Fulfillment updates the matching operation on the VM. The existing ComputeInstance API returns current operations and retained results in one read-only list that the CLI also reads.

## High-Level Design

### Definitions

- **Operation:** Configuration work that Fulfillment records for a VM when it accepts a request, even if the work hasn’t started.
- **Kind:** The group of work: initial configuration, resize, or changes to an External IP binding.
- **ID:** Identifies one accepted request, not a provider job or resource. Retries keep the same ID.

### Shared flow

A configuration change is a request to update an existing VM’s settings or external access. This design reports resize and External IP attach or detach. It also reports initial compute configuration and automatic External IP setup requested at VM creation.

Fulfillment uses the same reporting rules for all supported configuration changes. A resize is one example: it uses the same `provision` task as initial configuration. OSAC-6008 reports its retries in `Provisioned` and keeps optional `last_provisioning_failure` details. External IPs use separate allocation, attach, and detach tasks.

```mermaid
sequenceDiagram
    actor T as Tenant User or Tenant Admin
    participant F as Fulfillment API
    participant R as Fulfillment controller
    participant H as Hub Kubernetes API
    participant C as ComputeInstance controller
    participant B as Feedback controller
    T->>F: Update spec.instance_type
    F->>F: Save resize and waiting operation together
    R->>F: Read the request and operation ID through the private API
    R->>H: Write the requested settings and ID to ComputeInstance
    H-->>C: Notify the operator of the change
    C->>H: Read ComputeInstance
    C->>C: Check prerequisites and run the existing job
    C->>H: Save attempt phase and source times
    H-->>B: Notify feedback of the saved status
    B->>F: Send the observation through the private API
    T->>F: List or Get VMs
    F-->>T: Return VM state and the operation list
```

Fulfillment assigns an ID when it accepts a request for tracked configuration work. The operation keeps that ID through every attempt and its feedback. The diagram shows resize as one example. External IP work uses its own hub resources.

### Guard Rails

1. Save intent and operations together, never on rejection, no-op, dry run, or rollback.
2. Keep all current operations, including `UNSPECIFIED`, and at most one finished result per kind; new requests replace only their kind’s result and superseded work.
3. Merge by ID under the VM row lock; lock additional rows in order: ExternalIP, ExternalIPAttachment.
4. Persist attempt evidence; stale reports cannot revive retired IDs or touch unrelated work.
5. Require confirmed execution and reliable source times, not VM lifecycle, provider queue, or failure details.
6. Exclude power actions (OSAC-7682), standalone IP allocation and release, VM teardown, notifications, and history; keep launch, retry, and cancellation rules.

## API and Access Changes

See [PRD #466](https://github.com/osac-project/enhancement-proposals/pull/466) and the requirement crosswalk in `testplan.md`. IC-1 and IC-4 cover FR-1–FR-6; IC-2 covers FR-1, FR-2, FR-4–FR-6; IC-3 covers FR-2–FR-5; IC-5 covers FR-2–FR-6.

| Interface | Change | Permissions |
|---|---|---|
| IC-1: ComputeInstance List/Get | gRPC and REST `/api/fulfillment/v1/compute_instances` return `status.configuration.operations`, ordered by `requested_at`, then ID. | Existing tenant VM read access; system writes status. |
| IC-2: VM list | List separates lifecycle from active work and applied or failed results. List returns `in_progress_since` only when the current attempt is applying and its start time is known. The UI could use that timestamp to calculate elapsed time, including after reconnect. Finished results show transition date and time. | Existing List access. |
| IC-3: VM Details | Get returns the same operation list as List and includes `last_provisioning_failure` when present. If an operation has `represents_provisioning_retry=true`, that failure describes an earlier attempt of the same operation. No extra API call is needed. The UI design owns layout, labels, indicators, time format, refresh, and whether Details has a timer. | Existing Get access. |
| IC-4: CLI | `CONFIGURATION` lists each operation and its state in API order. Distinguish attach from detach and current work from finished results. `describe` adds the ID, target, safe message, and RFC 3339 UTC times. JSON/YAML keep all fields. No new command or live CLI clock. | Existing VM access. |
| IC-5: Hub status and private Update | Save operation ID, task, attempt, confirmed phase, times, retry count, and sequence on the owning hub resource. Send through the existing `ComputeInstances.Update`, `ExternalIPs.Update`, or `ExternalIPAttachments.Update` mask. | Owning controllers only; no public source bindings. |

Public Create ignores supplied status. Successful dry-run Create returns the validated VM without an operation entry or accepted operation ID, saves nothing, reserves no IP, and starts no work. Public Update rejects explicit masks for `status` or any descendant with `InvalidArgument`; maskless or writable-field updates preserve status.

VM List/Get reports attach and detach progress in `status.configuration.operations`. No separate attachment lookup is needed. `ExternalIPAttachments.Create` still returns the attachment, not the VM operation ID.

A VM can have only one attachment that isn’t being deleted. Once Fulfillment marks the old attachment for deletion, it can accept an attach for a different, available IP on the ready VM while cleanup is pending. VM List/Get shows both operations separately without implying that both addresses are usable. Reattaching the same IP requires the old attachment record to be gone.

```protobuf
// Private source for ComputeInstanceStatus; generate into the public API.
ComputeInstanceConfigurationStatus configuration = 15;

message ComputeInstanceConfigurationStatus {
  repeated ComputeInstanceConfigurationOperation operations = 1;
}

message ComputeInstanceConfigurationOperation {
  string id = 1;
  ComputeInstanceConfigurationOperationKind kind = 2;
  ComputeInstanceConfigurationOperationState state = 3;
  string reason = 4;
  string message = 5;
  google.protobuf.Timestamp requested_at = 6;
  google.protobuf.Timestamp state_transition_time = 7;
  google.protobuf.Timestamp in_progress_since = 8;
  bool represents_provisioning_retry = 9;
  optional uint32 retry_count = 10;
  InstanceTypeLocalReference target_instance_type = 11;
  ExternalIPLocalReference target_external_ip = 12;
  optional string target_external_ip_address = 13;
  ExternalIPConfigurationAction external_ip_action = 14;
}

enum ComputeInstanceConfigurationOperationKind {
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_UNSPECIFIED = 0;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_INITIAL_CONFIGURATION = 1;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_RESIZE = 2;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_EXTERNAL_IP_BIND = 3;
}

enum ExternalIPConfigurationAction {
  EXTERNAL_IP_CONFIGURATION_ACTION_UNSPECIFIED = 0;
  EXTERNAL_IP_CONFIGURATION_ACTION_ATTACH = 1;
  EXTERNAL_IP_CONFIGURATION_ACTION_DETACH = 2;
}

enum ComputeInstanceConfigurationOperationState {
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_UNSPECIFIED = 0;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_WAITING = 1;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_IN_PROGRESS = 2;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_RETRYING = 3;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_FAILED = 4;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_COMPLETED = 5;
}
```

**External IP actions.** Fulfillment saves `ATTACH` when it accepts a manual attach or VM Create with automatic External IP setup. Automatic setup keeps `ATTACH` from allocation through attachment. The first accepted attachment Delete saves `DETACH`. The action stays with its operation through retries and completion. Compute operations have no External IP action. Both actions use `EXTERNAL_IP_BIND`, so a detach replaces the retained attach result for that VM rather than keeping both.

**Operation target.** On acceptance, Fulfillment copies the resolved InstanceType ID and name into compute operations. For manual attach or detach, it copies the External IP ID and address from the validated attachment record. Automatic setup starts with the ID of its pending External IP. Fulfillment adds the address when it confirms allocation. If setup resumes after its old result was replaced, Fulfillment copies the target from the same private IP record when it creates the attachment. Keep each operation’s own target in its finished result. `status.instance_type` and `status.external_ip_address` keep reporting what is running and attached.

**Retry count.** `retry_count` starts at `0` for a new operation and counts only retries confirmed to have started. A step’s first run, a scheduled retry, and a queued retry do not count. Automatic External IP setup counts retries from both allocation and attachment. A finished result keeps its count. Omit the field if the count cannot be confirmed.

**List/Get examples.** These are JSON excerpts of `status.configuration.operations`.

A completed resize has a finish time but no applying timer:

```json
[
  {
    "id": "op-40",
    "kind": "COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_RESIZE",
    "state": "COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_COMPLETED",
    "reason": "Applied",
    "message": "The requested configuration is applied.",
    "requested_at": "2026-12-18T09:55:00Z",
    "state_transition_time": "2026-12-18T09:58:00Z",
    "retry_count": 0,
    "target_instance_type": {"id": "type-8-32", "name": "standard-8-32"}
  }
]
```

An old IP is detaching while an attach for a different IP is waiting. Each operation has its own target. Only the applying operation has a timer:

```json
[
  {
    "id": "op-41",
    "kind": "COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_EXTERNAL_IP_BIND",
    "state": "COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_IN_PROGRESS",
    "reason": "Applying",
    "message": "Applying the requested configuration.",
    "requested_at": "2026-12-18T10:00:00Z",
    "state_transition_time": "2026-12-18T10:00:10Z",
    "in_progress_since": "2026-12-18T10:00:10Z",
    "retry_count": 0,
    "target_external_ip": {"id": "ip-41"},
    "target_external_ip_address": "192.0.2.10",
    "external_ip_action": "EXTERNAL_IP_CONFIGURATION_ACTION_DETACH"
  },
  {
    "id": "op-42",
    "kind": "COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_EXTERNAL_IP_BIND",
    "state": "COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_WAITING",
    "reason": "RequestAccepted",
    "message": "Configuration change is waiting to start.",
    "requested_at": "2026-12-18T10:00:20Z",
    "state_transition_time": "2026-12-18T10:00:20Z",
    "retry_count": 0,
    "target_external_ip": {"id": "ip-42"},
    "target_external_ip_address": "192.0.2.20",
    "external_ip_action": "EXTERNAL_IP_CONFIGURATION_ACTION_ATTACH"
  }
]
```

**Retry display.** `represents_provisioning_retry` is true only on the current compute operation that owns an active `Provisioned=False` retry (`RetryScheduled` or `RetryRunning`). Only that link associates any `last_provisioning_failure`; failure details alone prove neither retry nor association. The CLI reads `Provisioned` from `status.conditions` and the operation from `status.configuration.operations`. If the displayed operation represents the same retry, the CLI hides the duplicate provisioning label. For a queued retry, the operation summary must say the retry is queued before the CLI hides that label.

| Example | `Provisioned` in `status.conditions` | Resize in `status.configuration.operations` | CLI output |
|---|---|---|---|
| `vm-scheduled` | `False / RetryScheduled` | `RETRYING`, retry marker `true` | `Resize: retry scheduled`. No separate provisioning retry label. |
| `vm-queued` | `False / RetryRunning` | `WAITING / ProviderQueued`, retry marker `true` | `Resize: retry queued`. No separate provisioning retry label. |
| `vm-other` | `False / RetryScheduled` | `WAITING / RequestAccepted`, retry marker `false` | `Resize: waiting to start`. Keep `PROVISIONING: Retrying` because it refers to different work. |

Here, **retry marker** means `represents_provisioning_retry`. The table and `describe` keep any safe details from the previous failed attempt. JSON and YAML keep both status views unchanged.

Selected columns from `osac get computeinstances`:

```text
NAME          CONFIGURATION             PROVISIONING   LAST FAILURE
vm-scheduled  Resize: retry scheduled   -              TIMED_OUT
vm-queued     Resize: retry queued      -              TIMED_OUT
vm-other      Resize: waiting to start  Retrying       -
```

For example, `describe` on `vm-scheduled` shows the resize retry and prior failure without a duplicate provisioning retry row.

```text
Configuration:                     Resize: retry scheduled
Last Provisioning Failure Reason:  TIMED_OUT
Last Provisioning Failure Message: The provisioning attempt timed out.
```

The CLI uses `external_ip_action` to distinguish `External IP attach: waiting` from `External IP detach: waiting`. `describe` shows the target on a separate line from the safe message. For an External IP without an allocated address, show its resource ID and omit the address line. Selected lines from two examples:

```text
Configuration:        Resize: applying
Target instance type: standard-8-32
Message:              Applying the requested configuration.

Configuration:        External IP attach: failed
Target address:       192.0.2.20
Message:              The External IP could not be attached because the VM failed.
```

## Observability

No new metrics, alerts, or Kubernetes events. Authorized support staff can match VM ID, operation ID, safe reason, and attempt to existing hub diagnostics. Check feedback health if status stays unavailable.

## Security

Keep tenant and project authorization, hub namespaces, and tenant and owner-reference annotations. VM readers can see the validated targets of that VM’s operations, including an address before attach or in a retained result after detach. This grants no access to the target resources. Map controller reasons to fixed, safe text. Never expose provider job IDs, links, logs, raw errors, provider network identifiers, or secrets. Add no hub or AAP access.

## Scale

List/Get returns a larger VM record, with no extra lookup, join, or per-VM Get. Store the list in the existing PostgreSQL JSON record. Write only on acceptance or status change; no new table, index, or cleanup job.

## Upgrade and Compatibility

Fresh installations only [User]. No upgrade to enable the feature, VM migration, history backfill, downgrade preservation, or mixed-writer support. Clients that accept additive fields still read existing status. Preserve field 5 `external_ip_address`, 11 `volumes`, private 12 `volume_registration`, 13 `last_provisioning_failure`, and 14 `interfaces`; do not reuse private or reserved numbers. Unknown entries do not hide known ones; unknown reasons use safe fallback text, not a guessed state.

## Deployment

Install matching Fulfillment, operator, and CRDs that preserve the new fields. Generate API and CRD types; follow the UI’s binding release process. Update API, CLI, and resize documentation. No new Helm settings, credentials, provider registrations, or Enclave Wizard changes.

## Implementation

- **New:** No component, RPC, filter, CRD kind, finalizer, or user action.
- **Changed:** The operator saves observation fields, not annotations. Reuse AAP polling and launch checkpoints. Exclude tracking fields from AAP and networking inputs and the configuration hash; tracking cannot trigger jobs.
- **Acceptance:** Save a new ID and kind as `WAITING / RequestAccepted`, with no applying start. Compare resolved InstanceType IDs. Manual `ExternalIPAttachments.Create` and first `Delete` get new IDs. Repeated Delete adds none; detach supersedes only its own active attach.
- **Successive resize requests.** An active `provision` job does not block a resize. Fulfillment applies the existing update checks and compares the requested InstanceType ID with the stored desired ID. A rejected update or a request for the same resolved ID creates no resize operation and leaves existing entries intact. On accepting a different ID, Fulfillment saves the desired type and its new `WAITING / RequestAccepted` entry in one transaction. It removes the previous current compute entry without keeping a finished result for that entry. The new resize also replaces any retained resize result. Feedback from a superseded operation cannot restore it or change the new entry.
  - The operator keeps polling the active job under the existing execution rules. The new entry reports `WAITING / PreviousAttemptRunning` once the older job is observed still running. After that job ends, reconciliation uses the latest desired configuration it observes. For example, if B and C are accepted while A is running and C is visible before the next launch, only C is eligible for the next launch. B can appear as waiting between the two commits and disappears when C is accepted. Each accepted change gets its own ID even when it never starts a job.
  - This replacement rule applies to compute work sharing `provision`. An old External IP detach can remain current alongside an attach for a different IP even though both have the same kind.

- **Tasks.** The same reporting rules apply regardless of which task runs the change. For example, resize uses `provision`, while an External IP change uses networking tasks.
- **VM Create with automatic external access.** If Fulfillment reserves a pool slot and saves a pending `ExternalIP`, it saves two operations in the same transaction: one for initial compute configuration and one for External IP setup. Fulfillment copies the setup ID and `requested_at` to the private `ExternalIP` record. If the pool has no capacity, Create saves neither. If networking is disabled and no `ExternalIP` is created, Create saves only the compute operation. [User]
- **Automatic External IP setup.**
  1. **Allocate the IP.** Report progress from the allocation job. If the job fails and no retry is planned, the feedback controller reports the failure through the private `ExternalIPs.Update` API. Fulfillment reads the operation ID from the private IP record and sets the matching entry in the VM’s `status.configuration.operations` to `FAILED / ExternalIPAllocationFailed`. It records the confirmed failure time in `state_transition_time`, clears `in_progress_since`, and leaves the compute operation unchanged. If allocation succeeds, Fulfillment clears the allocation timer and waits for the VM to be ready.
  2. **Wait for the VM.** After allocation, report `WAITING / EndpointNotReady` while the VM is still getting ready. When Fulfillment saves allocation success or a VM transition to `FAILED`, it checks both records under lock. If the IP is allocated, the VM has failed and is not being deleted, and the IP has no attachment, save `FAILED / ExternalIPEndpointFailed` with the first saved confirmation time. Keep the address allocated and leave the compute operation unchanged.
  3. **Attach the IP.** In the transaction that creates the automatic attachment, Fulfillment reads the operation ID and `requested_at` from the private IP record. If setup failed while waiting for the VM, Fulfillment puts the same operation back in the VM’s list as `WAITING / RequestAccepted`, even if the old failure is gone. Keep any newer finished result. A rejected or duplicate Create does not reopen setup. Ignore late allocation reports, and mark setup complete only when the attachment is ready. [User]
- **Shared rule.** Fulfillment updates a VM operation only if the report matches its operation ID, tenant, project, VM target, task, attempt, and source resource. The operator increases the report’s sequence number when the reported facts change. Fulfillment uses that number to ignore duplicate or older reports from the same source.

  | Example | Where the operator saves the report | How Fulfillment finds the VM |
  |---|---|---|
  | Initial configuration or resize (`provision`) | Hub `ComputeInstance` | Use the VM that the report is for. |
  | Automatic External IP allocation | Hub `ExternalIP` | Read the VM owner from the stored system-owned IP record. |
  | External IP attach or detach | Hub `ExternalIPAttachment` | Read the VM target from the stored attachment record. |

  Fulfillment uses those stored records, not labels supplied by the caller. Each task source saves its running retry count for the matching operation ID and counts a confirmed retry attempt only once. Fulfillment writes the count from the report rather than adding one per report. For automatic setup, Fulfillment saves the allocation count on the private IP record at allocation success. After handoff, it adds that saved count to the attachment count. This keeps the allocation count even if a newer result replaces a setup failure on the VM.

  **Save the report.** The feedback controller reads the corresponding record through Fulfillment’s private API. It sends the report with `lock=true` and the `metadata.version` from that read. If the record changed since the read, Fulfillment saves nothing and returns `Aborted`. The feedback controller reads it again and retries. [Codebase: `fulfillment-service/internal/servers/generic_server.go:960–974`]
- **Retention:** Final results clear the timer and retry marker. Compare finished results of the same kind under the VM row lock. Keep the result with the later `state_transition_time`. If those times match, use the later `requested_at`. Use ID order only as the final tie-breaker. If both timestamps match, compare the IDs as text and keep the result whose ID sorts last. Leave independent entries and unrelated VM fields unchanged. Readers can miss replaced results.
- **Retry writes:** Write the linked operation, `Provisioned`, marker, and failure together from the matching attempt. Neither view derives from the other. A new request waiting on an older job does not own its retry. Clear the marker when retry or identity is lost. Preserve OSAC-6008 failure values and clearing rules. External IP retries never set the marker or change compute retry fields.

| Evidence | State / reason | Safe explanation |
|---|---|---|
| Accepted | `WAITING / RequestAccepted` | Configuration change is waiting to start. |
| Provider queue, including queued retry | `WAITING / ProviderQueued` | Waiting for the configuration job to start. |
| Confirmed execution | `IN_PROGRESS / Applying` | Applying the requested configuration. |
| Retry backoff | `RETRYING / RetryScheduled` | The configuration attempt did not finish. The system will retry. |
| No further retry after failure | `FAILED / ApplyFailed` | The configuration could not be applied. Contact your administrator. |
| Accepted, execution status unknown | `UNSPECIFIED / StatusUnavailable` | Configuration status is temporarily unavailable. |
| Storage gate | `WAITING / StorageNotReady` | Waiting for tenant storage to be ready. |
| Network gate | `WAITING / NetworkNotReady` | Waiting for the VM network to be ready. |
| Previous compute attempt blocks launch | `WAITING / PreviousAttemptRunning` | Waiting for an earlier configuration attempt to finish. |
| Compute target applied | `COMPLETED / Applied` | The requested configuration is applied. |
| IP allocated; endpoint not ready | `WAITING / EndpointNotReady` | Waiting for the VM network to be ready for external access. |
| Final automatic allocation failure | `FAILED / ExternalIPAllocationFailed` | The External IP address could not be allocated. |
| IP allocated; VM failed before automatic attach | `FAILED / ExternalIPEndpointFailed` | The External IP could not be attached because the VM failed. |
| Attachment ready | `COMPLETED / ExternalIPAttached` | The External IP is attached. |
| Detach cleanup complete or not needed | `COMPLETED / ExternalIPDetached` | The External IP is detached. |

| Transition | Time source |
|---|---|
| Accept | Transaction sets `requested_at` and `state_transition_time`. |
| Enter `WAITING` | First saved confirmation; only a reason or message change keeps the existing time. |
| Start applying | Verified AAP `Started` sets the transition and `in_progress_since`; if missing, use the first saved running observation for the transition and omit the timer. |
| Schedule retry | First durable decision; reuse the original OSAC-6008 failure observation time for `provision` when available. |
| Finish | Verified AAP `Finished` only if it establishes the outcome; otherwise first saved confirmation by the controller or Fulfillment. |

Omit invalid, missing, or pre-request times. Always set a finished result’s transition time using the Finish rule above. Never substitute zero. Repeated reports for the same attempt and state keep the transition time. Clear the start when execution stops or the attempt or IP stage changes. Never use feedback arrival, Delete receipt, or browser time as a source. If resize `op-42` starts at `10:03:00Z` and is still applying at `10:03:46Z`, its elapsed time is 46 seconds.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Validation or commit fails | No operation is saved. | Existing request handling. | Existing error, prior entries intact. |
| Hub write delayed | No execution confirmed. | Existing controller reconciles. | Waiting, no applying timer. |
| Launch uncertain | Reservation is not execution. | Existing attempt recovery. | No guessed phase or start time. |
| Conflict or restart | Stale or duplicate reports do not change the VM. | Read again and use saved attempt evidence. | Existing entries and times remain until confirmed updates. |

### Gotchas

- `Running` can mean reserved or queued; `PENDING`, `DELETING`, `attached=false`, and absence do not prove execution or completion. STOPPED is not a configuration failure. VM deletion preserves teardown and does not assert an apply result.
- Detach: save confirmed cleanup and its source time on the hub before removing the cleanup finalizer. When Fulfillment accepts a detach completion, it saves the operation ID, source sequence, and completion time on the old attachment in the same transaction that applies the VM retention rule. This confirmation is private and stays with the attachment until it is archived, even if the VM does not keep the result.
- Keep the feedback finalizer until the save is confirmed. If the reply is lost, the feedback controller reads the old attachment through private `ExternalIPAttachments.Get`. A confirmation matching the detach ID and source sequence lets it remove the feedback finalizer without updating the VM, restoring an older result, or rerunning cleanup. Without a match, keep the finalizer and retry with the fresh `metadata.version`. An `Aborted` update saves neither the private confirmation nor the VM result.
- If the first Delete archives the locked attachment before its controller saves a finalizer, store `COMPLETED / ExternalIPDetached` with Fulfillment’s confirmation time in that transaction. No hub report is expected. Failed cleanup keeps retrying as before.
- Only one compute operation can be current for `provision`. A distinct equal-resource InstanceType gets a new ID and can complete without a job if the target is confirmed satisfied. Use the new confirmation time.
- A completed resize means the requested configuration is applied, not that the running VM already uses the new resources. The existing VM-level `RestartRequired` condition in `status.conditions` says whether a restart is needed. Other VM changes can set it too. Clearing it does not change the resize result or its completion time.
- For compute, a new power-triggered `provision` attempt that can apply the same retained failed target reopens that ID and keeps `requested_at`, clearing old timing and retry association. A power-only request adds no operation. A power field or hash change alone does not prove a new attempt. Completed and superseded operations never reopen. [User]

## Validation Strategy

- **Unit:** Safe state mapping, timestamps, missing evidence, API/CLI fields, and retry display.
- **Integration:** Envtest for durable observations and recovery; Fulfillment/PostgreSQL for acceptance, locks, retention, tenant visibility, and read-only status. `compute-storage` covers public feedback with controlled AAP replies. The AAP contract test uses real AAP and a fixture playbook, not real VM work.
- **E2E:** Extend resize and browser flows for List/Get and running type, and Netris VMaaS for manual and automatic External IP outcomes and resize plus attach. `TC-FR3-09` tries to observe both real jobs applying. If the window is too brief, verify each operation’s ID and outcome on the deployed VM. `TC-FR3-04` checks simultaneous `IN_PROGRESS` and independent completion with controlled reports. Repeatable deployed overlap is not yet verified.

The companion `testplan.md` has 89 planned cases. None has run.

## Alternatives

- One operation slot hides independent work; conditions alone cannot identify attempts or supply their source times.
- Reusing existing field numbers breaks clients; exposing jobs leaks details the API does not need.
- A separate operation API and history store add access and cleanup work without meeting a requirement.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Deployed compute retry and final failure with a real provider | [OSAC-7812](https://redhat.atlassian.net/browse/OSAC-7812) | This design uses controlled AAP replies for those failure cases. |

## Open questions

---

## Provenance

Authored: draft @ design 0.15.0 - 87d14ea, workspace main @ f34109e7b
Final: revise @ design 0.17.0 - 88d2544, workspace main @ 44256c6e7

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"44256c6e7","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
