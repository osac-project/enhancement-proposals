---
title: global-maintenance-banners
authors:
  - shirelbar80
creation-date: 2026-12-27
last-updated: 2026-12-30
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7058
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-75-notifications"
---

# Global Maintenance Banners and Service Announcements for Tenants

OSAC-7058 extends `Notification` and `Notifications` with a shared administrator-maintained lifecycle. One master announcement carries category, audience, schedule, content, and clear state; OSAC Events feed administrator history. The UI adds a non-blocking banner and active list; the CLI adds `osac get announcements` without changing ordinary commands. See `prd.md` for goals and non-goals; this design uses `AR-1`–`AR-3` and `TR-1`–`TR-5`.

## High-Level Design

```mermaid
flowchart LR
  A[Cloud admin] -->|create, update, clear| B[Notifications API]
  B --> C[(Notification current state)]
  B --> D[OSAC Events]
  D --> E[(Event-derived history projection)]
  F[Tenant UI] -->|list active applicable| B
  G[OSAC CLI] -->|get announcements| B
  A -->|query history| E
```

The diagram shows one authoritative current-state object, one event stream, and one read-only history projection. Administrators change the current object through the existing Notifications service; OSAC Events feed the history projection; tenant surfaces only read active applicable announcements. The global banner appears on every signed-in tenant route, including VM provisioning and management pages.

### Definitions

- **Master announcement:** one `Notification` row of kind `ANNOUNCEMENT`, stored under `metadata.tenant = osac-system` for platform and selected-tenant audiences; no per-user copies are created.
- **Audience:** `PLATFORM` for every tenant or `SELECTED_TENANTS` for a non-empty list of tenant IDs.
- **Effective window:** optional start and end timestamps; an omitted start means publication time and an omitted end means no automatic expiry.
- **Lifecycle state:** `SCHEDULED`, `ACTIVE`, `ENDED`, or `CLEARED`, derived at query time from server time and the stored clear action.
- **History projection:** a read-only table populated from Notification OSAC Events; the API never writes it directly.
- **Active applicable announcement:** a non-cleared announcement whose effective window contains the current server time and whose audience includes the caller's current tenant.

### Guard Rails

1. One announcement has exactly one master row, is never expanded into per-user inbox rows, and audience size never multiplies current-state or history rows.
2. Tenant scope is applied before filters, counts, sorting, and pagination; tenant-user filters cannot reference `spec.tenants`.
3. Lifecycle state is derived from server time, the effective window, and `status.clear_time`; no scheduler transitions state.
4. Clear is a lifecycle action that hides an announcement from new reads while retaining current state and history.
5. Administrator history is read-only, uses OSAC-983 replay, deduplicates by `event_id`, and checkpoints after durable writes.
6. The UI and CLI receive announcements only through explicit reads; ordinary CLI commands make no announcement request and keep their existing stdout, stderr, and exit status.
7. Announcement content is short Unicode plain text with `YYYY-MM-DD HH:mm UTC` dates; Markdown, HTML, and localization are rejected.
8. Announcement results are ordered Incident, Scheduled maintenance, Informational, Legacy, then newest effective start, then ID ascending, before pagination.
9. History responses expose `history_complete` and `incomplete_reason`; expired cursors alert operators and record gaps without silent skipping.

## API and Access Changes

| IC | Interface | Change | Requirements | Permissions |
|---|---|---|---|---|
| IC-1 | `Notifications.List` | Add announcement category, audience, schedule, derived status, and announcement ordering | AR-1, AR-2, TR-1, TR-2, TR-4, TR-5 | Tenant users list active applicable announcements; cloud-provider-admin manages all announcements |
| IC-2 | `Notifications.Update` | Permit masked updates to announcement category, audience, schedule, title, and description | AR-1, AR-3 | cloud-provider-admin |
| IC-3 | `Notifications.Clear` | Add Clear and reject announcement `Delete` with `FAILED_PRECONDITION`, preserving inbox `Delete` | AR-1, AR-2, AR-3 | cloud-provider-admin |
| IC-4 | `Notifications.ListHistory` | Add an admin-only, paginated, CEL-filtered history query with `history_complete` coverage, backed by the event projection | AR-3 | cloud-provider-admin |
| IC-5 | `osac get announcements` | Add a dedicated read-only CLI command that lists active, applicable announcements; tenant users cannot request non-active states | TR-2, TR-3, TR-4 | Signed-in tenant users |
| IC-6 | UI banner and `/announcements` | Add an accessible global banner and explicit active-announcement list | TR-1, TR-4, TR-5 | Signed-in tenant users |
| IC-7 | Admin broadcasts UI | Extend the existing broadcasts area with category, audience, schedule, clear, filters, and history | AR-1, AR-2, AR-3 | cloud-provider-admin |
| IC-8 | OSAC Events and Audit | Extend Notification events with stable `event_id` and add `NotificationReference` to `AuditRecord.target_object` | AR-3 | Internal producer and cloud-provider-admin audit readers |
| IC-9 | `Notifications.Create` | Accept announcement category, audience, schedule, title, description, and severity | AR-1, AR-3 | cloud-provider-admin |

