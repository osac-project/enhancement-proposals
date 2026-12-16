---
title: vm-power-action-status
authors:
  - clobrano
creation-date: 2026-12-10
last-updated: 2026-12-16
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
| IC-4: CLI `get computeinstance`, `describe computeinstance` | Table shows action status. JSON and YAML return both fields. Describe adds timing and safe explanations. | Existing VM read rules. |
| IC-5: UI VM list | Shows action status beside power state. No action label without a report. | Existing VM read rules. |
| IC-6: UI VM Details | Shows the same summary at the top. Details shows timing and safe explanations. | Existing VM read rules. |

Add these fields to `ComputeInstanceStatus` in the private proto. Generate the public schema without `power_action_id`.

```protobuf
ComputeInstancePowerAction power_action = 15;
optional google.protobuf.Timestamp last_verified_restart_at = 16;
optional string power_action_id = 17 [(cleanapi.field).private = true];
```

The draft for OSAC-7158 also uses field 15. Reconcile numbering at implementation. With no report, omit `power_action`. Fulfillment generates the private UUID on acceptance.

| `ComputeInstancePowerAction` field | Type | Allowed values or meaning |
|---|---|---|
| `kind` (1) | Required enum | `START`, `STOP`, `RESTART` |
| `state` (2) | Required enum | `WAITING`, `IN_PROGRESS`, `RETRYING`, `FAILED`, `COMPLETED`, `UNVERIFIED` |
| `accepted_at` (3) | Required timestamp | When Fulfillment accepted the action. |
| `updated_at` (4) | Required timestamp | When Fulfillment last changed the report. |
| `started_at` (5) | Optional timestamp | When AAP first started a matched attempt. |
| `finished_at` (6) | Optional timestamp | When OSAC confirmed completion or final failure. |
| `retry_stage` (7) | Optional enum | `SCHEDULED` or `RUNNING`, only while `RETRYING` and when known. |
| `message` (8) | Optional string | A safe explanation when available. |

Use UTC timestamps. Prefix enums with `COMPUTE_INSTANCE_POWER_ACTION_` and their type (`KIND`, `STATE`, `RETRY_STAGE`). Number values in table order from 1. Reject zero (`UNSPECIFIED`), unknown values, and invalid retry stages with proto validation.

Describe and Details show `last_verified_restart_at`. Save it with verified Restart completion. It records when OSAC first observed the verified replacement running. Later actions leave it unchanged. Absence means no verified restart.

After its own power request succeeds, the UI fetches fresh VM data for open views. The UI keeps the existing 10-second refresh interval. No view needs to show every intermediate state. Details shows age since `accepted_at` while an outcome is unresolved. Details shows the date and time for each known timestamp and follows the existing accessibility rules. The action label stays separate from the VM state. For example: `Running` and `Restart: Failed`.

## Observability

N/A: No new metrics, logs, or diagnostics. The power-action status names the missing evidence when OSAC cannot verify an outcome.

## Security

Fulfillment writes action IDs itself. The Fulfillment controller copies the stored action ID into the power-action annotation on the hub `ComputeInstance`. The controller does not take the action ID from tenant-supplied annotations. Public status excludes job IDs, links, task names, logs, and provider text. Messages use fixed text based on existing safe failure categories.

## Scale

Each VM stores one report, one attempt binding, and one verified restart time. Only Restart adds a bounded lookup. List and Get add no provider reads.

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
  before?: {vmUID: nonempty string, vmState?: Running | Stopped, vmiUID?: nonempty string}
  state?: report state; retryStage?: retry stage; message?: safe string
  startedAt?: date-time; finishedAt?: date-time
```

`before` records the VM and, for Restart, the predecessor VMI. Use the existing hub spec fingerprint. No new hash, RPC, or database table.

**Record a new power action.** Under the existing row lock, compare `spec.run_strategy` before and after an accepted Update. An explicit change to `Always` records Start; a change to `Halted` records Stop, including when the previous value was unset. Classify by the requested value, not a template default; templates may have different defaults, and supported templates must honor an explicit value. An unchanged value is a no-op and creates no new report. Clearing the field is not an explicit Start or Stop request. If one Update also changes the restart signal, apply the combined-update rule below rather than classifying either individual action. Otherwise, a changed restart signal newer than the processed marker records Restart. Compare timestamps at hub precision. Do not record Create, a rejected request, a no-op, or a replay. When one accepted update changes both power signals, clear the previous action ID in that write. Acceptance rules stay the same.

For a combined update, keep any prior report. If it is `WAITING`, `IN_PROGRESS`, or `RETRYING`, set `UNVERIFIED` and clear `retry_stage`. Explain: “OSAC could not confirm this action after a newer power update.” If no report exists, show none.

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

**Verify Start and Stop.** Save the VM UID and state from the existing read before launch. After matched success, require the same VM UID and requested strategy on a later pass. Start needs `Stopped` to `Running` and a running VMI owned by that VM. Stop needs `Running` to `Stopped` and no active owned VMI. A non-running VMI may still be active. A read error, missing VM, default status, or old OSAC phase cannot prove completion. Use the same checks for built-in and custom templates. Add no provider reads for Start or Stop. Add no guest readiness checks.

**Verify Restart.** After acceptance and before the first matched launch, read the VMI directly from the target API. If the VM owns a `Running` instance that is not being deleted, save both UIDs with the reservation. Keep that snapshot across retries. Allow five seconds per read and retry once on a temporary API error or timeout. Stop after ten seconds total. Do not retry a successful read with no eligible instance. Launch as usual if the snapshot is missing.

After matched success, confirm the saved instance ended after acceptance. Use the existing watches and reads to observe a different instance of the same VM reach `Running`. Use observations that establish this order. Do not infer replacement from a stale read or a timestamp alone. Verify the power cycle, not its cause. If the evidence is missing, report `UNVERIFIED`.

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
Final: revise @ design 0.17.0 - 88d2544, workspace osac-wt-OSAC-7682-design @ c980daf1f (78 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"c980daf1f","source_repo_branch":"osac-wt-OSAC-7682-design","commits_behind_main":78,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
