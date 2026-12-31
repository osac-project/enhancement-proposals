# Testplan — OSAC-7058

## Overview

- **Feature:** OSAC-7058 — Global Maintenance Banners and Service Announcements for Tenants
- **Total test cases:** 35
- **Requirements covered:** 8 of 8
- **Interface changes covered:** 9 of 9

The PRD does not assign formal requirement IDs. This plan uses the derived IDs from the design document. History assertions wait for a projection checkpoint barrier that covers all writes under test, then use bounded polling only where useful; history pages assert `history_complete` and `incomplete_reason`.

- **AR-1:** Manage announcements
- **AR-2:** Lifecycle filters
- **AR-3:** Read-only history
- **TR-1:** Signed-in UI visibility
- **TR-2:** On-demand CLI list
- **TR-3:** Automation safety
- **TR-4:** Presentation contract
- **TR-5:** Shared visibility

## Execution Grounding

| Boundary | Tier / owner | Cases | Suite and command | Prerequisites |
|---|---|---|---|---|
| API, DAO, and history projection | Component integration (server/database) / DEV | TC-AR1-01–07, TC-AR2-01–04, TC-AR3-01–09 | `fulfillment-service/internal/servers`; `ginkgo run --timeout 10m internal/servers` | Real PostgreSQL; in-process server; mocked transport; real projection consumer |
| Deployed API and CLI | Component integration / DEV | TC-AR1-01–07, TC-AR2-01–04, TC-AR3-01–09, TC-TR2-01–03, TC-TR3-01–02 | `fulfillment-service/it`; `make -C ../osac-installer test PLATFORM=<authorized-remote> PROFILE=dev NS=osac SUITE=fulfillment` | Authorized remote cluster; real Fulfillment, PostgreSQL, CLI, and Events |
| Shared UI | Component integration / DEV | TC-TR1-01–04, TC-TR4-01–03, TC-TR5-01–03 | `osac-ui/apps/app-frontend`; `pnpm --filter @osac/app-frontend run test` | Mock Connect transport; real React components |
| Live browser accessibility | Manual / QE | TC-TR4-03 | `osac-ui/apps/playwright`; `pnpm playwright` | Real browser, deployed UI, and documented screen-reader procedure |

---

## Test Cases

### AR-1: Manage announcements

#### TC-AR1-01: Create a platform-wide announcement

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-9, IC-1, IC-4 | critical | automated |

##### Preconditions

- A cloud-provider-admin is signed in.
- No announcement named `platform-incident-01` exists.

##### Steps

1. Call `Notifications.Create` with kind `ANNOUNCEMENT`, category `INCIDENT`, scope `PLATFORM`, title `Network incident`, description `API latency is elevated.`, and a two-hour effective window starting now.
2. Read the announcement through `Notifications.List`.
3. Poll `Notifications.ListHistory` every 250 ms for up to 5 seconds until one `CREATE` entry appears.

##### Expected Results

- The create response returns a single master `Notification` object.
- `spec.category` is `INCIDENT`.
- `status.state` is `ACTIVE`.
- The object is stored once under `metadata.tenant = osac-system`, creates no `shared` row, and has no recipient ID.
- History contains one `CREATE` entry with the actor, event time, and the created snapshot.

---

#### TC-AR1-02: Create a selected-tenant announcement

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-9, IC-1 | critical | automated |

##### Preconditions

- Tenants `tenant-a` and `tenant-b` exist.
- A cloud-provider-admin is signed in.
- Tenant users in `tenant-a` and `tenant-b` are available.

##### Steps

1. Create an announcement with scope `SELECTED_TENANTS`, category `SCHEDULED_MAINTENANCE`, and audience `[tenant-a]`.
2. Set the effective start in the future and no end time.
3. List the announcement as the cloud-provider-admin before the start time.
4. List active announcements as the tenant users in `tenant-a` and `tenant-b` before the start time.
5. Advance the test clock to the effective start.
6. List active announcements as both tenant users again.

