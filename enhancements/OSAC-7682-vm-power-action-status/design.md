---
title: vm-power-action-status
authors:
  - clobrano
creation-date: 2026-12-10
last-updated: 2026-12-23
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7682
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-7158-vm-configuration-status"
  - "/enhancements/OSAC-6008-expose-computeinstance-provisioning-failures"
---

# Show progress and failures for VM start, stop and restart

Fulfillment exposes the latest classified VM power action, timestamps, and safe explanation through the API, CLI, and UI.

## High-Level Design

Today Start and Stop set `run_strategy`; Restart sets `restart_requested_at`. Fulfillment projects both to the hub, where the operator launches AAP work and observes KubeVirt. The UI reports request acceptance and VM phase. Neither phase nor the processed restart marker tells clients whether a specific action is waiting, retrying, failed, or verified complete.

### Definitions

- **Power-action annotation:** A hub annotation that carries the accepted action ID and kind.
- **Matched attempt:** A provision attempt reserved for the action with the requested power change.
- **Unverified:** OSAC knows the action was accepted but lacks evidence for a definitive outcome.

### Flow

The hub annotation `osac.openshift.io/power-action-report` correlates operator observations with the accepted action.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as Fulfillment API
    participant FC as Fulfillment controller
    participant H as Hub ComputeInstance
    participant O as OSAC operator
    C->>F: Submit Start, Stop, or Restart
    F->>F: Save the power change and Waiting status together
    F-->>C: Return acceptance
    Note over FC,O: The controllers continue without the client
    FC->>F: Read the power change and action ID
    F-->>FC: Return the VM record
    FC->>H: Write the VM spec and power-action annotation
    H-->>O: VM spec and annotation
    Note over O: Read AAP job and KubeVirt evidence
    O->>F: Send observations for the accepted action
    F->>F: Update status.power_action
```

### Guard Rails

Persist accepted intent and its report atomically. Match action ID and attempt, and use a fresh Fulfillment version for feedback. Preserve final results until a new classified action. Keep existing authorization, job and retry behavior, VM phase, and billing timestamps.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1: Public `ComputeInstances.Get`, `List`, `Update` | Returns optional `status.power_action` and `status.last_verified_restart_at`. Status remains read-only. | Existing VM read and update rules. |
| IC-2: Private `ComputeInstances.Update` feedback | Writes observations for the accepted action. Keeps IDs and evidence private. | Existing operator service access. |
| IC-3: Hub `ComputeInstance` | Stores the controller-owned annotation and optional private evidence. | Existing controller writes. |
| IC-4: CLI `get computeinstance`, `describe computeinstance` | Table shows action status. JSON and YAML include these fields when present. Describe adds timing and safe explanations. | Existing VM read rules. |
| IC-5: UI VM list | Shows action status beside power state. No action label without a report. | Existing VM read rules. |
| IC-6: UI VM Details | Shows the same summary at the top. Details shows timing and safe explanations. | Existing VM read rules. |

Add these private proto fields and omit `power_action_id` from the public schema.

```protobuf
ComputeInstancePowerAction power_action = 18;
optional google.protobuf.Timestamp last_verified_restart_at = 19;
optional string power_action_id = 20 [(cleanapi.field).private = true];
```

Use fields 18–20 to leave field 15 available to OSAC-7158. Fulfillment generates the private UUID. Public Update rejects either reporting field with `InvalidArgument` when selected by the mask. The provisioning failure ordinal describes an AAP attempt that can combine configuration and power changes. The power report exposes the action and retry stage; attempt ordinals remain private.

The report is absent until the first classified action. The verified time is absent until the first verified Restart. CLI JSON and YAML omit unset fields.

```protobuf
message ComputeInstancePowerAction {
  ComputeInstancePowerActionKind kind = 1;
  ComputeInstancePowerActionState state = 2;
  // When Fulfillment accepted the action.
  google.protobuf.Timestamp accepted_at = 3;
  // When Fulfillment last changed the report.
  google.protobuf.Timestamp updated_at = 4;
  // When AAP first started a matched attempt.
  optional google.protobuf.Timestamp started_at = 5;
  // When OSAC confirmed completion or final failure.
  optional google.protobuf.Timestamp finished_at = 6;
  // Only while RETRYING and when the stage is known.
  optional ComputeInstancePowerActionRetryStage retry_stage = 7;
  // A safe explanation when available.
  optional string message = 8;
}

enum ComputeInstancePowerActionKind {
  COMPUTE_INSTANCE_POWER_ACTION_KIND_UNSPECIFIED = 0;
  COMPUTE_INSTANCE_POWER_ACTION_KIND_START = 1;
  COMPUTE_INSTANCE_POWER_ACTION_KIND_STOP = 2;
  COMPUTE_INSTANCE_POWER_ACTION_KIND_RESTART = 3;
}

