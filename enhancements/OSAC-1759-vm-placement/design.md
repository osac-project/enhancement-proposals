---
title: vm-placement-for-related-computeinstances
authors:
  - slintes
creation-date: 2026-12-15
last-updated: 2026-12-16
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-1759
prd: "prd.md"
---

# VM placement for related ComputeInstances

OSAC adds placement rules that keep related ComputeInstances close together or apart. A ComputeInstance is a virtual machine (VM). The existing operator and Ansible Automation Platform (AAP) apply placement rules to KubeVirt VM templates. Kubernetes chooses the worker node. OSAC reports the result.

[AI] AI-assisted draft. OSAC source baseline: `2827047f3`.

## High-Level Design

A placement group (`PlacementGroup`) is a named set of VMs with one placement rule. The rule has two settings:

- **Mode:** `together` asks for the same worker node. `separate` asks for different worker nodes.
- **Strength:** `required` blocks placement if no eligible worker satisfies the rule. `preferred` influences the choice but never blocks placement by itself.

A tenant creates a group in a project, chooses its rule, then assigns VMs from that same project. A VM can belong to several groups in its project. OSAC translates each rule into native Kubernetes pod affinity (`together`) or anti-affinity (`separate`). OSAC neither chooses workers nor changes how Kubernetes schedules VMs.

**Usage examples:**

- **App and cache.** The `app-cache` placement group keeps the `app` and `cache` VMs together. The `app` VM also belongs to `app-replicas`, a placement group that keeps it apart from `app-2`.
- **Database replicas.** The `database-replicas` placement group uses `separate` and `required` so its three replica VMs run on different workers.

```mermaid
flowchart LR
  Client[Public API clients] --> F[Fulfillment: groups and VM memberships]
  F -->|group IDs| H[Hub ComputeInstance]
  H --> O[OSAC operator]
  F -->|referenced group rules| O
  O --> A[AAP: apply VM template]
  A --> K[KubeVirt: create launcher pod]
  K --> S[Kubernetes scheduler: choose worker]
  K -->|observed VM placement| O
  O -->|placement result| F
```

### Definitions

- **VirtualMachineInstance (VMI):** KubeVirt's record of a VM instance.
- **Launcher:** the Kubernetes pod that runs the guest.

### Guard Rails

1. Saving a rule or membership change makes it visible immediately. The group stays pending until the affected KubeVirt VM templates reflect the saved rule. The operator then reports whether the running VMs meet it.
2. Updates are best effort for the next start, restart requiring scheduling, or independently triggered migration. A placement can still use the previous settings while the change reaches KubeVirt.
3. A membership change never restarts, migrates or evicts a running VM, or retargets an operation already underway.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 ComputeInstances | Set `spec.placement_group_ids` on Create/Update. Get/List returns those IDs, not peer lists or placement results. | Existing VM access. |
| IC-2 CLI | Manage groups, assign VMs and read placement results. | Public API. |
| IC-3 Console | Same operations and results. | Public API. |
| IC-4 Private placement feedback | Update placement group status through the existing feedback loop. | Scoped operator identity. |
| IC-5 Hub ComputeInstance and AAP job input | The ComputeInstance carries group IDs only. The AAP job receives the rules for those IDs. | Fulfillment controller, operator and AAP. |
| IC-6 PlacementGroups | `PlacementGroups` supports `Create`, `Get`, `List`, `Update` and `Delete`. Each group has a string ID, standard tenant/project metadata, and a spec containing only `mode` and `strength`. Group reads return placement status, identifying affected or waiting VMs by ID and reason. Membership is set on each VM through `spec.placement_group_ids`. | Corresponding ComputeInstance access in scope. No admin role required. |

Create a group empty. While any VM belongs to it, even a stopped VM, Fulfillment rejects rule edits and group deletion (`FailedPrecondition`). Fulfillment also rejects group deletion with `FailedPrecondition` while any VM is still listed as waiting for placement rule removal.

To join or leave, update the VM's group IDs. Omit the field from the update mask to keep its memberships. Include it to replace the list. An empty list detaches the VM from every group. Deleting a VM removes only its memberships and needs no extra permission.

To replace an in-use rule, create a new group. Swap the old group ID for the new one on each VM in a single request per VM. There is no group-wide switch.

## Observability

Placement status lives only on the placement group. Clients follow a VM's group IDs to read the result and reason. A rule or membership edit clears outdated VM reasons and sets the group's result to `pending/applying_rule`.

The normal operator feedback loop compares each running VM's placement with every other running VM in the group.