##### Expected Results

- The admin response includes the announcement with state `SCHEDULED`.
- `spec.tenants` contains only `tenant-a`.
- The master row is stored once under `metadata.tenant = osac-system` and has no recipient ID.
- Before the start time, both tenant active lists exclude the announcement.
- After the start time, `tenant-a` sees the announcement and its response omits the selected-tenant list.
- `tenant-b` never sees the announcement.

---

#### TC-AR1-03: Update an announcement

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-7 | critical | automated |

##### Steps

1. Create an active `INFORMATIONAL` announcement.
2. Call `Notifications.Update` with masks for category, title, description, and schedule.
3. Change the category to `SCHEDULED_MAINTENANCE`, move the start time one hour later, and update the text.
4. Attempt the same update with `spec.severity` and `metadata.name` in the mask.
5. Read the current object, then poll history every 250 ms for up to 5 seconds until the `UPDATE` entry appears.

##### Expected Results

- The valid update response returns `metadata.version` increased by one.
- Only the allowlisted masked fields changed.
- The disallowed mask request returns `INVALID_ARGUMENT`.
- `status.state` is derived from the new schedule.
- History contains an `UPDATE` entry with the actor, event time, and the updated snapshot.

---

#### TC-AR1-04: Clear an active announcement

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-7 | critical | automated |

##### Preconditions

- An active announcement exists.

##### Steps

1. Call `Notifications.Clear` as cloud-provider-admin.
2. List active announcements as a tenant user.
3. Poll history as cloud-provider-admin every 250 ms for up to 5 seconds until one `CLEAR` entry appears.
4. Call `Notifications.Clear` again as an idempotency retry.
5. Publish a test-only marker event after the retry in the same ordered stream.
6. Wait for the projection checkpoint to pass the marker.
7. Query history by notification ID.

##### Expected Results

- The first response returns `status.state = CLEARED`, with `clear_time` and `clear_actor` populated.
- The master row remains present and is not archived or deleted.
- New tenant reads exclude the announcement.
- History contains exactly one `CLEAR` entry.
- The repeated clear returns the existing object and creates no second history entry.
- The projection checkpoint passes the marker without depending on a second clear event.

---

#### TC-AR1-05: Reject announcement Delete

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

##### Preconditions

- An active announcement exists.
- A personal inbox notification exists for the signed-in tenant user.

##### Steps

1. Call `Notifications.Delete` on the announcement as cloud-provider-admin.
2. Call `Notifications.Delete` on the personal inbox notification as its recipient.
3. Read the announcement and history as cloud-provider-admin.

##### Expected Results

- The announcement request returns `FAILED_PRECONDITION`.
- The master row and history remain available.
- The inbox request succeeds and removes only the personal notification.
- The rejected announcement `Delete` does not create a history entry.

---

#### TC-AR1-06: Manage announcements in the admin broadcasts UI

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-3, IC-7 | high | automated |

##### Preconditions

- A cloud-provider-admin is signed in to the admin broadcasts UI.
- An active announcement exists.

##### Steps

1. Edit the announcement category, title, description, and schedule in the UI.
2. Save the change.
3. Clear the announcement from the UI.
4. Filter the list by `Cleared`.
5. Open the announcement history.

##### Expected Results

- The edited values are saved and visible.
- The cleared announcement disappears from the active tenant list.
- The `Cleared` filter shows the announcement.
- History contains the `UPDATE` and `CLEAR` entries.

---

#### TC-AR1-07: Reject tenant audience filters

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | critical | automated |

##### Preconditions

- Tenants A and B exist.
- An active selected-tenant announcement targets both A and B.
- A tenant user in tenant A and a cloud-provider-admin are available.

##### Steps

1. As tenant A, call `Notifications.List` with a filter that references `spec.tenants`.
2. As tenant A, request the count and first page without the forbidden filter.
3. As cloud-provider-admin, repeat the audience-based filter.

