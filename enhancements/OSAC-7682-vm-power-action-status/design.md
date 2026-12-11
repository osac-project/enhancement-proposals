---
title: vm-power-action-status
authors:
  - clobrano
creation-date: 2026-12-10
last-updated: 2026-12-10
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7682
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-7158-vm-configuration-status"
  - "/enhancements/OSAC-6008-expose-computeinstance-provisioning-failures"
---

# Show progress and failures for VM start, stop and restart

This design proposes that Fulfillment store the latest accepted power action in the VM’s `status.power_action` field. The field records the action, its status, and its timestamps. It includes a safe explanation when available. The API returns this field to the CLI and UI. OSAC updates the field from existing job and VM observations without changing how actions run or retry.

## High-Level Design

### Definitions

- **Power-action annotation:** A private Kubernetes annotation that stores the accepted action ID and a fingerprint of the VM spec.
- **Matched attempt:** An existing provision attempt reserved for the hub spec version marked with the action ID.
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
    Note over O: Use the existing AAP job and KubeVirt observations
    O->>F: Send observations for the accepted action
    F->>F: Update status.power_action
```

Fulfillment sets the power-action status to `Waiting` in the same update as the accepted power change. The power-action annotation does not select, trigger, or change any job. The operator checks that each observation belongs to the accepted action before sending it through the private API. Fulfillment updates `status.power_action`. When work ends without proof of the outcome, or OSAC can no longer link the work to the request, it sets the action status to `UNVERIFIED`. For example: **Restart: Outcome not verified.** OSAC observed the VM running but could not confirm that it restarted in response to this request.

The UI, CLI, or another API client makes a separate `Get` or `List` request. Fulfillment returns the VM’s power state and any stored `status.power_action`. Reading status does not start a job.

### Guard Rails

1. Acceptance and the initial power-action status commit together, or neither commits.
2. Only a newly accepted power action replaces the stored power-action status, including a retained final result.
3. The operator ignores observations from older attempts and leaves a final result unchanged.
4. Feedback uses a fresh Fulfillment read and its version lock to prevent older feedback from replacing a newer action or result.
5. Neither the power-action status nor the power-action annotation changes job inputs, retry decisions, VM phase, or billing timestamps.
6. The existing VM read permissions control who sees the power-action status.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1: Public `ComputeInstances.Get`, `List`, `Update` | Response adds optional `status.power_action`. Public writes to status remain rejected. | Existing VM read and update rules. |
| IC-2: Private `ComputeInstances.Update` feedback | Updates the status from observations for the accepted action. Keeps the action ID and evidence private. | Existing operator service access. |
| IC-3: Hub `ComputeInstance` | Stores the controller-owned power-action annotation and an optional private observation in status. | Existing controller writes. |
| IC-4: CLI `get computeinstance`, `describe computeinstance` | Table adds power-action status. JSON and YAML return `status.power_action`. Describe adds timing and safe explanation. | Existing VM read rules. |
| IC-5: UI VM list | Shows the action and its status beside the power state. Without `status.power_action`, shows no action label. | Existing VM read rules. |
| IC-6: UI VM Details | Shows the same summary at the top. Shows timing and the safe explanation in Details. | Existing VM read rules. |

The `status.power_action` field has `kind` (`START`, `STOP`, `RESTART`), `state`, and UTC timestamps. `accepted_at` records the server time at acceptance. `started_at` is optional and records when AAP first started a matched attempt. `updated_at` changes when published facts change. `finished_at` is set on observed completion or final failure. A retry or failure can include a safe `message`. `retry_stage` is optional (`SCHEDULED` or `RUNNING`). An older or untracked VM has no `status.power_action` field.

After its own power request succeeds, the UI fetches fresh VM data for open views. The UI keeps the existing 10-second refresh interval. No view needs to show every intermediate state. Details shows age since `accepted_at` while an outcome is unresolved. Details shows the date and time for each known timestamp and follows the existing accessibility rules. The action label stays separate from the VM state. For example: `Running` and `Restart: Failed`.

## Observability

N/A: No new metrics, logs, or diagnostics. The power-action status names the missing evidence when OSAC cannot verify an outcome.

## Security

Fulfillment writes action IDs itself. The Fulfillment controller copies the stored action ID into the power-action annotation on the hub `ComputeInstance`. The controller does not take the action ID from tenant-supplied annotations. Public status excludes job IDs, links, task names, logs, and provider text. Messages use fixed text based on existing safe failure categories.

## Scale

N/A: Each VM stores one power-action status and one current attempt binding. List and Get add no provider reads. The operator uses observations from its existing reconciliation and job polls.

## Upgrade and Compatibility

The new fields are optional. No history is backfilled. Preserve `status.last_restarted_at` on the public and private APIs and the hub resource. It records a processed request and remains an input to restart replay prevention. New displays must not present it as a verified success. Describe labels the existing timestamp `Last Processed Restart Request`.

Apply the updated hub `ComputeInstance` schema before the operator writes the new status fields. The UI reads `status.power_action` after the separately approved update to its pinned API bindings.

## Deployment

Use the existing component rollout. There is no new setting or service. The same AAP templates and execution environment remain in place.

## Implementation

- **New:** Optional `ComputeInstanceStatus.power_action` in the public and private protobufs. Private status also stores an opaque action ID and the evidence needed to reject stale feedback.
- **Changed:** Fulfillment stores and returns `status.power_action`. The Fulfillment controller writes the power-action annotation on the hub resource. The operator records and sends its observations. CLI and UI display the power-action status. No new database table is needed.

**Record a new power action.** Compare the stored and merged specs under the existing VM row lock. `spec.run_strategy` is the VM’s requested power setting. Fulfillment records Start when an accepted update changes that setting to `Always`. It records Stop when an accepted update changes it to `Halted`. A changed restart signal newer than the processed marker records Restart. Compare timestamps at hub precision. Do not record Create, a rejected request, a no-op, or a replay. Do not guess an action when one update changes both power signals. This does not change which updates the API accepts.

**Match job observations to the accepted action.**

1. The Fulfillment controller writes the power change and the power-action annotation together on the existing hub `ComputeInstance`.
2. The operator links a job to the power action only if the job uses the VM spec version recorded in the annotation. When it reserves that job, it saves the action ID, spec fingerprint, and attempt number. The annotation and new status fields stay out of the AAP job inputs.
3. The operator sends a status update only if the action ID still matches the current power-action status in Fulfillment. If the operator cannot match a recovered job to its saved inputs, it reports `UNVERIFIED` with a safe reason.

| State | Evidence required |
|---|---|
| `WAITING` | Fulfillment accepted the action. OSAC has no evidence of a running attempt, failed attempt, or outcome. |
| `IN_PROGRESS` | AAP reports a matched attempt running. OSAC has no recorded failure for this action. A reserved job entry is not enough. |
| `RETRYING` | A matched attempt failed and the existing engine decided to retry. Report a scheduled or running retry only when the engine or AAP confirms that stage. |
| `FAILED` | The existing engine reports final failure for the matched attempt. This says the attempt failed, not that the VM is off or unusable. |
| `COMPLETED` | A matched Start or Stop job applied the requested strategy and OSAC observed the VM reach the target state. See the checks below. |
| `UNVERIFIED` | Work has ended without the required observation, or OSAC can no longer match the work to the action. It can resolve if matching evidence arrives. |

For Start and Stop, require the same VM UID before and after the matched attempt. Save the VM state from the existing read before job launch. Compare it with an observation of the VM after the matched job and strategy change. Start requires a transition from `Stopped` to `Running` and a running VMI owned by that VM. Stop requires a transition from `Running` to `Stopped` and no active VMI owned by that VM. A missing VM, default status, or previously reported OSAC phase does not prove the transition. No guest readiness check is added.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Matched attempt fails | Copy the existing retry or final decision. Use a safe explanation such as `The power action attempt timed out.` | Existing retry behavior. | Retry or failure beside the unchanged VM power state. |
| Older feedback races with acceptance | The version lock rejects the stale update. | Feedback reads again and ignores observations for the replaced action. | The new action stays visible. |
| A successful job does not establish the power outcome | Keep the last proven facts and leave `finished_at` unset. | Existing observations can supply missing evidence. No new timeout or retry. | `Outcome not verified`, with a safe reason. |

### Gotchas

- A queued AAP retry can have a local job state of `Running`. The raw AAP job state decides whether the retry is actually underway.
- A VMI replacement can come from KubeVirt recovery. The existing restart marker and an observed `Running` VM do not prove this restart occurred.
- A config rerun is not a failed power attempt. It does not update a retained final result or create a retry label.
- The power-action status records only the latest facts. Refresh may show the final result first.

## Validation Strategy

Test locked updates and tenant read access in Fulfillment. Test matching, late feedback, retry mapping, and missing evidence in the operator with controlled job and VM observations. Test CLI output and UI refresh with the same public payloads. Extend the deployed VM lifecycle checks to compare Start and Stop action statuses with actual VM outcomes and preserve legacy Restart behavior. The detailed test plan records the missing verification coverage.

## Alternatives

- **Reuse VM phase and provisioning conditions.** They cannot name the accepted action or preserve its result across other VM work.
- **Extend the playbook to wait for or return action proof.** This changes the verified execution path and is outside this reporting change.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Verified Restart completion and last verified successful restart time | OSAC-7682 coverage gap. Follow-up not assigned. | Existing signals lack action-linked proof of VMI replacement. Do not add or populate a verified timestamp from the legacy marker. |

## Open questions

1. Can all supported VM templates provide the pre-action and post-action observations for Start and Stop without another provider read? **Owner:** VM operator maintainers. **Impact:** Missing evidence leaves the action unverified on that template.
2. Can the existing API identify one power action in an update that changes both power signals? **Owner:** Fulfillment API maintainers. **Impact:** The draft leaves the previous power-action status unchanged for an ambiguous update.

---

## Provenance

Authored: draft @ design 0.17.0 - 88d2544, workspace osac-wt-OSAC-7682-design @ c980daf1f
Final: revise @ design 0.17.0 - 88d2544, workspace osac-wt-OSAC-7682-design @ c980daf1f (22 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"c980daf1f","source_repo_branch":"osac-wt-OSAC-7682-design","commits_behind_main":22,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
