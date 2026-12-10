# Show progress and failures for VM start, stop and restart

| Field | Value |
| --- | --- |
| Author(s) | Carlo Lobrano |
| Jira | [OSAC-7682](https://redhat.atlassian.net/browse/OSAC-7682) |
| Date | 2026-12-03 |

## Problem Statement

Users can already start, stop, and restart VMs in OSAC, but the VM’s power state does not tell them whether a particular request is waiting, retrying, or finished. A VM can remain `Running` after a failed restart, and accepting a power request does not prove it took effect. In one reported case, the UI went from `Running` to `Stopped` without showing `Stopping`; the report does not establish why. [Jira: OSAC-8460] Without an explicit action status, users cannot reliably tell whether to keep waiting or trust that the requested action took effect.

## In Scope

- Progress, retry, failure, and observed completion for existing Start, Stop, and Restart actions on OSAC-managed VMs across the UI, API, and CLI, including the last verified successful restart time.
- Safe explanations for retries and final failures, limited to what OSAC can substantiate.

## Out of Scope

- New or reimplemented power actions, forced shutdown, cancellation, manual retries, and changes to retry policy or error classification.
- Changes to existing power-action permissions, VM visibility, or tenant isolation.
- New workflows for any persona.
- Requiring suggested fixes or generic support guidance for final failures.
- The initial provisioning stepper, configuration-change status itself, and access to VMs during deletion.
- Full operation history, notifications, and new infrastructure diagnostics or dashboards. Existing authorized infrastructure diagnostics remain unchanged. User-facing power-action status in the UI, API, and CLI excludes Ansible Automation Platform job IDs, links, task names, logs, and raw provider errors.

## User Stories

### Tenant User

- As a Tenant User, I want to see which power action OSAC is reporting and whether it was accepted and is waiting, is in progress, is retrying after a failed attempt, has failed with no retry pending, or is verified complete, so that I know whether to keep waiting. When OSAC knows whether a retry is scheduled or underway, I want to tell which. [Clarify: R1.Q1]
- As a Tenant User, I want to distinguish my request’s outcome from the VM’s power state, so that I don’t miss a failed action on a VM that stays `Running` or mistake an ordinary `Stopped` state for a failure.
- As a Tenant User, I want VM Details to explain why an attempt is being retried or why the power action failed, so that I understand what went wrong.
- As a Tenant User, I want to know how long my request has been outstanding since acceptance, including time spent waiting before work or a retry, so that I can judge whether to keep waiting. When applicable, I also want to know when work started, when the details last changed, and when work completed.
- As a Tenant User, I want to check the latest completed or failed result while the VM exists and until another Start, Stop, or Restart is accepted, so that I can return later to see what happened without mistaking an old failure for an active one after a newer success. [Clarify: R1.Q2]
- As a Tenant User, I want a completed Start to mean OSAC observed my VM reach `Running` in response to my request, so that I can begin checking what depends on a running VM, such as network connectivity.
- As a Tenant User, I want a completed Stop to mean OSAC observed my VM reach `Stopped` in response to my request, so that I can proceed with work that requires the VM to be powered off.
- As a Tenant User, I want a completed Restart to mean OSAC observed my requested restart occur and the VM return to `Running`, so that I don’t mistake an unchanged `Running` state for a successful restart.
- As a Tenant User, I want the time of my VM’s last verified successful restart to stay visible even when a newer restart is pending or fails, so that I can tell when the VM last actually restarted. Only a verified success updates that time. If there is none to report, I want one unambiguous meaning: no verified successful restart.

Start and Restart confirm the observed power outcome, not guest OS, network, or application readiness.

### Tenant Admin

- As a Tenant Admin, I want to spot pending or failed power actions alongside power state in the UI VM list, and to spot them in CLI and API VM listings, so that I can identify which of my organization’s VMs need attention without inspecting each one.
- As a Tenant Admin, I want the latest accepted power action and its status alongside the VM’s power state at the top of VM Details, and equivalent information when I inspect a VM through the CLI or API, so that I can give users the same answer regardless of which interface I use. For example, the VM’s power state is `Running`; its latest accepted action is `Restart`, and that action is `In progress`.

### Cloud Provider Admin

- As a Cloud Provider Admin, where my existing permissions let me view a VM and its power-action status, I want to see safe progress and outcomes so that I can identify failures that need attention. This is status visibility, not a new power-action permission.

## Dependencies

- **Current behavior assessment:** Before choosing implementation changes, assess the existing backend and UI behavior for Start, Stop, and Restart and document gaps in progress, retry, failure, and observed completion. Request acceptance or a successful backend job alone does not establish completion; OSAC must observe the requested power outcome. Design determines how to verify each outcome and how to meet the timing, presentation, refresh, and retention requirements.
- **Status terminology:** UI summaries and detailed explanations use the same operation-status meanings as [OSAC-7158](https://redhat.atlassian.net/browse/OSAC-7158). Only the status meanings are shared; this PRD covers VM power actions and defines how long their results remain visible.

---

## Provenance

Authored: manual-edit [manual] @ prd 0.11.5 - 7653641, workspace main @ 0edab5f21
Phases: manual-edit, manual-edit

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"7653641","source_repo":"0edab5f21","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["manual-edit","manual-edit"],"authoring_modes":["manual"],"context_changed":false,"origin_untracked":true} -->
