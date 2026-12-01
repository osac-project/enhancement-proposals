# Expose VM configuration operation status across UI, API, and CLI

| Field | Value |
|---|---|
| Author(s) | Carlo Lobrano |
| Jira | [OSAC-7158](https://redhat.atlassian.net/browse/OSAC-7158) |
| Date | 2026-11-16 |

## Problem Statement

Tenant Users and Tenant Admins can view a VM's overall state, but VM summaries do not show configuration work separately, and VM details do not provide one predictable place for the operation and its outcome. A VM can remain RUNNING while a configuration change is waiting, applying, being retried, or failed, making it hard to find VMs that need attention. API and CLI users also lack a clear way to monitor or troubleshoot the same status without relying on the UI. Without consistent status across these surfaces, users may not know whether to wait or seek help.

## In Scope

- API
  - VM list and get responses expose current configuration operations and the most recent configuration result. When operations run in parallel, report each operation separately. Include the operation, its status and latest outcome (including whether the change was applied), a safe explanation in plain language, and relevant timestamps. Existing VM access controls are unchanged. [Clarify: R2.Q2, R5.Q1, R6.Q1]
  - Distinguish waiting to start, applying, retry scheduled after a failed attempt, failed with no further retry planned, and complete. Report only states supported by the available data; don’t infer missing states. If a reported prerequisite blocks an operation, show it as waiting and explain why. Document any unsupported distinctions during design. [Clarify: R1.Q2, R3.Q3]
- CLI: Show a concise summary in table and describe output. Include the full operation status in JSON and YAML output. [Clarify: R5.Q1]
- UI
  - VM list: Show configuration status separately from lifecycle state so users can scan for work in progress or VMs that need attention. Show when the requested configuration is applied without marking it as outstanding. Show elapsed time only while actively applying. For applied or final failure states, show the date and time of the transition. Don’t show a lifecycle timer. [Clarify: R1.Q1, R1.Q3, R2.Q1, R2.Q3, R3.Q1]
  - VM Details: Show each current operation, including parallel operations, with its status and a safe explanation. Show the most recent configuration result, not a full history. Leave the timing display in Details to design. [Clarify: R4.Q3, R6.Q1]

## Out of Scope

- VM start, stop, and restart status. These actions belong to [OSAC-7682](https://redhat.atlassian.net/browse/OSAC-7682).
- Implementing new configuration operations, such as adding disks or networks.
- Full operation history, notifications, or a shared way to track all types of VM operations. VM details show only current configuration operations and the most recent configuration result. [Clarify: R6.Q1]
- Changes to retry behavior, including a user action to stop or cancel a retrying operation. [Clarify: R6.Q2]
- Showing provider job IDs, links, logs, or raw errors is out of scope.

## User Stories

### Tenant User

- As a Tenant User, I want to see configuration status in VM summaries and the corresponding operation and outcome in VM details, the API, and the CLI, so I know whether to wait or seek help.

### Tenant Admin

- As a Tenant Admin, I want to scan my organization's VM summaries and access an explanation for each configuration operation through VM details, the API, and the CLI, so I can help users and identify VMs that need attention.

---

## Provenance

Authored: draft @ prd 0.11.5 - 7b2b8de, workspace main @ a818dfe69
Final: manual-edit [manual] @ prd 0.11.5 - 87d14ea, workspace main @ f34109e7b

> Context changed between draft and manual-edit.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"87d14ea","source_repo":"f34109e7b","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","draft","revise","revise","revise","revise","manual-edit"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
