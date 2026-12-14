# OSAC Scheduled Operations

| Field | Value |
| --- | --- |
| Author(s) | Noam Nakash |
| Jira | [OSAC-4333](https://redhat.atlassian.net/browse/OSAC-4333) |
| Date | 2026-12-14 |

## Problem Statement

Tenants can perform OSAC resource actions manually and check their outcomes afterward. Today, OSAC has no built-in workflow for recurring actions. For VM power changes, a missed manual Start can leave a VM unavailable when needed, and a missed Stop can leave it running longer than intended. Tenants need one scheduling workflow for explicitly supported actions across OSAC services.

## In Scope

OSAC introduces one tenant-facing `ScheduledOperation` resource for recurring actions across services. Each schedule targets one existing resource and one explicitly supported action. Schedule management, authorization, and run reporting follow the same model across integrations.

The first end-to-end workflow in 0.7 lets a tenant schedule recurring Start or Stop on an existing VM and see the outcome. The UI, CLI, and API expose this same workflow. Tenant-wide discovery lets admins oversee schedules, and existing OSAC events provide earlier outcomes. Scheduling has no separate charge. Normal resource metering and billing continue.

## Out of Scope

- Schedule suspension and resumption, one-time and rate-based schedules, and continuous enforcement of VM power windows.
- Automatic retries, catch-up runs, active notifications, and a dedicated run-history API or screen.
- VM Pause, other VM actions, non-VM actions, dynamic selectors, and bulk or multi-target schedules.
- A separate cross-service scheduling console, catalog-based scheduling, arbitrary API calls, user-defined patches, and tenant-supplied commands, images, or jobs.

## User Stories

### Tenant User / Tenant Admin

- As a Tenant User or Tenant Admin, I want to manage recurring schedules for supported actions on my OSAC resources within my permissions so that I can automate routine power changes.

  - Authorized tenants can list, create, edit, and delete schedules through the UI, CLI, and API. Deleting a schedule stops future runs and preserves the target resource. [Clarify: R1.Q1] [Clarify: R1.Q2]
  - A schedule uses minute-resolution cron and an IANA time zone. OSAC rejects invalid schedules, missing targets at creation, and unsupported target and action combinations.
  - OSAC enforces tenant isolation when users manage schedules and when schedules run. It checks the owner's permission to perform the action on the target before each run. Cross-tenant access is denied. If the owner's permission is revoked or the target is deleted, the scheduled action does not run and the outcome includes a reason. Creating a schedule grants no additional permissions on the target. To edit a schedule, the editor needs permission to edit it and permission to perform the resulting action on its target. The target is fixed at creation.

- As a Tenant User or Tenant Admin, I want to see the latest run on a schedule so that I can tell whether the scheduled action completed.

  - The UI, CLI, and API show the latest run. A schedule that has yet to run has no run result. Users can see `PENDING`, `SUCCESS`, `FAILED`, or `MISSED`, with relevant UTC timestamps and a reason where applicable. [Clarify: R1.Q1] [Clarify: R1.Q2]
  - If a clock moves from 01:59 to 03:00, a 02:30 occurrence is recorded as `MISSED` with a daylight-saving reason. If the clock repeats 01:30, a schedule for 01:30 runs once at the first occurrence. [Clarify: R1.Q3]

- As a Tenant User or Tenant Admin, I want to look up earlier run outcomes in OSAC events so that I can investigate failures and missed runs after the schedule shows a newer result.

  - After a second run, the schedule shows the newer result and the earlier outcome is available as an event associated with the schedule. Events include relevant UTC timestamps and a reason where applicable.

### Tenant Admin

- As a Tenant Admin, I want a tenant-wide schedule list so that I can find schedules across my tenant. [Clarify: R1.Q1]
- As a Tenant Admin, I want to inspect and delete tenant schedules and edit them when authorized so that I can manage recurring operations for the tenant. An admin edit preserves the original owner's execution authority.

### Tenant User / Tenant Admin — First integration in 0.7

- As a Tenant User or Tenant Admin, I want to schedule recurring Start or Stop for an existing VM so that I can automate routine power changes.

  - The existing VM UI provides schedule management and latest-run status for that VM. The CLI and API support the same VM scheduling workflow. Tenant admins also have a tenant-wide schedule list. [Clarify: R1.Q1] [Clarify: R1.Q2]
  - A scheduled Start or Stop reports `SUCCESS` only after the VM reaches the requested power state. For example, an accepted Start request followed by a VM that is still stopped has yet to meet the success condition. If the completion timeout expires before the VM reaches the requested state, the run reports `FAILED` and identifies the expected state in the reason. The timeout duration is TBD in the technical design. [Clarify: R1.Q4] [OSAC-4337](https://redhat.atlassian.net/browse/OSAC-4337)
  - Manual Start and Stop remain available. For example, if a scheduled Stop is delayed and the tenant subsequently starts the VM, the older Stop cannot override that newer change. The same rule applies to a newer accepted scheduled power change. When a newer accepted power change prevents the older occurrence from starting, the older occurrence reports `MISSED`. If the newer change supersedes an already-started run before OSAC observes the requested state, the older run reports `FAILED`. The latest-run view, when showing that run, and the OSAC event both report that a newer power change superseded it.
  - Only occurrences authorized at run time count toward same-minute conflicts. If the Stop owner's permission has been revoked, the Stop reports `FAILED` with a permission reason and an authorized Start remains eligible. When authorized opposite actions are due for the same VM in the same UTC minute, all conflicting occurrences report `MISSED`. For example, if two authorized Starts and one authorized Stop are due, all three report `MISSED`.

## Dependencies

- VMaaS supplies the first supported actions and the existing VM UI workflows. The scheduling model is shared across supported actions so another OSAC service can use the same schedule lifecycle, authorization, and status semantics.
- OSAC events provide historical outcomes. Active notifications work tracked under OSAC-75 is outside the 0.7 dependency chain.
- The technical design and the UX and UI reviews cover the agreed 0.7 workflows. The technical design follows PRD approval. [Technical design](https://redhat.atlassian.net/browse/OSAC-4337) · [UX specification](https://redhat.atlassian.net/browse/OSAC-4338) · [UI design](https://redhat.atlassian.net/browse/OSAC-4339)

---

## Provenance

Authored: respond @ prd 0.13.0 - 88d2544, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Phases: draft, draft, draft, respond, respond, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"774d329a5","source_repo_branch":"OSAC-8171","commits_behind_main":102,"commits_ahead_main":1,"main_ref":"main","phases":["draft","draft","draft","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
