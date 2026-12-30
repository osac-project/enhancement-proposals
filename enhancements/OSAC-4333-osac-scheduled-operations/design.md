---
title: OSAC-4333-osac-scheduled-operations
authors:
  - NoamNakash
creation-date: 2026-12-16
last-updated: 2026-12-17
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-4337
prd: "prd.md"
---

# OSAC Scheduled Operations

Fulfillment stores schedules and their reported results. A separate scheduler decides when to run each action, requests the action, and tracks the result. In 0.7 it supports starting and stopping VMs.

## High-Level Design

```mermaid
flowchart LR
  Clients --> API["Fulfillment gRPC"]
  Worker["Scheduler pod"] <--> API
  Worker <--> State["Scheduler tables"]
  API <--> DB["Fulfillment tables"]
  subgraph Storage["Shared PostgreSQL instance"]
    State
    DB
  end
  API --> VM["VM reconciliation"]
  VM --> API
  API --> Events["OSAC Events"]
```

### Definitions

- An occurrence is one run due under a schedule, including a run skipped when clocks move forward.
- A due group contains all runs due for the same VM and tenant in the same UTC minute. Each run is a member. The scheduler keeps the group internally.
- Acceptance means Fulfillment committed the requested power change and its execution reference.

1. Fulfillment saves a new schedule and publishes an event. The scheduler reads schedules at startup and adjusts its timers when schedules change. After a disconnect it reads the current schedules and recovers any edits it missed before resuming affected schedules.
2. Each schedule uses a five-field cron expression and an IANA time zone. If clocks skip a scheduled time, such as 02:30 on a spring-forward day, mark that run MISSED. It cannot block another action. If clocks repeat a scheduled time, run at its first occurrence. [Locked: D3]
3. Use the schedule settings that were in effect when the run was due. If two edits take effect in the same minute, use the higher version. Keep old settings and grant references while a run can still use them.
4. Group runs due for the same VM and tenant in the same UTC minute.
5. Before deciding whether runs conflict, the scheduler asks Fulfillment whether each schedule’s service account may perform its action on the VM. Suppose a Start and a Stop are due at 10:00. If the Stop account lost permission, report FAILED for Stop and let Start proceed. If both are authorized, mark both MISSED.
6. Save the group’s members and decisions before advancing schedule progress.
7. Request VM power changes through ComputeInstances.Update. Fulfillment checks permission again when writing, in case it changed after the conflict check. Record the outcome from VM feedback. Fulfillment publishes the status update as an event.

### VM power integration for 0.7

Start sets the run strategy to Always. Stop sets it to Halted. Eligible runs that request the same power change can share one VM update. Before accepting the update, check each run’s due time, schedule and permission. Mark the run FAILED if the VM is gone or permission cannot be verified.

The deadline for starting a run is the end of its due UTC minute. For a 10:00 UTC run, Fulfillment checks the time as part of the VM write. At or after 10:01, mark the run MISSED. If the check passes and the write commits, it counts even if the commit finishes after 10:01. A newer accepted power change takes precedence. Enable dispatch once the Update and authorization contracts below are settled.

A run succeeds when reliable VM feedback confirms the requested state. The proposed timeout is five minutes, subject to the feedback policy below. [Locked: D4]

### Guard Rails

1. Limit access to schedules, delegated permissions and event history to the owning tenant.
2. Keep Fulfillment CRUD and its existing one-transaction-per-gRPC-request model. The scheduler owns dispatch and recovery.
3. A delayed Start or Stop cannot override a newer accepted power request.
4. Advance schedule progress only after the group decision is recorded.
5. Order permission revocation and action acceptance against the same authorization state so neither can race past the other.

## API and Access Changes

IC means interface change. The test plan uses these IDs to refer to the table.

| Interface | Change | Permissions |
| --- | --- | --- |
| ScheduledOperations.Create (IC-1) | Add gRPC/REST create | Schedule write, action and delegation authority |
| ScheduledOperations.Get (IC-1) | Return the schedule and its latest run | Authorized tenant user or admin |
| ScheduledOperations.List (IC-1) | List schedules by target or tenant, in pages | Authorized tenant view |
| ScheduledOperations.Update (IC-1) | Add field-mask update with version check | Schedule write, resulting action and delegation authority |
| ScheduledOperations.Delete (IC-1) | Delete the schedule and stop future runs. Keep the target VM | Schedule delete or tenant admin |
| ComputeInstances.Get/Update (IC-1) | Use existing methods to read state and request a power change | Current permission for the action and target |
| VM UI (IC-2) | Per-VM schedules and latest run, plus tenant admin list | ScheduledOperations permissions |
| CLI (IC-3) | Scheduled-operation CRUD and latest result | ScheduledOperations permissions |
| Private ScheduledOperations.Update (IC-1) | Persist scheduler-reported status | Authenticated scheduler |
| Events Watch (IC-4) | Emit ScheduledOperation snapshots on terminal outcomes | Existing Events visibility |

