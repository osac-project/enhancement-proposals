# Clarification Log — OSAC-8104

## Status

- Rounds completed: 3
- Open gaps: 0
- Exit criteria met: Yes

## Round 1 — Scope and ownership

### R1.Q1: Release scope

Which services and storage networking use cases must the first supported delivery cover? Is single-NIC BMaaS with VAST NFS the first supported release or a lab proof within a broader release?

#### Answer

All nine use cases must ship in the same release. A single networking solution should make storage work as expected for BMaaS, CaaS, and VMaaS, with tenant isolation enforced at the network level.

#### Impact

The PRD covers UC-1 through UC-9 for the 0.6 release target. A BMaaS-only lab proof can validate part of the solution but does not change the release scope. Do not assume that any vendor, protocol, or specific implementation has been selected by this answer.

#### Decision (D1)

Deliver one tenant-isolated storage networking capability covering all nine use cases across BMaaS, CaaS, and VMaaS in the same release. No use case is deferred.

Superseded by D5 for UC-5 only. The other eight use cases remain in the same release.

---

### R1.Q1 follow-up: Connectivity versus isolation

What outcome must the feature deliver, and which choices belong in the design rather than the PRD?

#### Answer

Existing storage connectivity already provides reachability. The feature should ensure tenant isolation at the network level. The PRD should describe requirements only; choices about how traffic is carried or how isolation is enforced belong in the design phase.

#### Impact

Treat basic storage reachability as a prerequisite. Describe the observable result: tenant workloads retain access to their own storage endpoints and cannot reach another tenant's endpoints. Clarify the performance and capacity outcomes behind the Jira user story without prescribing a network mechanism.

#### Decision (D2)

The PRD specifies the tenant-isolation outcome and treats basic storage reachability as a prerequisite. It does not prescribe a storage route, use or bypass of NAT, or an enforcement mechanism. Those decisions belong in the design.

---

### R1.Q2: Storage preparation and networking ownership

Who prepares and assigns storage endpoints, and what must this feature do once an endpoint is available to a tenant?

#### Answer

This is a networking feature. Storage preparation belongs to the storage team. The feature must enforce tenant isolation at the network level; it need not specify how storage is prepared.

#### Impact

The storage side making endpoints available and identifying which tenant they serve is a dependency. Do not prescribe whether that work is manual or automated. OSAC-8104 covers enforcing isolation for those endpoints, without requiring tenants or admins to configure networking by hand for each tenant.

#### Decision (D3)

Storage preparation and assignment are outside this networking feature's responsibilities. The feature must enforce network-level tenant isolation for storage endpoints made available to a tenant. This does not change which use cases are in scope.

---

### R1.Q3: Storage management isolation

Is it sufficient that tenant workloads cannot directly reach storage management endpoints and that OSAC acts only on the requesting tenant's storage, or must OSAC's own management traffic also be network-isolated by tenant?

#### Answer

Yes. OSAC may use the same storage management endpoint for multiple tenants if tenant workloads cannot reach it directly and operations performed on a tenant's behalf are limited to that tenant's own storage.

#### Impact

UC-8 and UC-9 remain in scope. This clarification narrows the management guarantee relative to the literal Jira goal, in line with the linked storage requirements discussion. It does not weaken network-level isolation on data paths or require the design to use a shared endpoint.

#### Decision (D4)

Tenant workloads cannot directly reach storage management endpoints. Operations OSAC performs on a tenant's behalf may access only that tenant's storage. Separate management endpoints or per-tenant network paths for OSAC's own management traffic are not required.

Refined by D9: per-tenant separation of OSAC's own management traffic is a
best-effort objective based on backend capabilities.

---

### R1.Q4: VM disk storage on shared hypervisors

Does the data-path network isolation requirement apply when a shared hypervisor opens a storage connection on behalf of a tenant's VM?

#### Answer

This is covered by D1. The tenant isolation guarantee follows the VM disk data path even when a shared hypervisor opens the storage connection. The management-path clarification in D4 does not extend to disk data traffic.

#### Impact

For UC-1, verify that a disk connection made for one tenant can reach its own storage endpoint but cannot reach another tenant's data endpoint, including on shared hypervisors. Leave the enforcement mechanism to design.

---

### R1.Q5: Bare metal with two tenant networks

