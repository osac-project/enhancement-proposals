[AI] AI-assisted draft.

# VM Placement for Related ComputeInstances

| Field | Value |
| --- | --- |
| Author(s) | Marc Sluiter |
| Jira | [OSAC-1759](https://redhat.atlassian.net/browse/OSAC-1759) |
| Date | 2026-12-07 |
| Target milestone | 0.6 |

## Problem Statement

If a tenant runs separate VMs for one workload on the same host, one host
failure can take them all down. [User]
VMs that communicate frequently can also incur cross-host latency when placed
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

- As a Tenant Admin or Tenant User, I want to request that related VMs, such
  as an app server and its cache, run on the same host so that I can reduce
  cross-host latency. [Clarify: R4.Q1]
- As a Tenant Admin or Tenant User, I want to spread related VMs, such as
  database VMs, across hosts so that one host failure does not take them all
  down. [Clarify: R4.Q1] [User]
- As a Tenant Admin or Tenant User, I want to mark a placement rule as
  required or preferred so that I can decide whether meeting it matters
  more than starting or moving a VM. If no eligible host can meet a required
  rule, placement is blocked. An unmet preference does not by itself block
  placement. [Clarify: R4.Q2]
- As a Tenant Admin or Tenant User, I want to change placement rules without
  interrupting running VMs so that I can adjust placement intent without
  forcing a move. OSAC applies the current rules whenever it selects a host,
  including at creation, after a restart that requires scheduling, or during
  a separately triggered live migration. Editing a rule does not itself
  trigger migration. [Clarify: R4.Q3]
- As a Tenant Admin or Tenant User, I want to see whether OSAC fully met,
  partly met, or did not meet my placement rule, and why, so that I can tell
  whether to act. After a rule changes, the displayed outcome reflects the
  current rule. Until OSAC evaluates it, the outcome is shown as pending,
  not as the result of the previous rule. For example, if only one host can
  run two related VMs that must be spread apart, a required rule leaves one VM
  unscheduled; a preferred rule may run both there and reports that separation
  was not achieved.
  [Clarify: R3.Q3, R4.Q2]
- As a Tenant Admin or Tenant User, I want to define and view placement
  through the web console, CLI, and public API so that manual work and
  automation use the same rules and show the same outcomes. I identify
  related VMs, not infrastructure locations; no host names or other
  infrastructure location details appear in the placement workflow.
  [Clarify: R1.Q1, R2.Q2, R2.Q4, R3.Q3, R4.Q4]
- As a Tenant Admin or Tenant User, I want documentation that explains what
  happens when a rule cannot be met and when rules apply again, so that I
  know what to expect before starting or moving a VM.

## Dependencies

- **OpenShift Virtualization:** VM placement follows Kubernetes and KubeVirt
  behavior for required rules and preferences when selecting a host.
  [Clarify: R3.Q1, R3.Q2, R4.Q3]

---

## Provenance

Authored: respond @ prd 0.12.0 - 5e62d34, workspace slintes/OSAC-1759 @ 7ace6bea3
Phases: draft, revise, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.12.0","ai_workflows":"5e62d34","source_repo":"7ace6bea3","source_repo_branch":"slintes/OSAC-1759","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
