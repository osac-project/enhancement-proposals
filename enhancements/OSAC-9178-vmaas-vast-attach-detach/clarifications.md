# Clarification Log — OSAC-9178

## Status

- Rounds completed: 1 (clarification Q&A) + architect-review round
  (2026-12-30) + design-revision round (2026-12-30)
- Open gaps: 0
- Exit criteria met: Yes

## Session decisions summary

D1–D9 (session seeding): epic-level scope; Jira+session as requirements
source; OSAC-7749 obsolete; credentials as dependency; OSAC-9317 assumed
complete; CSP tenants out of scope with mutually exclusive registration;
OSAC-4884 superseded; this epic delivers the internal API; Fulfillment path
replaces direct proxy for CaaS and VMaaS.

D10–D14 (Round 1): caller-agnostic API with VM-lifecycle-only trigger
surface; persisted error states with consumer propagation, VM reaction out of
scope; both deployment topologies; bounded completion without numeric
latency; clean cutover with architect-flagged removal-vs-flag decision.

## Session Decisions (pre-clarify, from working session)

Decisions made while establishing context for this PRD. Recorded here so
`/draft` treats them as binding.

### S1: Design target is the Epic; stories come later

**Question (implicit):** Is this PRD for the Epic OSAC-9178 or one of its
future stories?

#### Answer

The design and PRD target the Epic. Stories will be created from the design
later, in accordance with the agentic flow.

#### Impact

The PRD scopes the whole epic: the internal API, the CSI driver attach
rewrite, the operator/feedback path, and deployed VAST validation. Story
breakdown is out of the PRD.

#### Decision (D1)

PRD and design cover the full epic scope; Jira stories are derived from the
design afterwards.

---

### S2: No PRD exists; requirements come from Jira plus this session

#### Answer

No PRD was published for OSAC-9178 or its parent Feature. Requirements are
drawn from the Jira issues (OSAC-9178, OSAC-8957, OSAC-3278) and the
clarifications in this log.

#### Impact

The PRD is the first formal requirements document for this work; it must
consolidate epic AC, feature DoD, and the OSAC-3278 contract scope into
enumerable requirements.

#### Decision (D2)

Jira epic/feature text plus this clarification log are the authoritative
requirements sources.

---

### S3: OSAC-7749 design is obsolete

#### Answer