`Notifications.Get` returns the extended object and, for tenant callers, enforces the same audience and active-state rules as `List`; invisible IDs return `NOT_FOUND`.

## Observability

Add announcement-active count by category, clear/update error count, history-projection lag, history-coverage status, and expired-cursor alerts. Emit the existing Notification object-change events for create, update, and clear. Structured logs must not contain announcement bodies or tenant lists.

## Security

Pending Open Question 9.1, rich management is limited to `cloud-provider-admin`; Tenant Admins and Users only view active applicable announcements. Cloud Provider Admin and Cloud Infrastructure Admin use that role; missing console mapping defers UI only. Validate selected tenant IDs, non-empty audience, and `end > effective_start`. Title and description require non-empty plain text; field caps are deferred until API stabilization. Reject Markup/HTML, rich text, and `LEGACY` writes. Tenant-user filters cannot reference `spec.tenants`; audience filters and counts are admin-only.

## Scale

Announcement volume is bounded by administrative activity. The dominant costs are one current-state row per announcement and one history row per create/update/clear event, regardless of audience size. Add PostgreSQL indexes for `kind`, stored start/end, clear time, and audience; use a GIN index on selected-tenant IDs and derive state at query time. No per-user fan-out is performed. The first likely bottleneck is history storage growth, mitigated by indexing and retaining only event-derived versions.

## Upgrade and Compatibility

Changes are additive: enum values, fields, RPCs, indexes, and one projection table. Existing announcement rows are not backfilled and retain their original fields. Missing audience uses stored scope; missing schedule means active immediately with no expiry; missing clear state means not cleared. Existing announcements use `LEGACY`. New lifecycle actions are recorded in OSAC Events; historical events are not fabricated. History depends on OSAC-983 durable replay. `Delete` is rejected for announcements and remains for inbox notifications; a new migration relaxes announcement-specific immutability, and inbox `spec.state` rules remain unchanged. Because OSAC is not GA, `osac-system` is an implementation correction, not a production migration; existing `shared` rows are development/test data and are not backfilled. A dual-read migration would be required only if production data existed.

## Deployment

No new service, chart, or topic is introduced. Fulfillment-service hosts the new RPCs, history projection consumer, and event publisher. The UI and CLI ship in existing artifacts. No installer values are required.

## Documentation

Update fulfillment-service API documentation, OSAC CLI help, tenant/administrator UI guides, notifications architecture documentation, and the history recovery runbook.

## Implementation

- **New:** `TenantReference`, `NotificationCategory`, `NotificationSchedule`, `NotificationLifecycleState`, `NotificationStatus`, `NotificationHistoryEntry`, `notification_history` projection, `Notifications.Clear`, and `Notifications.ListHistory`.
- **Changed:** `NotificationScope`, `NotificationSpec`, `Notification`, `Notifications.Create`, `Notifications.List`, `Notifications.Update`, `AuditRecord.target_object`, OSAC CLI `get` command tree, and the shared UI `AppShell` and notifications pages.

`Notifications.Create` requires a writable category and valid audience for rich announcements. `Notifications.Update` accepts only these mask paths:

```text
spec.title
spec.description
spec.category
spec.tenants
spec.schedule
```

Any other path returns `INVALID_ARGUMENT`. Audience and schedule masks replace whole messages; the result is validated atomically. Inbox updates remain `spec.state` only. Stale versions with `lock=true` return `ABORTED`. Clear is idempotent.