##### Expected Results

- The tenant request returns `INVALID_ARGUMENT`.
- The tenant response and count do not reveal tenant B.
- The admin audience-based filter succeeds.

---

### AR-2: Lifecycle filters

#### TC-AR2-01: Filter scheduled announcements

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-7 | high | automated |

##### Preconditions

- One announcement starts in one hour.
- One announcement is active now.

##### Steps

1. List announcements with the scheduled-state filter.

##### Expected Results

- The response contains only the future announcement.
- Its derived state is `SCHEDULED`.
- The active announcement is absent.

---

#### TC-AR2-02: Filter active announcements

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-7 | critical | automated |

##### Preconditions

- One announcement is active, one is scheduled, one has ended, and one is cleared.

##### Steps

1. List announcements with the active-state filter.

##### Expected Results

- Only the announcement whose effective window contains the current server time is returned.
- Scheduled, ended, and cleared announcements are absent.

---

#### TC-AR2-03: Filter ended announcements

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-7 | high | automated |

##### Preconditions

- One announcement has an end time in the past and was not cleared.

##### Steps

1. List announcements with the ended-state filter.

##### Expected Results

- The past announcement is returned with state `ENDED`.
- An active announcement is absent.
- The ended announcement remains readable by the administrator.

---

#### TC-AR2-04: Filter cleared announcements

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-7 | high | automated |

##### Preconditions

- One announcement was manually cleared.
- One announcement ended automatically.

##### Steps

1. List announcements with the cleared-state filter.

##### Expected Results

- Only the manually cleared announcement is returned.
- The automatically ended announcement is absent.
- The cleared response includes `clear_time` and `clear_actor`.

---

### AR-3: Read-only history

#### TC-AR3-01: Record creation history

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-8 | critical | automated |

##### Preconditions

- No announcement with the test name exists.

##### Steps

1. Create an announcement.
2. Poll `Notifications.ListHistory` filtered by notification ID every 250 ms for up to 5 seconds until one `CREATE` entry appears.

##### Expected Results

- History returns one `CREATE` entry.
- The entry contains the actor, event timestamp, notification ID, and the created snapshot.
- No direct write to the history table is exposed through the public API.

---

#### TC-AR3-02: Record update history

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-8 | high | automated |

##### Preconditions

- An announcement exists with version 1.

##### Steps

1. Update the title and schedule.
2. Poll history by notification ID every 250 ms for up to 5 seconds until the `CREATE` and `UPDATE` entries appear.

##### Expected Results

- History contains `CREATE` and `UPDATE` entries in event-time order.
- The `UPDATE` entry has version 2 and a focused `NotificationHistorySnapshot`.
- Each snapshot stores title, description, category, scope, tenants, and schedule; the plan does not compare before/after snapshots.

---

#### TC-AR3-03: Record clear history

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-8 | high | automated |

##### Preconditions

- An active announcement exists.

##### Steps

1. Clear the announcement.
2. Poll history by notification ID every 250 ms for up to 5 seconds until the `CLEAR` entry appears.

##### Expected Results

- History contains a `CLEAR` entry with the clear actor and clear time.
- The current object remains available to administrators with state `CLEARED`.
- The history entry is read-only and cannot be modified through any public method.

---

#### TC-AR3-04: Restrict history to cloud-provider-admin

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-8 | high | automated |

##### Preconditions

- A cloud-provider-admin and a tenant user are available.
- At least one announcement history entry exists.

##### Steps

1. Query `Notifications.ListHistory` as cloud-provider-admin.
2. Query the same method as tenant user.

##### Expected Results

- The cloud-provider-admin receives the history page.
- The tenant user receives `PERMISSION_DENIED`.
- The tenant user can still list active applicable announcements.

---

#### TC-AR3-05: Deduplicate a redelivered Clear event

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-8 | high | automated |

##### Preconditions

- An announcement has been cleared once.
- The event projection can redeliver the original `CLEAR` event with the same `event_id`.

