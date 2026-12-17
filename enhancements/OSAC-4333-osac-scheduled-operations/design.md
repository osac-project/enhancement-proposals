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

Fulfillment uses PostgreSQL and registered action handlers to schedule recurring operations. The worker evaluates schedules and tracks durable occurrences. VM Start and Stop are the 0.7 handlers. OSAC Events exposes historical outcomes.

## High-Level Design

```mermaid
flowchart LR
  Clients["OSAC clients"] --> API["ScheduledOperations API"]
  API --> DB[("Schedules, occurrences and events")]
  Worker["Fulfillment scheduling worker"] <--> DB
  Worker --> Registry["Registered action handlers"]
  Registry --> Power["VM power handler · 0.7"]
  Power --> VM["ComputeInstance reconciliation"]
  VM --> Feedback["Observed VM state"]
  Feedback --> Power
  DB --> Events["OSAC Events"]
```

The worker owns the occurrence lifecycle.

Handlers provide target checks, conflict decisions, acceptance, and completion evidence.

1. Poll due schedules using database time. Evaluate five-field cron with IANA zones. Record skipped gap matches as MISSED before arbitration, retaining their civil minute and the transition UTC minute. Execute repeated local minutes at their first UTC instant. [Locked: D3]
2. Lock each tenant and action group. Read every due occurrence in that UTC minute. Edits take effect in the next minute. Choose the latest effective minute at or before the due minute, then the highest schedule version among revisions effective in that minute. Retain each revision and grant reference until all its due occurrences are recorded and none can still dispatch. Recheck deletion and lock authorization state as specified under Security.
3. After acquiring all dispatch locks, check the current database clock at the acceptance decision. Use a wall-clock reading taken after lock acquisition. An occurrence outside its eligible UTC minute becomes MISSED and cannot dispatch. Missing targets or unverifiable grants yield FAILED. Arbitrate authorized matches while the authorization locks are held. Carry the decisions into the transaction in step 4.
4. Pass a stable execution ID to the handler. For VM power, commit occurrence decisions and cursor advances once in the same Fulfillment PostgreSQL transaction under the dispatch and authorization locks. When the group accepts an action, include the desired run strategy, power marker, and PENDING occurrence state in that commit. Resume observation after recovery without repeating an accepted action. A handler using separate storage must reconcile uncertain acceptance by execution ID before it can be registered.
5. Serialize completion, supersession and timeout. Commit the terminal outcome and its event together.

### VM power integration for 0.7

Group VM actions by tenant, VM UUID and UTC minute. Authorized opposite actions all become MISSED. Same-direction occurrences can share one write with individual outcomes.

Start maps to Always and Stop to Halted. Manual and scheduled writes share a VM lock, including explicit same-value requests. Accepted intent records a VM-local sequence and acceptance time. Newer intent makes older unstarted occurrences MISSED.

Qualifying observed state completes the run. The proposed deadline is five minutes plus the reconciliation policy in the open question on VM completion evidence. Policy 2 finalizes a superseded pending run as FAILED. Policy 1 retains the supersession marker for delayed evidence. [Locked: D4]

### Definitions

- An occurrence is one evaluated cron match, including a skipped civil minute.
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
| Events history (IC-4) | Add paged lookup by schedule ID | Tenant and Events visibility |
| Events Watch (IC-4) | Add terminal outcome payload | Existing Events visibility |

IC-1 covers R1–R6. IC-2 and IC-3 cover R1–R3. IC-4 covers R3–R7. R1–R7 are the local PRD trace references in the test plan.

Update accepts action, cron and zone. Target is immutable. Return InvalidArgument for invalid input, NotFound for missing or invisible targets, PermissionDenied for unauthorized actions and Aborted for stale versions. Latest run is absent until the first occurrence. Events carry schedule, occurrence and target identifiers, action, outcome, UTC timestamps and reason.

## Observability

Measure due lag, terminal outcomes by reason, completion latency and event outbox age. Log schedule ID, occurrence ID and accepted sequence for correlation. Audit schedule lifecycle, delegate changes and accepted execution identity. Keep tenant and schedule identifiers out of metric labels.

## Security