enum ComputeInstancePowerActionState {
  COMPUTE_INSTANCE_POWER_ACTION_STATE_UNSPECIFIED = 0;
  COMPUTE_INSTANCE_POWER_ACTION_STATE_WAITING = 1;
  COMPUTE_INSTANCE_POWER_ACTION_STATE_IN_PROGRESS = 2;
  COMPUTE_INSTANCE_POWER_ACTION_STATE_RETRYING = 3;
  COMPUTE_INSTANCE_POWER_ACTION_STATE_FAILED = 4;
  COMPUTE_INSTANCE_POWER_ACTION_STATE_COMPLETED = 5;
  COMPUTE_INSTANCE_POWER_ACTION_STATE_UNVERIFIED = 6;
}

enum ComputeInstancePowerActionRetryStage {
  COMPUTE_INSTANCE_POWER_ACTION_RETRY_STAGE_UNSPECIFIED = 0;
  COMPUTE_INSTANCE_POWER_ACTION_RETRY_STAGE_SCHEDULED = 1;
  COMPUTE_INSTANCE_POWER_ACTION_RETRY_STAGE_RUNNING = 2;
}
```

Use UTC timestamps. Require `kind`, `state`, `accepted_at`, and `updated_at` through proto validation. Reject zero (`UNSPECIFIED`), unknown values, and invalid retry stages.

Describe and Details show the latest verified Restart observation time. Only another verified Restart updates it. Details shows known timestamps and unresolved action age. The UI refreshes open views after acceptance and every 10 seconds. It shows VM state and action status separately, for example `Running` and `Restart: Failed`.

## Observability

Log acceptance after commit and significant outcome changes, including `UNVERIFIED`. Use existing loggers with VM ID, action ID, kind, outcome, and safe reason. Omit unchanged polls, credentials, provider output, and resource payloads.

## Security

Fulfillment generates action IDs and the controller projects them from stored records. Public status uses fixed safe messages and excludes job identifiers, links, task names, logs, and provider text.

## Scale

Each VM stores one report, one attempt binding, and one verified restart time. Restart adds a bounded pre-launch lookup and uses a fresh read to verify replacement. Stop reuses the existing VMI lookup when it supplies sufficient evidence. List and Get add no provider reads.

## Upgrade and Compatibility

Do not backfill. Preserve `status.last_restarted_at` on both APIs and the hub for replay prevention. It holds the processed request time, not a verified success. Describe labels it `Last Processed Restart Request`.

Roll out the updated hub schema before operator status writes. Update pinned UI bindings through their approval process.

## Deployment

Use the existing rollout, AAP templates, and execution environment.

## Implementation

The Fulfillment controller writes `{"actionID":"<uuid>","kind":"STOP"}` as the annotation value. An invalid or absent marker supplies no evidence and does not block work.

```text
status.powerActionObservation (optional, operator-owned)
  actionID: UUID string; specFingerprint: nonempty string; attempt: positive int32
  before?: {vmUID: nonempty string, vmState?: Running | Paused | Stopped, vmiUID?: nonempty string}
  state?: report state; retryStage?: retry stage; message?: safe string
  startedAt?: date-time; finishedAt?: date-time