##### Steps

1. Redeliver the original `CLEAR` event with the same `event_id`.
2. Wait for the projection checkpoint to pass the redelivery.
3. Query history by notification ID.

##### Expected Results

- History contains exactly one `CLEAR` entry.
- The redelivered event creates no duplicate row.
- The checkpoint advances only after the duplicate no-op commits.

---

#### TC-AR3-06: Report incomplete history

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

##### Preconditions

- A history projection is deliberately behind.
- A non-empty history page and an empty history page are available.

##### Steps

1. Query the non-empty history page.
2. Query the empty history page.
3. Allow the projection to catch up.
4. Query the same range again.

##### Expected Results

- Both initial responses return `history_complete=false` and `incomplete_reason=HISTORY_INCOMPLETE_REASON_RECOVERING`.
- After catch-up, `history_complete=true` and `incomplete_reason=HISTORY_INCOMPLETE_REASON_UNSPECIFIED`.
- Empty results are distinguishable from incomplete history.

---

#### TC-AR3-07: Recover an expired cursor

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-8 | high | automated |

##### Preconditions

- The saved projection cursor is older than the retained event window.
- A durable recovery source or gap-recording mechanism is available.

##### Steps

1. Expire the saved cursor.
2. Attempt to resume the projection.
3. Query history during and after recovery.

##### Expected Results

- The retained event window is at least seven days.
- Recovery after 72 hours offline catches up within 24 hours at the documented peak rate.
- An expired-cursor alert is emitted.
- Recovery either replays from the durable source or records a durable gap.
- History remains marked incomplete until recovery completes.
- The projection never silently skips the missing range.

---

#### TC-AR3-08: Audience size does not multiply history rows

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-8 | high | automated |

##### Preconditions

- Five tenants exist.
- A cloud-provider-admin is signed in.
- No announcement named `audience-history-01` exists.

##### Steps

1. Create one announcement that targets all five tenants.
2. Wait for the projection checkpoint to pass the create event.
3. Query `Notifications.ListHistory` filtered by notification ID.
4. Count current-state rows for that notification ID.

##### Expected Results

- One master `Notification` row exists.
- History contains exactly one `CREATE` entry.
- No per-tenant history rows are created.
- `spec.tenants` contains five stable tenant IDs.
- `history_complete=true` after the projection catches up.

---

#### TC-AR3-09: Apply default and explicit history ordering

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

##### Preconditions

- One announcement has three history entries with the same `event_time` and different IDs.
- The page size is small enough to split those entries across pages.

##### Steps

1. Query `Notifications.ListHistory` without `order`.
2. Query with `order = event_time DESC, id ASC`.
3. Query with an explicit override such as `event_time ASC, id DESC`.
4. Repeat each query across pagination.

##### Expected Results

- The default and explicit default-equivalent queries return newest `event_time` first and ascending ID for ties.
- The explicit override returns the requested order.
- Ordering remains stable across pages.
- Page boundaries do not reorder results.

---

### TR-1: Signed-in UI visibility

#### TC-TR1-01: Show the highest-priority active announcement in the global banner

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | critical | automated |

##### Preconditions

- Two active announcements apply to the current tenant:
  - `INFORMATIONAL` started one hour ago.
  - `INCIDENT` started five minutes ago.

##### Steps

1. Sign in as a tenant user.
2. Open a tenant page.
3. Inspect the global banner.
4. Select the link to the active-announcement list.

##### Expected Results

- The banner shows only the `INCIDENT` announcement.
- The banner is non-dismissible and does not move keyboard focus.
- The banner link navigates to `/announcements`.
- `/announcements` shows both active announcements in the server-provided order.

---

#### TC-TR1-02: Show only active applicable announcements in the list

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | high | automated |

##### Preconditions

- One platform announcement, one announcement targeting the current tenant, one announcement targeting another tenant, and one cleared announcement exist.

##### Steps