The OSAC-7749 design ("Volume API owns VMaaS volume provisioning
end-to-end") will not be implemented as written. It predates the decision to
use osac-csi-driver for VMaaS.

#### Impact

OSAC-7749 is historical context only, not a constraint. The provisioning
path reality (OSAC CSI → private Volume API) is assumed as delivered
infrastructure.

#### Decision (D3)

Do not treat OSAC-7749 as binding; the OSAC CSI provisioning path is the
assumed baseline.

---

### S4: CSI credential work (OSAC-9179) is a dependency, not in-epic scope

#### Answer

Everything related to credentials will be implemented as part of the parent
Feature, but probably not in this epic. The internal attach API must carry
tenant context the same way the existing CreateVolume call does (the CSI
driver is tenant-scoped today).

#### Impact

Credential issuance/mechanics are listed as an external dependency. The PRD
requires tenant-scoped authorization for publish/unpublish, without
specifying the credential mechanism.

#### Decision (D4)

Tenant-scoped identity for the internal API is a requirement; the credential
mechanism (OSAC-9179) is a dependency outside this epic.

---

### S5: DataVolume routing (OSAC-9317) is assumed complete

#### Answer

OSAC-9317 ("Route DataVolumes through OSAC CSI and attribute Volume
ownership") is work-in-progress and will be implemented before this epic's
stories start.

#### Impact

The PRD assumes DataVolumes already route through OSAC CSI with Volume
ownership attribution. Listed as a dependency.

#### Decision (D5)

OSAC-9317 is a prerequisite dependency, not in-epic scope.

---

### S6: CSP-managed tenants are out of scope; registration is mutually exclusive

#### Answer

CSP tenants' DataVolumes do not pass through osac-csi-driver at all — they
keep the existing VMaaS-controller registration and are out of scope for this
design. Registration is mutually exclusive by tenant type: VMaaS-controller
registration for CSP tenants, OSAC CSI registration for OSAC-managed
tenants. There is no dual-registration case.

#### Impact

The "existing CSP-managed path still works" acceptance criterion is a
non-interference requirement. The PRD explicitly narrows OSAC-9185's per-disk
route resolution: no mixed-disk VMs, no per-disk route resolution logic.

#### Decision (D6)

Registration owner is determined by tenant type; dual/mixed registration is
out of scope. CSP-path non-interference must be verified.

---

### S7: OSAC-4884 is superseded

#### Answer

OSAC-4884 was an obsolete planning effort for attach/detach independent of
VAST support. No design exists for it. Its stories may be mined for ideas
only.

#### Impact

OSAC-4884 imposes no requirements. This PRD/design is the operative
requirements and architecture source.

#### Decision (D7)

OSAC-4884 is non-binding reference material.

---

### S8: This epic delivers the internal StorageControlPlane API

#### Answer

The stories created from this design deliver the internal Fulfillment
PublishVolume/UnpublishVolume API itself (proto, server, persistence,
orchestration, authorization). One of the stories adds the API. OSAC-3278
remains the umbrella contract ticket.

#### Impact

The PRD includes the internal API as an in-scope deliverable with its
authorization requirements (per OSAC-3278: CSI/component identities allowed,
CSP-admin access blocked).

#### Decision (D8)

The internal StorageControlPlane API is delivered by this epic; OSAC-3278 is
the contract umbrella.

---

### S9: Fulfillment-mediated attach/detach replaces the direct vendor proxy for both CaaS and VMaaS

#### Answer

The replacement applies to both CaaS and VMaaS deployments. Either the
existing direct-proxy implementation is removed altogether or a transition
flag ("use-direct-proxy-for-attach") is added; the user leans toward removing
it. Whether removal vs. flag is a design decision — flagged to be re-raised
as an explicit open point during design drafting.

#### Impact

The PRD states the end-state requirement: all deployments route
publish/unpublish through Fulfillment. The removal-vs-flag mechanism and any
CaaS migration path are design-phase questions.

#### Decision (D9)

End state: publish/unpublish always route through Fulfillment (CaaS and
VMaaS). Removal vs. transition flag is deferred to design.

---

## Round 1 — lifecycle, failure visibility, acceptance, and migration

### R1.Q1: Attach/detach lifecycle surface and caller-agnostic API

**Question:** Since VM hot-plug and public API changes are out of scope, is
the only attach/detach surface in this delivery the VM lifecycle — publish
when the VM starts (boot and data disks, driven by kubevirt's
VolumeAttachment when the virt-launcher pod schedules), unpublish when the VM
is stopped or deleted — with no attach-existing-disk-at-create (OSAC-5888
territory) and no detach-without-VM-removal? And does anything in this
delivery need to preserve future reusability of the attach path?

#### Answer

Yes, the VM lifecycle is the only trigger surface for this delivery; a VM
hot-plug API is still not needed. However, nothing in the implementation
should prevent future use of the same path: when the osac-csi-driver calls
the Fulfillment attach API, there is no reason that API could not later be
called from, say, the UI or osac-cli. The behavior must be the same
regardless of caller.

#### Impact

The PRD scopes this delivery's trigger surface to the kubevirt/CSI VM
lifecycle (attach at VM start for boot and data disks; detach at VM stop or
deletion) and keeps hot-plug and attach-existing-at-create out of scope. It
adds an explicit extensibility requirement: the internal
PublishVolume/UnpublishVolume API is a Fulfillment-owned, caller-agnostic
volume-attach capability — the CSI driver is its first consumer, not its
defining one. Future callers (UI, CLI, other OSAC components) must get
identical behavior without re-implementation.

#### Decision (D10)

The internal attach/detach API contract must be caller-agnostic and free of
CSI- or VM-lifecycle-specific assumptions; this delivery's only trigger
surface is the VM lifecycle (no hot-plug, no attach-existing-at-create).

---

### R1.Q2: Attach failure visibility and error propagation

**Question:** When attach fails (array error, capacity, connectivity), what
is the minimum user-visible signal this epic commits to? (a) failure state on
the Volume record plus an actionable VM-start error through existing status
surfaces, (b) internal state/logs only, or something in between?

#### Answer

Something in between. The attach error state must be stored in the
fulfillment service as an explicit error on the volume record. The
osac-csi-driver, which polls or gets notified by the fulfillment service,
must also become aware of the error. However, an attach error must not be
required to prevent the VM from starting — a failing data volume should not
necessarily fail the whole VM. Since storage is a low-level infrastructure
component, VM-related logic (how to react to the error) remains out of scope.
As for logs: attach should be logged only in alignment with the logging
strategy of other actions — whether we log volume creation (success or
failure) should determine whether we log attach the same way.

#### Impact

The PRD requires: (1) attach/unpublish failures are persisted as explicit,
first-class error states on the fulfillment Volume record; (2) the error
propagates to the calling consumer (the CSI driver) so it can report the
failure through standard CSI error semantics to Kubernetes; (3) how the VM or
VMaaS reacts to an attach failure is explicitly a non-goal — storage reports
state, VM-layer policy is elsewhere; (4) logging parity with the existing
volume create/delete lifecycle operations rather than a new logging
convention. VM-reaction behavior and richer tenant-facing error reporting are
out of scope.

#### Decision (D11)

Attach/detach failures are persisted as explicit error states on the Volume
record and propagated to the calling consumer; VM-layer reaction to storage
errors is out of scope; logging follows existing volume-lifecycle
conventions.

---

### R1.Q3: Deployment topology and acceptance environment

**Question:** Should the PRD pin deployed acceptance to a remote VMaaS
workload cluster (per the parent feature DoD's "standalone OSAC CSI
workload-cluster installer"), or is hub-hosted VMaaS acceptable for this
epic's validation?

#### Answer

Both deployment topologies must be supported. Assume the osac-csi-driver can
be installed on the VMaaS workload cluster (the target cluster) when it is
different from the hub cluster; it may also be installed on the hub cluster
when the hub cluster is itself the workload cluster. The current origin/main
branch already contains the code that installs the osac-csi-driver on the hub
cluster; the PR enabling installation on a remote target cluster is on the
way.

#### Impact

The PRD requires the attach/detach flow to work in both topologies: CSI
driver co-located with Fulfillment (hub = workload cluster) and CSI driver
remote from the hub. This is precisely the assumption the current direct
vendor-proxy implementation gets wrong, so the design must not assume the
driver and the vendor controller or Fulfillment share a cluster. The
remote-target installer capability (in-flight PR) is listed as a dependency
for remote-topology validation.

#### Decision (D12)

Both hub-hosted (hub = workload cluster) and remote VMaaS workload-cluster
deployments are supported; no co-location assumption between the CSI driver,
Fulfillment, and the vendor controller.

---

### R1.Q4: Attach timeliness requirement

**Question:** Is there a concrete expectation for how long attach should
take under normal conditions (how much latency the Fulfillment-mediated path
may add to VM start time), or should the PRD only require bounded completion
with retries and backoff?

#### Answer

There is no specific number. The PRD should only require bounded completion
with retries and backoff. No numeric latency budget is committed at this
point.

#### Impact

The PRD states a non-functional requirement qualitatively: publish/unpublish
operations complete or fail within a bounded time, with retries and backoff
on transient failures. No numeric target is promised; any measurable latency
budget is deferred to design and testing.

#### Decision (D13)

Attach/detach require bounded completion with retries and backoff; no
numeric latency commitment.

---

### R1.Q5: CaaS migration and direct-proxy removal strategy

**Question:** Do existing CaaS deployments need a transition path (direct
vendor proxy stays functional until clusters are upgraded/reconfigured), or
is a clean cutover in one release acceptable? This also decides whether
"remove the direct proxy entirely vs. keep a transition flag" remains a live
design question.

#### Answer

A clean cutover in one release is the preferred strategy. However, during
review the architects may come to a different conclusion — draw their
attention to this point: mention that alternatively a feature flag (for
example, "use-direct-proxy-for-attach") can be kept, and state that this
requires their decision.

#### Impact

The PRD commits to the end state — the direct vendor-proxy attach path is
removed and all deployments (CaaS and VMaaS) route publish/unpublish through
Fulfillment — with a clean cutover as the working migration strategy. The
design document must present the removal-vs-feature-flag choice as an
explicit open decision point for architect review, documenting the feature
flag alternative alongside the recommended clean cutover.

#### Decision (D14)

Clean cutover in one release is the working strategy; the design must flag
removal vs. feature flag as an explicit architect decision point.

## Remaining Gaps

None — all Round 1 questions resolved. Deferred items tracked for the design
phase:

- Removal vs. feature flag for the direct-proxy path — flagged for architect
  decision during design review (D14)
- CSI driver wait mechanism for async completion (poll, long-RPC, or
  streaming) — deferred by the OSAC-2872 design; the design phase must
  decide
- Idempotency and retry semantics for (volume, node) pairs — design phase
- Kubevirt attach trigger details (VolumeAttachment lifecycle) — design
  phase, informed by D10's caller-agnostic contract

## Round 2 — Architect review (2026-12-30)

Decisions made while addressing the architect review on the PRD pull
request. Where they supersede earlier positions, the earlier entries above
remain as history.

### R2.1: Attachment errors live on the attachment, not the volume

#### Answer

The volume's health and the attachment's health are separate notions: a
volume can be perfectly healthy while an attach or detach fails. Each
attachment is a first-class binding (its own database row and hub custom
resource, following the ExternalIPAttachment pattern) and is the sole
carrier of attachment state, including errors. The volume record stores
nothing about attachments; the volume deletion guard is a live in-use check
against the active bindings.

#### Impact

Supersedes the volume-side error-state wording of R1.Q2/D11. The PRD
failure story records the error on the attachment, keeps the volume's
current attachments visible, and requires propagation to the VM workflow.

#### Decision (D15)

The attachment binding is the sole carrier of attachment state and errors;
the volume record carries no attachment state.

### R2.2: Attachment management inherits the volume permission model

#### Answer

The CSI driver runs in the tenant workload cluster with tenant-scoped
credentials — it is not a trusted hub component. Attachment operations
follow the same permissions as volume operations: performable by identities
authorized to act on the tenant's volumes, and readable by anyone who can
already read them. Attachments stay within the volume's tenant and project.

#### Impact

Supersedes the trusted-component / CSP-admin-carve-out framing of D8 (from
OSAC-3278's original scoping). The PRD carries a Tenant Admin authorization
story; the design EP records the enforcement.

#### Decision (D16)

Attachment permissions inherit the volume permission model; the
trusted-component / CSP-admin-carve-out framing is superseded.

### R2.3: Attachments are a top-level resource, not an internal verb service

#### Answer

The attachment binding is a top-level private-API resource whose
Create/Delete are publish/unpublish and whose Get/List serve polling and
tracking, following the ExternalIPAttachments pattern. The internal
StorageControlPlane verb service from OSAC-3278's original scoping is
superseded. No CLI or REST surface ships in this increment; the CSI driver
is the only caller, and future public exposure is additive on the existing
resource.

#### Impact

The design EP replaces the internal verb service with the resource
service. Multi-attach (several simultaneous attachments per volume, within
one tenant and project) becomes a small future extension of the
binding-per-row model rather than a redesign.

#### Decision (D17)

The attachment binding is a top-level private-API resource; OSAC-3278's
internal verb-service framing is superseded. Multi-attach is future
capability (Out of Scope in the PRD).

### R2.4: Project scoping of attachments is current behavior

#### Answer

Attachment operations validate the caller's tenant and project against the
volume's, the same way volume operations do today. A volume's attachments
stay within its project.

#### Impact

The PRD tenant-ownership story carries the project boundary; the design
validates it at accept time.

#### Decision (D18)

Attachment operations honor tenant and project boundaries.

## Round 3 — Design revision (2026-12-30)

### R3.1: D14 resolved — clean cutover

#### Answer

The direct vendor-proxy attach path is removed outright in one release; no
transition flag ships. The design states the cutover explicitly. The
storage architect may revisit the choice during design review.

#### Impact

The design's Upgrade and Compatibility section states the clean cutover and
its Open questions section is empty. D14 is resolved.

#### Decision (D19)

Outright removal, no transition flag. The storage architect may revisit in
review.

### R3.2: Attachment mutation permissions are driver-only in this increment

#### Answer

Reads (Get, List) inherit volume reads: whoever can read a volume can read
its attachments. Create and Delete are restricted to the CSI driver in this
increment. When the attach-existing flow arrives (attaching a standalone
disk to a VM or CLaaS workload), mutations widen to volume-create
permissions.

#### Impact

The design's API table and Security section state the split. The tech debt
table defers the widening (OSAC-5888). The PRD's Tenant Admin permission
story says the operations are performed only by the tenant's authorized
storage components.

#### Decision (D20)

Attachment reads inherit volume reads now. Mutations are CSI-driver-only
this increment and widen to volume-create permissions with OSAC-5888.

### R3.3: The hub holds wide backend credentials; the driver holds tenant credentials

#### Answer

The hub is part of OSAC and authenticates to storage backends with one wide
credential set per backend, serving all tenants. The CSI driver runs on the
tenant's target cluster and authenticates to Fulfillment with tenant-scoped
credentials (D20). Tenant separation is enforced at the OSAC layer.

#### Impact

The design's flow, diagrams and Security section say the operator reads
backend credentials from the hub Secret. This supersedes the storage
control plane design's per-tenant vendor-secret wording
(`vast-tenant-config-{tenant}`).

#### Decision (D21)

Hub-side vendor interaction uses wide backend credentials for all tenants.
The driver never holds storage credentials.
