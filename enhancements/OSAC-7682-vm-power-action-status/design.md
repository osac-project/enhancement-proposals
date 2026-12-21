---
title: vm-power-action-status
authors:
  - clobrano
creation-date: 2026-12-10
last-updated: 2026-12-18
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7682
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-7158-vm-configuration-status"
  - "/enhancements/OSAC-6008-expose-computeinstance-provisioning-failures"
---

# Show progress and failures for VM start, stop and restart

This design proposes that Fulfillment store the latest accepted power action in the VM’s `status.power_action` field. The field records the action, its status, and its timestamps. It includes a safe explanation when available. The API returns this field to the CLI and UI. OSAC uses job and VM observations without changing the actions or retry rules.

## High-Level Design

### Definitions

- **Power-action annotation:** A hub annotation that carries the accepted action ID and kind.
- **Matched attempt:** A provision attempt reserved for the action with the requested power change.
- **Unverified:** OSAC knows the action was accepted but lacks evidence for a definitive outcome.

### Flow

The Fulfillment controller writes the power-action annotation (`osac.openshift.io/power-action-report`) on the hub `ComputeInstance`. It links operator observations to the accepted action.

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

The power-action annotation does not select, trigger, or change any job. The operator sends matching observations through the private API. Fulfillment updates `status.power_action`. For example: **Restart: Outcome not verified.** OSAC observed the VM running but could not confirm a power cycle after acceptance.

The UI, CLI, or another API client makes a separate `Get` or `List` request. Fulfillment returns the VM’s power state and any stored `status.power_action`. Reading status does not start a job.

### Guard Rails

1. Acceptance and the initial power-action status commit together, or neither commits.
2. Only a newly accepted power action replaces the stored power-action status, including a retained final result.
3. The operator ignores observations from older attempts and leaves a final result unchanged.
4. Feedback uses a fresh Fulfillment read and its version lock to prevent older feedback from replacing a newer action or result.
5. Neither the power-action status nor the power-action annotation changes job inputs, retry decisions, VM phase, or billing timestamps.
6. Tenant Users, Tenant Admins, and Cloud Provider Admins can see the report only for VMs they already have permission to read.

Tenant boundaries stay the same.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1: Public `ComputeInstances.Get`, `List`, `Update` | Returns optional `status.power_action` and `status.last_verified_restart_at`. Status remains read-only. | Existing VM read and update rules. |
| IC-2: Private `ComputeInstances.Update` feedback | Writes observations for the accepted action. Keeps IDs and evidence private. | Existing operator service access. |
| IC-3: Hub `ComputeInstance` | Stores the controller-owned annotation and optional private evidence. | Existing controller writes. |
| IC-4: CLI `get computeinstance`, `describe computeinstance` | Table shows action status. JSON and YAML include these fields when present. Describe adds timing and safe explanations. | Existing VM read rules. |
| IC-5: UI VM list | Shows action status beside power state. No action label without a report. | Existing VM read rules. |
| IC-6: UI VM Details | Shows the same summary at the top. Details shows timing and safe explanations. | Existing VM read rules. |

Add these fields to `ComputeInstanceStatus` in the private proto. Generate the public schema without `power_action_id`.

```protobuf
ComputeInstancePowerAction power_action = 15;
optional google.protobuf.Timestamp last_verified_restart_at = 16;
optional string power_action_id = 17 [(cleanapi.field).private = true];
```

The draft for OSAC-7158 also uses field 15. Reconcile numbering at implementation. Fulfillment generates the private UUID on acceptance.

Creation does not set `power_action`, even if the VM is already `Running`. It remains absent until the first recorded Start, Stop, or Restart; later actions replace the retained report. `last_verified_restart_at` remains absent until a verified successful Restart. CLI JSON and YAML omit absent fields rather than emitting `null` or empty objects.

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

Describe and Details show `last_verified_restart_at`, the observation time of the latest verified successful Restart. Save it when OSAC first observes that restart's replacement instance running, after the prior instance ended. Only another verified successful Restart updates it. Pending, failed, or unverified Restarts and later Start or Stop actions leave it unchanged. Absence means no verified restart. Do not retain separate last-success timestamps for Start or Stop.

After its own power request succeeds, the UI fetches fresh VM data for open views. The UI keeps the existing 10-second refresh interval. No view needs to show every intermediate state. Details shows age since `accepted_at` while an outcome is unresolved. Details shows the date and time for each known timestamp and follows the existing accessibility rules. The action label stays separate from the VM state. For example: `Running` and `Restart: Failed`.

## Observability

Use existing component loggers for accepted power actions and significant outcome changes, including `UNVERIFIED`. Log acceptance only after Fulfillment persists it. Include the VM ID, action ID, action kind, outcome, and a safe reason when available to connect the outcome to its request. Do not log unchanged polls, credentials, raw provider output, or full resource payloads.

No new metrics, logging service, history API, or log-retention guarantee. The power-action status names the missing evidence when OSAC cannot verify an outcome.

## Security

Fulfillment writes action IDs itself. The Fulfillment controller copies the stored action ID into the power-action annotation on the hub `ComputeInstance`. The controller does not take the action ID from tenant-supplied annotations. Public status excludes job IDs, links, task names, logs, and provider text. Messages use fixed text based on existing safe failure categories.

## Scale

Each VM stores one report, one attempt binding, and one verified restart time. Restart adds a bounded pre-launch lookup and uses a fresh read to verify replacement. Stop reuses the existing VMI lookup when it supplies sufficient evidence. List and Get add no provider reads.

## Upgrade and Compatibility

Do not backfill. Preserve `status.last_restarted_at` on both APIs and the hub for replay prevention. It holds the processed request time, not a verified success. Describe labels it `Last Processed Restart Request`.

