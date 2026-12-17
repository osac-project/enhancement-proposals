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

A separate scheduler evaluates recurring operations and calls Fulfillment over gRPC. Fulfillment owns schedule and occurrence records and persists VM intent. VM Start and Stop are the 0.7 handlers.

## High-Level Design

```mermaid
flowchart LR
  Clients --> API["Fulfillment gRPC"]
  Worker["Scheduler pod"] <--> API
  API <--> DB[("Fulfillment PostgreSQL")]
  API --> VM["VM reconciliation"]
  VM --> API
  API --> Events["OSAC Events"]
```

1. The scheduler lists schedules on startup, computes a calendar and sets timers. Schedule changes trigger recalculation. On reconnect, re-list and resume from each schedule’s last accounted UTC minute in private status.
2. Evaluate five-field cron in IANA zones. Record gap matches as MISSED before arbitration. Execute folded minutes at their first UTC instant. Select the latest effective revision, breaking minute ties by version. Retain revisions and grant references while their occurrences can dispatch. [Locked: D3]
3. Create a private ScheduledOperationDueGroup keyed by tenant, target and due UTC minute. Create persists the group. On a lost response or duplicate key, Get it and resume.
4. For VM dispatch, call private ComputeInstances.Update with the group key. Fulfillment validates the group, current revisions, target and grants. It records the decision on the VM and, on acceptance, writes power intent and its marker in the same request.
5. Use separate versioned updates to record group results and advance schedule progress. Recover unfinished groups by reading the VM decision before retrying. Use the recorded VM power sequence to correlate feedback and supersession. Publish terminal results via versioned schedule status updates.

### VM power integration for 0.7

Within ComputeInstances.Update, check for an existing decision by group key first. Otherwise, verify completeness and check eligibility with database wall time at the guarded write. An expired group yields MISSED. A timely write counts if committed. Missing targets or unverifiable grants yield FAILED.

Authorized opposite actions all become MISSED. Same-direction occurrences can share one write. Start maps to Always and Stop to Halted. Manual and scheduled writes share the existing VM update boundary. Every accepted power write, including an explicit same-value request, records a sequence and timestamp. Newer intent makes older unstarted occurrences MISSED.

Qualifying observed state completes the run. The proposed deadline is five minutes plus the reconciliation policy in the open question on VM completion evidence. Policy 2 finalizes a superseded pending run as FAILED. Policy 1 retains the supersession marker for delayed evidence. [Locked: D4]

### Definitions

- An occurrence is one evaluated cron match, including a skipped civil minute.
- A due group contains the occurrences for one target and UTC minute. For example, two Starts and one Stop due on the same VM at 10:00 form one group.
- Acceptance is the durable commit of action intent and its execution reference.

### Guard Rails

1. Scope schedules, delegation, and event history by tenant.
2. Keep one transaction per gRPC request. Persist VM intent and its decision together on the VM.
3. Use version checks to order VM writes and terminal updates.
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
| Private ComputeInstances.Get/Update (IC-1) | Read or resolve a group’s VM decision | Scheduler identity for recovery. Live delegation for new acceptance |
| VM UI (IC-2) | Per-VM CRUD and latest run, plus tenant admin list | ScheduledOperations permissions |
| CLI (IC-3) | Scheduled-operation CRUD and latest result | ScheduledOperations permissions |
| ScheduledOperationDueGroups.Create/Get/Update (IC-1) | Store groups and reconcile their status | Authenticated scheduler |
| Events Watch (IC-4) | Emit ScheduledOperation snapshots on terminal outcomes | Existing Events visibility |

IC-1 covers R1–R6. IC-2 and IC-3 cover R1–R3. IC-4 covers R3–R7. R1–R7 are the local PRD trace references in the test plan.

Update accepts action, cron and zone. Target is immutable. Return InvalidArgument for invalid input, NotFound for missing or invisible targets, PermissionDenied for unauthorized actions and Aborted for stale versions. Latest run follows occurrence order. A terminal update sets last_completed_run to the finalized occurrence, even when latest_run already shows a newer one. Events Watch publishes that ScheduledOperation snapshot.

## Observability

Measure due lag, outcomes by reason, completion latency and outbox age. Audit schedule and grant changes. Log occurrence IDs and accepted sequences for correlation.

## Security

Delegation authority permits binding a tenant service account to the exact target and action. Schedule writes also require action permission. Audit the scheduler and service account separately. Creator departure leaves the grant eligible. [Locked: D5]

The authenticated scheduler can recover stored decisions and update their status after grant revocation. Recovery cannot accept new VM intent. Within the existing VM Update request, serialize acceptance with authoritative grant changes and recheck live permissions. Use the grant for each effective revision. Keep prior grants usable while their revisions can dispatch. Explicit revocation takes effect immediately in Fulfillment. Fail closed if authority cannot be verified.

## Scale

Index due UTC minute and action group. Process bounded batches across groups. Track oldest due minute and outbox age.

## Upgrade and Compatibility

