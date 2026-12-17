# Show VM Provisioning Progress and Failures

| Field | Value |
|---|---|
| Author(s) | Carlo Lobrano |
| Jira | https://redhat.atlassian.net/browse/OSAC-7681 |
| Date | 2026-12-11 |

## Problem Statement

Today, VMaaS users can see an overall VM state, but it does not show which provisioning work has completed or is active. It also does not tell them whether a wait is ordinary or follows a failed attempt, or what needs attention. Users must interpret provider jobs or raw conditions to understand what is happening, so they cannot tell whether to keep waiting or seek support.

## In Scope

- **Target milestone: 0.7.** Show VM provisioning progress in VM Details and in the supported API and CLI. After OSAC accepts a creation request for a managed ComputeInstance, users can follow its progress and see the final result: OSAC reports the ComputeInstance as Ready, or provisioning fails with no further automatic retry. [Clarify: R1.Q2]
- Tenant-visible provisioning status for OSAC-managed ComputeInstances, including failure messages and reason codes that do not reveal whether resources the tenant is not authorized to view exist.

OSAC reports Ready when the VM is ready and any required network setup is complete. This does not imply guest OS or application readiness.

## Out of Scope

- A general timestamp for when provisioning details last changed, beyond the per-step start time and latest failure observation time already required.
- Ongoing configuration-change progress and failure visibility, covered by [OSAC-7158](https://redhat.atlassian.net/browse/OSAC-7158). The latest configuration-application result remains separate from provisioning success. Start, stop, and restart status, covered by [OSAC-7682](https://redhat.atlassian.net/browse/OSAC-7682), and deletion-time access are also out of scope.
- Changes to retry policy or failure classification, manual retry controls, cancellation, or root-cause analysis for every provider failure.
- Full operation history, notifications, or new infrastructure diagnostics dashboards.
- Raw provider diagnostics in end-user status, including AAP job IDs, links, task names, logs, and raw errors. Detailed diagnostics remain available only through access-controlled operator tooling.
- New infrastructure diagnostics or tools for the Cloud Infrastructure Admin; existing authorized diagnostic facilities remain unchanged.
- Changes to existing role permissions or tenant isolation.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want safe provisioning progress and failure information for VMs I am permitted to view, so I can identify work that needs attention.

### Tenant Admin

- As a Tenant Admin, I want to see provisioning progress and failures for my organization's VMs, so I can give users accurate status and seek support.

### Tenant User

- As a Tenant User, I want to see the same provisioning progress by step whether I use VM Details, the CLI, or the API, so I know whether to keep waiting or ask for help. [Clarify: R1.Q1]

- As a Tenant User, I want provisioning states to be unambiguous, so I can tell whether my request was only accepted or OSAC has reported my ComputeInstance as Ready. [Clarify: R1.Q2]

- As a Tenant User, I want a clear, plain-language explanation of the latest provisioning failure, including whether OSAC has scheduled or started a retry and any useful next step when one is known, so I can decide whether to wait or take action. [Clarify: R2.Q1]

- As a Tenant User, I want provisioning failures to include a tenant-safe reason code alongside the message in API and machine-readable CLI status, so I can classify failures without parsing the message.

- As a Tenant User, I want VM Details and supported API and CLI status to show a successful retry without the earlier failure, while keeping provisioning in progress until OSAC reports the ComputeInstance as Ready, so I can distinguish recovery from completion. [Clarify: R2.Q1]

- As a Tenant User, I want the final provisioning outcome for my ComputeInstance, including a terminal failure at any step, to remain available for as long as the ComputeInstance exists, so I can review what happened later. [Clarify: R1.Q4]

- As a Tenant User, I want to see when each provisioning step began and, during a scheduled or active retry, when the latest failure was observed, so I can judge how long the step has been underway and how recently a failure was reported. [Clarify: R3.Q1]

## Dependencies

- **OSAC-6008:** Provisioning retry status and its latest failure information must be available in the VM status surfaces. This feature does not change retry decisions. [Jira: OSAC-6008]
- **VMaaS UX/design:** Confirm the user-facing milestone labels and order based on observable progress, and decide how VM Details keeps progress current while open. [Clarify: R1.Q1, R1.Q3]

---

## Provenance

Authored: draft @ prd 0.13.0 - 88d2544, workspace OSAC-7681-vm-provisioning-status @ 1585ed92c
Final: respond @ prd 0.13.0 - 88d2544, workspace OSAC-7681-vm-provisioning-status @ 1585ed92c (56 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"1585ed92c","source_repo_branch":"OSAC-7681-vm-provisioning-status","commits_behind_main":56,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","respond","respond","respond","revise","revise","revise","revise","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
