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
3. Create a private ScheduledOperationDueGroup over gRPC. Fulfillment verifies group completeness, revision, deletion and live grants. After locking, enforce eligibility in the final guarded intent write using database wall time. A write at or after cutoff yields MISSED. A timely write counts if committed, even after cutoff. Missing targets and unverifiable grants yield FAILED.
4. Proposed Create boundary: one request transaction commits due-group decisions, schedule progress and any accepted VM intent, power marker and PENDING status. On an ambiguous response, Get by the stable group key before retrying. Resume observation of accepted work.
5. Consume VM feedback through Fulfillment and complete the run using a versioned status update. Serialize completion, supersession and timeout. Fulfillment publishes the resulting object-change event.

### VM power integration for 0.7

Group VM actions by tenant, VM UUID and UTC minute. Authorized opposite actions all become MISSED. Same-direction occurrences can share one write with individual outcomes.

Start maps to Always and Stop to Halted. Manual and scheduled writes share a VM lock, including explicit same-value requests. Accepted intent records a VM-local sequence and acceptance time. Newer intent makes older unstarted occurrences MISSED.

Qualifying observed state completes the run. The proposed deadline is five minutes plus the reconciliation policy in the open question on VM completion evidence. Policy 2 finalizes a superseded pending run as FAILED. Policy 1 retains the supersession marker for delayed evidence. [Locked: D4]

### Definitions

- An occurrence is one evaluated cron match, including a skipped civil minute.
- A due group contains the occurrences for one target and UTC minute. For example, two Starts and one Stop due on the same VM at 10:00 form one group.
- Acceptance is the durable commit of action intent and its execution reference.

### Guard Rails

1. Scope schedules, delegation, and event history by tenant.
2. Commit VM action acceptance and occurrence state together.
3. Serialize dispatch, manual power writes, and terminal decisions per VM.
4. Persist terminal outcomes and their event IDs atomically.
5. Serialize grant revocation and scheduled acceptance on the same authorization state.

## API and Access Changes

| Interface | Change | Permissions |
| --- | --- | --- |
| ScheduledOperations.Create (IC-1) | Add gRPC/REST create | Schedule write, action and delegation authority |
| ScheduledOperations.Get (IC-1) | Add detail with latest result | Authorized tenant user or admin |
| ScheduledOperations.List (IC-1) | Add paged target filter and tenant inventory | Authorized tenant view |
| ScheduledOperations.Update (IC-1) | Add field-mask update with version check | Schedule write, resulting action and delegation authority |
| ScheduledOperations.Delete (IC-1) | Add deletion that cancels future dispatch | Schedule delete or tenant admin |
| ComputeInstances.Update (IC-1) | Record accepted power marker | Existing VM update permission |
| VM UI (IC-2) | Per-VM CRUD and latest run, plus tenant admin list | ScheduledOperations permissions |
| CLI (IC-3) | Scheduled-operation CRUD and latest result | ScheduledOperations permissions |
| ScheduledOperationDueGroups.Create/Get (IC-1) | Private resource CRUD for grouped decisions and recovery | Authenticated scheduler and current delegated authority |
| Events Watch (IC-4) | Emit ScheduledOperation snapshots on terminal outcomes | Existing Events visibility |

IC-1 covers R1–R6. IC-2 and IC-3 cover R1–R3. IC-4 covers R3–R7. R1–R7 are the local PRD trace references in the test plan.

Update accepts action, cron and zone. Target is immutable. Return InvalidArgument for invalid input, NotFound for missing or invisible targets, PermissionDenied for unauthorized actions and Aborted for stale versions. Latest run is absent until the first occurrence. Terminal updates publish ScheduledOperation snapshots through existing Events Watch. Each snapshot carries the run result for that update.

## Observability

Measure due lag, outcomes by reason, completion latency and outbox age. Audit schedule and grant changes. Log occurrence IDs and accepted sequences for correlation.

## Security

