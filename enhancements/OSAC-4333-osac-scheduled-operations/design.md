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

Fulfillment stores ScheduledOperation objects through its usual CRUD API. A separate scheduler evaluates schedules, dispatches actions and tracks outcomes. VM Start and Stop are the 0.7 handlers.

## High-Level Design

```mermaid
flowchart LR
  Clients --> API["Fulfillment gRPC"]
  Worker["Scheduler pod"] <--> API
  Worker <--> State[("Scheduler recovery state")]
  API <--> DB[("Fulfillment PostgreSQL")]
  API --> VM["VM reconciliation"]
  VM --> API
  API --> Events["OSAC Events"]
```

1. Create saves the schedule and emits an object event. The scheduler lists at startup and recalculates timers on changes. After disconnect, re-list current specs and recover missed revisions before resuming affected schedules.
2. Evaluate five-field cron in IANA zones. Record gap matches as MISSED before arbitration. Run repeated minutes at the first UTC instant. Select the latest effective revision, breaking minute ties by version. Retain revisions and grant references while they can dispatch. [Locked: D3]
3. Group occurrences in the scheduler by tenant, target and UTC minute. Check current grants before counting conflicts. Persist group membership and decisions in scheduler storage. Advance progress after recording decisions.
4. Submit eligible VM intent through ComputeInstances.Update. Recover ambiguous responses under the VM Update contract in Open questions.
5. Finalize from VM feedback. A successful status Update stores the report. Its run state describes the outcome. Fulfillment publishes object-change events.

### VM power integration for 0.7

Start maps to Always and Stop to Halted. Authorized opposite actions all become MISSED. Eligible same-direction occurrences can share one write. Recheck eligibility per member before acceptance. Missing targets or unverifiable grants yield FAILED. Check the due-minute cutoff at the guarded write. A write at or after cutoff yields MISSED. A timely write counts if committed, even after cutoff. Acceptance also requires current delegation. A newer accepted power change supersedes older intent. Gate dispatch on the Update and authorization contracts below.

Qualifying observed state completes the run. The proposed deadline is five minutes plus the reconciliation policy in the open question on VM completion evidence. Policy 2 finalizes a superseded pending run as FAILED. Policy 1 retains the supersession marker for delayed evidence. [Locked: D4]

### Definitions

- An occurrence is one evaluated cron match, including a skipped civil minute.
- A due group is an internal scheduler record for one target and UTC minute. For example, two Starts and one Stop for a VM at 10:00 form one group. Fulfillment exposes no due-group resource.
- Acceptance is the durable commit of action intent and its execution reference.

### Guard Rails

1. Scope schedules, delegation, and event history by tenant.
2. Keep Fulfillment CRUD and its existing one-transaction-per-gRPC-request model. The scheduler owns dispatch and recovery.
3. Stale scheduler work must never overwrite newer accepted power intent.
4. Advance schedule progress only after the group decision is recorded.
5. Serialize grant revocation and scheduled acceptance on the same authorization state.

## API and Access Changes

| Interface | Change | Permissions |
| --- | --- | --- |
| ScheduledOperations.Create (IC-1) | Add gRPC/REST create | Schedule write, action and delegation authority |
| ScheduledOperations.Get (IC-1) | Add detail with latest result | Authorized tenant user or admin |
| ScheduledOperations.List (IC-1) | Add paged target filter and tenant inventory | Authorized tenant view |
| ScheduledOperations.Update (IC-1) | Add field-mask update with version check | Schedule write, resulting action and delegation authority |
| ScheduledOperations.Delete (IC-1) | Add deletion that cancels future dispatch | Schedule delete or tenant admin |
| ComputeInstances.Get/Update (IC-1) | Read VM state and submit eligible power intent | Live target-action authority for writes |
| VM UI (IC-2) | Per-VM CRUD and latest run, plus tenant admin list | ScheduledOperations permissions |
| CLI (IC-3) | Scheduled-operation CRUD and latest result | ScheduledOperations permissions |
| Private ScheduledOperations.Update (IC-1) | Persist scheduler-reported status | Authenticated scheduler |
| Events Watch (IC-4) | Emit ScheduledOperation snapshots on terminal outcomes | Existing Events visibility |

IC-1 covers R1–R6. IC-2 and IC-3 cover R1–R3. IC-4 covers R3–R7. R1–R7 are the local PRD trace references in the test plan.

Update accepts action, cron and zone. Target is immutable. Return InvalidArgument for invalid input, NotFound for missing or invisible targets, PermissionDenied for unauthorized actions and Aborted for stale versions. Latest run follows occurrence order. A terminal update sets last_completed_run to the finalized occurrence, even when latest_run already shows a newer one. Events Watch publishes that ScheduledOperation snapshot. Each run records the action from its effective revision. Later edits leave that action intact. Earlier outcomes belong in Events history.

## Observability

Measure due lag, outcomes by reason, completion latency and outbox age. Audit schedule and grant changes. Log occurrence IDs and accepted sequences for correlation.

## Security

Delegation authority permits binding a tenant service account to the exact target and action. Schedule writes also require action permission. Audit the scheduler and service account separately. Creator departure leaves the grant eligible. [Locked: D5]

The scheduler can recover and report already accepted work after revocation. New intent requires the current grant for its effective revision. Revocation committed before acceptance blocks dispatch. The authorization check must remain valid through acceptance. Fail closed if authority cannot be verified.

## Scale

Index due UTC minute and action group. Process bounded batches across groups. Track oldest due minute and outbox age.

## Upgrade and Compatibility

Apply additive schedule migrations first. Gate dispatch on the VM Update, authorization and feedback contracts. Preserve VM APIs and metering, and follow the UI pinned bindings procedure. Scheduling has no separate charge.