1. Sign in as a tenant user in the current tenant.
2. Open `/announcements`.

##### Expected Results

- The page shows the platform announcement and the current-tenant announcement.
- The other-tenant announcement is absent.
- The cleared announcement is absent.
- The list heading identifies the number of active applicable announcements.

---

#### TC-TR1-03: Preserve tenant isolation in the UI

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | high | automated |

##### Preconditions

- Tenant A and tenant B exist.
- An announcement targets only tenant A.

##### Steps

1. Sign in as a tenant user in tenant A.
2. Open `/announcements`.
3. Sign in as a tenant user in tenant B.
4. Open `/announcements`.

##### Expected Results

- Tenant A sees the targeted announcement.
- Tenant B does not see it.
- Neither response includes the selected-tenant ID array.

---

#### TC-TR1-04: Remove an expired cached banner while refetches fail

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | medium | automated |

##### Preconditions

- The UI has cached an active announcement with a known end time.
- The announcement’s end time is in the near future.
- The banner refetch request can be forced to fail.

##### Steps

1. Open a tenant page while the announcement is active.
2. Prime the banner cache.
3. Force the banner refetch to fail and keep the failure active.
4. Advance the test clock past the announcement’s end time.
5. Verify that a failed refetch occurred.
6. Inspect the global banner.

##### Expected Results

- The expired announcement is removed from the cached banner.
- The page content remains usable.
- The UI continues retrying the banner query.
- A failed refetch is observed before the cache-expiry assertion.
- No expired announcement remains visible solely because refetches are failing.

---

### TR-2: On-demand CLI list

#### TC-TR2-01: List active announcements by default

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | automated |

##### Preconditions

- The CLI is signed in to tenant A.
- One active platform announcement and one future announcement exist.

##### Steps

1. Run `osac get announcements`.

##### Expected Results

- The command exits with status 0.
- The table output contains the active platform announcement.
- The future announcement is absent.
- No announcement request is made by any other command in this test.

---

#### TC-TR2-02: Restrict tenant CLI state filters

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Preconditions

- Scheduled, active, ended, and cleared announcements exist.
- The CLI is signed in as a tenant user.

##### Steps

1. Run `osac get announcements`.
2. Run `osac get announcements --state active`.
3. Run `osac get announcements --state scheduled`.
4. Run `osac get announcements --state ended`.
5. Run `osac get announcements --state cleared`.

##### Expected Results

- The default and active commands return only active, applicable announcements.
- The scheduled, ended, and cleared commands return `PERMISSION_DENIED` or are rejected by the CLI.
- No non-active announcement is exposed to the tenant user.

---

#### TC-TR2-03: Support table, JSON, and YAML output

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Preconditions

- One active announcement exists.

##### Steps

1. Run `osac get announcements --output table`.
2. Run `osac get announcements --output json`.
3. Run `osac get announcements --output yaml`.

##### Expected Results

- The table output contains category, title, message, and UTC dates.
- The JSON output parses as an object or array containing the same announcement ID.
- The YAML output parses to the same fields.
- All three commands exit with status 0.

---

### TR-3: Automation safety

#### TC-TR3-01: Keep ordinary CLI command output unchanged

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | automated |

##### Preconditions

- No announcements exist.
- A tenant user is signed in to the CLI.

##### Steps

1. Run an existing command such as `osac get clusters`.
2. Create an active announcement that applies to the tenant.
3. Run the same command again without changing cluster state.
4. Compare stdout, stderr, and exit status.

##### Expected Results

- The two runs produce identical stdout for the same cluster state.
- Neither run writes announcement text to stderr.
- Both commands exit with the same status.
- Neither run calls `Notifications.List` for announcements.

---

#### TC-TR3-02: Do not fetch announcements automatically

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | medium | automated |

##### Preconditions

- A transport spy records `Notifications.List` calls.
- An active announcement exists.

##### Steps

1. Run `osac get clusters`.

##### Expected Results