```protobuf
enum NotificationCategory {
  NOTIFICATION_CATEGORY_UNSPECIFIED = 0;
  NOTIFICATION_CATEGORY_INFORMATIONAL = 1;
  NOTIFICATION_CATEGORY_SCHEDULED_MAINTENANCE = 2;
  NOTIFICATION_CATEGORY_INCIDENT = 3;
  NOTIFICATION_CATEGORY_LEGACY = 4;
}

enum NotificationScope {
  NOTIFICATION_SCOPE_UNSPECIFIED = 0;
  NOTIFICATION_SCOPE_TENANT = 1;
  NOTIFICATION_SCOPE_PLATFORM = 2;
  NOTIFICATION_SCOPE_SELECTED_TENANTS = 3;
}

enum NotificationLifecycleState {
  NOTIFICATION_LIFECYCLE_STATE_UNSPECIFIED = 0;
  NOTIFICATION_LIFECYCLE_STATE_SCHEDULED = 1;
  NOTIFICATION_LIFECYCLE_STATE_ACTIVE = 2;
  NOTIFICATION_LIFECYCLE_STATE_ENDED = 3;
  NOTIFICATION_LIFECYCLE_STATE_CLEARED = 4;
}

enum NotificationChangeType {
  NOTIFICATION_CHANGE_TYPE_UNSPECIFIED = 0;
  NOTIFICATION_CHANGE_TYPE_CREATE = 1;
  NOTIFICATION_CHANGE_TYPE_UPDATE = 2;
  NOTIFICATION_CHANGE_TYPE_CLEAR = 3;
}

enum HistoryIncompleteReason {
  HISTORY_INCOMPLETE_REASON_UNSPECIFIED = 0;
  HISTORY_INCOMPLETE_REASON_RECOVERING = 1;
  HISTORY_INCOMPLETE_REASON_RETENTION_GAP = 2;
}

message TenantReference {
  string id = 1;
}

message NotificationSchedule {
  google.protobuf.Timestamp start = 1;
  google.protobuf.Timestamp end = 2;
}

message NotificationStatus {
  google.protobuf.Timestamp clear_time = 1;
  string clear_actor = 2;
  NotificationLifecycleState state = 3;
}

message NotificationsClearRequest {
  string id = 1;
}
message NotificationsClearResponse {
  Notification object = 1;
}
message NotificationsListHistoryRequest {
  optional int32 offset = 1;
  optional int32 limit = 2;
  optional string filter = 3;
  // Default order: event_time DESC, id ASC.
  optional string order = 4;
}
message NotificationsListHistoryResponse {
  int32 size = 1;
  int32 total = 2;
  repeated NotificationHistoryEntry items = 3;
  bool history_complete = 4;
  HistoryIncompleteReason incomplete_reason = 5;
}
message NotificationHistorySnapshot {
  string title = 1;
  string description = 2;
  NotificationCategory category = 3;
  NotificationScope scope = 4;
  repeated TenantReference tenants = 5;
  NotificationSchedule schedule = 6;
}
message NotificationHistoryEntry {
  string id = 1;
  string notification_id = 2;
  int32 version = 3;
  string actor = 4;
  google.protobuf.Timestamp event_time = 5;
  NotificationChangeType change_type = 6;
  NotificationHistorySnapshot result = 7;
  string event_id = 8;
}
```

