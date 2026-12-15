# Show VM Provisioning Progress and Failures

| Field | Value |
|---|---|
| Author(s) | Carlo Lobrano |
| Jira | https://redhat.atlassian.net/browse/OSAC-7681 |
| Date | 2026-12-11 |

## Problem Statement

Today, VMaaS users can see an overall VM state, but it does not show which provisioning work has completed or is active. It also does not tell them whether a wait is ordinary or follows a failed attempt, or what needs attention. Users must interpret provider jobs or raw conditions to understand what is happening, so they cannot tell whether to keep waiting or seek support.

## In Scope

- **Target milestone: 0.7.** Initial provisioning for OSAC-managed VMaaS ComputeInstances, from creation request through the platform-defined VM Ready outcome, in VM Details and supported API and CLI status surfaces. Existing role permissions and tenant isolation remain unchanged; users see status only for VMs they are already allowed to view. [Clarify: R1.Q2]

## Out of Scope

- A general timestamp for when provisioning details last changed, beyond the per-step start time and latest failure observation time already required.
- Ongoing configuration-change progress and failure visibility, covered by [OSAC-7158](https://redhat.atlassian.net/browse/OSAC-7158). The latest configuration-application result remains separate from provisioning success. Start, stop, and restart status, covered by [OSAC-7682](https://redhat.atlassian.net/browse/OSAC-7682), and deletion-time access are also out of scope.
- Changes to retry policy or failure classification, manual retry controls, cancellation, or root-cause analysis for every provider failure.
- Full operation history, notifications, or new infrastructure diagnostics dashboards.
- Raw provider diagnostics in end-user status, including AAP job IDs, links, task names, logs, and raw errors. Detailed diagnostics remain available only through access-controlled operator tooling.
- New infrastructure diagnostics or tools for the Cloud Infrastructure Admin; existing authorized diagnostic facilities remain unchanged.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want safe provisioning progress and failure information for VMs I am permitted to view, so I can identify work that needs attention.

### Tenant Admin

- As a Tenant Admin, I want to see provisioning progress and failures for my organization's VMs, so I can give users accurate status and seek support.

### Tenant User

- As a Tenant User, I want VM Details to show meaningful provisioning milestones with pending, active, completed, retrying, and failed outcomes, so I know whether to keep waiting or ask for help. The same progress, retry, and failure meanings appear in supported API and CLI status surfaces. Ordinary waiting is distinct from a scheduled or active retry after a failed attempt. [Clarify: R1.Q1]

  The stepper uses progress OSAC can substantiate. UX/design confirms the milestone labels and order after confirming which progress is observable. [Clarify: R1.Q1]

- As a Tenant User, I want provisioning to be reported complete only after OSAC observes the platform-defined VM Ready outcome, so I do not mistake request acceptance for successful provisioning. Allocation, readiness, and the latest configuration-application result remain distinct facts, not one success indicator. VM Ready does not imply guest operating system or application readiness. [Clarify: R1.Q2]

- As a Tenant User, I want a clear, plain-language explanation of a provisioning failure, with a useful next step when one is known, so I can decide what to do next.

  The explanation names a specific cause only when it is confirmed and safe to disclose. Otherwise, it identifies the confirmed step or says provisioning failed. The latest failure remains visible during a scheduled or active retry. VM Details, API, and CLI show the same explanation without sensitive values or raw provider details.

- As a Tenant User, I want to see when each provisioning step began and, during a scheduled or active retry, when the latest failure was observed, so I can judge how long the step has been underway and how recently a failure was reported. If a later attempt fails, show the observation time for that failure instead. The UI may calculate elapsed time from the step start; UX/design decides whether and how to display it. Missing timing or progress information is not invented. [Clarify: R3.Q1]

- As a Tenant User, I want the latest final provisioning result to remain available while the VM exists until a separate provisioning operation starts, so I can review what happened later. An automatic retry does not clear the previous failure; when the retry succeeds, show the successful result only and no longer show the earlier failure. [Clarify: R1.Q4, R2.Q1]

## Dependencies

- **OSAC-6008:** Provisioning retry status and its latest failure information must be available in the VM status surfaces. This feature does not change retry decisions. [Jira: OSAC-6008]
- **VMaaS UX/design:** Confirm the user-facing milestone labels and order based on observable progress, and decide how VM Details keeps progress current while open. [Clarify: R1.Q1, R1.Q3]

---

## Provenance

Authored: draft @ prd 0.13.0 - 88d2544, workspace OSAC-7681-vm-provisioning-status @ 1585ed92c
Final: revise @ prd 0.13.0 - 88d2544, workspace OSAC-7681-vm-provisioning-status @ 1585ed92c (56 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"1585ed92c","source_repo_branch":"OSAC-7681-vm-provisioning-status","commits_behind_main":56,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
