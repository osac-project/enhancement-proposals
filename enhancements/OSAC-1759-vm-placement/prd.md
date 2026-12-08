[AI] AI-assisted draft.

# VM Placement for Related ComputeInstances

| Field | Value |
| --- | --- |
| Author(s) | Marc Sluiter |
| Jira | [OSAC-1759](https://redhat.atlassian.net/browse/OSAC-1759) |
| Date | 2026-12-07 |
| Target milestone | 0.6 |

## Problem Statement

If VMs for one workload share infrastructure, a single infrastructure failure
can take them all down. [User]
VMs that communicate frequently can also incur extra latency when placed
apart. Today tenants can provision VMs through
OSAC, but cannot tell OSAC which VMs to keep together or spread apart, or see
whether such a placement goal was met.

## In Scope

- Placement of related ComputeInstances within one tenant and one OpenShift
  Virtualization cluster in VMaaS. Existing ComputeInstance permissions
  govern what each user can configure and see. [Clarify: R2.Q3]

## Out of Scope

- Selecting hosts or regions, placement across clusters, and automatic scaling.
- Bare-metal HostPool affinity.
- Integration with planned node maintenance under
  [OSAC-5927](https://redhat.atlassian.net/browse/OSAC-5927). [Clarify: R6.Q1]
- In-place upgrades from another OSAC minor release, which OSAC does not
  support.

## User Stories

### Tenant Admin / Tenant User

- As a Tenant Admin or Tenant User, I want to keep related VMs, such as an
  app server and its cache, together so that I can reduce communication
  latency. [Clarify: R4.Q1]
- As a Tenant Admin or Tenant User, I want to keep related VMs, such as
  database VMs, separate so that a single infrastructure failure does not
  take them all down. [Clarify: R4.Q1] [User]
- As a Tenant Admin or Tenant User, I want to mark a placement rule as
  required or preferred so that I can decide whether meeting it matters
  more than starting or moving a VM. If OSAC cannot meet a required rule,
  placement is blocked. An unmet preference does not by itself block
  placement. [Clarify: R4.Q2]
- As a Tenant Admin or Tenant User, I want to change placement rules without
  interrupting running VMs so that I can adjust placement intent without
  forcing a move. OSAC applies the current rules whenever it places a VM,
  including at creation, after a restart that requires scheduling, or during
  a separately triggered live migration. Editing a rule does not itself
  trigger migration. [Clarify: R4.Q3]
- As a Tenant Admin or Tenant User, I want to see whether OSAC fully met,
  partly met, or did not meet my placement rule, and why, so that I can tell
  whether to act. After a rule changes, the displayed outcome reflects the
  current rule. Until OSAC evaluates it, the outcome is shown as pending,
  not as the result of the previous rule. For example, if one of two related
  VMs is running and the second cannot be placed separately, a required rule
  leaves the second VM unscheduled; a preferred rule may allow both to run
  together and reports that separation was not achieved.
  [Clarify: R3.Q3, R4.Q2]
- As a Tenant Admin or Tenant User, I want to define and view placement
  through the web console, CLI, and public API so that manual work and
  automation use the same rules and show the same outcomes. I identify
  related VMs, not infrastructure locations; no infrastructure location
  details appear in the placement workflow.
  [Clarify: R1.Q1, R2.Q2, R2.Q4, R3.Q3, R4.Q4]
- As a Tenant Admin or Tenant User, I want documentation that explains what
  happens when a rule cannot be met and when rules apply again, so that I
  know what to expect before starting or moving a VM.

## Dependencies

- **OpenShift Virtualization:** VM placement follows Kubernetes and KubeVirt
  behavior for required rules and preferences when scheduling VMs.
  [Clarify: R3.Q1, R3.Q2, R4.Q3]

---

## Provenance

Authored: draft @ prd 0.12.0 - 5e62d34, workspace slintes/OSAC-1759 @ 7ace6bea3
Final: respond @ prd 0.12.0 - 5e62d34, workspace slintes/OSAC-1759 @ 7ace6bea3 (22 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.12.0","ai_workflows":"5e62d34","source_repo":"7ace6bea3","source_repo_branch":"slintes/OSAC-1759","commits_behind_main":22,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