Callers can update action, cron and time zone. The target is fixed. Return InvalidArgument for invalid input, NotFound for missing or invisible targets, PermissionDenied for unauthorized actions, and Aborted for stale versions.

Show only the most recently due run in the schedule view. If a 10:00 Start finishes after a 10:01 run is marked MISSED, publish the Start outcome in Events and keep 10:01 as the latest run. Each result keeps its original action. The event representation remains open.

## Observability

Proposed scheduler metrics measure start delay, run duration, outcomes by reason, and event publication delay. Use the existing Prometheus scraping pattern. Audit schedule and permission changes. Log run IDs and accepted power-change sequences.

## Security

To create or edit a schedule, the caller needs permission to write the schedule, perform the action, and authorize the tenant service account for that action and target. Audit the scheduler and service account separately. The creator leaving the tenant does not revoke the account’s grant. [Locked: D5]

If revocation follows acceptance, the scheduler can still recover the accepted action and report its outcome. For a new run, verify the permission for the schedule version that produced it. The permission check must hold through the commit that accepts the action. Block the action if verification fails or revocation committed first.

## Scale

Index runs by UTC due minute and group. Limit each batch. Track the oldest due run and unpublished event.

## Upgrade and Compatibility

Apply additive schedule migrations first. Enable dispatch after settling VM update, permission and feedback rules. Preserve VM APIs and metering, and follow the UI pinned bindings procedure. Scheduling has no separate charge.

## Deployment

Deploy the scheduler alongside Fulfillment. It reads schedules over gRPC and watches for changes. The scheduler stores revisions, run decisions, progress and recovery records in its own tables on the Fulfillment PostgreSQL instance. Its database role can access only those tables. It uses gRPC for Fulfillment records. Agree on backup and restore before deployment. Restoring an older backup must not repeat a power action.

## Implementation

| Record | Fields and constraints |
| --- | --- |
| Schedule (Fulfillment) | Spec holds recurrence and action. Status holds scheduler-reported results. Metadata holds tenant and attribution |
| Revisions (scheduler) | Schedule version, effective UTC minute, action, cron, zone and grant reference |
| Due group (scheduler) | Tenant, target, UTC minute, member revisions, occurrence decisions and dispatch evidence |
| Schedule progress (scheduler) | Last UTC minute for which all due runs have been accounted for |
| Event publication | ScheduledOperation status snapshot through existing object changes |

Reuse ComputeInstanceReference and ServiceAccountReference. Resolve and save IDs within the schedule’s tenant. Look up a VM by ID or by project and name. Look up a service account by ID or by name in the default project.

```proto
message ScheduledOperation {
  string id = 1; // Server-assigned object ID.
  Metadata metadata = 2;
  ScheduledOperationSpec spec = 3;
  ScheduledOperationStatus status = 4;
}
message ScheduledOperationSpec {
  ScheduledOperationTarget target = 1;
  string action = 2; // Registered Start or Stop action in 0.7.
  string cron = 3; // Five-field civil-time expression.
  string time_zone = 4; // IANA zone.
  ServiceAccountReference service_account = 5; // Tenant account authorized at dispatch.
}
message ScheduledOperationTarget {
  oneof value {
    ComputeInstanceReference compute_instance = 1;
  }
}
enum ScheduledOperationState {
  SCHEDULED_OPERATION_STATE_UNSPECIFIED = 0;
  SCHEDULED_OPERATION_STATE_PENDING = 1;
  SCHEDULED_OPERATION_STATE_SUCCESS = 2;
  SCHEDULED_OPERATION_STATE_FAILED = 3;
  SCHEDULED_OPERATION_STATE_MISSED = 4;
}
message ScheduledOperationStatus {
  ScheduledOperationRun latest_run = 1; // Latest occurrence by due order.
}
message ScheduledOperationRun {
  ScheduledOperationState state = 1;
  string reason = 2; // Failure or skip explanation.
  google.protobuf.Timestamp due_timestamp = 3;
  google.protobuf.Timestamp accepted_timestamp = 4;
  google.protobuf.Timestamp completed_timestamp = 5;
  string action = 6; // Action from the revision that produced this run.
}
```