- The command completes normally.
- The transport spy records no announcement list request.
- No announcement text appears in the command output.

---

### TR-4: Presentation contract

#### TC-TR4-01: Order announcements deterministically

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-5, IC-6 | high | automated |

##### Preconditions

- Five announcements are active:
  - informational with the oldest start,
  - scheduled maintenance,
  - incident,
  - informational with the newest start,
  - two informational announcements with the same effective start and different IDs.

##### Steps

1. Request the active announcement list from the API.
2. Run `osac get announcements`.
3. Open `/announcements`.

##### Expected Results

- The order is Incident, Scheduled maintenance, newest informational, then older informational.
- The two same-start informational announcements appear in ascending ID order.
- Ties within a category use newest effective start first.
- The final tie-breaker is ascending ID.
- All three surfaces show the same first item.

---

#### TC-TR4-02: Render plain Unicode and UTC dates

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5, IC-6 | medium | automated |

##### Preconditions

- An active announcement contains Unicode text and a start time of `2026-12-27 14:05 UTC`.

##### Steps

1. Open `/announcements`.
2. Run `osac get announcements --output json`.

##### Expected Results

- Both surfaces render the Unicode text exactly as stored.
- Neither surface interprets Markdown or HTML.
- Dates are displayed as `2026-12-27 14:05 UTC`.
- The JSON timestamp remains the original protobuf timestamp value.

---

#### TC-TR4-03: Verify banner accessibility

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | medium | manual |

##### Preconditions

- An active incident announcement exists.

##### Steps

1. Open a tenant page with a screen reader.
2. Navigate by keyboard from the masthead into the page content.
3. Trigger a banner refresh with a new active announcement.

##### Expected Results

- The banner is announced politely without stealing keyboard focus.
- The banner has an accessible name and status text.
- Keyboard focus remains in the main page content.
- The new announcement is announced after the refresh.

---

### TR-5: Shared visibility

#### TC-TR5-01: Show the same announcement to every user in the audience

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-6 | high | automated |

##### Preconditions

- Two tenant users belong to tenant A.
- One active platform announcement exists.

##### Steps

1. Sign in as the first tenant user and open `/announcements`.
2. Sign in as the second tenant user and open `/announcements`.

##### Expected Results

- Both users see the same announcement ID, category, title, body, and dates.
- Neither response contains a per-user read or dismissal state.
- The announcement is stored as one master row.

---

#### TC-TR5-02: Hide a cleared announcement for every user

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-6 | critical | automated |

##### Preconditions

- Two tenant users belong to tenant A.
- One active announcement applies to tenant A.

##### Steps

1. Open `/announcements` as both users.
2. Clear the announcement as cloud-provider-admin.
3. Refresh `/announcements` as both users.

##### Expected Results

- Before clear, both users see the announcement.
- After refresh, neither user sees it.
- The administrator can still query the cleared object and its history.

---

#### TC-TR5-03: Do not expose per-user dismissal

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | medium | automated |

##### Preconditions

- An active informational announcement exists.

##### Steps

1. Open `/announcements` as a tenant user.
2. Inspect the banner and active-list controls.

##### Expected Results

- Neither surface offers a per-user dismiss action.
- The announcement remains visible after navigation and refresh.
- No per-user preference row is created.

---

## Gaps

### Requirement Coverage Gaps

All PRD-derived requirements have test cases.

### Interface Change Coverage Gaps

All interface changes are exercised by test cases.

## Graduation Criteria

The feature graduates only when:

- all required automated API, CLI, UI, and projection tests pass with none skipped;
- the manual accessibility checklist passes;
- legacy inbox and announcement behavior remains compatible;
- there are no unresolved critical or high findings.

---

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 35 |
| Critical | 11 |
| High | 19 |
| Medium | 5 |
| Low | 0 |
| Automated | 34 |
| Manual | 1 |
| Requirements with test cases | 8 / 8 |
| Interface changes with test cases | 9 / 9 |
