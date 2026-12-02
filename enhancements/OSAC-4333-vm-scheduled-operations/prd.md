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

- **VMaaS only:** Tenants can create, view, update, and cancel recurring Start or Stop schedules for one existing VM. Each schedule identifies one VM and one action; separate Start and Stop schedules may target the same VM.
- **Timezones:** Recurring schedules use minute-resolution cron expressions. Users can specify an IANA timezone (e.g., `America/New_York`), which handles DST shifts automatically (skipping nonexistent times, executing once on repeated times). Use the first occurrence when a local time repeats. Execution timestamps and underlying execution/audit records remain in UTC; schedule definitions retain the selected IANA timezone. Invalid expressions and timezone names are rejected, and users can see the next scheduled occurrence.
- **Scheduled changes:** Each occurrence requests the selected power state; schedules do not continuously enforce a window. Manual VM power changes remain available. A manual change made before a scheduled occurrence does not cancel it. A manual change accepted after an occurrence's scheduled time but before it starts takes precedence: the delayed occurrence is `MISSED`, and the manual state remains until a later scheduled occurrence. For example, a manual Stop at 09:59 does not cancel a 10:00 Start; a manual Stop at 10:00:30 prevents an unstarted 10:00 Start from running.
- **Permissions:** Tenant Users manage their own schedules. Creating or editing a schedule requires the acting user's permission to perform its Start or Stop action, without granting permission to edit unrelated VM settings. Tenant Admins can inspect and cancel any schedule within their tenant without the schedule owner's VM-action permission. An Admin edit requires the Admin's own VM-action permission, regardless of the owner's current permission. Every occurrence checks the schedule owner's current permission for its Start or Stop action. An Admin edit retains the owner and records who changed the schedule; it does not transfer execution authority or grant the owner new permissions. Owners can cancel their schedules even after losing permission to operate the VM.
- **Execution results:** users can view occurrence status and its reason through the UI or API. `PENDING` means an execution attempt or an accepted VM transition is in progress. `SUCCESS` means the requested power state was observed; a VM already in that state is a successful no-op. `FAILED` means an attempted operation could not complete, including permission denial, a deleted target, an update/transition error, or a documented completion timeout. `MISSED` means the occurrence was skipped without an execution attempt, with its reason shown. Tenant Admins can inspect execution status within their tenant. Active push notifications, including UI alerts, and emails are deferred to V2 as a fast follow; V1 is not blocked on OSAC-75.
- **Missed or failed occurrences:** an occurrence may begin execution only during its scheduled UTC minute. If it has not started before the next UTC minute begins, record `MISSED` with an expired-deadline reason. After downtime, expired occurrences are recorded as `MISSED` and are not replayed. The deadline governs starting an attempt, not completion of an accepted VM transition, which can remain `PENDING` afterward. Record attempted operations that cannot complete as `FAILED`. Both outcomes leave future occurrences enabled; V1 does not automatically retry failed occurrences or replay missed ones.
- **Conflicts and ordering:** If both Start and Stop are due for one VM in the same scheduled UTC minute, every occurrence due for that VM in that minute is skipped and reported as `MISSED` with a conflict reason. For example, one 10:00 Start and one 10:00 Stop are both `MISSED`; two 10:00 Starts and one 10:00 Stop are all `MISSED`. Conflicts are checked when occurrences are due, so overlapping schedules may be created. Adjacent-minute actions are allowed: a 10:00 Start and 10:01 Stop are not a same-minute conflict. An unstarted 10:00 occurrence is `MISSED` when 10:01 begins. A delayed occurrence must not override a newer scheduled or manual power-state change. If a 10:00 Start is still `PENDING` when the 10:01 Stop is due, the Stop proceeds; the Start is `FAILED` as superseded if its requested state has not been observed. A Start already recorded as `SUCCESS` remains successful.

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

### Tenant User

- As a Tenant User, I want to create, update, view, and cancel cron schedules in my chosen IANA timezone for Start or Stop of one existing VM I am allowed to operate, so that planned usage stays aligned with local time across DST changes.
- As a Tenant User, I want to see successful, failed, and missed occurrences in the UI or API, so that I can investigate when a scheduled change does not complete.

### Tenant Admin

- As a Tenant Admin, I want the same scheduling capabilities for VMs I am allowed to operate and the ability to inspect, edit, or cancel Tenant User schedules within my tenant, so that I can enforce tenant policy and manage operational problems.

## Dependencies

- **[Technical design — OSAC-4337](https://redhat.atlassian.net/browse/OSAC-4337):** the design must specify a reusable scheduling contract that satisfies the user-visible authorization, ordering, and status rules above, including how to recognize a power-only update without granting permission to edit unrelated VM settings.
- UX and UI must be delivered through the bootstrap UX/UI Design gates. Completion requires the PRD and technical Design to be merged.

---

## Provenance

Authored: commit @ prd 0.11.3 - d9d66a5, workspace main @ 0fe0e4595 (15 behind origin/main)
Final: respond @ prd 0.11.3 - d9d66a5, workspace main @ 4d968ec85

> Context changed between commit and respond.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.3","ai_workflows":"d9d66a5","source_repo":"4d968ec85","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["commit","respond","revise","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":true} -->