Authorize schedule writes, target actions, and delegation separately. The internal dispatch path authenticates the worker and evaluates the tenant's managed principal, role assignments, and exact target-action grant. Fulfillment PostgreSQL is authoritative for this scheduled-dispatch state. Audit the worker and delegated identity separately. Use existing tenancy and attribution, and store only identity references on schedules. Creator departure leaves delegated authority eligible. [Locked: D5]

Dispatch locks an authorization row per tenant and principal, in stable order for groups with several principals. Read current permissions under those locks. Resolve each occurrence’s exact target-action grant from its effective schedule revision. An action-changing edit retains the earlier revision’s grant while that revision can still dispatch. Explicit revocation blocks use of that grant immediately. Hold them through conflict arbitration and the VM intent commit. All Fulfillment mutations that can invalidate this authorization acquire the same locks and update the affected state before commit. A revocation that commits first blocks acceptance. An action accepted first can still report its outcome.

Fail closed if the required authorization state cannot be confirmed. Record FAILED with a permission reason if a safe outcome write is available, or record it when persistence recovers. Never accept an action from a stale or unavailable authorization decision.

## Scale

Index due UTC minute and action group. Process bounded batches across groups. Track oldest due minute and outbox age.

## Upgrade and Compatibility

Apply additive PostgreSQL migrations first. Existing VMs acquire power markers on their first explicit accepted write. Roll out Fulfillment write and operator feedback support before dispatch and gate mixed versions on their readiness. Existing VM APIs and metering continue. Follow the UI pinned binding procedure. Scheduling has no separate charge.

## Deployment

Deploy the worker with Fulfillment against shared PostgreSQL. Enable dispatch after database, intent writes and feedback are ready.

## Implementation

| Record | Fields and constraints |
| --- | --- |
| Schedule | UUID, tenant, typed immutable target, action, cron, IANA zone, revision, due cursor, and creator/editor attribution |
| Revision | Schedule ID and monotonically increasing schedule version as the key, effective UTC minute, action, cron, zone and grant reference |
| Delegation | Grant ID, tenant, schedule, principal, target, action, revocation state and audit trail |
| Occurrence | Unique schedule, zone and civil minute. Revision, UTC due, status, reason, execution reference and timestamps |
| VM marker | Per-VM bigint sequence and acceptance timestamp |
| Event and outbox | Stable event ID, tenant, schedule, terminal payload and publication state |

Public protobuf uses a typed target reference, action string, int64 version and optional latest-run message with status enum and UTC timestamps. Apply existing tenant and applicable owner-reference annotations.

### Failure Handling and Recovery

| Failure | Behavior | Recovery | User-visible result |
| --- | --- | --- | --- |
| Worker unavailable past due minute | Expired occurrence cannot dispatch | Advance cursor and record missed | MISSED |
| Dispatch transaction aborts | Prior VM state, marker, and cursor remain unchanged. No new occurrence decision commits | Re-evaluate within the eligible minute or record MISSED after expiry | No partial action or skipped cursor |
| Worker crashes after acceptance | Execution reference persists | Resume observation | Eventual terminal result |
| Revoked grant or deleted target | Block dispatch | Recheck at next due occurrence | FAILED with reason |
| Missing completion evidence | Apply selected window policy | Finalize once at window close | FAILED with expected state |
| Event relay fails | Outcome and outbox persist | Publish again with stable ID | History available and live event may be delayed |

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

### Events history

Query by schedule ID and authorize against stored event tenancy and visibility. Keep history after schedule deletion. Return newest first with an opaque cursor scoped to tenant and schedule, ordered by completion time and event ID. Events maintainers need to confirm retention and paging under concurrent inserts and expiration.

---

## Provenance

Authored: respond @ design 0.17.0 - 3bf4464, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Phases: draft, revise, respond, respond, respond, respond, respond, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"774d329a5","source_repo_branch":"OSAC-8171","commits_behind_main":102,"commits_ahead_main":1,"main_ref":"main","phases":["draft","revise","respond","respond","respond","respond","respond","respond"],"authoring_modes":["manual","skill"],"context_changed":false,"origin_untracked":false} -->