Should the release require storage access for bare-metal servers attached to two tenant networks, given that BMaaS currently supports only one tenant network attachment per server?

#### Answer

Multi-NIC support is not available today. Remove this case from the PRD requirements.

#### Impact

Record UC-5 as out of scope for this release and retain it as a follow-up candidate. Keep UC-4 for bare metal using its supported single tenant network attachment. Preserve UC-5 in the raw requirements as source history.

#### Decision (D5)

The release does not require bare-metal multi-network or multi-NIC support for storage (UC-5). This overrides D1 for UC-5 only; UC-1 through UC-4 and UC-6 through UC-9 remain in scope across BMaaS, CaaS, and VMaaS.

---

## Round 2 — Release guarantees

### R2.Q1: Storage backend coverage

Must the PRD name particular storage vendors, or should the isolation guarantee apply wherever the underlying storage use case is supported?

#### Answer

Proceed with a vendor-neutral requirement. The PRD does not need to name a backend.

#### Impact

The design and test plan identify which backends validate the requirement. If an in-scope use case relies on a storage capability that is not yet available, record that capability as a dependency rather than dropping the use case.

#### Decision (D6)

Network-level tenant isolation applies to supported storage backends for the in-scope use cases. OSAC-8104 does not introduce new storage vendor or protocol support and does not prescribe a vendor in the PRD.

Superseded by D10 for vendor coverage: the 0.6 PRD must name and require VAST
Data, NetApp, and Pure Storage.

---

### R2.Q2: Performance and capacity

Must enabling tenant isolation meet a storage performance and connection capacity
requirement for 0.6? If so, which outcomes must it preserve or improve?

#### Answer

Do not set numeric targets for 0.6. Make a best effort to avoid introducing known
storage bottlenecks, such as a shared software NAT gateway that would constrain
throughput or connection capacity.

#### Impact

Carry the objective into the PRD without prescribing NAT bypass, RDMA, or
another mechanism (D2). A benchmark against a known-good path can inform design
but is not required for 0.6 acceptance. Network-level data-path isolation
remains a hard requirement.

#### Decision (D7)

For 0.6, avoiding known storage bottlenecks is a best-effort objective, with no
numeric performance or connection-capacity release gate.

---

### R2.Q3: Phase-1 compatibility

What migration, if any, must existing tenants be able to perform when adopting
tenant-isolated storage networking?

#### Answer

There are no tenants onboarded in phase 1. Tenant onboarding starts in phase 2.

#### Impact

The PRD covers tenant onboarding directly into the isolated storage model.
There is no phase-1 tenant population whose workloads or live mounts need to be
migrated.

#### Decision (D8)

Phase-1-to-phase-2 tenant migration is not a requirement for 0.6.

---

### R2.Q4: Readiness and failures

What does each admin need to know about storage networking readiness, and what
can proceed while isolation is not ready?

#### Answer

Each admin should see a readiness status for the part of the workflow they are
responsible for.

Tenant creation and onboarding, and workloads that do not depend on storage, can
proceed while isolated storage is not ready. Storage-dependent provisioning and
storage access wait until the required path is isolated and ready.

Each admin should see storage-network readiness and failure details in the same
place they see storage readiness and details. Follow what storage already does
where an admin has no tenant-wide view.

#### Impact

Match the existing storage readiness surfaces and visibility by role:

- **Cloud Infrastructure Admin:** show network-path readiness and diagnostics
  alongside storage details on the management-cluster Tenant resource.
- **Cloud Provider Admin:** show storage-network readiness alongside the existing
  storage readiness information in the private Tenant API.
- **Tenant Admin:** show storage-network readiness and failure information in
  the existing storage status for affected workloads and volumes in their own
  tenant, without provider-only diagnostics.

Do not infer storage requirements from tenant creation. Existing storage
readiness signals report storage setup, not readiness of the isolated network
path; report them alongside each other without conflating them.

Today the management-cluster Tenant resource holds detailed storage status. The
private Tenant API projects the initial CSP-managed storage onboarding signal,
and the admin Tenant details page does not display it. The public Tenant
API has no tenant-wide storage readiness; tenant-visible storage status is
resource-specific, for example on a volume.

#### Decision (D12)

