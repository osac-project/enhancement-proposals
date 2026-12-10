---
title: vm-configuration-status
authors:
  - c.lobrano@gmail.com
creation-date: 2026-11-17
last-updated: 2026-12-09
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7158
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-1027-computeinstance-phase-condition-expansion"
  - "/enhancements/OSAC-6008-expose-computeinstance-provisioning-failures/design.md"
  - "/enhancements/OSAC-1433-unified-networking/design.md"
  - "/enhancements/OSAC-1435-vmaas-networking/design.md"
replaces:
  - N/A
superseded-by:
  - N/A
---

# VM Configuration Operation Status

## Summary

Report current VM configuration operations and their retained results in one list through the existing ComputeInstance API, without changing how the existing configuration change workflow runs. See [PRD #466](https://github.com/osac-project/enhancement-proposals/pull/466) for detailed requirements.

## Motivation

The existing `CONFIGURATION_APPLIED` condition reports whether the provider has applied the requested compute configuration. It does not identify a request, distinguish waiting from applying, or supply a start time for the current attempt. A single condition also cannot report each request and its outcome separately.

OSAC upstream `main` at `bee6d9812b31b37340b2ee5c068d194d94f0310b` already implements the [OSAC-6008 retry contract](https://github.com/osac-project/enhancement-proposals/pull/508). The task engine saves the latest failure on the hub ComputeInstance. The feedback controller copies the `Provisioned` retry condition and latest failure from the hub ComputeInstance into Fulfillment's ComputeInstance status. The CLI reads both fields from the public API. Reuse that evidence and add the missing request identity, timing, and per-operation status. [Codebase: `fulfillment-service/docs/API.md:147`, `osac-operator/internal/networktask/engine.go:495–566,708–730`]

### Goals

- Derive each status from the controller that owns the work. Preserve source times and use the same safe explanations across clients.
- Store the operation list on the VM without a separate history table.

### Non-Goals

- Tracking start, stop, restart, or a shared history of VM operations. Power action status belongs to OSAC-7682. [Locked: D13]
- Do not add a separate operations API or new configuration actions. Do not change how existing actions run, retry, or are canceled. [Locked: D14]
- Do not change how External IPs are allocated, attached, or removed. Do not track standalone address allocation or release, or automatic cleanup during VM deletion, as VM configuration operations. [User]
- Do not add notifications or expose provider job IDs, links, logs, or raw errors.

## Proposal

**Current behavior.** Initial compute configuration and resize use the same `provision` task. External IP allocation, attach, and detach use separate networking tasks. The existing VM fields answer different questions. In `status.conditions`, `CONFIGURATION_APPLIED` tells us whether compute configuration was applied. `Provisioned` describes infrastructure readiness and reports retries of the compute `provision` task. The `external_ip_address` field tells us which external address is present. None of these fields shows the progress and outcome of each configuration change.

**Proposed change.** Add read-only `status.configuration` to ComputeInstance. The existing feedback paths send operation updates to Fulfillment. Fulfillment stores each current operation and the retained results on the VM, then returns them through List/Get without changing the meaning of the existing fields. [User]

**Terminology.** An **operation** is accepted configuration work for a specific VM and target. An **attempt** is one execution of an existing task. Retries keep the operation ID and use new attempt evidence. **Current operations** are accepted requests without a final outcome. A **finished result** records one request's success or final failure. It does not say whether every part of the VM configuration is applied.

### Workflow Description

#### Proposed configuration status workflow

A Tenant User or Tenant Admin requests a configuration change through an existing API. For example, they resize a VM by updating its `spec.instance_type`. Fulfillment returns `status.configuration.operations` in the existing ComputeInstance List/Get response. **Current work and finished results use the same list.**

```text
ComputeInstanceStatus
  configuration = 15
    operations[]:
      id                              # Identifies one accepted request
      kind                            # Identifies what the request changes
      state                           # WAITING, IN_PROGRESS, RETRYING, COMPLETED, FAILED
      reason                         # Why the operation is in this state, when known
      message                        # Safe explanation, when needed
      requested_at                   # When Fulfillment accepted the request
      state_transition_time          # When the operation entered its current state
      in_progress_since?             # When this attempt actually started applying
      represents_provisioning_retry  # Whether the OSAC-6008 retry belongs to this operation
```

1. **Accept the request.** Fulfillment saves the requested configuration and adds a record to `operations` in the same transaction. It assigns `id` and `kind`, sets `state=WAITING` and `reason=RequestAccepted`, and sets `requested_at` and `state_transition_time` to the acceptance time. It leaves `in_progress_since` absent. The same write removes the previous finished result of that `kind`, if any. It does not remove an active entry merely because the kind matches. Rejected requests and updates that make no configuration change add no record.
2. **Link the job to the request.** Fulfillment writes the operation ID to the hub resource that owns the work. For a resize, it writes the ID and the new settings to the hub ComputeInstance in one update. The operator saves the ID with the attempt before launching the job. The feedback controller sends the ID, attempt, observed state, and times back to Fulfillment.
3. **Update the matching record.** Fulfillment finds the record by `id`, not by `kind`. It ignores stale reports and reports for requests that are no longer current. It updates only that record's `state`, `reason`, `message`, and applicable timestamps. A confirmed start sets `state=IN_PROGRESS` and fills `in_progress_since` from the provider's start time, if known. When the engine schedules a retry, Fulfillment sets `state=RETRYING` and clears `in_progress_since`. The next attempt keeps the same `id` and gets its own start time. Repeated reports for the same attempt and state do not move its transition time.
4. **Keep the outcome in the list.** On success or final failure, Fulfillment updates the same record to `COMPLETED` or `FAILED`. It saves the outcome's `state_transition_time` and safe explanation, clears `in_progress_since`, and sets `represents_provisioning_retry=false`. The result stays visible until a new request of that `kind` replaces it. A new request of another kind leaves it alone.

#### Why configuration and provisioning status can report the same retry

OSAC-6008 reports retries of the VM’s `provision` task through `Provisioned` and provides failed-attempt details in `last_provisioning_failure` when available. It does not report the progress of each configuration change. For example, an External IP attach has its own job and can retry without changing either field.

The resize configuration change runs a `provision` job, as does initial VM configuration. When that job retries for a tracked operation, the same job observation updates both provisioning status and the operation in `status.configuration.operations`. Neither view derives its state from the other. Fulfillment sets `represents_provisioning_retry=true` on the matching operation so readers know both views refer to the same retry.

**How the UI reads both status views.** The UI reads the operation's `kind`, `state`, and times from `status.configuration.operations`. If an operation has `represents_provisioning_retry=true` and the same VM response includes `last_provisioning_failure`, the UI can show the previous attempt’s safe failure message for that operation. The operation does not copy the failure record, and the UI does not guess which operation it belongs to.

| Point in the workflow | OSAC-6008 fields | Proposed OSAC-7158 fields | What the UI could show |
|---|---|---|---|
| VM creation is accepted. The first job has not started. | No retry or failed-attempt details. Once the controller reports that no VM exists yet, `Provisioned=False / WaitingForVM`. | `INITIAL_CONFIGURATION`, `WAITING`, no applying start time. | **Initial configuration: waiting to start.** |
| The first resize attempt starts on an already provisioned VM. | `Provisioned=True / InfrastructureReady` while the infrastructure remains ready. No failure for this resize. | `kind=RESIZE`, `id=op-42`, `state=IN_PROGRESS`, with the first attempt's start time. | **Resize: applying.** Show elapsed time from that start. |
| The first resize attempt timed out. The retry starts at `10:03:00Z`. | `Provisioned=False / RetryRunning`. `last_provisioning_failure` still describes the timeout. | `kind=RESIZE`, `id=op-42`, `state=IN_PROGRESS`, with `in_progress_since=10:03:00Z` and `represents_provisioning_retry=true`. | **At `10:03:46Z`: Resize: applying for 46s.** The timer counts from `in_progress_since=10:03:00Z`. Previous attempt: timed out. |
| The resize succeeds. | The existing success path clears the retry and failed-attempt details. | `kind=RESIZE`, `id=op-42`, `state=COMPLETED` in `operations`, with its `state_transition_time` and no applying start time. | **Resize: applied.** Show the result date and time, not a timer. |
| **Overlap example:** The resize retry is applying while an External IP attach waits for its own retry. | `Provisioned=False / RetryRunning` and the timeout details refer only to the resize. | Resize is `IN_PROGRESS` and linked to the OSAC-6008 retry. `EXTERNAL_IP_ATTACHMENT` is `RETRYING` and not linked to it. | **Resize: applying for 46s.** Previous attempt: timed out. **External IP attach: retry scheduled.** |
| **Independent retry:** An External IP attach on a ready VM fails and the networking engine schedules another attempt. | `Provisioned=True / InfrastructureReady` stays unchanged. OSAC-6008 records no failure for the attach. | `EXTERNAL_IP_ATTACHMENT` is `RETRYING`, with its own safe explanation and no applying start time. | **External IP attach: retry scheduled.** |

These are examples of the proposed output, not evidence of deployed overlap.

```mermaid
sequenceDiagram
    actor T as Tenant User or Tenant Admin
    participant F as Fulfillment API
    participant R as Fulfillment controller
    participant H as Hub Kubernetes API
    participant C as ComputeInstance controller
    participant B as Feedback controller
    T->>F: Update the VM's InstanceType
    F->>F: Save the accepted resize and its waiting record
    R->>F: Read the accepted resize through the private API
    R->>H: Write the requested configuration and operation ID to ComputeInstance
    H-->>C: Notify the operator that ComputeInstance changed
    C->>H: Read the updated ComputeInstance
    C->>C: Check prerequisites and start the existing job when allowed
    C->>H: Save the attempt status and source times
    H-->>B: Return the observed status
    B->>F: Send the matching observation through the private API
    T->>F: List or Get VMs
    F-->>T: Return VM state and configuration operation list
```

The diagram follows one resize. The Fulfillment API saves the request. The Fulfillment controller writes it to the hub ComputeInstance. The ComputeInstance controller watches that resource and starts work when it sees the update. Each report updates only the entry for its own operation. The diagram does not show two operations running at once.

#### External IP configuration

- **Manual attach and detach.** Use the existing `ExternalIPAttachments.Create` and `.Delete` APIs for VM targets. Fulfillment records a separate `EXTERNAL_IP_ATTACHMENT` operation with a new ID when it accepts an attach or the first Delete. A duplicate Delete does not create another entry. An accepted detach replaces the previous finished result of that kind. If the attach for that same resource is still current, retire it as superseded so its late feedback cannot revive it. Do not retire independent work. Standalone allocation of the IP is not part of this manual flow. [Codebase: `fulfillment-service/internal/servers/private_external_ip_attachments_server.go:216–310,387–420`]
- **Automatic external access.** When VM Create reserves a pool slot and stores a pending ExternalIP, save two entries in the same transaction: `INITIAL_CONFIGURATION` and `EXTERNAL_IP_ATTACHMENT`. A rejected Create, such as when the pool is full, saves neither. When existing disabled-mode behavior creates no ExternalIP, save only the compute entry. [Codebase: `fulfillment-service/internal/servers/external_ip_pool_selector.go:119–181`]
- **Allocation to attachment.** Fulfillment uses the automatic ExternalIP's feedback to update the External IP entry before any attachment exists. A final allocation failure leaves a `FAILED` External IP result without changing the compute entry. Allocation success is not completion: clear its applying time and wait for the VM endpoint or the attachment to start. When the existing automatic workflow creates the attachment, bind its feedback to the same ID. An older allocation report cannot roll the operation back after this handoff. Only confirmed attachment readiness completes it. [User; Codebase: `fulfillment-service/internal/controllers/autoexternalipattachment/auto_external_ip_attachment_reconciler_function.go:111–176`]
- **Detach completion.** `DELETING` and the early change to `attached=false` mean deletion was accepted, not that cleanup finished. Record completion and its source time when the existing controller confirms cleanup, including the branch that confirms no provider cleanup is needed. Save that observation before removing the cleanup finalizer and send it before releasing the feedback finalizer. Mere absence of an attachment or address does not prove completion. The existing retry policy still applies. [Codebase: `fulfillment-service/internal/servers/external_ip_lifecycle.go:616–638`, `osac-operator/internal/controller/externalipattachment_controller.go:226–246`]

### API Extensions

FR-1 through FR-6 refer to the requirement crosswalk in `testplan.md`. They map by behavior to the merged PRD, not by the order of its bullets. There are no new public RPCs, filters, CRD kinds, finalizers, or operation actions.

#### IC-1: Public configuration status

**Requirements:** FR-1, FR-2, FR-3, FR-4, FR-5, FR-6.

Add the following field in the private ComputeInstance proto source and generate it into the public API. The existing gRPC List/Get and REST `/api/fulfillment/v1/compute_instances` list and item routes return the same status shape. `status` remains system-owned. Public Create ignores supplied status. Public Update rejects explicit `status` or `status.configuration` masks and any descendants with `InvalidArgument`; maskless or writable-field updates cannot replace observed status.

```protobuf
// In ComputeInstanceStatus. All existing fields keep their numbers.
ComputeInstanceConfigurationStatus configuration = 15;

message ComputeInstanceConfigurationStatus {
  repeated ComputeInstanceConfigurationOperation operations = 1;
}

message ComputeInstanceConfigurationOperation {
  // Fulfillment assigns this ID when it accepts the configuration request.
  // Retries keep the same ID.
  string id = 1;
  ComputeInstanceConfigurationOperationKind kind = 2;
  ComputeInstanceConfigurationOperationState state = 3;
  string reason = 4;
  string message = 5;
  google.protobuf.Timestamp requested_at = 6;
  google.protobuf.Timestamp state_transition_time = 7;
  google.protobuf.Timestamp in_progress_since = 8;
  // True when Provisioned reports a scheduled or running retry for this operation.
  // If present, last_provisioning_failure describes a failed attempt of this operation.
  bool represents_provisioning_retry = 9;
}

enum ComputeInstanceConfigurationOperationKind {
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_UNSPECIFIED = 0;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_INITIAL_CONFIGURATION = 1;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_RESIZE = 2;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_KIND_EXTERNAL_IP_ATTACHMENT = 3;
}

enum ComputeInstanceConfigurationOperationState {
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_UNSPECIFIED = 0;
  // The request is waiting for an attempt to start, including a queued retry.
  // Use RETRYING while the system waits before submitting the next attempt.
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_WAITING = 1;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_IN_PROGRESS = 2;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_RETRYING = 3;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_FAILED = 4;
  COMPUTE_INSTANCE_CONFIGURATION_OPERATION_STATE_COMPLETED = 5;
}
```

- `operations` contains current requests and retained results, ordered by `requested_at` then ID. Each ID appears once. `WAITING`, `IN_PROGRESS`, and `RETRYING` are current states. An accepted request with unknown execution status can remain current with `UNSPECIFIED`; it is not applying. `COMPLETED` and `FAILED` are finished states and have no applying start time or active retry marker. Accepting a new request replaces the finished result of its own kind, not the results of other kinds. Before any eligible operation is recorded, `configuration` can be absent.
- Use the ID to identify the operation. Do not infer meaning from its format. The ID stays the same across retries. It is not a provider job ID or a separate resource address. The kind identifies the work, and the ID distinguishes simultaneous requests even when kinds match. The state controls presentation; `reason` is a string label and `message` is server-selected safe text. Clients tolerate unknown enum values or reason labels without inferring status from text. Timestamp fields with no reliable source are absent, not zero.
- Preserve all shipped names, numbers, visibility, and meanings. In particular, `external_ip_address = 5`, `volumes = 11`, private `volume_registration = 12`, `last_provisioning_failure = 13`, and `interfaces = 14` already exist. Do not consume private or reserved numbers or reinterpret `ConfigurationApplied`, `Provisioned`, `state`, or metering timestamps. [User; Codebase: `proto/private/osac/private/v1/compute_instance_type.proto:217–331`]
- `represents_provisioning_retry` is true only on the one current compute operation whose attempt lineage accounts for the active `Provisioned=False` retry reason. It can be true in backoff, during the queue for that retry, or while the provider is running it. If the public retry reason is active and the marker is absent, unknown to the client, or false, keep the existing provisioning summary. `last_provisioning_failure` is optional supporting detail, not evidence by itself of retry or association. Preserve its original reason, message, failed-attempt number, observation time, and clearing rules.

#### IC-2: API data for the VM list

**Requirements:** FR-1, FR-2, FR-4, FR-5, FR-6.

ComputeInstance List returns VM lifecycle state separately from `status.configuration.operations`. The operation records let the list distinguish current work from finished results and show safe explanations. An applying entry carries `in_progress_since` when the start is known, so the list can show elapsed time after reconnecting. Finished entries carry `state_transition_time` for the result date and time. Neither waiting nor retry backoff counts as applying time. The list does not show a lifecycle timer. [Locked: D1, D2, D4, D5, D6, D7, D8]

When `status.configuration` is absent, `CONFIGURATION_APPLIED=True` is evidence that compute configuration is applied. It does not establish an operation ID or a historical timestamp. When the time is unavailable, do not invent a timestamp or an operation. Missing or unknown evidence must not hide known entries. A stopped VM is not evidence of a configuration failure. [Locked: D5, D10; User]

The separate UI design owns the layout, labels, indicators, and time format. The workflow examples illustrate what the API makes possible; they do not specify the UI. [User]

#### IC-3: API data for VM Details

**Requirements:** FR-2, FR-3, FR-4, FR-5.

ComputeInstance Get returns the same operation list as List: each current operation and the retained results by kind, not a full history. The response provides each operation's ID, kind, state, safe explanation, and available timestamps. For a retry explicitly linked to an operation, the same response provides any retained failed-attempt details through `last_provisioning_failure`. Details does not need another API call to fetch those details. [Locked: D13]

The separate UI design decides how to present this information, including whether to show an elapsed timer in Details. The PRD leaves Details timing to design. [Locked: D11; User]

#### IC-4: CLI summary and structured output

**Requirements:** FR-1, FR-2, FR-3, FR-4, FR-5, FR-6.

Add a `CONFIGURATION` column to the existing public ComputeInstance table. List short kind/state summaries in API order and distinguish current operations from finished results. `describe` shows each listed operation's ID, kind, state, safe message, and available timestamps in RFC 3339 UTC. The existing `PROVISIONING` and `LAST FAILURE` columns and describe rows remain; suppress only the redundant retry label when a displayed configuration entry represents that retry. Do not suppress the independent retry or discard safe latest-failure details. JSON and YAML carry the full `configuration` object, the unchanged `last_provisioning_failure`, `interfaces`, and other existing fields. Do not add a new command or a live CLI clock. [Codebase: `fulfillment-service/internal/rendering/tables/osac.public.v1.ComputeInstance.yaml:38–47`; `fulfillment-service/internal/cmd/cli/describe/computeinstance/describe_computeinstance_cmd.go:120–152`]

**Example: one retry, one label.** On `vm-linked`, the VM response has `Provisioned=False` with `RetryScheduled` and a resize entry in `RETRYING` with `represents_provisioning_retry=true` (the retry reported by `Provisioned` belongs to this resize). Both describe the same retry, so the table shows `-` under `PROVISIONING` and keeps `LAST FAILURE`. On `vm-other`, the displayed resize has `represents_provisioning_retry=false` (not linked), so the table still shows `Retrying` under `PROVISIONING`.

Selected columns from the proposed `osac get computeinstances` output:

```text
NAME        CONFIGURATION             PROVISIONING   LAST FAILURE
vm-linked   Resize: retry scheduled   -              TIMED_OUT
vm-other    Resize: waiting to start  Retrying       -
```

Selected lines from `osac describe computeinstance vm-linked` show the resize retry and the previous failure. There is no separate `Provisioning: Retrying` line for the same retry:

```text
Configuration:                     Resize: retry scheduled
Last Provisioning Failure Reason:  TIMED_OUT
Last Provisioning Failure Message: The provisioning attempt timed out.
```

Only the human-readable retry label is hidden. JSON and YAML still include the configuration entry, the `Provisioned` condition, and any `last_provisioning_failure`.

#### IC-5: Durable controller observations and private feedback

**Requirements:** FR-2, FR-3, FR-4, FR-5, FR-6.

The operator saves a record of what it observed in the hub resource’s status: ComputeInstance for provision, ExternalIP for automatic allocation, and ExternalIPAttachment for attach or detach. Fulfillment reads the separate fields in this record rather than parsing a message. Record the bound operation ID, task and attempt, observed phase, source times, and a private sequence number that advances when the observation changes. Fulfillment writes the operation ID with the matching work on the hub resource. The ID stays out of provider input and the configuration hash. Tenants cannot write these fields, and annotations do not store them.

Send the observation through the owning resource's existing private feedback update mask: `ComputeInstances.Update`, `ExternalIPs.Update`, or `ExternalIPAttachments.Update`. Fulfillment validates the source and updates only the matching entry under its VM row lock. For automatic allocation, use the stored system-owned ExternalIP's VM owner, not user-supplied labels. For attach or detach, use the stored attachment's VM target. Check the bound resource ID, tenant and project scope, task, attempt, and sequence. When a transaction touches several rows, preserve the existing order: VM, then ExternalIP, then ExternalIPAttachment. Keep source bindings private; no public List/Get join or new feedback RPC. Generated CRDs must preserve the added fields.

### Implementation Details/Notes/Constraints

#### How Fulfillment saves updates to the right operation

1. **Accept.** Assign a new operation ID in the transaction that accepts the VM Create, resize, or manual External IP change. Reuse resize validation's comparison of resolved InstanceType IDs and the existing networking acceptance checks. Save `WAITING / RequestAccepted`, `requested_at`, and the initial `state_transition_time` with the request. Remove a finished entry of the same kind in that transaction. Failed validation, quota refusal, or rollback leaves the list unchanged. [Codebase: `fulfillment-service/internal/servers/private_compute_instances_server.go:310–338,490–551`]
2. **Bind.** At the existing launch checkpoint, save the accepted operation ID and requested target with the attempt. When a new configuration request takes the place of an earlier request, remove only the earlier request’s operation from the list. Keep independent operations. An older attempt can finish, but cannot set the newer operation's result or clear another current entry. Show the newer request as `WAITING / PreviousAttemptRunning` when the earlier attempt is a known blocker. If a distinct InstanceType has equal resolved resources, evidence that the target is already satisfied may complete the new ID without adding a job. Date that completion from the new confirmation, not an old job.
3. **Observe.** Record whether the matching job attempt is queued, running, or finished. Record whether the job engine schedules another attempt or stops after a failure. Use the existing AAP poll for both compute and External IP jobs. Save valid start and finish times and when the controller first observes each transition. The saved job state `Running` can also cover a reserved launch or a queued job; it is not proof of execution. Do not add polls or change job inputs, launch rules, retries, cancellation, or playbooks. [Codebase: `osac-operator/pkg/aap/client.go:112–123`, `osac-operator/internal/networktask/engine.go:403–427,495–577,708–730`]
4. **Merge.** Read the object through the private API before sending feedback. Send the update with `lock=true` and the `metadata.version` from that read. If the stored version differs, Fulfillment returns `Aborted` without saving the update. The feedback controller reads the object again before retrying. Under the VM row lock, check the accepted operation ID, target, source identity, and observation sequence before updating its entry. Reject stale versions, ignore duplicate or superseded observations, and never revive a retired ID. This path does not add a cross-resource lookup to public List/Get. [Codebase: `fulfillment-service/internal/servers/generic_server.go:873–954`]
5. **Finish.** Write `COMPLETED` or `FAILED`, the safe explanation, and the source `state_transition_time` into the matching record. Clear its applying start time and active retry marker in the same VM write. If the provider supplies no usable end time, the controller saves the time it first observes the outcome. Reports for a superseded request cannot update the list. Unrelated entries and fields such as volumes, interfaces, and lifecycle or running-type timestamps remain unchanged.

A power-only request creates no configuration entry and leaves a completed result unchanged. If a new provision attempt can apply the same unapplied target of a retained `FAILED` entry, bind that attempt to the existing operation ID. Resume from the new attempt's evidence, keep `requested_at`, and discard the old applying and retry association. A power field change or spec hash change alone is not proof of a new applying attempt. Do not revive a superseded ID. [User; Codebase: `osac-operator/internal/controller/computeinstance_controller.go:807–875`]

When the existing provision feedback changes an active retry and its corresponding operation, write the `Provisioned` condition, retained failure, and association together. Derive the association from the bound provision target and retry lineage. A newer compute request waiting on the old job is not that job's retry, even if another current record says `RETRYING`. If identity is lost or the old retry is cleared, remove the association without changing OSAC-6008's retention rules. External IP operations always return `represents_provisioning_retry=false`; their retries do not change `Provisioned` or use `last_provisioning_failure`. [Codebase: `fulfillment-service/docs/API.md:147–179`]

#### State and explanation mapping

**Shared states.** Both compute and External IP operations use these states. The task-specific rules below supply reasons and messages when more detail is known.

| Evidence for this operation | State / reason | Safe message |
|---|---|---|
| Accepted request, not yet reconciled | `WAITING / RequestAccepted` | Configuration change is waiting to start. |
| Matching provider job is new, pending, or waiting | `WAITING / ProviderQueued` | Waiting for the configuration job to start. |
| Provider confirms matching execution | `IN_PROGRESS / Applying` | Applying the requested configuration. |
| Existing engine schedules another attempt after a failure | `RETRYING / RetryScheduled` | The configuration attempt did not finish. The system will retry. |
| Existing engine reports a final failure | `FAILED / ApplyFailed` | The configuration could not be applied. Contact your administrator. |
| The owning controller confirms that the requested work is complete | `COMPLETED` | Use the task-specific completion message below. |
| No reliable current execution evidence | `UNSPECIFIED / StatusUnavailable` | Configuration status is temporarily unavailable. |

The API returns the operation kind and state separately. A queued retry can include a safe explanation that it is waiting to start without implying active execution. Compute readiness, normal STOPPED state, a reservation without a confirmed launch, and the existence of a failure object cannot establish an operation state. Saving the confirmed phase and times is new work. [Locked: D2, D8, D10]

**Compute (`provision`).** Initial compute configuration and resize use the `provision` task. Only a retry of this task can match the retry reported by `Provisioned`.

| Evidence for this operation | State / reason | Safe message |
|---|---|---|
| Known compute storage gate | `WAITING / StorageNotReady` | Waiting for tenant storage to be ready. |
| Known compute network gate prevents launch | `WAITING / NetworkNotReady` | Waiting for the VM network to be ready. |
| New compute request held behind a previous attempt | `WAITING / PreviousAttemptRunning` | Waiting for an earlier configuration attempt to finish. |
| Matching compute target is applied | `COMPLETED / Applied` | The requested configuration is applied. |

**External IP.** For automatic setup, allocation success moves the same operation on to attachment. It does not complete it. `PENDING` and `DELETING` describe the networking resource, not whether a job attempt is running. A failed detach attempt keeps retrying under the existing cleanup rules.

| Evidence for this operation | State / reason | Safe message |
|---|---|---|
| External IP is allocated, but the VM endpoint is not ready for attachment | `WAITING / EndpointNotReady` | Waiting for the VM network to be ready for external access. |
| Automatic address allocation fails for good | `FAILED / ExternalIPAllocationFailed` | The External IP address could not be allocated. |
| Matching attachment becomes ready | `COMPLETED / ExternalIPAttached` | The External IP is attached. |
| Detach cleanup finishes or the controller confirms none is needed | `COMPLETED / ExternalIPDetached` | The External IP is detached. |

#### Time, retention, and read cost

The List/Get response carries more data, but it doesn’t need more lookups.

| Event | Timestamp source |
|---|---|
| Accepted request | Fulfillment transaction assigns `requested_at` and the first `state_transition_time`. |
| Prerequisite wait or provider queue | First persisted observation of that reason for the matching operation and attempt. |
| Provider running | Verified AAP `Started` goes into `in_progress_since`; use it for the running transition when valid. If the phase is known but Started is not, record the first running observation as `state_transition_time` and omit the timer. |
| Retry scheduled | The first durable retry decision for the failed attempt. Reuse the original OSAC-6008 failure observation time on `provision` when present. |
| Completed or final failure | Use verified AAP `Finished` only when the matching outcome directly establishes the terminal state. Otherwise use the first saved controller confirmation, such as attachment readiness, cleanup completion, rejection of a provider result, or application without a job. Do not use feedback receipt, a delete request time, or a browser time. |

**Timestamps.** Do not use invalid times or times earlier than `requested_at`. Save when the change happened, not when feedback arrived. Keep the saved time when the report hasn’t changed. Use `in_progress_since` only for the current running attempt. Clear the old start when execution stops or the attempt or External IP stage changes. After reconnect, List/Get returns the saved start if the same attempt is still running. A failed read tells clients nothing new. The UI design decides when to refresh and how to show elapsed time.

**Stored results.** Fulfillment saves the list in the VM’s existing JSON record. It keeps current operations and up to one finished result per kind. Accepting a new request replaces that kind’s finished result. A reader can miss a result if it is replaced before the next read. Initial configuration and resize share the `provision` task, so only one of them can be current for that task.

**Database work.** List/Get returns the stored list with the VM. No extra lookup or separate Get per VM is needed. Fulfillment writes only when it accepts a request or the status changes. There is no new table, index, or periodic cleanup.

**Docs and generated types.** Update the ComputeInstance API and resize guides for the new fields, CLI usage, and when a resize takes effect. Use the existing API and CRD generators and the approved UI API update process. No changes to Helm values, provider registrations, credentials, or Enclave Wizard controls are needed.

### Security Considerations

Use fixed, allowlisted operation reasons and explanations; never copy `status.jobs.message`, provider errors or job IDs, network identifiers, or confidential values into the configuration view. Preserve existing public status behavior, including OSAC-6008's safe mapping. If reusing a configuration gate in a public explanation, map its typed reason to safe text; UTF-8 cleanup is not redaction. The operation ID grants no permissions. Cover forged status writes, wrong-tenant/target feedback, and diagnostic text with negative tests.

### Failure Handling and Recovery

| Failure or recovery | Behavior and visible result |
|---|---|
| Validation or commit fails | Existing error; no new operation and no change to existing entries. |
| Writing the request to the hub is delayed or a prerequisite is missing | Show waiting for the affected request; no applying timer. Other work can continue. |
| Launch outcome is uncertain or a timing source is missing | Reuse existing attempt recovery. Do not guess execution or timestamps. Disclose unavailable status or timing. |
| Retry is scheduled or running | The matching record alone reflects it. Retry waits show no applying time. Preserve OSAC-6008's failed attempt data and report a linked retry once. |
| One operation finishes and another is active | Write the outcome into the matching entry and leave the other entry and timer intact. A late report for a superseded request cannot restore its old entry. |
| Conflicting status write or controller restart | Re-read and resume from durable identity and observations. Do not replay stale feedback or launch work due to reporting. |
| VM deletion is accepted | Preserve existing teardown and finalizers and do not revive removed work from late observations. Deletion itself does not assert an apply outcome. |

### RBAC / Tenancy

No new RBAC or tenancy rules. Tenant User and Tenant Admin see the VM status only through their current ComputeInstance permissions. Keep existing tenant and project authorization, hub namespaces, and tenant and owner-reference annotations. No access to the hub CRs or AAP is added. [Locked: D9]

### Observability and Monitoring

No new metrics, alerts, or Kubernetes events. Existing logs and diagnostics apply. For support, logs can correlate VM ID, operation ID, safe reason, and attempt number without exporting raw provider content.

### Risks and Mitigations

| Risk | Mitigation |
|---|---|
| An update overwrites an unrelated current entry, or a delayed result takes precedence | Write only the matching entry under the VM lock. Check source sequence and terminal times. Test both feedback orders with controlled records. |
| A reservation, old timestamp, or OSAC-6008 failure makes work look active | Require verified execution and attempt identity for the timer. Preserve the failure fields independently and do not infer retry association. |
| A result for one operation implies overall success | Label each finished result with its kind; never infer overall application from an unrelated outcome. Preserve the existing compute applied condition. |
| Feedback writes unrelated information to a VM | Check the accepted operation's VM, target, and source. Return only safe status fields and reject public status writes. |
| A deployment exposes the fields before producers have matching evidence | Omit unsupported observations, keep legacy status intact, and validate the deployed boundary before claiming coverage. |

### Drawbacks

Compared with a single VM condition, this design stores more data. The operator sends the operation ID with each job report, and Fulfillment checks that it matches the right request before saving the update. That prevents an old report from changing the wrong operation. Clients need updated API types to read the new fields.

The VM record keeps current operations and up to one finished result per kind, not a full history. A tenant may miss a result if a new request of the same kind replaces it before the next read. No separate history component is needed.

## Alternatives (Not Implemented)

| Alternative | Why not |
|---|---|
| One current-or-last record | Smaller schema, but hides independent work and can erase another kind's result when a new request starts. |
| Derive from `CONFIGURATION_APPLIED` and `Provisioned` | No new API field, but these conditions do not identify or time the actual current attempts. Clients would have to guess. |
| Replace `last_provisioning_failure` or reuse field 14 | Fewer fields, but breaks shipped consumers. Provisioning failure, interface addresses, and configuration operations are distinct facts. |
| Expose jobs or add an operation service and history table | More execution detail or query flexibility, but exceeds scope and introduces new data exposure, tenancy, and cleanup work. |

## Open Questions

### How will QE observe resize and External IP attach applying at the same time?

- **Owner:** VMaaS maintainers and QE.
- **Impact:** The two tasks have independent controllers. The test starts a manual attach on a ready VM and requests resize before the attach finishes. Choose repeatable test controls that hold both real jobs long enough to observe them, then release one while the other remains active. In the meantime controlled records verify independent reporting, not deployed overlap.

## Test Plan

The companion `testplan.md` contains the planned cases and execution matrix for the one-list contract. It covers retention across kinds and replacement of a finished result by a new request of the same kind. No feature case has been implemented or executed.

### Unit Tests

Test source state mapping, safe text, missing evidence, and linked and unrelated provisioning retries. Verify the List/Get data and CLI formats. VM list elapsed time and Details status agreement with Get remain behavior checks; the UI design owns their presentation. Exercise both feedback orders, changing an entry in place on completion, and replacing a finished result only for the same kind.

### Integration Tests

- **DEV, Envtest:** Extend existing compute and networking operator suites for persistent attempt observations, cleanup completion, recovery, and stale feedback. Use real Kubernetes API/etcd and controlled AAP or Fulfillment responses.
- **DEV, component integration:** Use the Fulfillment server tests for transactions, source handoff, and locks. Use the deployed Fulfillment suite for read-only status and authenticated tenant visibility. Extend `compute-storage` to check the new status in List/Get after retry recovery and final failure, alongside existing OSAC-6008 fields. It uses real feedback, API, and database with controlled AAP responses.
- **DEV, Contract:** Reuse `TestProvisionRetryAAPBoundary` for the real AAP API boundary with its controlled playbook. It does not run Fulfillment, real Kubernetes persistence, or VM/provider operations.

### E2E Tests

- **QE:** Extend the existing resize sanity and tracked browser flow. Check the result in public List/Get, the VM list, and Details. Verify that an applied resize does not mean the new type is running before a required restart.
- **QE:** Extend the ordered Netris VMaaS networking suite for manual and automatic External IP outcomes and resize plus manual attach on the same VM. A repeatable way to hold both jobs remains open. Controlled records do not prove parallel execution.
- The end-to-end compute retry and final failure scenario with a real provider is a separate QE follow-up to [OSAC-7812](https://redhat.atlassian.net/browse/OSAC-7812), not a new failure fixture this design must deliver.

## Graduation Criteria

No target milestone is assigned. Define graduation criteria when targeting a release. Before claiming coverage, confirm the new runtime evidence for all reported states and run the qualifying DEV and QE checks. Apply the agreed unavailable-time fallback where historical evidence is missing. Keep generated clients and user documentation aligned with the delivered API.

## Upgrade / Downgrade Strategy

OSAC does not support in-place upgrades; this design adds none. Fields are additive and existing persisted values keep their meaning. No history backfill is attempted. For old records, show only what existing sources establish and do not invent times. Replacing stored objects with older writers can drop new status; rollback to such writers is not guaranteed to preserve configuration progress or finished results.

## Version Skew Strategy

Old readers that tolerate additive fields can continue to consume the existing VM status. New readers retain legacy provisioning and applied status when configuration data is absent, and safely ignore unknown kinds or states without hiding known entries. Release the matching operator CRDs, feedback, Fulfillment, and client types before claiming the new states are supported. No compatibility promise is made for older writers or strict clients that reject unknown JSON fields. OSAC-7682 must coordinate any separate field allocations against the same proto source.

## Support Procedures

Use public List/Get or existing `osac get computeinstance` and `osac describe computeinstance` to report the VM, operation kind/ID, safe reason, and timestamps. Authorized operators can match these to the owning hub resource and its existing diagnostics. If status stays unavailable, inspect CRD/API version and feedback health rather than infer progress from VM state. There is no separate disable flag or retry control. The status feature does not alter existing workload or cleanup behavior.

## Infrastructure Needed

No new production service is needed. Reuse the existing Envtest, PostgreSQL, Kind, real-AAP contract, provider-backed VMaaS, and committed browser suites. A reproducible deployed setup for an in-scope overlap case remains open.

---

## Provenance

Authored: draft @ design 0.15.0 - 87d14ea, workspace main @ f34109e7b
Final: revise @ design 0.15.0 - 7653641, workspace main @ 72c05da22

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"7653641","source_repo":"72c05da22","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
