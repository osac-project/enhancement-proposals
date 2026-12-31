# Reliable VM Disk Attach and Detach for VMaaS VAST Block Storage

| Field       | Value |
|-------------|-------|
| Author(s)   | Mark Bramnik |
| Jira        | https://redhat.atlassian.net/browse/OSAC-9178 |
| Date        | 2026-12-28 |
| Milestone   | 0.7 |

## Problem Statement

On OSAC-managed VMaaS clusters, a tenant user's virtual machine can get a
VAST-backed block disk provisioned, but the disk cannot be attached reliably.
Attachment fails when the VM runs on a remote workload cluster, and even
where it succeeds, it happens outside the hub control plane — invisible to
administrators, uncoordinated with the disk's lifecycle state, and unchecked
against tenant boundaries. Until this is fixed, tenant users cannot reliably
use OSAC-managed VAST block storage on VMaaS at all, and Cloud Infrastructure
Admins have no central control or visibility over storage attachment.

## In Scope

This increment delivers OSAC's volume attachment management: a platform
capability that attaches and detaches OSAC-managed block volumes to the
compute entities that use them and tracks which volume is attached where.
The capability is storage-agnostic — VAST block is the first validated
backend — and serves every OSAC service whose workloads consume OSAC CSI
block storage, CLaaS (Cluster as a Service) included, with bare metal as a
future consumer. This increment
validates it for VM disks on VMaaS workload clusters: VAST-backed block
disks (boot and data) attached through the VM lifecycle, whether the
workload cluster is the hub itself or a separate remote cluster. CLaaS
workloads take the same path but are not validated in this increment. This
increment also delivers the
Fulfillment attachment resource itself: a private-API record per
attachment, with permissions following the volume permission model. Only
its tenant-facing surface — public API, UI, and CLI — stays out of scope.
The end state is fixed: all deployments (CLaaS and VMaaS) route attach and
detach through Fulfillment. The CSI driver's direct vendor-proxy attach path
is removed. Clean cutover in one release is the working strategy. How
existing deployments get there — removal or a transition flag — is a design
decision for the storage architect, which the design EP must present
explicitly.

## Out of Scope

- VM hot-plug (runtime attach/detach on a running VM) and attaching an
  existing disk to a new VM at creation time — including attaching one
  volume to several VMs simultaneously (multi-attach)
- Public attach/detach API surface, UI, or CLI
- Validated delivery beyond this increment: the capability serves CLaaS and
  bare-metal workloads and other storage vendors, but this increment
  validates only VMaaS on VAST block — NetApp arrives via OSAC-8972
- Standalone volumes — volumes with no VM lifecycle to drive attach/detach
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
- As a Tenant Admin, I want attach and detach to honor tenant and project
  ownership, so that my tenant's volumes cannot be attached or detached by
  another tenant's components, and a volume's attachments stay within its
  project.
- As a Tenant Admin, I want attach and detach to follow volume-like
  permissions — readable by anyone who can already read those volumes, and
  performed only by the tenant's authorized storage components (the CSI
  driver) — so that attachment management introduces no new access surface.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want VM disk attach and detach
  coordinated through the hub control plane instead of direct calls from
  workload clusters to storage arrays, so that attachment operations are
  centralized, observable, and consistent with the volume's lifecycle state.
- As a Cloud Infrastructure Admin, I want a failed attach or detach recorded
  as an explicit error state on the attachment, with the volume's current
  attachments unaffected and still queryable, so that I can tell whether
  the disk is attached anywhere, whether the operation worked, and retry the
  operation — and I want the failure reported to the requesting caller and
  onward to the VM workflow, so the VM's storage status shows it, not only
  the attachment record — and I want attach and detach logged alongside
  volume operations, so that I can audit them in the same place.
- As a Cloud Infrastructure Admin, I want the same attach/detach behavior
  whether the CSI driver runs on the hub or on a remote workload cluster, so
  that deployment topology does not change storage behavior.
- As a Cloud Infrastructure Admin, I want attach and detach to complete or
  report failure within a bounded time, automatically retrying transient
  failures, so that I do not need to intervene for temporary problems.
- As a Cloud Infrastructure Admin, I want attach and detach delivered as a
  platform capability that behaves identically for any authorized caller, so
  that future consumers — other interfaces and services — get the same
  behavior without re-implementation.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want CSP-managed tenants' existing storage
  path to keep working unchanged, so that adopting this capability requires
  no change for existing tenants.

## Assumptions

- DataVolume routing through OSAC CSI with volume ownership attribution
  (OSAC-9317) is complete before this epic's stories are implemented.
- The CSI driver authenticates with its existing identity, which is
  sufficient for this increment's functionality. Right-sizing that identity
  to least-privilege tenant credentials is a separate work track
  (OSAC-9179), not a dependency of this increment.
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
  feature, not this epic. Not a blocking dependency: the attach flow uses
  the driver's existing identity, which the credential work right-sizes to
  least-privilege tenant credentials.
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
Final: respond @ prd 0.13.1 - 65f7773, workspace feat/OSAC-9178-design @ e78461f76 (77 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"65f7773","source_repo":"e78461f76","source_repo_branch":"feat/OSAC-9178-design","commits_behind_main":77,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