| Comparisons meeting the rule | `current.outcome` |
|---|---|
| All / some / none | `met` / `partly_met` / `unmet` |
| No running peer to compare against yet | `pending/waiting_for_peers` |

For `partly_met` or `unmet`, status lists each affected VM once and explains why. For example, if only `db-1` and `db-2` miss the separation rule, list them with the reason “VMs not separated.”

Status also names each VM waiting to start or migrate. Report a placement block only when a required rule is the confirmed cause. Remove entries when they no longer apply.

## Security

Fulfillment resolves membership IDs only within the VM's tenant and project, even for tenant admins. An out-of-scope or unknown ID returns `NotFound`. Existing ComputeInstance permissions govern reads and writes. Joining or leaving requires edit access to the VM and affected peers. Groups cannot belong to the platform `shared` tenant.

Reject duplicate IDs and invalid enums with `InvalidArgument` and stale writes with `Aborted`. Derive reserved labels from verified ownership, never tenant input. Never expose infrastructure locations or raw provider messages.

## Scale

Cluster size and available worker capacity limit which placements are possible. A required rule can leave a VM waiting even when the cluster has spare capacity elsewhere. A preference alone cannot block it.

## Upgrade and Compatibility

Ungrouped VMs keep existing behavior. Enable group writes once Fulfillment, the operator and the AAP role support placement. No in-place minor upgrade required.

## Deployment

Use OSAC 0.7 on OCP 4.22 with matching OpenShift Virtualization 4.22. A group applies within one tenant's VM cluster. Placement groups never select or change that cluster. Multi-cluster deployments rely on tenant VM-cluster assignment ([OSAC-977](https://redhat.atlassian.net/browse/OSAC-977)). No new workload-cluster service is needed.

## Implementation

1. **Fulfillment** checks scope, permissions and in-use references. A VM stores only its own group IDs. Fulfillment finds a group's members by looking up the VMs that reference it. It saves changed references and marks the affected groups pending in one transaction. On detach, the same transaction records the VM ID in the old group’s status with the reason “Waiting for placement rule removal.” The VM is no longer a member. After a restart, the operator reads that entry and retries against the VM’s current memberships. It clears the entry once it confirms the old group’s settings are gone from the template or the template no longer exists. Until then, the group stays `pending/applying_rule` unless the VM rejoins. A membership edit counts as a group update even if already pending. Unrelated edits do not reset placement status. Generate public APIs from private protos.
2. **The Fulfillment controller** copies the VM's group IDs to its hub ComputeInstance. The operator reads the referenced rules from Fulfillment and passes them to the existing AAP provisioning job.
3. **The AAP VM role** updates group labels in `spec.template.metadata.labels` and placement terms in `spec.template.spec.affinity`. When a VM leaves a group, remove that group's settings. Preserve unrelated settings and never request a restart for a membership change.
4. **KubeVirt and Kubernetes** handle scheduling through the normal VM lifecycle.
5. **The operator** reads the group's rule and members from Fulfillment and reports their observed placement on the group.

### Failure Handling and Recovery

| Failure | What happens | Recovery | Tenant sees |
|---|---|---|---|
| AAP cannot apply an edit | Running VMs stay in place. | Operator retries the current settings. | `pending/applying_rule`. |
| Provider observations unavailable | OSAC cannot evaluate placement. | Read live state again. | `pending/check_unavailable`. |
| Required rules leave no migration target | Source guest stays in place. | Restore eligibility or relax membership before an independent retry. | No compliant placement when proven. |

### Gotchas

- Updating a VM template does not rewrite an existing launcher's affinity. Its old anti-affinity can still affect another VM's placement.

## Validation Strategy

Test membership, permissions and stale feedback in Fulfillment. Test retries in operator Envtest and template updates in AAP integration. On deployed CNV, verify actual placement, guest continuity and tenant-visible results. [Detailed test plan](testplan.md).

## Alternatives

- A workload webhook would make starts and migrations depend on OSAC availability. Best-effort application does not require it.
- One group per VM cannot keep `app` with its cache and apart from its replica.
- Topology spread balances counts without guaranteeing pairwise separation.

## Tech debt management

None.

## Open questions

None.

---

## Provenance

Authored: draft @ design 0.17.0 - 3bf4464, workspace prd/OSAC-1759 @ 75d9542 (22 behind origin/main)
Final: respond @ design 0.17.0 - 3bf4464, workspace design/OSAC-1759 @ 18f7da2

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"18f7da2","source_repo_branch":"design/OSAC-1759","commits_behind_main":0,"commits_ahead_main":3,"main_ref":"main","phases":["draft","revise","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