Apply the updated hub `ComputeInstance` schema before the operator writes the new status fields. The UI reads `status.power_action` after the separately approved update to its pinned API bindings.

## Deployment

Use the existing component rollout. There is no new setting or service. The same AAP templates and execution environment remain in place.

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

[OSAC #3141](https://github.com/osac-project/osac/pull/3141) rejects a new pending Restart when the stored or requested strategy is `Halted`. A Stop that clears a pending Restart records only Stop. Clearing a field does not request an action. Save the new spec, action ID, and `WAITING` report together. Do not record Create, rejections, no-ops, or replays.

Create requires a strategy after defaults. A masked Update can clear it. An update that restores `Always` and adds a pending Restart can still pass validation. Fixing that gap is outside this design. For this case, clear the prior action ID without creating a report. Change a prior `WAITING`, `IN_PROGRESS`, or `RETRYING` report to `UNVERIFIED` and clear `retry_stage`. Explain: “OSAC could not confirm this action after a newer power update.”

**Match job observations to the accepted action.**

1. The Fulfillment controller writes the power change and the power-action annotation together on the existing hub `ComputeInstance`.
2. At reservation, match the marked action to `Always` for Start, `Halted` for Stop, or a pending restart signal for Restart. Save the action ID, existing spec fingerprint, and attempt together. A resize can share this job and report separately. Only actual retries keep the binding; a later configuration job cannot take it over.
3. Match the observation’s action ID to a fresh Fulfillment read before the locked write. Power feedback changes only its report and, on verified Restart, its retained time. If recovered inputs cannot be matched, report `UNVERIFIED`.

For every provision or delete launch, serialize a hub object copy without the `osac.openshift.io/power-action-report` annotation or `status.powerActionObservation`. Keep `lastRestartedAt` and all other inputs unchanged.

| State | Evidence required |
|---|---|
| `WAITING` | Fulfillment accepted the action. OSAC has no evidence of a running attempt, failed attempt, or outcome. |
| `IN_PROGRESS` | AAP reports a matched attempt running. OSAC has no recorded failure for this action. A reserved job entry is not enough. |
| `RETRYING` | A matched attempt failed and the existing engine decided to retry. Report a scheduled or running retry only when the engine or AAP confirms that stage. |
| `FAILED` | The existing engine reports final failure for the matched attempt. This says the attempt failed, not that the VM is off or unusable. |
| `COMPLETED` | A matched job succeeded and OSAC verified the outcome below. |
| `UNVERIFIED` | Work ended without proof, or OSAC lost the match to the action. Matching evidence can resolve it. |

**Verify Start and Stop.** Save the VM UID and state from the existing read before launch. After matched success, require the same VM UID and requested strategy on a later pass. Start needs `Stopped` to `Running` and a running VMI owned by that VM. Stop needs a pre-launch state of `Running` or `Paused` and a later observation of the same VM UID in `Stopped` with strategy `Halted`. For supported templates, the VMI uses the VM's namespace and name. Require the target API lookup at that key to return `NotFound` or an owned VMI in terminal phase `Succeeded` or `Failed`. Reuse the lookup already performed during reconciliation when it supplies this evidence. Use the raw result because `runningVMI` returns nil for both absence and non-running phases. A nonterminal VMI, owner mismatch, or read error leaves the outcome `UNVERIFIED` until a later observation supplies the evidence. A missing VM, default status, or old OSAC phase cannot prove completion. Apply these checks to built-in and custom templates. Add no guest readiness checks.

**Verify Restart.** After acceptance and before the first matched launch, read the VMI directly from the target API. If the VM owns a `Running` instance that is not being deleted, save both UIDs with the reservation. Keep that snapshot across retries. Allow five seconds per read and retry once on a temporary API error or timeout. Stop after ten seconds total. Do not retry a successful read with no eligible instance. Launch as usual if the snapshot is missing.

After matched success, use a fresh read from the target API at the VM's namespace and name. Verify replacement when it returns a non-deleting `Running` VMI with a different UID and a controller owner UID matching the saved VM UID. The two UIDs observed at the same key establish replacement after the saved snapshot. Watches can trigger reconciliation. The persisted snapshot and fresh read also work after missed events or an operator restart. If evidence is incomplete, report `UNVERIFIED` and preserve the previous `last_verified_restart_at`. On verification, save the observation time. Use wording such as “VM power cycle observed” in the API, CLI, and UI. A guest shutdown under `Always` can also produce a replacement.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Matched attempt fails | Copy the existing retry or final decision. Use a safe explanation such as `The power action attempt timed out.` | Existing retry behavior. | Retry or failure beside the unchanged VM power state. |
| Older feedback races with acceptance | The version lock rejects the stale update. | Feedback reads again and ignores observations for the replaced action. | The new action stays visible. |
| A successful job does not establish the power outcome | Keep the last proven facts and leave `finished_at` unset. | Existing observations can supply missing evidence. No new job timeout or retry. | `Outcome not verified`, with a safe reason. |

### Gotchas

- A queued AAP retry can have a local job state of `Running`. The raw AAP job state decides whether the retry is actually underway.
- A processed marker and a `Running` VM do not prove an observed power cycle.
- A config rerun is not a failed power attempt. It does not update a retained final result or create a retry label.
- The power-action status records only the latest facts. Refresh may show the final result first.

## Validation Strategy

Test locked updates, tenant reads, and verified time retention in Fulfillment. Use controlled observations to test matching, retries, and missing evidence in the operator. Test CLI and UI against the public report. Extend deployed VM lifecycle checks to compare Start, Stop, and Restart reports with KubeVirt.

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