```

`before` records the VM and, for Restart, the predecessor VMI. Use the existing hub spec fingerprint. No new hash, RPC, or database table.

**Record a new power action.** Under the row lock, compare the stored spec with the validated Update. A change to `Always` records Start. A change to `Halted` records Stop. Both rules apply to an unset prior strategy. Templates must honor an explicit strategy. A changed `spec.restart_requested_at` (`spec.restartRequestedAt` on the hub) records Restart if it is newer than the processed marker or no marker exists. Compare timestamps at hub precision.

[OSAC #3141](https://github.com/osac-project/osac/pull/3141) rejects a new pending Restart when the stored or requested strategy is `Halted`. A Stop that clears a pending Restart records only Stop. Clearing a field does not request an action. Save the new spec, action ID, and `WAITING` report together. Do not record Create, rejections, or no-ops. With an existing processed marker, a submitted Restart timestamp at or before that marker at hub precision is a replay. Ignore it for action classification. An accepted strategy change still records Start or Stop with a new ID and `WAITING`. A replay-only update leaves the report unchanged.

A masked Update can clear strategy, then restore `Always` and add a pending Restart in one accepted update. The latest-action report covers classified Start, Stop, and Restart requests. Accept the combined update and clear the prior action ID atomically. Retain a final report with its original timestamps. Change a prior `WAITING`, `IN_PROGRESS`, or `RETRYING` report to `UNVERIFIED` and clear `retry_stage`. Explain: “OSAC could not confirm this action after a newer power update.”

**Match job observations to the accepted action.**

1. The Fulfillment controller writes the power change and the power-action annotation together on the existing hub `ComputeInstance`.
2. At reservation, match the marked action to `Always` for Start, `Halted` for Stop, or a pending restart signal for Restart. Save the action ID, existing spec fingerprint, and attempt together. A resize can share this job and report separately. Only actual retries keep the binding; a later configuration job cannot take it over.
3. Match the observation’s action ID to a fresh Fulfillment read before the locked write. Power feedback changes only its report and, on verified Restart, its retained time. If recovered inputs cannot be matched, report `UNVERIFIED`.

After projecting an action, reconcile its report even when no job is reserved. If the applicable intent disappears before binding (for example, Start is cleared or the processed marker overtakes Restart), report `UNVERIFIED` for the current action ID using a fresh read and version check. Allow later matching evidence to resolve it.

If the latest projected Start or Stop already matches the applied spec and no job is needed, require fresh target-state evidence and no outstanding power-changing work. Then report `COMPLETED` with the observation time and leave `started_at` absent. Keep waiting while earlier work can change the state. This also handles a Stop followed by Start before either is projected. Restart requires a matched successful job and replacement evidence.

For every provision or delete launch, serialize a hub object copy without the `osac.openshift.io/power-action-report` annotation or `status.powerActionObservation`. Keep `lastRestartedAt` and all other inputs unchanged.

| State | Evidence required |
|---|---|
| `WAITING` | Fulfillment accepted the action. OSAC has no evidence of a running attempt, failed attempt, or outcome. |
| `IN_PROGRESS` | Raw AAP status shows the first matched attempt running. A reservation alone is insufficient. |
| `RETRYING` | A matched attempt failed and the existing engine decided to retry. Use engine state for scheduling and raw AAP state for a running retry. |
| `FAILED` | The existing engine reports final failure for the matched attempt. This says the attempt failed, not that the VM is off or unusable. |
| `COMPLETED` | OSAC verified the outcome after matched success or the already-applied Start or Stop check. |
| `UNVERIFIED` | Work ended without proof, or OSAC lost the match to the action. Matching evidence can resolve it. |

**Verify Start and Stop.** For matched jobs, save pre-launch VM UID and state. After success, require the same VM UID, requested strategy, and transition from `Stopped` to `Running` for Start or from `Running` or `Paused` to `Stopped` for Stop. Apply the final-state checks below to both matched and already-applied actions.

Use the VMI at the VM's namespace and name. Start requires an owned running VMI. Stop requires `NotFound` or an owned VMI in terminal phase `Succeeded` or `Failed`. Reuse the raw reconciliation lookup when sufficient. The `runningVMI` helper conflates absence with non-running phases. Nonterminal VMIs, owner mismatches, read errors, and missing, default, or stale VM state leave the outcome `UNVERIFIED`.

**Verify Restart.** After acceptance and before the first matched launch, read the VMI directly from the target API. If the VM owns a `Running` instance that is not being deleted, save both UIDs with the reservation. Keep that snapshot across retries. Allow five seconds per read and retry once on a temporary API error or timeout. Stop after ten seconds total. Do not retry a successful read with no eligible instance. Launch as usual if the snapshot is missing.

After matched success, use a fresh read from the target API at the VM's namespace and name. Verify replacement when it returns a non-deleting `Running` VMI with a different UID and a controller owner UID matching the saved VM UID. The two UIDs observed at the same key establish replacement after the saved snapshot. Watches can trigger reconciliation. The persisted snapshot and fresh read also work after missed events or an operator restart. If evidence is incomplete, report `UNVERIFIED` and preserve the previous `last_verified_restart_at`. On verification, save the observation time. Use wording such as “VM power cycle observed” in the API, CLI, and UI. A guest shutdown under `Always` can also produce a replacement.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Matched attempt fails | Copy the existing retry or final decision. Use a safe explanation such as `The power action attempt timed out.` | Existing retry behavior. | Retry or failure beside the unchanged VM power state. |
| Older feedback races with acceptance | The version lock rejects the stale update. | Feedback reads again and ignores observations for the replaced action. | The new action stays visible. |
| A successful job leaves the power outcome uncertain | Keep the last proven facts and leave `finished_at` unset. | Existing observations can supply missing evidence. No new job timeout or retry. | `Outcome not verified`, with a safe reason. |

## Validation Strategy

Use Fulfillment integration tests for locked writes and authorization, operator tests for matching and evidence, and CLI/UI tests for rendering. Deployed tests check KubeVirt outcomes and actual AAP launch inputs.

## Alternatives

- **Reuse VM phase and provisioning conditions.** They cannot name the accepted action or preserve its result across other VM work.
- **Extend the playbook to wait for or return action proof.** This changes the verified execution path and is outside this reporting change.

## Tech debt management

None.

## Open questions

---

## Provenance

Authored: draft @ design 0.17.0 - 88d2544, workspace osac-wt-OSAC-7682-design @ c980daf1f
Final: respond @ design 0.17.0 - 88d2544, workspace osac-wt-OSAC-7682-design @ c980daf1f (78 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"c980daf1f","source_repo_branch":"osac-wt-OSAC-7682-design","commits_behind_main":78,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
