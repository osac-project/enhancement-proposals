# OSAC Scheduled Operations

| Field | Value |
| --- | --- |
| Author(s) | Noam Nakash |
| Jira | [OSAC-4333](https://redhat.atlassian.net/browse/OSAC-4333) |
| Date | 2026-12-14 |

## Problem Statement

Tenants need recurring operations to match how they run their workloads. Examples include scaling a workload down for the weekend and back up on Monday, or taking a nightly VM snapshot. Today, tenants perform OSAC resource actions manually and check the outcome themselves. A common scheduling workflow lets tenants choose when supported operations run and see whether they completed.

## In Scope

For 0.7, tenants can use `ScheduledOperation` to schedule recurring Start or Stop on one existing VM per schedule. Scheduling has no separate charge. Normal resource metering and billing continue.

## Out of Scope

- Schedule suspension and resumption, one-time and rate-based schedules, and continuous enforcement of VM power windows.
- Automatic retries, catch-up runs, active notifications, and a dedicated run-history API or screen.
- Dynamic selectors and bulk or multi-target schedules.
- A separate cross-service scheduling console, catalog-based scheduling, arbitrary API calls, user-defined patches, and tenant-supplied commands, images, or jobs.

## User Stories

### Tenant User / Tenant Admin

- As a Tenant User or Tenant Admin, I want to manage recurring schedules for supported actions on my OSAC resources within my permissions so that I can automate routine power changes.

  - Authorized tenants can list, create, edit, and delete schedules through the existing VM UI, CLI, and API. Deleting a schedule stops future runs and preserves the target resource. [Clarify: R1.Q1] [Clarify: R1.Q2]
  - A schedule uses minute-resolution cron and an IANA time zone. OSAC accepts Start and Stop on existing VMs in 0.7 and rejects unsupported action and target combinations, invalid schedules, and missing targets at creation.
  - The tenant owns the schedule. OSAC runs it on the tenant's behalf using a service identity explicitly authorized for the action and target. Only authorized users can configure that delegation. OSAC enforces tenant isolation and records the creator and editors in the audit trail. [Clarify: R2.Q1]
  - Fulfillment checks the service identity's current permissions before accepting an action from a run that remains eligible after conflict checks. Removing the creator's tenant access alone leaves the next scheduled action eligible. If the service identity lacks permission or the target is missing, the eligible run reports `FAILED` with the reason and no action runs.
  - To edit a schedule, the editor needs permission to edit it and perform the resulting action on its target. The target is fixed at creation. Creating or editing a schedule grants no additional permissions on the target.

- As a Tenant User or Tenant Admin, I want to see the latest run on a schedule so that I can tell whether the scheduled action completed.

  - The existing VM UI, CLI, and API show the latest run. A schedule that has yet to run has no run result. Users can see `PENDING`, `SUCCESS`, `FAILED`, or `MISSED`, with relevant UTC timestamps and a reason where applicable. [Clarify: R1.Q1] [Clarify: R1.Q2]
  - If a clock moves from 01:59 to 03:00, a 02:30 occurrence is recorded as `MISSED` with a daylight-saving reason. If the clock repeats 01:30, a schedule for 01:30 runs once at the first occurrence. [Clarify: R1.Q3]

- As a Tenant User or Tenant Admin, I want to look up earlier run outcomes in OSAC events so that I can investigate failures and missed runs after the schedule shows a newer result.

  - After a second run, the schedule shows the newer result and the earlier outcome is available as an event associated with the schedule. Events include relevant UTC timestamps and a reason where applicable.

### Tenant Admin

- As a Tenant Admin, I want a tenant-wide schedule list so that I can find schedules across my tenant. [Clarify: R1.Q1]
- As a Tenant Admin, I want to inspect and delete tenant schedules and edit them when authorized so that I can manage recurring operations for the tenant. Runs use the tenant's authorized service identity after an admin edit.

### Tenant User / Tenant Admin — First integration in 0.7

- As a Tenant User or Tenant Admin, I want to schedule recurring Start or Stop for an existing VM so that I can automate routine power changes.

  - A scheduled Start or Stop reports `SUCCESS` only after the VM reaches the requested power state. For example, an accepted Start request followed by a VM that is still stopped has yet to meet the success condition. If the completion timeout expires before the VM reaches the requested state, the run reports `FAILED` and identifies the expected state in the reason. The timeout duration is TBD in the technical design. [Clarify: R1.Q4] [OSAC-4337](https://redhat.atlassian.net/browse/OSAC-4337)
  - Manual Start and Stop remain available. For example, if a scheduled Stop is delayed and the tenant subsequently starts the VM, the older Stop cannot override that newer change. The same rule applies to a newer accepted scheduled power change. When a newer accepted power change prevents the older occurrence from starting, the older occurrence reports `MISSED`. If the newer change supersedes an already-started run before OSAC observes the requested state, the older run reports `FAILED`. The latest-run view, when showing that run, and the OSAC event both report that a newer power change superseded it.
  - If Start and Stop are due for the same VM in the same UTC minute, all conflicting runs report `MISSED` and no action runs. For example, if two Starts and one Stop are due, all three report `MISSED`. OSAC decides conflicts before checking permissions, so the outcome is the same if the Stop service identity has lost permission. Fulfillment checks permissions as usual for runs that do not conflict.

## Dependencies

- VMaaS supplies the first supported actions and the existing VM UI workflows. The scheduling model is shared across supported actions so another OSAC service can use the same schedule lifecycle, authorization, and status semantics.
- OSAC events provide historical outcomes. Active notifications work tracked under OSAC-75 is outside the 0.7 dependency chain.
- The technical design and the UX and UI reviews cover the agreed 0.7 workflows. The technical design follows PRD approval. [Technical design](https://redhat.atlassian.net/browse/OSAC-4337) · [UX specification](https://redhat.atlassian.net/browse/OSAC-4338) · [UI design](https://redhat.atlassian.net/browse/OSAC-4339)

---

## Provenance

Authored: draft @ prd 0.13.0 - 88d2544, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)
Final: respond @ prd 0.13.0 - 3bf4464, workspace OSAC-8171 @ 774d329a5 (102 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"3bf4464","source_repo":"774d329a5","source_repo_branch":"OSAC-8171","commits_behind_main":102,"commits_ahead_main":1,"main_ref":"main","phases":["draft","draft","draft","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