`NotificationSpec` gains category, schedule, and tenants; `Notification` gains status. History is an action log using `CREATE`, `UPDATE`, and `CLEAR`; each entry stores a focused resulting snapshot—title, description, category, scope, tenants, and schedule—not a before/after diff. The projection stores the next read position per stream partition in the history database and advances it only with the history write or duplicate no-op; it resumes from that checkpoint, not broker auto-commit. If OSAC-983 lacks explicit resume, the transactional outbox is the replay source. `ListHistory` returns `history_complete` and typed `incomplete_reason` on every page and defaults to `event_time DESC, id ASC` before pagination. OSAC-983 retains events for seven days; the projection recovers after 72 hours offline and catches up within 24 hours; the event-stream owner owns these targets. Expired cursors alert operators and either replay from a durable source or record a gap.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Announcement write fails | Transaction rolls back; no event or history row is written | Retry the API request | Previous announcement remains unchanged |
| Event/history projection lags or its cursor expires | Current state remains readable; `history_complete=false` and `incomplete_reason` identify the affected range | Resume from the durable cursor, or alert and replay from a durable source; otherwise record the gap before resuming from the oldest retained event | Admin sees incomplete history, not an empty success |
| Projection crashes after delivery | The event is not checkpointed | Replay from the stored database checkpoint and deduplicate by `event_id` | History remains incomplete until recovery finishes |
| Banner query fails before first load | UI renders no banner | TanStack Query retries | Page content is not blocked |
| Banner refetch fails after first load | Unexpired cached banners are retained; expired entries are removed | Query retries | Unexpired banner remains; expired banner disappears |
| CLI announcement query fails | Command returns nonzero | Retry the command | Other commands remain unaffected |
| Clear is repeated | No second state change or history entry | No action needed | Current cleared object is returned |

### Gotchas

- Do not use the in-flight OSAC-7638 per-user announcement fan-out for these notices.
- Reject `Delete` for announcements; `Clear` retains the master row and history, while `Delete` remains for inbox notifications.
- Do not persist `status.state`; derive it in SQL from `NOW()`, schedule, and clear time.
- Apply server-side ordering before pagination.
- Keep `/announcements` separate from the personal notification drawer.
- Do not expose `spec.tenants` in tenant filters, counts, or pagination.
- Do not advance the projection checkpoint before the history write or duplicate no-op commits.
- Do not silently skip an expired-cursor gap.

## Validation Strategy

Unit tests cover field validation, derived state, audience filtering, ordering, update masks, and clear idempotency. Fulfillment integration tests exercise API authorization, tenant isolation, history projection, and CLI behavior. UI tests validate banner/list rendering, accessibility, polling, and admin workflows. Deployed E2E coverage checks the signed-in banner and `osac get announcements` against a real fulfillment service. The feature graduates only when required automated tests pass with none skipped, manual accessibility passes, legacy behavior remains compatible, and no critical or high findings remain.

## Alternatives

Reusing `Notification` avoids a second API but couples announcement rules to the inbox contract; event-derived history avoids a second write but adds replay and monitoring work.

- **Per-user announcement copies.** Rejected because they conflict with shared visibility, create per-user dismissal state, and complicate audience and schedule changes.
- **Embedded history list.** Rejected because it duplicates event history inside the current object and is harder to query.
- **Reusing `Delete` as clear.** Rejected because clear must retain state and history.

## Tech debt management

None.

## Open questions

### 9.1 Should Tenant Admins keep OSAC-75 announcement management rights, or should OSAC-7058 make announcements cloud-admin-only?

OSAC-75 currently allows Tenant Admins to create and delete simple tenant-scope announcements. OSAC-7058’s PRD excludes tenant-authored notices from this workflow and describes Tenant Admins and Tenant Users as viewers of applicable announcements. The richer announcement lifecycle is therefore designed for Cloud Provider Admins and Cloud Infrastructure Admins only.

Two options are available:

- **Option A — Preserve OSAC-75 behavior.** Tenant Admins can publish, update, and clear announcements for their own tenant. This is backward compatible, but it expands Tenant Admin permissions into the new lifecycle and conflicts with the PRD’s tenant-authored-notices exclusion.
- **Option B — Keep the OSAC-7058 decision.** Tenant Admins only view announcements; Cloud Provider Admins and Cloud Infrastructure Admins manage all rich announcements. This matches the PRD, but it is a compatibility change because Tenant Admins lose their existing OSAC-75 create/delete capability unless legacy simple announcements are kept separately.

- **Owner:** OSAC-Core
- **Impact:** Authorization, compatibility, API permissions, and the admin broadcasts UI

---

## Provenance

Authored: draft @ design 0.12.0 - aa334df, workspace shirelbar80/OSAC-7058 @ a9e7a1f71
Final: revise @ design 0.12.0 - aa334df, workspace shirelbar80/OSAC-7058 @ a9e7a1f71

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.12.0","ai_workflows":"aa334df","source_repo":"a9e7a1f71","source_repo_branch":"shirelbar80/OSAC-7058","commits_behind_main":null,"commits_ahead_main":null,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