## Deployment

Deploy a separate scheduler pod and subproject with its own durable storage. It uses gRPC and a change stream for Fulfillment access.

## Implementation

| Record | Fields and constraints |
| --- | --- |
| Schedule (Fulfillment) | Spec holds recurrence and action. Status holds scheduler-reported results. Metadata holds tenant and attribution |
| Revisions (scheduler) | Schedule version, effective UTC minute, action, cron, zone and grant reference |
| Due group (scheduler) | Tenant, target, UTC minute, member revisions, occurrence decisions and dispatch evidence |
| Schedule progress (scheduler) | Last accounted UTC minute per schedule |
| Event publication | ScheduledOperation status snapshot through existing object changes |

Proposed public protobuf reuses ComputeInstanceReference and ServiceAccountReference. Resolve references within the schedule tenant and persist IDs. The VM uses ID or project and name. The service account uses ID or name in the default project.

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
  ScheduledOperationRun last_completed_run = 2; // Most recently finalized occurrence, including skips.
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

| Failure | Behavior | Recovery | User-visible result |
| --- | --- | --- | --- |
| Worker unavailable past cutoff | No new VM intent | Record missed occurrence and advance progress | MISSED |
| Scheduler records group, VM Update aborts | Prior VM state unchanged | Re-evaluate while eligible, else record MISSED | No partial VM write |
| VM Update response lost | Acceptance uncertain | Reconcile under the agreed Update contract | At most one accepted action |
| Grant revoked or target deleted | Block new acceptance | Record failure or recover prior acceptance | FAILED for a blocked action |
| Completion evidence absent | Apply completion policy | Finalize at cutoff | FAILED with expected state |
| Event delivery interrupted | Status remains readable | Apply Events recovery contract | Latest result available |

### Gotchas

- A deletion timestamp blocks new dispatch. Consider a finalizer to retain status for accepted runs. Define a bounded cleanup policy for timeout or scheduler failure. A finalizer alone cannot guard acceptance.
- Schedules survive target deletion. A future multi-target schedule can remain when some or all targets disappear.
- New handlers define target, permission, grouping, acceptance and observation.

## Validation Strategy

- Unit tests cover cron gaps, folds and skipped matches adjacent to valid actions.
- Component integration covers scheduler revision choice, durable group recovery, revocation races and the agreed VM Update contract.
- Contract tests cover public CRUD, tenant boundaries and Events compatibility.
- Deployed VMaaS tests cover actual VM feedback and user journeys. See [testplan.md](testplan.md).

## Alternatives

- Kubernetes CronJob leaves shared action arbitration and durable acceptance to application code.
- In-memory timers lose durable occurrence state across restarts.
- Role-only grants provide broader access than the required target-action binding.
- Live Events Watch cannot replay outcomes emitted while disconnected.

## Tech debt management

None.

## Open questions

### Schedule revision recovery

Evaluate private Events Watch with a stable consumer group. Groups can replay retained changes after disconnect. Delivery does not acknowledge scheduler persistence. Test a crash between delivery and persistence. Use retained revisions if replay leaves a gap. Pause affected dispatch and progress until revisions are recovered. Skip expired occurrences.

### VM completion evidence

Prefer fresh OSAC feedback during a bounded grace window, which extends the deadline. A qualifying observation can complete a run while it remains unsuperseded. The handler issues the action once and continues consuming normal feedback. An active refresh would require a VM integration capability.

Alternatively, keep the deadline fixed and accept delayed evidence during the window if it proves completion by the deadline and before supersession. Comparing cached phase alone provides no freshness evidence. If the selected condition remains unsatisfied at window close, finalize FAILED with the expected state.

Evaluate state_transition_time as evidence of when the VM entered its reported state. It persists for unchanged state and can fall back to observation time. Confirm its ordering against accepted and superseding intent, including when the VM already matches. VMaaS and Fulfillment maintainers own the evidence contract and timeout.

### Delegated dispatch

Fulfillment authorization maintainers need to confirm which external identity or policy changes must revoke scheduled dispatch. To enforce the ordering rule, an external revocation must update the authoritative Fulfillment state before it is acknowledged as effective. A permission that depends on unsynchronized external state is ineligible for scheduled dispatch.

### VM Update contract

Confirm that VM acceptance can enforce cutoff, current grant and newer-intent ordering. Evaluate a generic conditional-write precondition within the existing request transaction. A VM version check alone cannot guard schedule deletion. Dispatch must reject work deleted before acceptance. Arbitration stays in the scheduler. For lost responses, propose a stable execution ID and a durable acceptance result recoverable after newer writes or target deletion. Matching VM state cannot prove acceptance. Block blind resubmission. Any API changes must preserve one transaction per request.

### Events history

AuditRecord captures API outcomes and omits payloads and error details. A successful status write therefore cannot supply run state and reason from audit alone. Before merge, agree on tenant-visible Events lookup by schedule ID, retention and access after deletion. Public Watch excludes disconnected delivery. Private grouped Watch serves scheduler recovery. [Events Watch contract](https://github.com/osac-project/osac/blob/main/proto/public/osac/public/v1/events_service.proto)

---

## Provenance

Authored: draft @ design 0.17.0 - 3bf4464, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Final: respond @ design 0.18.1 - aa334df, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.18.1","ai_workflows":"aa334df","source_repo":"774d329a5","source_repo_branch":"OSAC-8171","commits_behind_main":102,"commits_ahead_main":1,"main_ref":"main","phases":["draft","revise","respond","respond","respond","respond","respond","respond","respond","respond","respond","revise","respond","respond","respond","respond","respond"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
