# OSAC Scheduled Operations

| Field | Value |
| --- | --- |
| Author(s) | Noam Nakash |
| Jira | [OSAC-4333](https://redhat.atlassian.net/browse/OSAC-4333) · [OSAC-4337](https://redhat.atlassian.net/browse/OSAC-4337) |
| PRD | [prd.md](prd.md) |
| Date | 2026-12-16 |

# 1. Overview

Fulfillment runs a PostgreSQL-backed scheduler for tenant-owned ScheduledOperations. A Go worker evaluates recurring schedules and manages durable occurrences. Registered action handlers define target validation, authorization, conflict rules, acceptance, and completion. VM Start and Stop are the 0.7 handlers. The schedule exposes its latest result and Events provides earlier outcomes.

# 2. Goals and Non-Goals

## 2.1 Goals

- Make occurrence identity, conflict decisions and accepted VM writes durable across replicas and restarts.
- Preserve existing tenant authorization and VM reconciliation boundaries. Keep schedule attribution separate from execution identity.
- Store UTC execution evidence and retain the civil time needed to explain daylight-saving skips.

## 2.2 Non-Goals

The 0.7 scope excludes one-time and rate-based schedules, suspension, continuous power enforcement, automatic action retries, catch-up dispatch, dynamic selectors, multi-target schedules, arbitrary actions, active notifications, and dedicated run-history APIs or screens.

# 3. Motivation / Background

Tenants manually repeat routine VM power changes, such as stopping a VM for the weekend and starting it again on Monday. They also check whether each action completed. Scheduled Operations automates those recurring changes and lets tenants see the latest outcome and investigate earlier runs.

Fulfillment already accepts VM power changes through run-strategy updates. VM feedback arrives asynchronously, so the scheduler needs to track acceptance and completion separately. Earlier outcomes also need a historical lookup through OSAC Events because the current Watch API delivers live events. [Research: §2, §4]

# 4. Design

## 4.1 Architecture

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

The worker owns the occurrence lifecycle. Handlers translate that lifecycle into resource-specific actions and return acceptance and completion evidence. The VM power handler uses ComputeInstance reconciliation and observed VM state.

1. Poll indexed due schedules using the database clock. Use a five-field cron parser based on robfig/cron v3 and Go IANA zone data. Inspect offset transitions for skipped matches and suppress the later UTC instant for repeated matches. For a gap, associate each skipped match with the transition UTC minute and retain its intended local minute. [Locked: D3] [Research: §1]
2. Resolve the action from the registry and group due occurrences by tenant, handler-defined serialization key, and UTC minute. Under the serialization lock, read the full group and recheck schedule revision and deletion. CRUD takes the same locks as dispatch, including both groups in stable order when an edit changes the serialization key. Changes take effect starting with the first UTC minute after the write.
3. Resolve the target and check the current delegated grant through the handler. Record FAILED for an absent target or invalid execution authority. Pass the authorized group to the handler for arbitration. Persist each occurrence decision and cursor advance together.
4. Give the handler a stable execution ID scoped to the accepted group. The handler returns accepted execution evidence, a terminal decision, or an error before acceptance. Persist acceptance atomically with the action when they share Fulfillment storage. An integration using a separate service must demonstrate how it can reconcile uncertain acceptance by execution ID without repeating the action. Persist PENDING at acceptance.
5. Route completion evidence through the handler using the accepted execution reference. Serialize completion, supersession where applicable, and timeout finalization. Record the terminal outcome and event together. A recovering worker resumes observation of accepted executions.

### VM power integration for 0.7

The handler resolves a tenant-scoped ComputeInstance and groups Start and Stop by tenant, VM UUID, and UTC minute. Its transaction-scoped lock remains available after VM deletion. If authorized opposite actions share a minute, all conflicting occurrences become MISSED. Same-direction occurrences can share one accepted write and retain individual results.

Start maps to Always and Stop maps to Halted. Manual and scheduled power changes persist a VM-local sequence and acceptance timestamp under the shared VM lock. An explicit authorized same-value request also records accepted intent. A newer accepted change makes an older unstarted occurrence MISSED. If it supersedes an accepted run before qualifying feedback, the older run becomes FAILED.

VM power completion uses observed state correlated with the accepted desired-state generation. Stale or unknown feedback cannot complete a run. The proposed VM power deadline is five minutes. At the deadline, the handler enters a bounded reconciliation window and applies the policy selected in §9.1 before finalizing SUCCESS or FAILED. A timeout failure identifies the expected state. [Locked: D4]

## 4.2 Data Model / Schema Changes

| Record | Fields and constraints |
| --- | --- |
| ScheduledOperation | UUID, tenant ID, immutable typed target reference (resource type and ID), registered action identifier, five-field cron string, IANA zone string, revision, next evaluation UTC minute, creation and modification timestamps, creator and editor attribution. Index due minute with tenant and serialization key. |
| Schedule delegation | Tenant ID, schedule ID, managed execution principal ID, typed target reference and action. Store the current authorized binding and its audit trail. A revocation invalidates the binding for subsequent eligibility checks. |
| Occurrence | Schedule ID and canonical civil minute plus zone as a unique key, schedule revision, UTC due minute, target and action, status and machine-readable reason, optional acceptance and completion timestamps, handler execution reference and observation deadline. Keep a latest pointer ordered by occurrence, with a stable tie-breaker for transition-gap matches. |
| ComputeInstance power marker (VM integration) | VM-local sequence and acceptance timestamp. Persist with the desired-state write. Existing instances start without a marker until their first accepted power change. |
| Event outbox and history | Stable occurrence outcome event ID, tenant and schedule IDs, outcome payload and publication state. Commit the historical event and outbox entry with terminal outcome. Retain schedule association independently of the active schedule row. |

## 4.3 API Changes

Add tenant-scoped ScheduledOperations Create, Get, List, Update and Delete in public protobuf and REST, with persistence operations on the private side. List supports narrowing by typed target reference and uses existing pagination conventions. Update masks allow action, cron and zone. Target, tenant, attribution and run fields are server-controlled. Reject malformed cron, offset-only or unknown zone, unsupported target/action and attempts to change immutable fields with InvalidArgument. Use NotFound for a missing or tenant-invisible target and PermissionDenied for an in-tenant action without authorization. Reject stale updates with Aborted. Return no latest run before the first recorded occurrence. Return reason and relevant UTC timestamps with the latest result.

Extend OSAC Events with tenant-authorized historical retrieval filtered by schedule ID, using a stable paginated cursor. Keep live Watch compatible. Terminal event payloads carry schedule ID, occurrence ID, typed target reference, action, status, relevant UTC timestamps and reason. [Research: §4]

## 4.4 Scalability and Performance

Use the due index and bounded batches. Distribute work across handler-defined groups and serialize decisions within each group. Evaluate only the due range on restart, with catch-up processing limited to recording missed outcomes and advancing cursors. Create stable paging order for history using completion time and event ID. Track oldest unprocessed due minute and outbox age to detect delays.

## 4.5 Security Considerations

The worker acts through a trusted execution context bound to the tenant service identity. Validate the live managed principal and the exact target/action grant at dispatch. Deny execution if either fails. Store identity references and audit metadata. Keep credentials outside schedules and event payloads. Scope all reads and writes by tenant and check the target's current tenant before accepting the write.

## 4.6 Failure Handling and Recovery

For handlers that commit action and occurrence together, transaction failure before commit leaves no accepted action. A worker recovering an accepted occurrence resumes observation and deadline processing. It never issues the action again. On restart, record elapsed undispatched minutes as MISSED and advance the cursor. Permit the current UTC minute for dispatch. Use stable outcome event IDs so relay retries can be deduplicated. Publication retries do not repeat the scheduled action. Schedule deletion prevents future dispatch and leaves already accepted runs eligible for outcome recording.

## 4.7 RBAC / Tenancy

Apply tenant annotations and existing Fulfillment attribution. Schedule creation and edits require schedule write permission, permission for the resulting target action and authority to configure the resulting delegation. Tenant admins can inspect and delete tenant schedules and can edit when authorized. Keep tenant-wide listing distinct from VM-filtered listing in the UI. Re-evaluate managed identity and grant state for every dispatch. Creator departure has no effect on the delegated grant. [Locked: D1, D5]

## 4.8 Extensibility / Future-Proofing

To onboard an operation, register its action identifier and target type, define the serialization key and conflict policy, bind its target-level permission check, and implement acceptance and observation. Each handler supplies a completion deadline and maps resource-specific failures to schedule outcome reasons. It must demonstrate durable acceptance, recovery after uncertain dispatch, and tenant isolation. The scheduler owns cron, schedule CRUD, cursor advancement, run status, and event publication. The 0.7 registry contains VM Start and Stop.

A ScheduledOperation has a lifecycle independent of its target. In 0.7, creation requires one existing target. If that target is later deleted, the schedule remains and the next due occurrence reports FAILED. This lifecycle also supports a future multi-target operation remaining in place when one or more targets disappear, including when no targets remain. A multi-target design can define how to handle the remaining targets and report partial or empty results.

# 5. Interface Changes

The PRD uses user stories without numbered requirements. R1–R7 below are local trace references.

## IC-1. ScheduledOperations API

**Requirements:** R1 lifecycle, R2 authorization, R3 latest run, R4 calendar handling, R5 VM completion, R6 precedence and conflicts.

Tenant-scoped CRUD, VM filter and latest result through gRPC and REST. Existing ComputeInstances updates participate in precedence through the common persistence path.

## IC-2. VM UI

**Requirements:** R1, R2, R3.

Add per-VM schedule list, create, edit, delete and latest result. Provide tenant admins a tenant-wide schedule list in the existing VM UI. [Locked: D1]

## IC-3. CLI

**Requirements:** R1, R2, R3.

Add create, get, list, update and delete under the scheduled-operation resource. Accept cron, IANA zone, target and action on create. Expose latest result in the supported output formats. [Locked: D2]

## IC-4. OSAC Events outcomes and history

**Requirements:** R3, R4, R5, R6, R7 historical outcomes.

Publish terminal outcome events and expose paginated tenant-scoped historical lookup by schedule ID through Events.

# 6. Alternatives Considered

- **Kubernetes CronJob.** It supports IANA zones and Job creation, with approximate delivery. The Fulfillment worker can atomically evaluate tenant authorization, group competing actions and persist handler acceptance in PostgreSQL for the initial VM integration. [Research: §1, §2]
- **Standalone in-memory cron or per-schedule timers.** These simplify local triggering. Durable occurrence identity and grouping are necessary across restarts and replicas, so use a cron parser inside the database-backed worker.
- **Role-only managed account grants.** Existing roles are a useful starting point for identity resolution. An explicit schedule binding scopes authorization to one typed target and action.
- **Live Events Watch alone.** Its contract excludes disconnected delivery. Persist terminal outcomes and use an outbox for live publication. [Research: §4]

# 7. Observability and Monitoring

Measure due lag, terminal outcomes by reason, completion latency and event outbox age. Log schedule ID, occurrence ID and accepted sequence for correlation. Audit schedule lifecycle, delegate changes and accepted execution identity. Keep tenant and schedule identifiers out of metric labels.

# 8. Impact and Compatibility

Public APIs and event types are additive. Existing clients retain manual Start and Stop. Extend the Fulfillment schema before enabling workers. Follow the UI's pinned generated API binding procedure. Operator feedback needs a freshness signal associated with the accepted desired state, with mixed-version rollout gating before dispatch. Metering continues to follow the underlying VM lifecycle. No separate charge applies to the schedule.

# 9. Open Questions

## 9.1 How should the VM handler reconcile delayed feedback at the completion deadline?

Keep the run PENDING during a short, bounded reconciliation window. Choose one of these policies:

1. **Allow delayed reports of on-time completion.** Keep the original completion deadline. Accept a report during the window only if trustworthy observation time and ordering evidence show that the VM reached the requested state by the deadline and before any superseding power change. This requires evidence tied to the accepted intent.
2. **Allow fresh OSAC feedback during the window.** The scheduled action executes once through the existing OSAC reconciliation path. During the window, the VM handler continues to consume observed state through the existing feedback path. Count a matching observation as success if the handler can establish that it is fresh and that the run has not been superseded. Rereading a cached phase provides no new freshness evidence. Under this policy, the window extends the effective completion deadline. If existing feedback cannot establish freshness, an active refresh would require a separate VM integration capability.

Finalize the result once and record FAILED with the expected state if the selected policy is unsatisfied when the window closes.

- **Owner** VMaaS and Fulfillment maintainers.
- **Impact** Determines the feedback contract, the effective completion deadline, and the handling of reports received during reconciliation. Validate the proposed five-minute deadline and choose a window length using VM completion and feedback latency.

## 9.2 How should Fulfillment authorize scheduled dispatch?

Use a narrow internal Fulfillment dispatch path for the scheduler. The schedule stores a managed tenant service identity reference and an explicit grant scoped to the target and action. The dispatch path authenticates the scheduler, loads the binding from the stored schedule, and evaluates the service identity's current tenant membership, permissions, and grant using the existing authorization rules. Keep the scheduler identity and the delegated execution identity distinct in audit records. Store identity references on the schedule and keep credentials in the existing authentication infrastructure.

Serialize grant revocation and action acceptance so a revocation that commits first blocks dispatch. A denied occurrence reports FAILED with a permission reason. An action accepted before revocation can still report its outcome. Removing the creator's tenant access leaves the separate service identity and grant eligible. [Locked: D5]

- **Owner** Fulfillment authorization maintainers.
- **Impact** Confirm how the internal dispatch path verifies the scheduler and evaluates managed identity without reusing a creator credential. Confirm how changes to the principal, role, or target grant are ordered against acceptance, including revocation state managed outside the action transaction.

## 9.3 What retention and cursor guarantees should Events history expose?

Add a historical query to OSAC Events filtered by schedule ID. Authorize against the stored event's tenant and apply Events visibility rules. Preserve the schedule ID on terminal events after schedule deletion so authorized users can still retrieve earlier outcomes.

Return outcomes newest first using completion time and stable event ID as the sort key. Use an opaque cursor based on that key, scoped to the tenant and schedule filter. Define how outcomes committed during pagination appear across pages.

Apply the existing OSAC Events history retention policy if it covers scheduled outcomes. If no policy applies, select and document a retention period for these events. The PRD requires access to earlier outcomes and leaves their retention duration open.

- **Owner** Fulfillment Events maintainers.
- **Impact** Confirm the applicable retention policy or choose a period, and define pagination behavior under concurrent publication and expiration.

---

## Provenance

Authored: revise [manual] @ design 0.17.0 - 3bf4464, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Phases: draft, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"774d329a5","source_repo_branch":"OSAC-8171","commits_behind_main":102,"commits_ahead_main":1,"main_ref":"main","phases":["draft","revise"],"authoring_modes":["manual","skill"],"context_changed":false,"origin_untracked":false} -->