Isolated storage readiness gates storage-dependent provisioning and access to
the affected storage, not tenant onboarding or workloads that do not depend on
that storage.

#### Decision (D14)

Show storage-network readiness and failure details alongside the corresponding
storage readiness and details for the same admin. Keep storage setup and network
isolation distinguishable.

#### Decision (D15)

For 0.6, match the scope of existing storage readiness and failure reporting.
Do not add a new tenant-wide readiness view or a standalone networking view
for this feature.

---

### R2.Q5: Management isolation across backends

What management-path isolation can 0.6 promise when backends differ in whether
they expose tenant-specific management endpoints?

#### Answer

The storage team confirmed that not all backends support distinct management
endpoints for each tenant. Network-level separation of OSAC's management traffic
by tenant is best effort and depends on backend capabilities.

#### Impact

The design and test plan distinguish backends that can provide tenant-specific
management isolation from those that need a shared endpoint. This qualification
applies only to OSAC-to-storage management traffic (UC-8 and UC-9), not to the
data path or tenant workload access to management endpoints.

#### Decision (D9)

Use tenant-specific management isolation on a best-effort basis where the
backend supports it. A shared management endpoint is acceptable where separate
endpoints are unavailable. Tenant workloads must not directly reach management
endpoints, and operations OSAC performs on a tenant's behalf must be scoped to
that tenant's storage. Network-level isolation of storage data paths is required.

---

### R2.Q6: Required backends and tenant assignment

Which backends must 0.6 support, and may they coexist in the same deployment?

#### Answer

0.6 must support VAST Data, NetApp, and Pure Storage. They may coexist in the
same OSAC deployment. For this release, assume that each tenant uses a single
storage backend; different tenants may use different backends.

#### Impact

The PRD names all three required backends. The design and test plan cover each
backend and verify isolation when tenants on different backends share an OSAC
deployment. A VAST-only test would not validate the release scope. Record any
underlying storage capability gaps rather than silently dropping a backend or
use case.

#### Decision (D10)

Support VAST Data, NetApp, and Pure Storage for 0.6, including coexistence in
one deployment. Scope the release to one storage backend per tenant; mixing
storage backends within a tenant is not required.

D13 removes the one-backend-per-tenant assumption. Required backends and
coexistence in one deployment are unchanged.

---

### R2.Q6 follow-up: Service coverage on each backend

Must each required backend support the in-scope use cases for all three services,
or can backend coverage differ by service?

#### Answer

BMaaS, CaaS, and VMaaS must each work with VAST Data, NetApp, and Pure Storage.

#### Impact

The design and test plan cover all nine service/backend combinations and the
in-scope use cases applicable to each combination. A backend may use a different
supported protocol or endpoint type to deliver the same use case. If an
underlying storage capability is missing, identify it as a dependency rather
than dropping coverage. D9 still governs management-path isolation.

#### Decision (D11)

For 0.6, deliver each in-scope use case on every required backend for the
service or services to which it applies. Covering a use case on one backend
does not satisfy it on the others.

---

### R2.Q7: Backend assignment ownership

Does OSAC-8104 assign storage backends to tenants or require one backend per
tenant?

#### Answer

No. Remove the one-backend-per-tenant assumption. Backend assignment and tenant
storage configuration are the storage team's responsibility. This feature covers
networking only.

#### Impact

Storage supplies the endpoints and their tenant associations as a dependency
(D3). The PRD requires network isolation for the storage made available to each
tenant. It does not require new backend selection at tenant creation or prescribe
how many backends the storage team may assign to a tenant. All nine
service/backend combinations and backend coexistence remain required.

#### Decision (D13)

OSAC-8104 does not assign storage backends or limit each tenant to a single
backend. The feature enforces network isolation for tenant storage supplied by
the storage team.

---

## Round 3 — Deployment scope

### R3.Q1: Provider networking disabled

Must OSAC provide storage-network isolation when OSAC provider networking is
disabled?

#### Answer

No. When OSAC is not provisioning the network path, this feature has no
storage connectivity to isolate.

#### Impact

State the deployment boundary in the PRD. The feature does not change any
provider-owned connectivity a deployment already uses with OSAC provider
networking disabled.

#### Decision (D16)

OSAC-8104 applies only to deployments with OSAC provider networking enabled.

---

## Remaining Gaps

None for PRD drafting.