Resolve the service account on create or authorized edit. Use UserReference for human attribution. [Locked: D5]

### Failure Handling and Recovery

| Failure | What happens next | What users see |
| --- | --- | --- |
| Scheduler returns after the due minute | Record the missed run and move on | MISSED |
| VM update aborts | Recheck within the due minute. Otherwise record a missed run | VM intent stays unchanged |
| VM update response is lost | Check for acceptance before resending. Lookup remains open | At most one accepted action |
| Permission revoked or VM deleted | Block new actions. Recover any earlier acceptance | FAILED if blocked |
| VM state cannot be confirmed | Wait until the agreed grace period ends | FAILED with expected state |
| Event delivery stops | Keep the latest result readable. History lookup remains open | Latest result on the schedule |

### Gotchas

- Once deletion is marked, no new runs can start. Consider a finalizer so accepted runs can report before removal. Set a cleanup deadline for scheduler failures. Block acceptance if deletion was marked before the VM update commits.
- Schedules survive target deletion. A future multi-target schedule can remain when some or all targets disappear.
- New handlers define target, permission, grouping, acceptance and observation.

## Validation Strategy

- Unit tests cover skipped and repeated times when clocks change, including a skipped run due alongside a valid action.
- Component tests cover choosing the right schedule version, recovering saved groups after a restart, permission races, and the agreed VM Update contract.
- Contract tests cover public CRUD, tenant boundaries and Events compatibility.
- Deployed VMaaS tests cover actual VM feedback and user journeys. See [testplan.md](testplan.md).

## Alternatives

- CronJob leaves conflict handling and saved acceptance records to OSAC.
- In-memory timers lose their records on restart.
- Roles can give schedules more access than one action on one target requires.
- Live Events Watch cannot replay outcomes emitted while disconnected.

## Tech debt management

None.

## Open questions

### Schedule revision recovery

Try private Events Watch with a stable consumer group to replay schedule changes after a disconnect. Receiving an event does not prove the scheduler saved it. Test a crash between those steps. If replay leaves a gap, recover the missing versions from retained history before resuming dispatch or advancing progress for affected schedules. Record missed runs without running them later.

### VM completion evidence

Prefer a short grace period for fresh VM feedback. The handler requests the change once and waits for normal feedback. It can report success if the VM reaches the requested state before a newer power change takes precedence. This option extends the deadline. If a newer power change is accepted while the run is still pending, mark the pending run FAILED.

With a fixed deadline, the grace period would instead allow delayed reports that prove the VM reached the requested state by the deadline and before any newer power change. Keep a record of when the newer change took precedence so delayed feedback can be checked against it. If the chosen policy cannot confirm success by the end of the grace period, report FAILED with the expected state.

A cached VM phase alone cannot show when the VM reached that state. Consider state_transition_time. It records when the VM entered its reported state and stays the same while that state holds. It can fall back to the time the state was observed. Confirm how to compare it with accepted power changes and how to verify a VM that already matches.

### Delegated dispatch

Confirm which external changes revoke permission. Record an external revocation in Fulfillment before confirming it took effect. If Fulfillment cannot keep its authorization state in sync with an external permission, that permission cannot be used for scheduled actions.

### VM Update contract

Confirm how a VM update can check the due minute, permission, schedule deletion and newer power requests within one transaction. A VM version alone cannot detect schedule deletion. If the response is lost, use a proposed execution ID to recover the saved result after newer writes or target deletion. A matching VM state cannot prove that request succeeded. Check for prior acceptance before retrying.

### Editing the action

Ask UX and the PRD owner whether changing Start to Stop should require creating a new schedule. The current design allows edits and keeps the original action on each run.

### Events history

AuditRecord captures API outcomes and omits payloads and error details. A successful status write therefore cannot supply run state and reason from audit alone. Before merge, agree on tenant-visible Events lookup by schedule ID, retention and access after deletion. Public Watch excludes disconnected delivery. Private grouped Watch serves scheduler recovery. [Events Watch contract](https://github.com/osac-project/osac/blob/main/proto/public/osac/public/v1/events_service.proto)

---

## Provenance

Authored: draft @ design 0.17.0 - 3bf4464, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Final: respond @ design 0.19.0 - 65f7773, workspace main @ e0054bcab (2 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.19.0","ai_workflows":"65f7773","source_repo":"e0054bcab","source_repo_branch":"main","commits_behind_main":2,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","respond","respond","respond","respond","respond","respond","respond","respond","respond","revise","respond","respond","respond","respond","respond","revise","revise","respond","respond"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
