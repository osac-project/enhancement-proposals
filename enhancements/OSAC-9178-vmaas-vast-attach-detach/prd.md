# VMaaS VAST Block Attach and Detach through Fulfillment

| Field       | Value   |
|-------------|---------|
| Author(s)   | Mark Bramnik |
| Jira        | [OSAC-9178](https://redhat.atlassian.net/browse/OSAC-9178) |
| Date        | 2026-12-24 |
| Milestone   | 0.7 |

## 1. Problem Statement

On OSAC-managed VMaaS clusters, a tenant user's virtual machine can already
get a VAST-backed block disk provisioned through the Fulfillment volume
lifecycle. But attaching and detaching that disk does not go through
Fulfillment: the CSI driver forwards attach and detach directly to the vendor
storage controller over the network, assuming the driver and the vendor
controller share a cluster. That assumption breaks on remote VMaaS workload
clusters, and even where it holds, attachment happens outside the hub control
plane — invisible to Fulfillment, uncoordinated with the volume's lifecycle
state, and unchecked against tenant boundaries. Until this is fixed, tenant
users cannot reliably use OSAC-managed VAST block storage on VMaaS at all,
and Cloud Infrastructure Admins have no central control or visibility over
storage attachment.

## 2. Goals and Non-Goals

### 2.1 Goals

- A Tenant User's VM on a VMaaS cluster can use a VAST-backed block disk end
  to end: provisioned once, attached at VM start, readable and writable,
  detached at VM stop or deletion, and cleaned up when the disk is deleted.
- Attach and detach for OSAC-managed storage are coordinated through
  Fulfillment's control plane in every deployment topology, replacing the CSI
  driver's direct calls to vendor controllers in all deployments, including
  CaaS.
- Storage attachment failures are recorded as explicit error states that the
  calling component can see — it is always possible to tell whether an attach
  or detach worked.
- The existing CSP-managed storage path continues to work unchanged.

### 2.2 Non-Goals

- VM hot-plug (runtime attach/detach on a running VM) and attaching an
  existing disk to a new VM at creation time.
- Public attach/detach API surface, UI, or CLI. The internal capability is
  caller-agnostic so future exposure reuses it, but nothing public is added
  here.
- NetApp or other storage vendors, CLaaS and BMaaS delivery, and standalone
  volumes.
- VM-layer reaction policy to storage attach errors (how a VM behaves when a
  data disk fails to attach).
- Credential issuance and tenant service account management for the CSI
  driver.
- CSP-managed tenants' disks — these do not pass through the OSAC CSI driver,
  and no disk is dual-registered: registration is mutually exclusive by
  tenant type (CSP-managed tenants keep VMaaS-controller registration;
  OSAC-managed tenants use OSAC CSI registration).

## 3. Requirements

### 3.1 Functional Requirements

- **FR-1:** A Tenant User can create a VM on a VMaaS workload cluster whose
  boot or data disks are backed by an OSAC-managed VAST block tier; each disk
  provisions exactly once and attaches when the VM starts.
  [Jira: OSAC-9178]
- **FR-2:** A Tenant User's VM can write data to and read data from an
  attached VAST-backed disk. [Jira: OSAC-9178]
- **FR-3:** When a VM's disks are detached — as a result of VM stop or
  deletion, driven by the VM-layer lifecycle — the unpublish preserves the
  disk data; unpublish never deletes the backing volume. [Jira: OSAC-9178]
- **FR-4:** A disk whose detach has completed can be explicitly deleted, and
  the deletion cleans up its backing volume on the storage array — the
  existing deletion flow continues to work unchanged alongside
  Fulfillment-mediated attach/detach. [Jira: OSAC-9178]
- **FR-5:** Attach and detach for OSAC-managed storage are requested through
  an internal Fulfillment API that behaves identically regardless of which
  trusted OSAC component calls it; the CSI driver is its first consumer, and
  future consumers (UI, CLI) reuse it without re-implementation.
  [Clarify: R1.Q1, R1.Q5]
- **FR-6:** Each attach or detach request is coordinated asynchronously
  through Fulfillment: the request persists, the storage backend operation
  runs, and its result is reported back to the component that issued the
  request — in this delivery, the OSAC CSI driver, which in turn replies to
  Kubernetes through standard CSI semantics. [Jira: OSAC-3278]
- **FR-7:** A failed attach or detach is recorded as an explicit error state
  on the volume record, and the error is reported to the calling component so
  it can surface the failure through its own error semantics.
  [Clarify: R1.Q2]
- **FR-8:** The same attach/detach behavior works with the CSI driver
  installed on the hub cluster (when the hub is the workload cluster) and on
  a remote VMaaS workload cluster. [Clarify: R1.Q3]
- **FR-9:** Attach and detach are tenant-scoped: a component identity can
  only operate on volumes belonging to its own tenant, and cross-tenant
  requests are refused. [Jira: OSAC-3278, Clarify: D4]
- **FR-10:** Trusted OSAC component identities can call the internal attach
  API; Cloud Provider Admin identities cannot. [Jira: OSAC-3278]
- **FR-11:** Repeated attach or detach requests for the same volume and node
  (for example, after a Kubernetes retry) are idempotent: they do not create
  duplicate attachment state and return the current result.
  [Clarify: R1.Q4]
- **FR-12:** The existing CSP-managed storage path for CSP-managed tenants
  continues to provision, attach, detach, and clean up as before.
  [Jira: OSAC-9178]

### 3.2 Non-Functional Requirements

- **NFR-1:** Attach and detach complete or fail within a bounded time;
  transient failures are retried with backoff. No numeric latency target is
  committed. [Clarify: R1.Q4]
- **NFR-2:** The internal attach API exists only as an internal service in
  fulfillment-service: it is reachable by trusted OSAC component identities
  and is not exposed through the tenant-facing public API, the Cloud
  Provider Admin-accessible private API, or any REST gateway.
  [Jira: OSAC-3278]
- **NFR-3:** Attach and detach operations are logged at the same level of
  detail as existing volume create/delete operations, following the
  platform's logging conventions. [Clarify: R1.Q2]

## 4. Acceptance Criteria

On one deployed VMaaS cluster with a real VAST block tier:

- [ ] A tenant user creates a VM with a VAST-backed data disk: the disk
  provisions exactly once, the VM starts with the disk attached, and data
  written inside the VM can be read back.
- [ ] A tenant user creates a VM whose boot disk uses a VAST-backed tier, and
  the VM boots and runs.
- [ ] Stopping and deleting the VM detaches the disk; the disk and its data
  still exist afterwards.
- [ ] Explicitly deleting the disk removes the backing volume from the
  storage array.
- [ ] An induced attach failure is visible as an explicit error state on the
  volume record and is reported to the calling component.
- [ ] Repeated attach requests for the same volume and node do not create
  duplicate attachments.
- [ ] The full flow works with the CSI driver installed on a remote workload
  cluster and on a hub-hosted cluster.
- [ ] A CSP-managed tenant's existing disk flow still provisions and attaches
  as before.
- [ ] A Cloud Provider Admin identity cannot call the internal attach API; an
  OSAC component identity can.

## 5. Assumptions

- DataVolume routing through OSAC CSI with volume ownership attribution
  (OSAC-9317) is complete before this epic's stories are implemented.
- Tenant-scoped credentials for the CSI driver are available from the parent
  feature's credential work; this epic consumes them but does not build them.
- Installing the OSAC CSI driver on a remote workload cluster is available
  for remote-topology validation (currently in review).
- A VAST block tier is deployed and configured on the acceptance cluster.
- Registration for OSAC-managed tenants is performed by OSAC CSI, mutually
  exclusive with the VMaaS-controller registration used by CSP-managed
  tenants.

## 6. Dependencies

- OSAC-9317 — DataVolumes route through OSAC CSI with volume ownership
  attribution (prerequisite).
- Tenant-scoped CSI credential mechanism (tracked under the parent feature,
  OSAC-9179/OSAC-4197) — must land with the parent feature.
- Remote workload-cluster CSI installation capability (in flight) — required
  for remote-topology acceptance.
- OSAC-8958 — OSAC CSI and backend components installed on the VMaaS
  workload cluster (acceptance prerequisite).
- Standalone OSAC CSI workload-cluster installer — the deployed acceptance
  vehicle per the parent feature's definition of done.
- Downstream: OSAC-8972 (NetApp VMaaS block) consumes the shared attach
  capability delivered here.

## 7. Risks

### 7.1 Clean cutover removes the CSI driver's direct vendor-proxy attach path in one release

- **Owner:** Storage architect
- **Mitigation:** The design presents removal versus a transition feature
  flag as an explicit decision point for architect review; OSAC does not
  support in-place upgrades today, which any transition path must account
  for.

### 7.2 A VM may start without its data disk when attach fails

- **Owner:** VMaaS team
- **Mitigation:** Attach failures are recorded as explicit error states
  visible to the calling component; VM-layer reaction policy is a documented
  non-goal for this delivery.

## 8. Open Questions

### 8.1 Should the direct vendor-proxy attach path be removed outright, or kept behind a transition feature flag?

- **Owner:** Storage architect
- **Impact:** Migration strategy for existing CaaS deployments, and the scope
  of the removal work in this epic (Goals, FR-5, and the design's CSI driver
  changes).

---

## Provenance

Authored: revise @ prd 0.13.1 - 07beedd, workspace feat/OSAC-9178-design @ e78461f76
Phases: draft, revise, revise, revise, revise

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.1","ai_workflows":"07beedd","source_repo":"e78461f76","source_repo_branch":"feat/OSAC-9178-design","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
