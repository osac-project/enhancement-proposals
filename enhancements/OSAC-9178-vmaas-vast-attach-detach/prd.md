# VMaaS VAST Block Attach and Detach through Fulfillment

| Field       | Value |
|-------------|-------|
| Author(s)   | Mark Bramnik |
| Jira        | https://redhat.atlassian.net/browse/OSAC-9178 |
| Date        | 2026-12-28 |
| Milestone   | 0.7 |

## Problem Statement

On OSAC-managed VMaaS clusters, a tenant user's virtual machine can get a
VAST-backed block disk provisioned through the Fulfillment volume lifecycle.
But attaching and detaching that disk does not go through Fulfillment: the
CSI driver forwards attach and detach directly to the vendor storage
controller over the network, assuming the driver and the vendor controller
share a cluster. That assumption breaks on remote VMaaS workload clusters,
and even where it holds, attachment happens outside the hub control plane —
invisible to Fulfillment, uncoordinated with the volume's lifecycle state,
and unchecked against tenant boundaries. Until this is fixed, tenant users
cannot reliably use OSAC-managed VAST block storage on VMaaS at all, and
Cloud Infrastructure Admins have no central control or visibility over
storage attachment.

## In Scope

Fulfillment-coordinated attach and detach of OSAC-managed VAST-backed block
disks (boot and data) on VMaaS workload clusters, covering one full VM
lifecycle: a disk provisions once, attaches at VM start, is readable and
writable, detaches at VM stop or deletion, and its backing volume is cleaned
up on explicit disk deletion. The same behavior must hold with the CSI driver
installed on the hub cluster (when the hub is the workload cluster) and on a
remote VMaaS workload cluster. This increment applies to OSAC-managed
tenants, whose disks are registered by OSAC CSI. After this increment, all
deployments — CaaS included — route attach and detach through Fulfillment.

## Out of Scope

- VM hot-plug (runtime attach/detach on a running VM) and attaching an
  existing disk to a new VM at creation time
- Public attach/detach API surface, UI, or CLI
- NetApp or other storage vendors, CLaaS and BMaaS delivery, and standalone
  volumes
- VM-layer reaction policy to storage attach errors (how a VM behaves when a
  data disk fails to attach)
- Credential issuance and tenant service account management for the CSI
  driver
- CSP-managed tenants' disks: these do not pass through the OSAC CSI driver,
  and no disk is dual-registered (registration is mutually exclusive by
  tenant type — CSP-managed tenants keep VMaaS-controller registration)

## User Stories

### Tenant User

- As a Tenant User, I want my VM on a VMaaS workload cluster to attach its
  VAST-backed boot and data disks when it starts, so that the VM boots and
  runs with its storage, and each disk is provisioned exactly once.
- As a Tenant User, I want to write data to and read data from my VM's
  attached VAST-backed disk, so that my workloads have working persistent
  storage.
- As a Tenant User, I want stopping my VM to detach its disks without data
  loss, so that a stopped VM leaves no attachment behind and my data is
  intact when I start it again.
- As a Tenant User, I want deleting my VM to detach its disks, so that
  attachment state never outlives the VM and detach itself never destroys my
  data.
- As a Tenant User, I want explicitly deleting a disk to clean up its backing
  volume on the storage array, so that deleted storage leaves no orphaned
  resources.

### Tenant Admin

- As a Tenant Admin, I want workloads on my tenant's VMs to use our
  configured VAST block tier through the normal VM workflow, so that tenants
  get storage without extra configuration.
- As a Tenant Admin, I want attach and detach to honor tenant ownership, so
  that my tenant's volumes cannot be attached or detached by another
  tenant's components.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want VM disk attach and detach
  coordinated through the hub control plane instead of direct calls from
  workload clusters to storage arrays, so that attachment operations are
  centralized, observable, and consistent with the volume's lifecycle state.
- As a Cloud Infrastructure Admin, I want a failed attach or detach recorded
  as an explicit error state on the volume, so that I can always tell
  whether an attachment operation worked and diagnose failures.
- As a Cloud Infrastructure Admin, I want the same attach/detach behavior
  whether the CSI driver runs on the hub or on a remote workload cluster, so
  that deployment topology does not change storage behavior.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want CSP-managed tenants' existing storage
  path to keep working unchanged, so that adopting this capability requires
  no change for existing tenants.

## Assumptions

- DataVolume routing through OSAC CSI with volume ownership attribution
  (OSAC-9317) is complete before this epic's stories are implemented.
- Tenant-scoped credentials for the CSI driver are available from the parent
  feature's credential work; this increment consumes them but does not build
  them.
- Installing the OSAC CSI driver on a remote workload cluster is available
  for remote-topology validation (currently in review).
- A VAST block tier is deployed and configured on the acceptance cluster.
- Registration for OSAC-managed tenants is performed by OSAC CSI, mutually
  exclusive with the VMaaS-controller registration used by CSP-managed
  tenants.

## Dependencies

- **OSAC-9317 (DataVolume routing):** routes DataVolumes through OSAC CSI
  with volume ownership attribution; must land before this epic's stories.
- **Tenant-scoped CSI credentials (OSAC-9179/OSAC-4197):** the identity the
  CSI driver uses for Fulfillment requests; delivered with the parent
  feature, not this epic.
- **Remote workload-cluster CSI installation (in flight):** required for
  remote-topology acceptance.
- **OSAC-8958 (CSI + backend installation):** OSAC CSI and backend
  components installed on the VMaaS workload cluster; acceptance
  prerequisite.
- **Standalone OSAC CSI workload-cluster installer:** the deployed
  acceptance vehicle per the parent feature's definition of done.
- **OSAC-8972 (NetApp VMaaS block, downstream):** consumes the shared attach
  capability delivered here.

---

## Provenance

Authored: draft @ prd 0.13.1 - 07beedd, workspace feat/OSAC-9178-design @ e78461f76
Final: respond @ prd 0.13.1 - c7d2362, workspace feat/OSAC-9178-design @ e78461f76 (22 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"c7d2362","source_repo":"e78461f76","source_repo_branch":"feat/OSAC-9178-design","commits_behind_main":22,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