Apply additive migrations first. Existing VMs gain a marker on their first accepted power write. Gate dispatch on API and feedback readiness. Preserve VM APIs and metering, and follow the UI pinned bindings procedure. Scheduling has no separate charge.

## Deployment

Deploy a separate scheduler pod and subproject using private gRPC and a change stream. Fulfillment alone has database credentials.

## Implementation

Fulfillment owns persistence. Store scheduling inputs and results in resource spec and status. The scheduler rebuilds its calendar through gRPC.

| Record | Fields and constraints |
| --- | --- |
| Schedule | Spec holds recurrence and action. Private status holds last accounted UTC minute and revision progress. Metadata holds tenant and attribution |
| Revision | Schedule ID and monotonically increasing schedule version as the key, effective UTC minute, action, cron, zone and grant reference |
| Delegation | Grant ID, tenant, schedule, principal, target, action, revocation state and audit trail |
| Due group | Spec identifies tenant-scoped target, UTC due minute and member revisions. Status holds per-occurrence decisions, internal execution references and timestamps |
| VM private status | Power sequence and timestamp, plus a durable decision per group key |
| Event publication | ScheduledOperation status snapshot through the existing object-change path |

Proposed public protobuf. Resolve the new ComputeInstanceReference by project and name to an immutable ID at creation.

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
  string service_account_id = 5; // Tenant account authorized at dispatch.
}
message ScheduledOperationTarget {
  oneof value {
    ComputeInstanceReference compute_instance = 1;
  }
}
message ComputeInstanceReference {
  oneof value {
    string id = 1;
    ComputeInstanceLocalReference local = 2; // Name in the given project.
  }
  string project = 3;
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
}
```

Commit all member decisions in one VM Update. Keep them readable until due-group status acknowledges them, including after a newer power write or target deletion. Treat an identical group-key retry as a read of the durable decision. The scheduler uses only gRPC and resumes status updates without submitting the VM write again.

### Failure Handling and Recovery

| Failure | Behavior | Recovery | User-visible result |
| --- | --- | --- | --- |
| Worker unavailable past cutoff | No new VM intent | Record missed occurrence and advance progress | MISSED |
| Group Create succeeds, VM Update aborts | Prior VM state unchanged | Re-evaluate while eligible, else record MISSED | No partial VM write |
| VM Update succeeds, reply or status write fails | VM decision remains readable | Restore group and schedule status by key | One accepted action |
| Grant revoked or target deleted | Block new acceptance | Record failure or recover prior acceptance | FAILED for a blocked action |
| Completion evidence absent | Apply completion policy | Finalize at cutoff | FAILED with expected state |
| Event delivery interrupted | Status remains readable | Apply Events recovery contract | Latest result available |

### Gotchas

- Schedule deletion cancels future dispatch. Accepted actions can still report outcomes.
- Schedules survive target deletion. A future multi-target schedule can remain when some or all targets disappear.
- New handlers define target, permission, grouping, acceptance and observation.

## Validation Strategy

- Unit tests cover cron gaps, folds and skipped matches adjacent to valid actions.
- Component integration covers revision choice, revocation races, VM Update atomicity and recovery between requests.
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

### VM completion evidence

Prefer fresh OSAC feedback during a bounded grace window, which extends the deadline. A qualifying observation can complete a run while it remains unsuperseded. The handler issues the action once and continues consuming normal feedback. An active refresh would require a VM integration capability.

Alternatively, keep the deadline fixed and accept delayed evidence during the window if it proves completion by the deadline and before supersession. Comparing cached phase alone provides no freshness evidence. If the selected condition remains unsatisfied at window close, finalize FAILED with the expected state.

VMaaS and Fulfillment maintainers need to confirm the evidence contract, deadline and window length.

### Delegated dispatch

Fulfillment authorization maintainers need to confirm which external identity or policy changes must revoke scheduled dispatch. To enforce the ordering rule, an external revocation must update the authoritative Fulfillment state before it is acknowledged as effective. A permission that depends on unsynchronized external state is ineligible for scheduled dispatch.

### VM decision retention

Fulfillment maintainers need to confirm how private VM decision records stay readable after deletion, until the scheduler acknowledges them. Verify that existing Update authorization and version checks can enforce revocation and supersession at acceptance.

### Events history

Ask Events maintainers whether existing Watch can support replay of missed outcomes with tenant filtering, retention and access after deletion. The current contract excludes disconnected delivery. [Events Watch contract](https://github.com/osac-project/osac/blob/main/proto/public/osac/public/v1/events_service.proto)

---

## Provenance

Authored: respond @ design 0.17.0 - 3bf4464, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Phases: draft, revise, respond, respond, respond, respond, respond, respond, respond, respond, respond, revise, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"774d329a5","source_repo_branch":"OSAC-8171","commits_behind_main":102,"commits_ahead_main":1,"main_ref":"main","phases":["draft","revise","respond","respond","respond","respond","respond","respond","respond","respond","respond","revise","respond"],"authoring_modes":["manual","skill"],"context_changed":false,"origin_untracked":false} -->