Delegation authority is permission to bind a managed tenant identity to the exact target and action. Create and Update also check schedule-write and target-action permission. The internal dispatch path authenticates the worker and evaluates the tenant's managed principal, role assignments, and exact target-action grant. Fulfillment PostgreSQL is authoritative for this scheduled-dispatch state. Audit the worker and delegated identity separately. Use existing tenancy and attribution, and store only identity references on schedules. Creator departure leaves delegated authority eligible. [Locked: D5]

The gRPC server locks an authorization row per tenant and principal, in stable order for groups with several principals. Read current permissions under those locks. Resolve each occurrence’s exact target-action grant from its effective schedule revision. An action-changing edit retains the earlier revision’s grant while that revision can still dispatch. Explicit revocation blocks use of that grant immediately. Hold them through conflict arbitration and the VM intent commit. All Fulfillment mutations that can invalidate this authorization acquire the same locks and update the affected state before commit. A revocation that commits first blocks acceptance. An action accepted first can still report its outcome.

Fail closed if the required authorization state cannot be confirmed. Record FAILED with a permission reason if a safe outcome write is available, or record it when persistence recovers. Never accept an action from a stale or unavailable authorization decision.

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
| VM marker | Per-VM bigint sequence and acceptance timestamp |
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
  ScheduledOperationRun latest_run = 1; // Absent before the first occurrence.
}
message ScheduledOperationRun {
  ScheduledOperationState state = 1;
  string reason = 2; // Failure or skip explanation.
  google.protobuf.Timestamp due_timestamp = 3;
  google.protobuf.Timestamp accepted_timestamp = 4;
  google.protobuf.Timestamp completed_timestamp = 5;
}
```

Standard private Create and Get use a stable due-group key scoped by tenant, target and UTC minute. Fulfillment validates membership and inputs.

### Failure Handling and Recovery

| Failure | Behavior | Recovery | User-visible result |
| --- | --- | --- | --- |
| Worker unavailable past due minute | Expired occurrence cannot dispatch | Advance cursor and record missed | MISSED |
| Dispatch transaction aborts | Prior VM state, marker, and cursor remain unchanged. No new occurrence decision commits | Re-evaluate within the eligible minute or record MISSED after expiry | No partial action or skipped cursor |
| Worker crashes after acceptance | Execution reference persists | Resume observation | Eventual terminal result |
| Revoked grant or deleted target | Block dispatch | Recheck at next due occurrence | FAILED with reason |
| Missing completion evidence | Apply selected window policy | Finalize once at window close | FAILED with expected state |
| Event relay fails | Outcome and outbox persist | Publish again with stable ID | Latest result available and event may be delayed |

### Gotchas

- Schedule deletion cancels future dispatch. Accepted actions still report outcomes.
- Schedules survive target deletion. Future multi-target operations can remain when some or all targets disappear.
- Onboard actions by registering a target type, permission, grouping rule, acceptance and observation contract.

## Validation Strategy

- Unit tests cover cron gaps, folds and skipped matches adjacent to valid actions.
- Component integration covers revision selection, locking, revocation races, atomic acceptance and relay recovery against PostgreSQL.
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

### Fulfillment write boundary

If Start commits and the scheduler crashes before recording it, the restarted worker needs proof that intent was accepted. Can due-group Create write both in its one request transaction? Separate CRUD calls need durable execution identity and authorization ordering.

### Events history

Confirm how tenants retrieve earlier snapshots, including retention and access after deletion. Current Watch excludes events emitted while disconnected. [Events Watch contract](https://github.com/osac-project/osac/blob/main/proto/public/osac/public/v1/events_service.proto)

---

## Provenance

Authored: respond @ design 0.17.0 - 3bf4464, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Phases: draft, revise, respond, respond, respond, respond, respond, respond, respond, respond, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"774d329a5","source_repo_branch":"OSAC-8171","commits_behind_main":102,"commits_ahead_main":1,"main_ref":"main","phases":["draft","revise","respond","respond","respond","respond","respond","respond","respond","respond","respond"],"authoring_modes":["manual","skill"],"context_changed":false,"origin_untracked":false} -->
