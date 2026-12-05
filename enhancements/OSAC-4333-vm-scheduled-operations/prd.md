# VM Power Management Scheduling

| Field | Value |
|---|---|
| Author(s) | Eran Cohen, with AI assistance |
| Jira | [OSAC-4333](https://redhat.atlassian.net/browse/OSAC-4333) |
| Date | 2026-12-02 |

## Problem Statement

OSAC lets tenants start and stop existing VMs manually, but provides no built-in scheduling for those changes. Tenant teams need VMs for known windows such as business hours, batch jobs, and demos. Manual operations lead to missed starts, VMs left running after hours, and repeated operational work. Scheduling power-state changes lets teams plan VM availability without relying on someone remembering each operation.

Scheduling has no service charge. Resource metering and billing follow the usual OSAC policies, as for equivalent manual operations.

## In Scope

- **VMaaS:** Recurring minute-resolution cron Start or Stop schedules for one existing VM per schedule, managed through the UI or API.
- **Local time:** User-selected IANA timezones, with the next occurrence visible and occurrence/audit times recorded in UTC.
- **Access and outcomes:** Tenant-scoped schedule management with Start/Stop-specific permission checks and visible occurrence status and reasons. Manual VM power changes remain available.

## Out of Scope

- VM creation and deletion.
- Resizing, changing instance types, and scaling of any kind, including time-based and usage-based scaling.
- Project, tag, owner/user, or other dynamic target selectors; bulk or multi-VM schedules.
- Scheduled VM changes other than Start or Stop, including Pause, Resume, Restart, arbitrary API execution, and user-defined update payloads.
- Scheduling for clusters, bare metal, or other services.
- Rate-based and one-time schedules, and continuous enforcement of power-state windows.
- Configurable retries and catch-up execution.
- Active push notifications, UI alerts, and email notifications; these are deferred to V2. Viewing execution status in the UI/API remains in V1.
- Changes to Cloud Provider Admin or Cloud Infrastructure Admin capabilities.

## User Stories

### Tenant User / Tenant Admin

- As a Tenant User or Tenant Admin, I want to create, view, update, and cancel recurring Start or Stop schedules for one VM I am allowed to operate, so that planned usage stays aligned with local time across DST changes.
  - Each schedule selects one existing VM and one action; separate Start and Stop schedules may target the same VM. Users enter a minute-resolution cron expression and an IANA timezone such as `America/New_York`. Invalid expressions or timezone names are rejected, and the next occurrence is visible.
  - Nonexistent local times are skipped. A repeated local time executes once, at its first occurrence. Schedule definitions retain the chosen timezone; occurrence timestamps and execution/audit records use UTC.
  - Tenant Users manage their own schedules. Creating or editing requires the acting user's permission for the selected Start or Stop action, without granting permission to edit unrelated VM settings. An owner can cancel a schedule after losing permission to operate the VM.
- As a Tenant User or Tenant Admin, I want scheduled power changes to respect manual changes and other schedules, so that a delayed action cannot undo later accepted intent.
  - Each occurrence requests its selected power state once; schedules do not continuously enforce a window. A manual power change before an occurrence does not cancel it: a manual Stop at 09:59 leaves a 10:00 Start eligible. If a manual Stop is accepted at 10:00:30 before that Start begins, the Start is `MISSED`; the manual state remains until a later scheduled occurrence.
  - If both Start and Stop are due for one VM in the same scheduled UTC minute, every occurrence in that minute is `MISSED` with a conflict reason. One 10:00 Start plus one 10:00 Stop are both `MISSED`; two Starts plus one Stop are all `MISSED`. Conflicts are checked when due, so overlapping schedules may be created.
  - Adjacent-minute actions are allowed. A 10:00 Start and 10:01 Stop are not a same-minute conflict. An unstarted 10:00 occurrence is `MISSED` when 10:01 begins. If both Start and Stop are due at 10:01, all 10:01 occurrences are `MISSED`, even while a 10:00 Start is `PENDING`.
  - If a 10:01 Stop is the only action due that minute and its change is accepted while a 10:00 Start is `PENDING`, the Stop proceeds; the Start is `FAILED` as superseded if its requested state was not observed. A denied or otherwise unaccepted Stop does not supersede the Start, which keeps its own status. A Start already recorded as `SUCCESS` remains successful. A delayed occurrence must not override a newer accepted scheduled or manual power-state change.
- As a Tenant User or Tenant Admin, I want to see each occurrence's status and reason in the UI or API, so that I can investigate a change that did not complete.
  - `PENDING` means an attempt or accepted VM transition is in progress. `SUCCESS` means the requested power state was observed; a VM already in that state is a successful no-op.
  - `FAILED` means an attempted operation could not complete, including permission denial, a deleted VM, update/transition error, supersession before the requested state was observed, or a documented completion timeout. `MISSED` means the occurrence was skipped without an attempt, with its reason shown.
  - An occurrence may begin only during its scheduled UTC minute. One not started before the next minute is `MISSED`, including after downtime, and is not replayed. An accepted transition may remain `PENDING` beyond that start deadline. Failed occurrences are not automatically retried; future occurrences remain enabled.

### Tenant Admin

- As a Tenant Admin, I want to inspect and cancel any schedule in my tenant, and edit one when I can perform its VM action, so that I can enforce tenant policy and manage operational problems.
  - An Admin may inspect and cancel a tenant schedule without the schedule owner's VM-action permission. Editing requires the Admin's own permission for its Start or Stop action, regardless of the owner's current permission.
  - Editing retains the schedule owner and records who changed it; it does not transfer execution authority or grant the owner new permissions. Each occurrence checks the owner's current permission for its Start or Stop action. An Admin may inspect occurrence status within the tenant.

## Dependencies

- **[Technical design — OSAC-4337](https://redhat.atlassian.net/browse/OSAC-4337):** the design must specify a reusable scheduling contract that satisfies the user-visible authorization, ordering, and status rules above, including how to recognize a power-only update without granting permission to edit unrelated VM settings.
- UX and UI must be delivered through the bootstrap UX/UI Design gates. Completion requires the PRD and technical Design to be merged.

---

## Provenance

Authored: commit @ prd 0.11.3 - d9d66a5, workspace main @ 0fe0e4595 (15 behind origin/main)
Final: respond @ prd 0.11.3 - d9d66a5, workspace main @ 4d968ec85

> Context changed between commit and respond.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.3","ai_workflows":"d9d66a5","source_repo":"4d968ec85","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["commit","respond","revise","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":true} -->
