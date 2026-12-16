# Volume API owns VMaaS volume provisioning end-to-end

| Field       | Value                                                       |
|-------------|-------------------------------------------------------------|
| Author(s)   | Mark Bramnik <mbramnik@redhat.com>                          |
| Jira        | [OSAC-7749](https://redhat.atlassian.net/browse/OSAC-7749) (design task [OSAC-7321](https://redhat.atlassian.net/browse/OSAC-7321), outcome [OSAC-7318](https://redhat.atlassian.net/browse/OSAC-7318)) |
| PRD         | [prd.md](prd.md)                                            |
| Date        | 2026-11-17                                                  |

# Amendment 1 — implementation-driven revisions (2026-12-01)

The first implementation story of this feature ([OSAC-8034](https://redhat.atlassian.net/browse/OSAC-8034), [osac#2591](https://github.com/osac-project/osac/pull/2591)) went
through architect and storage-team review. Six decisions from that review
amend this design. Each affected section is edited in place below; this
preamble records what changed and why. The Jira stories (OSAC-8034,
OSAC-8040, OSAC-8047, OSAC-8480, epic OSAC-8029) already reflect these
contracts.

| # | Change | Supersedes | Driver |
|---|--------|------------|--------|
| 1 | The owner is an inline oneof of `*LocalReference` arms (the repo's polymorphic-reference pattern, ExternalIPAttachment), not a `VolumeOwner {type, reference}` wrapper. Only the `compute_instance` arm ships; additional owner kinds are added as oneof arms by their own stories. The owner is assigned by the system at creation and immutable afterward — the adoption sentence is removed until the standalone-volume story (OSAC-7318) implements it. | §4.2 owner shape, §4.8, IC-1 | Architect review (rgolangh); single-arm per storage-team review (akshaynadkarni) |
| 2 | Placement data leaves the volume record entirely. The DataVolume name is the volume's own identity, referenced by the CI side from the `Volumes.Create` response — the CI controller computes no storage names. The VM namespace is resolved by the operator's Volume controller through a shared read-only helper (extracted from the CI controller, OSAC-8480), cached once on the Volume CR status before any storage is created. The record carries `disk_key` (which of the owner's disks) and `supplied_hub` (fallback for owner kinds whose hub cannot be calculated). | §4.1 target-location resolution, §4.1 component responsibilities, §4.2 `VolumeTarget`, IC-3 | Storage-team architecture discussion; VMaaS team input on namespace derivation |
| 3 | The disk image reference is resolved at the volume Create boundary to its canonical form (id or name, tenant-scoped), through the same shared resolver the ComputeInstance flow uses. The stored reference carries the resolved identifier when a disk image is set. | §4.3 (new contract), IC-3 | Review (ygalblum): resolution belongs at the boundary that owns the data |
| 4 | The private `Volumes.Create` is create-or-fail: a duplicate name returns `AlreadyExists` uniformly for every caller. Crash recovery is client-side — the CI controller adopts via deterministic name + owner query + spec comparison (OSAC-8047's scope). Server-side idempotency is no longer a Volume API contract; OSAC-8035 is closed. The "exactly one stored volume" invariant is preserved by the unique name-per-tenant constraint plus the client-side adopt. | §4.3 idempotency, §4.6 crash safety, IC-8 | Implementation review (separate session) |
| 5 | Out-of-band Volume CR loss (deleted directly from the hub) is out of scope — the same contract class as direct database manipulation. Recovery is automatic while the owner's NetworkAttachment is still available — the reconciler recreates the CR and the Volume controller re-resolves the namespace. After the attachment is gone (whether through owner deletion or the teardown window, where the attachment is deleted before the owner record), recovery is an operational action. | §4.6 (new note), §4.1 | Storage-team decision |
| 6 | The originally rejected "Volume controller derives placement from the CI" alternative (§6) is partially revived in modified form: the operator resolves the namespace once via a read-only shared helper and caches it on the Volume CR. This differs from the rejected variant in that the cache makes the deletion path self-sufficient (no per-reconcile foreign reads, no dependency on the CI surviving teardown). | §6 note | Storage-team architecture discussion |

# 1. Overview

This design moves VMaaS ComputeInstance disk provisioning into the Volume
API's control loop. Today, disk registration creates Volume records in
fulfillment, while the real storage — CDI DataVolumes on the target
cluster — is created by the AAP `ocp_virt_vm` playbook; the two paths are
correlated only by an ID annotation, and the Volume record's own
vendor-provisioning leg fails for these volumes (OSAC-7670). The design
collapses the two paths into one: the operator's ComputeInstance
controller — which knows the instance's placement — creates volumes
through the private Volume API with the owner, disk image, and disk
key; the operator's Volume controller resolves the placement and
provisions the DataVolume, with
a lifecycle and failure reasons derived from the DataVolume, and
cascade-deleted with the instance. See [PRD](prd.md) for detailed
requirements.

The ComputeInstance create API remains the entry point; the Volume API is
called from it internally, and no public ComputeInstance API changes
[PRD: REQ-7] [User].

# 2. Goals and Non-Goals

## 2.1 Goals

- Select the provisioning strategy per Volume at the Volume CR
  reconciliation point: vendor CSI for volumes without a
  ComputeInstance owner, DataVolume
  creation for ComputeInstance-owned volumes.
- Carry ownership, disk source, and placement on the Volume object so
  the provisioner has everything it needs without reading resources that
  do not belong to it.
- Derive volume state and failure reasons from the DataVolume's actual
  phase and conditions, through the existing operator→fulfillment
  feedback bridge.
- Reuse the existing cross-cluster finalizer chain for cascade delete
  instead of introducing any new agent or garbage-collection mechanism.
- Preserve the exact current DataVolume shape (registry source with
  node pull, blank sources, names, RWO) so VM behavior is unchanged.

## 2.2 Non-Goals

- Standalone volumes, add-disk, remove-disk, transfer, and hot-plug /
  hot-unplug — owned by the parent outcome OSAC-7318.
- A stable name mapping between an OSAC volume and its provisioned
  storage (OSAC-7318). The DataVolume name is the volume's
  deterministic record name, `ci-<ci-id>-<disk-key>` — the name the
  `Volumes.Create` response returns, the CI side references in the VM
  spec, and the Volume controller, deletion path, and adoption matching
  all use. Every reference to the DataVolume name in this design means
  this value.
- Long-lived `PENDING` semantics for standalone volumes — a volume
  waiting for an owner before its target cluster and namespace can be
  resolved (OSAC-7318). This feature introduces `PENDING` as the initial
  state of every volume, with a quick transition to `CREATING` [User].
- Any change to the public ComputeInstance API surface, to networking
  contracts, or to the CaaS/CSI volume path.
- Backfill or migration of existing volumes and instances [PRD: REQ-7].

# 3. Motivation / Background

Currently, each OSAC service creates its own mechanism for provisioning
volumes — the AAP playbook creates DataVolumes for VMaaS, the CSI driver
creates volumes for CaaS. This means there is no single ownership model,
no consistent lifecycle, and no foundation for future capabilities like
add-disk or volume transfer. This design moves VMaaS volume
provisioning into the Volume API so that all volume lifecycle management
goes through one service, owned by the storage team, with a consistent
model that future capabilities can build on.

# 4. Design

## 4.1 Architecture

The provisioning decision moves to the Volume CR, and every component
reads only its own resources. The operator's CI controller — which owns
the ComputeInstance CR and knows its placement — creates the volumes
through the private Volume API with **complete information**: owner,
disk source, and target (namespace and DataVolume name). The Volume
record is therefore stored once, complete from birth, and the Volume CR
is **self-contained**: the operator's Volume controller reconciles
`osacv1alpha1.Volume` CRs and branches on `spec.owner` — CRs without
a ComputeInstance owner take the existing
`VendorProvisioner` path (CaaS, unchanged);
ComputeInstance-owned CRs take a new VMaaS branch that creates and
watches a CDI DataVolume on the target cluster, using only the target
recorded in the CR's own spec. These non-VMaaS volumes are CaaS
volumes created through the osac-csi-driver; they are owned by their
CaaS cluster — a Cluster owner type is future work (OSAC-7318) —
and their vendor-provisioner path is
existing behavior preserved unchanged — standalone volumes (created
without any owner) are likewise a future capability owned by OSAC-7318.
Fulfillment's CI reconciler no longer
performs disk registration at all — it creates the ComputeInstance CR
directly. The AAP playbook keeps creating the VirtualMachine, Secrets,
and optional Service, but no longer creates, resolves storage for, or
deletes DataVolumes.

```mermaid
sequenceDiagram
    participant TU as Tenant User
    participant F as fulfillment-service
    participant H as hub cluster
    participant CI as osac-operator<br/>(CI controller)
    participant VC as osac-operator<br/>(Volume controller)
    participant FB as osac-operator<br/>(feedback controller)
    participant T as target cluster
    participant AAP as AAP job (ocp_virt_vm)

    TU->>F: Create ComputeInstance (disks, disk image)
    F->>H: CI reconciler creates ComputeInstance CR<br/>(no volume calls)
    CI->>H: reads CI CR: resolve VM namespace,<br/>tier→StorageClass (+ JIT)
    CI->>F: calls the private Volume API:<br/>Volumes.Create per disk (owner, disk_image,<br/>disk_key, spec) — create-or-fail,<br/>records persist, start PENDING
    CI->>F: writes status.volumes<br/>on the CI (projection)
    F->>H: volume reconciler creates Volume CRs<br/>on the CI's hub (complete from birth)
    VC->>H: picks up Volume CR:<br/>CR phase → Progressing
    FB->>F: Volumes.Update — fulfillment state<br/>PENDING → CREATING
    VC->>T: create DataVolumes named after the volume,<br/>in the resolved namespace (create-or-adopt)
    VC->>H: Volume CR status: DataVolumeProvisioned
    CI->>AAP: launch provision job (VM only)
    AAP->>T: VirtualMachine references existing DataVolumes
    T-->>VC: DV phase: Succeeded/Failed
    VC->>H: Volume CR phase/conditions<br/>(Ready / Failed)
    FB->>F: fulfillment state<br/>AVAILABLE / FAILED + message
    TU->>F: volume get/list: owner, AVAILABLE/FAILED + reason
```

The diagram shows the create flow. The three osac-operator participants
(CI controller, Volume controller, feedback controller) are **separate
reconcile loops in the same operator binary** — there are no network
boundaries between them; they coordinate through Volume CR conditions.
The diagram deliberately uses each level's own
vocabulary — DataVolume phases (CDI), Volume CR phases (`Progressing`,
`Ready`, `Failed`), and fulfillment `VolumeState` values (`PENDING`,
`CREATING`, …); the state-mapping table below defines the translation.
The key handoffs: the CI controller is a **client** of the Volume API on
both directions of the lifecycle — `Volumes.Create` with owner, disk_image,
and target (one write, complete), and `Volumes.Delete` on teardown. The
volume reconciler reacts to the new records and creates the Volume CRs
on the CI's hub. The Volume controller's pickup of the Volume CR (CR
phase `Progressing`) is the signal for the first feedback write: the
volume feedback controller calls `Volumes.Update`, persisting the
`PENDING → CREATING` transition in fulfillment's database — this write
is asynchronous and does not gate DataVolume creation. The operator
Volume controller is the single writer of DataVolumes; and the feedback
bridge remains the only path from cluster state to fulfillment Volume
status, carrying both the `CREATING` transition and the terminal
`AVAILABLE`/`FAILED` states.

Component responsibilities:

- **fulfillment-service** — the CI reconciler creates the
  ComputeInstance CR directly (disk registration is removed); the volume
  reconciler places CI-owned Volume CRs on the CI's hub instead of
  selecting one at random; CI delete requests volume deletion through
  the private Volume API (`Volumes.Delete`) and never removes volume
  records itself.
- **osac-operator, CI controller** — reads its own ComputeInstance CR,
  resolves placement (VM namespace, StorageClasses incl. JIT, target
  cluster from operator configuration), calls
  `Volumes.Create` per disk with owner, disk_image (the
  DiskImageReference copied verbatim from the CI's
  spec.disk_image, not a resolved
  URL), target, and spec
  (idempotent; §4.6), writes the CI's `status.volumes` projection from
  the Create responses, and launches the AAP job in the same reconcile
  pass — no ordering gate between volume creation and job launch
  (§4.1, benign race).
- **osac-operator, Volume controller** — new VMaaS branch: on each
  reconcile pass, verifies the owner still exists (via
  `ComputeInstances.Get`) and surfaces orphans — marks the volume
  `FAILED` with an "owner not found" message and emits an event;
  deletion is API-initiated only (§4.1 Orphan Detection);
  resolves the StorageClass from the tier; resolves the DiskImage
  via `DiskImages.Get` on the operator's existing fulfillment gRPC
  connection to get the registry URL. The controller creates the
  DataVolume named after the volume, in the namespace resolved via
  the shared read-only helper and cached on the CR status
  (Amendment 1), on the operator's configured remote cluster — the same single target
  cluster the VM itself is placed on, so the volume follows the VM's
  placement (multi-cluster resolution is the §4.8 extension path)
  (create-or-adopt), maps DataVolume status to
  the Volume CR, deletes the DataVolume on Volume CR deletion under a
  finalizer. It never reads the ComputeInstance CR. Pull-secret and
  ServiceAccount management for private registries is owned by the
  OSAC-7339 integration, not this design. Until it lands, this
  release supports public-registry images only: a boot disk
  referencing a private-registry DiskImage fails the import visibly
  (DataVolume `Failed` → fulfillment `FAILED` with the pull error in
  `status.message`).
- **osac-aap, `ocp_virt_vm`** — `create_resources` drops DataVolume
  creation and tier resolution; the VM spec keeps referencing the same
  DataVolume names; `delete_resources` drops DataVolume deletion and the
  DataVolume label sweep.
- **osac-operator, volume feedback controller** — unchanged mechanism;
  its source of truth (Volume CR phase/conditions) now also reflects
  DataVolume state.

### Target-location resolution [PRD: REQ-3] (Amendment 1)

"The same location as the owning ComputeInstance" resolves as a split
by fact, with no placement data on the volume record:

- **Hub:** the fulfillment volume reconciler calculates the hub from the
  owning ComputeInstance's `status.hub` (replacing random hub selection
  for owned volumes), so the Volume CR is co-located with the CI CR.
  The reconcile requeues fail-closed while the owner's hub is not yet
  assigned. Private `disk_key` and `supplied_hub` fields on the record
  support this resolution: `disk_key` identifies which of the owner's
  disks the volume is, and `supplied_hub` is the fallback for owner
  kinds whose hub cannot be calculated — it is ignored when the owner
  kind is calculable (a ComputeInstance owner resolves its hub from
  the owner's status; a supplied hub for such volumes is never
  consulted).
- **Target cluster:** the operator's configured remote cluster — the
  same single target cluster the VM itself is placed on. Never
  represented on the Volume; multi-cluster placement is the §4.8
  extension path.
- **DataVolume name:** the volume's deterministic record name
  (`ci-<ci-id>-<disk-key>`), referenced by the CI side from the
  `Volumes.Create` response. The CI controller computes no storage
  names; the Volume controller names the DataVolume after the volume.
- **VM namespace:** the operator's Volume controller resolves it once
  through a shared read-only helper (extracted from the CI controller's
  NetworkAttachment reconciliation — find the attachment by its
  deterministic name, read the accepted `vm_attachment` namespace;
  tenant namespace with provider networking disabled; OSAC-8480), and
  caches it on the Volume CR **status**. The cache is persisted
  **before** the DataVolume is created, so an absent cache always
  means no storage was created — the deletion path may release the
  finalizer when the cache is absent. The controller requeues while
  the namespace cannot be resolved. The deletion path is
  self-sufficient from the CR: it reads the cached namespace from its
  own status, with no NetworkAttachment, ComputeInstance CR, or CI API
  dependency during cleanup.

The operator obtains target-cluster access through a kubeconfig Secret
supplied by the installer (the same credential AAP launch jobs use
today), consumed through the operator's existing remote-cluster
(multicluster-runtime) client. Compatibility of the remote-cluster
mechanism with provider networking is an open question (§9.1); if it
cannot be resolved, the AAP-transport alternative (§6) keeps this design
intact by swapping only the DataVolume writer.

Out of scope (Amendment 1): out-of-band Volume CR loss — deleted
directly from the hub by an operator — is outside the system's
contract, the same class as deleting a record row from the database
directly. Recovery is automatic while the owner's NetworkAttachment
is still available — the reconciler recreates the CR from the record
and the Volume controller re-resolves the namespace. Once the
attachment is gone (through owner deletion, or the teardown window
where the CI controller deletes the attachment before the owner record
is removed), the namespace cannot be re-derived and recovery is an
operational action, not an automated mechanism.

### State mapping [PRD: REQ-4]

The Volume controller maps DataVolume state to the Volume CR, and the
existing feedback bridge maps the Volume CR to fulfillment `VolumeState`:

| DataVolume | Volume CR | Fulfillment `VolumeState` |
|---|---|---|
| (not yet picked up by the operator — no CR activity) | (no phase) | PENDING |
| Pending, PVCBound, ImportScheduled, ImportInProgress, WaitForFirstConsumer | Progressing | CREATING |
| Any other DataVolume phase (clone, snapshot, Paused, Unknown, …) | Progressing | CREATING — fallback so feedback never stalls or regresses on an unlisted phase |
| Succeeded | Ready | AVAILABLE |
| Failed (+ condition reason/message) | Failed | FAILED, `status.message` = DV condition message |
| (CR deleting, DV delete in flight) | Deleting | DELETING |

While a volume is `CREATING`, the Volume controller copies the
DataVolume's current condition reason and message (for example
`ImportScheduled` stalled because no PersistentVolume matches the
StorageClass) into `status.message`. The message is informational
only — it never drives a state transition, and the volume remains
retryable; a stall surfaces as a persistent `CREATING` with an
explanatory message rather than a false `FAILED`. The same rule
applies to the fallback row: an unrecognized DataVolume phase maps
to `CREATING` with the raw phase name in `status.message`.

**Initial state and the PENDING → CREATING transition.** Every volume
starts in `PENDING`: the private volumes server's `Create` sets it
(previously it set `CREATING`), and the fulfillment volume reconciler's
defaulting matches (UNSPECIFIED → PENDING). `PENDING` represents the
window between "volume record exists" and "the operator has started
provisioning" [User]. The transition to `CREATING` is not set by
fulfillment: the operator writes it on the Volume CR when it picks the
CR up and begins provisioning (phase `Progressing`), and the regular
volume feedback controller loop persists the new state in fulfillment's
database, because the status change must be reflected there for
consistency [User]. In the CI flow this window is short (about a
second); for the future standalone-volume flow `PENDING` will persist
until an attach resolves the target — that long-lived semantics is
OSAC-7318's, not this feature's. The initial state applies to all volume
creation flows, including CaaS/CSI volumes [User].

The `CREATING` observation is **best-effort**: the feedback loop reads
the current Volume CR phase, and a fast-provisioned volume (e.g. a
blank disk) may reach `Ready` before the loop ever observes
`Progressing` — in that case fulfillment records `AVAILABLE` directly
from `PENDING`. Terminal states are always recorded; intermediate
states are recorded when observed. No extra database update is forced
for a transition the system has already passed.

AVAILABLE is defined as DataVolume `Succeeded`, deliberately **not** as
PVC `Bound`: on WaitForFirstConsumer storage classes the PVC binds only
when the VM's virt-launcher pod consumes it, so a Bound-based definition
would never fire before the VM exists [Research: Domain 1].

### Ordering and the benign race

No ordering gate exists between volume creation and VM creation — the
CI controller launches the AAP job in the same reconcile pass that
calls `Volumes.Create`. This is safe because KubeVirt handles a VM
referencing a DataVolume that doesn't exist yet the same as one that
is still importing: the VMI enters `Pending` with reason
`FailedPvcNotFound` (*"PVC does not exist, waiting for it to appear"*)
and proceeds once the DataVolume appears [verified on an OpenShift
Virtualization 4.22 bare-metal cluster]. The `DataVolumeProvisioned`
condition on the Volume CR is informational (observability), not an
ordering gate. Import itself is also not gated: the VM is created
while imports run, and KubeVirt holds the VMI unscheduled until they
finish [Research: Domain 1].

### Deletion flow (cascade delete) [PRD: REQ-5]

Deleting a ComputeInstance cascades to its volumes through the same API
boundaries as creation — with the same responsibility rule: **the
ComputeInstance delete flow never removes volume records itself.** It
issues `Volumes.Delete` per disk through the private Volume API (the
existing `releaseFinalizerAfterVolumeCleanup` chain), so the decision of
what "deleting a volume" means — record removal, Volume CR teardown,
DataVolume deletion — stays inside the Volume API, owned by the storage
team [User]. The CI side only waits for the Volume API's answer before
releasing its own finalizer.

**Resource independence.** Volumes and ComputeInstances are independent
resources: the Volume API never reads or writes the compute_instances
table, and CI-side code never reads or writes the volumes table — all
cross-resource access goes through the respective APIs [User].
`Volumes.Create` stores the owner reference as data without validating
the owner's state; the CI controller is responsible for not creating
volumes for a CI being deleted (it checks the CR's `deletionTimestamp`
before calling Create — natural Kubernetes controller behavior).

**Orphan detection (eventual consistency).** In the rare race where the
CI controller reads a healthy CR but the CI is deleted before the
Create lands, the resulting volume has an owner that no longer exists.
The **Volume controller** detects this on every **non-deleting**
reconcile pass: before creating or managing a DataVolume for an owned
Volume CR whose `deletionTimestamp` is not set, it calls
`ComputeInstances.Get` for the owner reference. If the owner is
`NotFound`, the controller does **not** delete — it marks the volume
`FAILED` with an "owner not found" message and emits an event.
Deletion is API-initiated only: the surfaced volume is cleaned up
through the Delete API, by an operator or a runbook acting on the
event. **Deletion passes skip the owner check entirely**: once the
CR's `deletionTimestamp` is set, the controller proceeds with the
normal deletion path — delete the DataVolume with the UID
precondition, release the finalizer only after the DataVolume and its
PVC are confirmed gone — so the `FAILED` / "owner not found" handling
can never block an API-initiated deletion of a surfaced orphan.
This also makes the check safe against a transient or wrongful
`NotFound` (an incident, a restore): the worst case is a recoverable
`FAILED` state that self-heals on the next pass when the owner
resolves again — never data loss. Because the Volume controller's
reconcile loop runs continuously (triggered by Volume CR events,
DataVolume watch, and periodic re-sync), this catches both the
creation-time race and the case where the owner is deleted after the
volume was already provisioned. No locks or cross-table transactions
are needed; the window is seconds. The owner check handles the
fully-deleted case (`NotFound`); the "deleting but not yet gone"
window is narrowed by the
cascade delete — the CI delete flow lists volumes by owner and
deletes them before the record is removed — but a Create that
commits after that listing is not caught by the cascade. Such a
volume becomes a surfaced orphan: it is marked `FAILED` with
"owner not found" and keeps any already-allocated DataVolume until
an operator invokes the Delete API. This is an accepted trade-off:
the race window is seconds wide, the orphan is fully visible
(event, owner query), and cleanup is a single API call — a
re-checking loop in the CI finalizer could not fully close the
window and would add delete-flow complexity. No supported flow can
orphan a Volume CR: the
record's finalizer holds the record in the database until the CR
(and its storage) is deleted, so the reconciler always completes
cleanup before the record disappears. A stale CR — record gone, CR
still on the hub — can only result from out-of-band manipulation
(deleting the record row directly in the database, or a restore
losing recent writes), which is outside the system's contract;
recovering from that is an operational action, not an automated
mechanism. The design's invariant is **eventual**: storage for a
deleted record is cleaned up eventually (within seconds in the
common case) — not instantaneously.

**Provisioning-vs-deletion ordering.** The ComputeInstance delete API
rejects deletion while the instance is in a provisioning state
(`STARTING`) with `FailedPrecondition` — the tenant retries after
provisioning completes or fails. This eliminates the
provision/deprovision job race: the deprovision job always runs
against a fully-provisioned (or failed) instance, never against an
in-flight provision job.

```mermaid
sequenceDiagram
    participant TU as Tenant User
    participant F as fulfillment-service
    participant H as hub cluster
    participant CI as osac-operator<br/>(CI controller)
    participant VC as osac-operator<br/>(Volume controller)
    participant FB as osac-operator<br/>(feedback controller)
    participant T as target cluster
    participant AAP as AAP job (ocp_virt_vm)

    TU->>F: Delete ComputeInstance
    F->>H: delete ComputeInstance CR
    CI->>AAP: deprovision job (VM only)
    AAP->>T: halt + delete VirtualMachine, Secrets, Service
    F->>F: CI cleanup calls the Volume API:<br/>Volumes.Delete per disk
    F->>H: volume reconciler deletes Volume CRs
    VC->>T: deletes DataVolumes by volume identity<br/>(foreground, holds while PVC in use)
    T-->>VC: DataVolumes and PVCs gone
    VC->>H: release DV finalizer → Volume CRs removed
    FB->>F: feedback: DELETING → records archived
    TU->>F: volume get/list: volumes no longer listed
```

The diagram shows the delete flow. The three osac-operator participants
(CI controller, Volume controller, feedback controller) are separate
reconcile loops in the same operator binary, as in the create flow. The
key handoffs: the CI delete
path's only storage action is the `Volumes.Delete` call — record,
Volume CR, and DataVolume teardown all belong to the Volume API's
components; the AAP deprovision job deletes the VM, Secrets, and
optional Service, and no longer touches DataVolumes.

The chain, each link holding until the next verifiably completes (the
same "don't release until clean" semantics as OCM's Foreground deletion
[Research: Domain 3]):

1. Fulfillment's ComputeInstance finalizer — released only after every
   disk's Volume record is gone or in a terminal deleting state
   (existing `releaseFinalizerAfterVolumeCleanup` behavior). The cleanup
   lists the CI's volumes **by owner query** (`Volumes.List` filtered on
   `owner.reference`), never trusting the `status.volumes` projection —
   the owner field in the volumes table is the source of truth, so a
   crash window that left the projection incomplete cannot orphan a
   record.
2. Volume record deletion — the volume reconciler removes the Volume CR
   from the CI's hub.
3. The `osac.openshift.io/volume-datavolume` finalizer on the Volume CR
   — the operator's Volume controller deletes the DataVolume named by
   the volume's own identity and cached namespace on the target cluster, **with
   foreground propagation**, and releases the finalizer only once the
   DataVolume *and its PVC* are gone. The lookup does not depend on
   the ComputeInstance CR existing.

   *Foreground propagation* is a built-in Kubernetes garbage-collection
   mode (`propagationPolicy: Foreground` on the delete call): the owner
   object is marked deleting and **typically stays in Terminating until
   its blocking dependents are removed**. (A dependent blocks only when
   it carries `blockOwnerDeletion: true` and is visible in the garbage
   collector's cache, so foreground propagation alone is not a hard
   guarantee — see the authoritative check below.) It
   is not the default (the default, background propagation, removes the
   owner object immediately and cleans dependents later). Here the PVC
   is a dependent of the DataVolume, and while the VM still uses the
   disk, Kubernetes PVC protection holds the PVC.
   The **authoritative guarantee** is the controller's explicit check:
   the finalizer is released only after the controller has verified
   that **both** the DataVolume object and its PVC are gone. Foreground
   propagation is chosen as defense in depth: it keeps the DataVolume
   object visible in Terminating during the wait, making the PVC-held
   window observable and the check robust — but the finalizer does not
   depend on it. Note
   that PVC protection tracks the consuming
   pod, not the VirtualMachine object, so the PVC may release before
   the VM object is deleted; the design's guarantee is that no storage
   permanently outlives the volume record, not a VM-object deletion order. Even
   under background propagation the explicit PVC check would prevent
   premature release; what would be lost is the observable Terminating
   state and the defense-in-depth of the DataVolume object remaining
   present.

Two semantics the diagram cannot show:

- **Concurrency, not choreography.** The record cleanup and the VM
  teardown start together once deletion begins; there is no hard
  sequencing between "VM gone" and "DataVolume delete requested", and
  none is needed. The guaranteed invariant is that **no storage
  permanently outlives the volume record**: the DataVolume typically remains in
  Terminating (foreground propagation) while its PVC is held —
  Kubernetes PVC protection tracks the *consuming pod*, so the PVC
  releases when the deprovision job halts the VM and the
  virt-launcher pod terminates, which may precede VM-object deletion —
  and the finalizer releases only after the controller's explicit
  check confirms both the DataVolume and its PVC are gone (§4.6).
  VM-object deletion order is explicitly not a guarantee of this
  design. A stale Volume CR (record deleted out-of-band, CR still on
  the hub) is outside the system's contract — see §4.5: no supported
  flow can orphan a CR, because the record's finalizer holds the
  record until the CR and its storage are gone. Recovering from
  out-of-band manipulation is an operational action.
- **The future preserve option.** The PRD deletes volumes automatically
  "for now"; preserving a volume when its ComputeInstance is deleted is
  the remove-disk/detach territory of OSAC-7318. This design enables it
  structurally: because ownership is a field on the Volume rather than a
  naming convention, preserve-on-delete becomes a policy decision at the
  cleanup step (skip the `Volumes.Delete` for selected volumes), not a
  re-architecture.

## 4.2 Data Model / Schema Changes

### Fulfillment proto (`proto/private/osac/private/v1/volume_type.proto`)

```protobuf
// VolumeSpec additions (all immutable after creation, Amendment 1):
message VolumeSpec {
  // ... existing storage_tier, size_gib, access_mode, topology ...

  // Owner of the volume: the workload that owns this volume's
  // lifecycle. At most one owner field may be set; unset means no
  // workload owns the volume. The owner is assigned by the system at
  // creation and is immutable afterward: no owner-to-owner moves and
  // no clearing. Ownership confers GC parenthood, quota and metering
  // attribution, and attach rights. A Volume is never a valid owner
  // of another volume. Additional owner kinds are added as oneof
  // arms by their own stories.
  oneof owner {
    // ComputeInstance that owns this volume.
    //
    // Must reference an existing ComputeInstance in the same tenant
    // and project as this Volume. The volume may be created before
    // the ComputeInstance is provisioned; ownership does not require
    // the instance to be running.
    ComputeInstanceLocalReference compute_instance = 5 [(buf.validate.field).cel = {
      id: "volume_owner_compute_instance_id"
      message: "compute_instance must have a non-empty id"
      expression: "this.id != ''"
    }];
  }

  // Disk image the volume is provisioned from, for image-backed boot
  // disks. Absent for blank disks. Private. The reference is resolved
  // to its canonical form at creation through the same shared
  // resolution the ComputeInstance flow uses: a name-only reference
  // selects the image by name within the volume's tenant, an
  // identifier selects it directly.
  DiskImageReference disk_image = 8 [
    (cleanapi.field).private = true,
    (buf.validate.field).cel = {
      id: "volume_disk_image_selector"
      message: "disk_image must have an id or a name when set"
      expression: "this.id != '' || this.name != ''"
    }
  ];

  // Disk key on the owning workload ("boot", "disk-1", ...).
  // Identifies which of the owner's disks this volume is; the Volume
  // controller uses it with the owner reference to resolve placement.
  // Absent for volumes without a ComputeInstance owner. Private.
  optional string disk_key = 9 [(buf.validate.field).string.min_len = 1, (cleanapi.field).private = true];

  // Hub supplied by the writer for owner kinds whose hub cannot be
  // calculated from the owner's record. Ignored when the owner kind
  // is calculable (a ComputeInstance owner resolves its hub from the
  // owner's status); trusted otherwise. Private.
  string supplied_hub = 10 [(cleanapi.field).private = true];
}
```

No `VolumeTarget` message exists on the record: the DataVolume name is
the volume's own identity and the VM namespace is resolved and cached
by the operator's Volume controller (§4.1, Amendment 1). There is no
`volume_common_type.proto` — the owner oneof lives inline in
`volume_type.proto`, typed with the existing public
`*LocalReference` messages.

Validation rules (protovalidate, not duplicated in Go):

- `owner` is either fully absent (CaaS volumes, owned by their cluster)
  or has both
  `type` and `reference` set; `type` must be `COMPUTE_INSTANCE` in this
  feature, and `reference` is non-empty. Consumers (CI-delete cleanup,
  same-tenant authorization) read `reference` directly — it is uniform
  across owner kinds.
- `disk_image` is set for boot disks (a DiskImageReference with
  non-empty `id`), absent for blank additional disks. Pull
  configuration (URL, pull method, pull secret) is owned by the
  referenced DiskImage, not carried on the Volume.
- The private volumes server rejects `owner` on public Create/Update
  paths with `InvalidArgument` ("owner is system-managed"), matching the
  treatment of other system-managed fields. `disk_image`, `disk_key`, and
  `supplied_hub` are accepted only on the private (system) path.
- The operator's create path requires the owner arm and `disk_key`
  for owned volumes, and `disk_image` for boot disks — a VMaaS
  boot-disk volume is created with exactly one owner, a known image,
  and a known disk [PRD: REQ-1] [User] (Amendment 1).
- Owned volumes are created without the vendor-path topology
  placeholder — the DataVolume branch handles placement through the
  target cluster's scheduler; vendor-side topology constraints do not
  apply to the DataVolume path.

`owner` is a public field (visible in volume get/list within the
tenant — the PRD's ownership-visibility story); `disk_image`,
`disk_key`, and `supplied_hub` are private (Amendment 1). The owner
is an inline oneof of `*LocalReference` arms — additional owner
kinds are added as oneof arms by their own stories, and an
attachment representation can be added alongside it later without
reshaping the field [Research: Domain 2].

`disk_image` is a `DiskImageReference` — the same existing type used
by `ComputeInstance.spec.disk_image`, following the OSAC
fullResourceReference standard (`id`, `name`, `project`, `shared`) —
the CI controller copies its reference verbatim, and the CRD
projection keeps the full shape. The DiskImage is the single source of
truth for image-pulling
configuration (URL, and when OSAC-7339 lands, pull secrets and
certificates). The Volume controller resolves the reference via
`DiskImages.Get` on its existing fulfillment gRPC connection (it already
calls `Volumes.Update`/`Volumes.Signal` for feedback) and creates the
DataVolume from the resolved details. When `disk_image` is absent, the
disk is blank. Source-type polymorphism (registry, snapshot, PVC, etc.)
lives in the DiskImage, not in the Volume API — when new source types
are supported, `DiskImageSpec` changes and the Volume controller adapts
its resolution, but the Volume's `spec.disk_image` reference does not
change. SA/Secret creation for private-registry pulls (ServiceAccount
with `imagePullSecrets`, `spec.serviceAccountName` on the DataVolume) is
owned by the OSAC-7339 integration, not this design.

The `VolumeState` enum gains `VOLUME_STATE_PENDING = 6`, appended after
the existing values 0–5 to preserve wire compatibility. `Create` and the
reconciler defaulting set `PENDING` as the initial state for every
volume (see the state mapping in §4.1); `CREATING` arrives only through
the feedback path once the operator has started provisioning [User].

### Database

No schema migration. Volumes are stored as JSONB blobs; `owner`,
`disk_image`, `disk_key`, and `supplied_hub` are additive fields within
the blob (Amendment 1). Existing rows without them are unaffected
(CaaS volumes).

`Create` writes **only the volumes table** — no cross-resource side
effects. The ComputeInstance's `status.volumes` is a **projection**,
maintained by the operator's CI controller from the Create responses
(and healable at any time from `Volumes.List` filtered by owner);
it is eventually consistent by design, and during the short window the
truth is discoverable from the other direction — the volume itself
carries its owner.

### CRD changes (`osac-operator/api/v1alpha1`)

```go
// VolumeSpec additions, all immutable (Amendment 1):
type VolumeSpec struct {
    // ... existing StorageTier, SizeGiB, AccessMode, Topology ...
    // Owner: the workload that owns this volume's lifecycle. At most
    // one owner field may be set; unset means no workload owns the
    // volume. The owner is assigned by the system at creation and is
    // immutable afterward — no owner-to-owner moves and no clearing.
    // CaaS volumes are owned by their CaaS cluster, for which a
    // dedicated owner arm is future work.
    ComputeInstance *ComputeInstanceLocalReference `json:"computeInstance,omitempty"`
    // DiskImage references the DiskImage catalog object.
    // Absent for blank disks.
    DiskImage *DiskImageReference `json:"diskImage,omitempty"`
    // DiskKey is which of the owner's disks this volume is ("boot",
    // "disk-1", ...), projected from the record. The Volume controller
    // uses it with the owner arm to derive the DataVolume name
    // (`ci-<owner-id>-<disk-key>`).
    // +kubebuilder:validation:MinLength=1
    DiskKey string `json:"diskKey,omitempty"`
}

// ComputeInstanceLocalReference follows the OSAC localReference
// standard, carried verbatim from the ComputeInstance reference.
type ComputeInstanceLocalReference struct {
    // +kubebuilder:validation:MinLength=1
    ID string `json:"id"`
    // +kubebuilder:validation:Optional
    Name string `json:"name,omitempty"`
}

// DiskImageReference follows the OSAC fullResourceReference standard
// ({id, name, project, shared}) — copied verbatim from the CI spec.
type DiskImageReference struct {
    // +kubebuilder:validation:MinLength=1
    ID string `json:"id"`
    // +kubebuilder:validation:Optional
    Name string `json:"name,omitempty"`
    // +kubebuilder:validation:Optional
    Project string `json:"project,omitempty"`
    // +kubebuilder:validation:Optional
    Shared bool `json:"shared,omitempty"`
}

// VolumeStatus additions (Amendment 1):
type VolumeStatus struct {
    // ... existing Phase, Conditions, ... ...
    // The Volume controller caches the resolved VM namespace here
    // before creating the DataVolume; the deletion path reads it
    // from its own status — self-sufficient, no dependency on the
    // NetworkAttachment or the ComputeInstance CR surviving teardown.
    // (The exact field shape is the Volume controller story's
    // contract, OSAC-8040.)
}
```

No `Target` field exists on the CRD spec. The owner arms carry
presence-stable immutability rules
(`has(self.X) == has(oldSelf.X)` plus value equality) and an
at-most-one-owner rule — never adopt, never move between kinds,
never clear. Only the `compute_instance` arm ships; additional arms
are added by their owner-kind stories.

New condition type `DataVolumeProvisioned` (true once the DataVolume
object exists and is adopted by this controller) with reasons such as
`Created`, `Adopted`, `CreateFailed`, `Deleting` — informational
(observability), not an ordering gate (§4.1). A new finalizer
(`osac.openshift.io/volume-datavolume`) holds Volume CR deletion until
the DataVolume is gone. **The finalizer is scoped to the owned-volume
branch only** — it is added after the owner dispatch (the controller
has confirmed an owner arm is set) and is never
installed on CaaS/CSI volumes (no ComputeInstance owner), which have
no DataVolume to
clean up. **The finalizer is persisted before any DataVolume is
created** — it is the first action in the Volume controller's
reconcile pass (after owner dispatch), so a Volume CR cannot be
removed while its DataVolume still exists. If a deletion request
arrives before the controller has added the finalizer (the controller
checks `deletionTimestamp` at the start of each pass and skips
DataVolume creation if set), no DataVolume is created and the CR is
allowed to go.

**DataVolume deletion safety.** Before deleting a DataVolume, the
controller verifies the `osac.openshift.io/storage-volume-id`
annotation matches the Volume CR's own id, and the delete is issued
with a **UID precondition** (the UID of the checked object) so a
replacement DataVolume taking the same name between the check and the
delete is not removed. If the annotation check finds the DataVolume
belongs to another volume (name collision), the controller does not
delete it — it **releases the finalizer after confirming that no
storage owned by this volume remains** (the colliding DataVolume is
not ours to clean up), and surfaces the collision as a condition on
the Volume CR for investigation.

The ComputeInstance CR **loses** `spec.diskVolumeIDs` — with placement
carried on the Volume itself, no component needs the id map on the CR
(the operator's Create responses and the owner query cover every
consumer), and the VM references DataVolumes by name as before. The
public `ComputeInstance.status.volumes` field keeps its shape, but its
writer moves: the operator's CI-status update path now includes it in
its update mask (today the CI feedback controller deliberately excludes
it, OSAC-6608, because fulfillment's registration wrote it — that
exclusion is reversed by this design), and fulfillment no longer writes
it.

## 4.3 API Changes

No new RPCs. The Volumes service (`List`, `Get`, `Create`, `Update`,
`Delete`, `Signal`) and the ComputeInstances service keep their shapes.

- **Public Volume type:** `spec.owner` becomes visible in Get/List
  responses (previously the field did not exist). Responses for
  CaaS/CSI volumes render it absent. Additive, non-breaking.
- **Public Volume Create/Update:** requests containing `spec.owner` are
  rejected with `InvalidArgument` — owner is system-managed.
- **Private Volume Create (operator path):** accepts the owner arm,
  `disk_image`, `disk_key`, and `supplied_hub` (Amendment 1). These
  fields are accepted only on the private (system) path — they do not
  exist on the public proto type. The owner arm and `disk_key` are
  required for owned volumes; `disk_image` is required for boot disks
  (resolved to canonical form at the boundary); `supplied_hub` is
  required only for owner kinds whose hub cannot be calculated. The call is
  **create-or-fail** (Amendment 1): a duplicate name returns
  `AlreadyExists` uniformly for every caller; no caller-based behavior
  split. Create never mutates. Crash recovery and retries are
  client-side: the CI controller receives `AlreadyExists`, lists
  volumes by owner, matches the deterministic name, compares the
  spec, and adopts on match or fails on mismatch (§4.6). The unique
  name-per-tenant constraint still guarantees exactly one stored
  volume for repeated identical requests — the arbitration moved from
  the server to the caller.
  Create stores the owner reference as data without validating the
  owner's state — resource independence means the Volume API never
  reads the compute_instances table (§4.1, orphan detection).
- **ComputeInstance status:** `status.volumes` keeps its shape; the
  operator's CI-status update path now writes it (mask change above),
  as a projection of the volumes table (queryable by owner).
- **Volume status:** `status.message` now carries DataVolume failure
  reasons (see IC-2).

Example — volume get after CI creation:

```json
{
  "id": "vol-01j...",
  "metadata": { "name": "ci-<ci-id>-boot", "tenant": "tenant-a" },
  "spec": {
    "storageTier": "tier-netapp-san",
    "sizeGiB": 10,
    "accessMode": "READ_WRITE_ONCE",
    "owner": { "type": "COMPUTE_INSTANCE", "reference": "ci-01a1..." }
  },
  "status": { "state": "AVAILABLE", "message": "" }
}
```

Example — failed import:

```json
{
  "spec": { "owner": { "type": "COMPUTE_INSTANCE", "reference": "ci-01a1..." } },
  "status": {
    "state": "FAILED",
    "message": "DataVolume import failed: registry import: unauthorized"
  }
}
```

## 4.4 Scalability and Performance

Impact is bounded by ComputeInstance disk counts (today's deployments
show 1–5 disks per instance; volume counts scale linearly with
instances). The Volume controller adds one remote-cluster watch per
target cluster for DataVolumes (single target cluster in this deployment
model) and no other cross-resource reads — placement arrives on the
Volume CR itself (the status cache), so there is no per-reconcile
ComputeInstance CR lookup. Fulfillment adds three fields to the JSONB
blob — no query-path changes. AAP job payloads shrink (no storage-class
resolution, no DataVolume tasks). No new retention concerns: DataVolumes
live exactly as long as their Volume CRs.

## 4.5 Security Considerations

The design inherits the existing security model. Tenant isolation is
unchanged: the owner is stamped by the operator's private create path,
which sets the volume's tenant from the owning ComputeInstance (the CR's
`osac.openshift.io/tenant` annotation) — a volume and its owner are
same-tenant by construction, and public visibility rules
(tenant-scoped List/Get) apply to the owner field as to every other
field. DataVolumes created on the target cluster carry
`osac.openshift.io/tenant` (an improvement over today's AAP-created
DataVolumes, which deliberately carry only the volume-ID annotation) and
the `osac.openshift.io/storage-volume-id` annotation. The target-cluster
kubeconfig is a mounted Secret reused from the AAP credential path —
never logged, never serialized into job vars. The registry URL is
resolved from the referenced DiskImage via `DiskImages.Get` at
provisioning time and passed through to the DataVolume registry
source; no credentials are embedded in the Volume API or the Volume
CR (private-registry pull credentials are OSAC-7339's work).

## 4.6 Failure Handling and Recovery

| Failure | Behavior | Recovery / user visibility |
|---|---|---|
| Operator down or Volume CR not picked up | Volume stays `PENDING` — the record exists in fulfillment, no CR activity | User sees `PENDING`, which distinguishes "not picked up" from "provisioning in progress"; transitions resume when the operator does |
| DataVolume create fails (API error, missing SC, missing namespace) | Volume controller requeues with backoff; Volume CR condition `DataVolumeProvisioned=False` reason `CreateFailed`. The job launches in the same pass as Volumes.Create (§4.1); DataVolume creation happens asynchronously and may fail at any point — if the VM is created, its VMI is held by KubeVirt waiting for the missing DataVolume; if the job itself fails (AAP unreachable, namespace missing), the existing job retry path applies | The failing volume shows `CREATING` with the create error in `status.message`; the CI reports which disks are not ready and why |
| Registry import fails | DV phase `Failed`; Volume CR phase `Failed`; feedback bridge sets fulfillment `FAILED` with the DV condition's reason/message | `status.message` carries the importer's exit reason (REQ-4's visible failure) |
| Operator restarts mid-provision | Create-or-adopt: the controller finds the existing DV by name + `storage-volume-id` annotation and adopts it; CDI rejects spec updates, so the controller never re-applies the spec [Research: Domain 1] | No duplicate storage; states converge |
| AAP job fails after DVs created | VM not created; volumes remain `AVAILABLE`; CI reports the job failure and the job retry path re-runs (existing engine semantics) | Volumes are not deleted — they belong to the CI, which still exists |
| DataVolume deletion blocked by PVC-in-use during CI teardown | The Volume controller deletes the DV with foreground propagation; the DV stays Terminating while Kubernetes PVC protection holds its PVC (the consuming virt-launcher pod still mounts the disk); the CI deprovision job halts the VM, terminating the pod, which releases the PVC — this may precede VM-object deletion — and the DV then completes | Volume CR finalizer holds deletion until the DV and its PVC are gone; volume shows `DELETING` for the duration |
| Target cluster unreachable | Volume controller requeues; volume stays `CREATING`/`DELETING` with message | Existing hub-unreachability handling applies (hub decommission path unchanged) |
| Orphaned DataVolume (Volume CR deleted out-of-band) | While the NetworkAttachment is still available (normal operation): the reconciler recreates the CR, the Volume controller re-resolves the namespace and re-creates or adopts the DV by name — automatic recovery. After the attachment is gone (owner deleted, or the teardown window where the CI controller deletes the attachment before the owner record): out of scope per Amendment 1 — operational recovery, not automated | Automatic while the attachment is available; manual after |
| ComputeInstance CR recreated out-of-band (lost and rebuilt with a new generated `vm-*` name) | The DataVolume name is derived from the volume's identity, not the CR name, so storage is unaffected; the CI controller's Create retry hits `AlreadyExists` and the client-side adopt resolves the record | Surfaced on the CI if the spec differs on adopt — never silent duplicate storage. A truly stable volume→storage name mapping is OSAC-7318's, deliberately out of scope |

### Crash safety (replaces the registration claim machine)

OSAC-6037's two-phase registration claim machine
(NEVER_ATTEMPTED / UNKNOWN / NON_COMMITTED_FAILURE / RESOLVED) is
**superseded**. The new model is level-triggered reconciliation plus an
deterministic name + client-side adopt — the database holds "real" change only once no
matter how many times the operator calls [User]:

- **Retry loop (free, from Kubernetes):** the CI controller does not
  remember where it stopped; every reconcile pass looks at the world
  and does what is missing (create missing volumes, wait for DVs,
  launch the job). A crash anywhere simply loses one pass; the next
  pass — event-driven or periodic re-sync — continues.
- **Deterministic name + client-side adopt (Amendment 1, supersedes
  server-side idempotent Create):** the "lost answer" window — the
  server committed the record but the controller crashed before
  reading the response — resolves when the CI controller's next pass
  receives `AlreadyExists`, lists volumes by owner, matches the
  deterministic name (`ci-<ci-id>-<disk-key>` — the resume token),
  compares the spec, and adopts on match; a spec mismatch fails the
  CI naming the conflicting field. The comparison keys on the
  immutable identifying fields — storage tier, size, access mode,
  and `disk_image.id` — not literal full-spec equality: the stored
  `disk_image` is the canonical resolved form (carrying tenant,
  project, and shared fields the raw request may not have), so a
  literal comparison would report a mismatch for a perfect retry.
  For boot disks, the identifier is always present in the comparison
  input: the ComputeInstance's `spec.disk_image` is resolved to its
  canonical form at ComputeInstance creation, so the CI controller's
  Create retry carries the resolved identifier and the comparison
  reads it directly. For blank disks (no `disk_image` on either
  side), the comparison treats both-absent as a match. Concurrent identical requests are
  arbitrated by the unique name-per-tenant constraint (the loser
  adopts). The "exactly one stored volume" invariant is preserved —
  by the constraint plus the client-side adopt rather than
  server-side dedup. OSAC-8035 (server-side idempotency) is closed.
- **Error classification (one rule):** permanent errors
  (`InvalidArgument`, `FailedPrecondition` — e.g. an invalid tier or
  source) stop the retry loop and surface as a failure reason on the
  CI/volume; transient errors ride the loop's backoff.
- **`status.volumes` healing:** a crash between `Volumes.Create` and
  the projection write is healed on the next pass — the CI controller
  re-derives the projection from the Create responses or from
  `Volumes.List` filtered by owner, then stores it.
- **Single-resource writes:** `Create` touches only the volumes table;
  the projection is maintained by the CI controller, and CI-delete
  cleanup queries by owner rather than trusting the projection — so no
  crash window can orphan a record.
- **Orphan detection (eventual consistency):** if a rare race creates
  a volume whose owner has been deleted (the CI controller read a
  healthy CR, but the CI was removed before the Create landed), the
  **Volume controller** detects it on every non-deleting reconcile
  pass — it calls `ComputeInstances.Get` for the owner reference, and
  if the owner is `NotFound`, marks the volume `FAILED` with an
  "owner not found" message and emits an event (§4.1). Deletion
  passes skip the owner check, so an API-initiated deletion of a
  surfaced orphan proceeds normally. Deletion remains API-initiated
  only; a transient `NotFound` self-heals on the next pass. The Volume
  controller's reconcile loop runs
  continuously (CR events, DataVolume watch, periodic re-sync), so
  both the creation-time race and late owner deletion are caught.
  No locks or cross-table transactions are needed; the window is
  seconds.

## 4.7 RBAC / Tenancy

- **Operator hub RBAC:** the operator ClusterRole gains
  `cdi.kubevirt.io datavolumes` verbs `create`, `update`, `patch`,
  `delete` (today: get/list/watch only)
  [Codebase: osac-operator/config/rbac/role.yaml]. The chart clusterrole
  is updated in the same change.
- **Target cluster:** the remote kubeconfig's identity must be allowed
  to manage DataVolumes (`get`, `list`, `watch`, `create`, `update`,
  `patch`, `delete`), read PersistentVolumeClaims (`get`, `list`,
  `watch`), manage StorageClasses (`get`, `list`, `create`,
  `update`, `patch`, `delete` — required by the JIT StorageClass
  creation in IC-5), The PVC read is
  required by the
  finalizer's explicit check that both the DataVolume and its PVC are
  gone (§4.1). This is the same
  credential AAP jobs use today, which already creates and deletes
  DataVolumes, reads PVCs, and creates StorageClasses there — no new
  privilege is introduced,
  only a new client. A Forbidden read on any of these resources is
  treated as a retryable
  error: the controller requeues with backoff and emits an event
  naming the missing permission; the finalizer is never released on
  an unreadable PVC.
- **Fulfillment tenancy:** no new roles or policies. `spec.owner` is
  subject to the existing tenant-scoped visibility; the operator's
  private create path is the only writer (enforced by validation, §4.3).

## 4.8 Extensibility / Future-Proofing

**Multi-cluster target placement.** The Volume deliberately carries
no target-cluster field. Today the operator configures a single
remote cluster, and the volume follows the VM's placement by
construction (both use the same configured cluster). When
multi-target-per-hub support arrives, the volume must follow the
owning VM's placement decision — which is known to the VM's
controller at placement time, not necessarily at volume-create time —
so the resolution belongs at reconcile time in the operator, not as a
value frozen into the generic Volume spec (where it would also be
VMaaS-specific data in a spec whose owner model is polymorphic:
Cluster for CaaS, BareMetalInstance for BMaaS) [User]. A
target-cluster field, if one is ever needed, is an additive optional
extension introduced together with the multi-cluster placement
design that defines its semantics.

The ownership field is a typed reference (`type` + `reference`, the
architect-agreed shape [User]) rather than a bare CI id, so BMaaS/CaaS
owners are additive enum values and, later, an attachment
representation (records or tickets, per the Cinder/EBS/Longhorn
precedents) can be added alongside it without reshaping the field
[Research: Domain 2] — this is the model
OSAC-7318 asked to be declared once. The VMaaS branch of the Volume
controller is a self-contained provisioning strategy behind the same CR;
if DataVolume creation is later moved behind the `VendorProvisioner`
interface or an AAP task (§6), the Volume CR contract defined here does
not change. The add-disk flow extends naturally (a new disk key
gets its own deterministic name and Create call) and, for standalone
volumes, placement resolves at attach time. The `PENDING`
state introduced here as the initial state of
every volume extends naturally to the standalone-volume flow, where it
persists until an attach resolves the target (OSAC-7318) — the state and
its feedback-driven transition are shared, only the duration differs.

# 5. Interface Changes

## IC-1: Volume public API `spec.owner` field (Amendment 1)

**Requirements:** REQ-1

Volume Get/List responses include the set owner arm (for VMaaS
volumes: `spec.compute_instance`, a `ComputeInstanceLocalReference`
with id and name) for VMaaS volumes; absent for CaaS/CSI volumes.
Public Create/Update requests containing any owner arm are rejected
with `InvalidArgument` ("owner is system-managed"). The owner is an
inline oneof of `*LocalReference` arms on `VolumeSpec` — only the
`compute_instance` arm ships; additional owner kinds are added as
oneof arms by their own stories. See §4.3 for the response schema
and §4.2 for the field definition.

## IC-2: Volume lifecycle and failure reasons from DataVolume conditions

**Requirements:** REQ-4

`Volumes.Get`/`List` report `status.state` transitions
(PENDING → CREATING → AVAILABLE / FAILED / DELETING / DELETED) driven by
the DataVolume lifecycle: every volume starts `PENDING` at creation; the
transition to `CREATING` is written by the operator when it picks up the
Volume CR and persisted in fulfillment through the regular volume
feedback controller loop; `status.message` carries the DataVolume
condition's reason and message on failure. See §4.1 (state mapping,
including the PENDING → CREATING transition) and §4.6 (failure table).

## IC-3: ComputeInstance create provisions disks through the Volume API

**Requirements:** REQ-2, REQ-3, REQ-6

Creating a ComputeInstance with disks (including an OCI registry disk
image) results in DataVolumes created by the osac-operator — not by the
AAP playbook. The operator's CI controller calls the private
`Volumes.Create` per disk with owner, disk_image, and target (the
deterministic DataVolume name `<ci-name>-root-disk` /
`<ci-name>-disk-N` and the VM namespace), idempotently; the operator's
Volume controller resolves the boot disk's DiskImage via
`DiskImages.Get` and creates the DataVolume at the recorded target
from the resolved registry URL, additional disks with a blank source,
both RWO with the tenant-resolved StorageClass. The CI's public
`status.volumes` is
populated by the operator as a projection of the created volumes. The
AAP job creates only the VirtualMachine, Secrets, and optional Service.
See §4.1.

## IC-8: Idempotent private Volumes.Create

**Requirements:** REQ-2

The private `Volumes.Create` for owned volumes is idempotent: a request
whose deterministic name matches an existing volume with the same owner
and spec returns the existing record; a name match with a different
spec returns `AlreadyExists` naming the conflicting fields and never
mutates. Repeated identical calls (retries after crashes, concurrent
requests) produce exactly one stored volume. See §4.3 and §4.6 (crash
safety).

## IC-4: ComputeInstance cascade delete removes volumes and DataVolumes

**Requirements:** REQ-5

Deleting a ComputeInstance deletes its Volume records, Volume CRs, and
DataVolumes: the CI delete flow's only storage action is calling
`Volumes.Delete` per disk through the private Volume API, listing the
CI's volumes **by owner query** — record, CR,
and DataVolume teardown belong to the Volume API (storage-team
ownership); the Volume controller holds a finalizer until the DataVolume
is gone; the AAP deprovision job deletes the VM (DataVolume teardown no
longer in its scope). After instance deletion, `volumes list` no longer
shows the instance's volumes and the DataVolumes are absent from the
target namespace. See §4.1 "Deletion flow" for the ordered flow, the
finalizer chain, and the concurrency semantics.

## IC-5: Tier→StorageClass resolution and JIT creation move to the operator

**Requirements:** REQ-2, REQ-3

The operator's CI-controller storage preparation resolves each disk's
tier to exactly one tenant StorageClass (fail-closed on ambiguity, same
rules as today's AAP `tenant_storage_class` role) and creates JIT
StorageClasses for requested tiers without a mapping (Go port of
`osac.service.storage_provider`'s `ensure_storage_class`, provisioning
target `vmaas`), before DataVolume creation. A CI create with an
unmapped tier succeeds through this path where previously the AAP
playbook performed the JIT step. See §4.1 and §9.2.

## IC-6: Operator RBAC and installer target-cluster configuration

**Requirements:** REQ-2, REQ-3

The operator ClusterRole/chart clusterrole gains DataVolume
create/update/patch/delete; the target-cluster identity requires
PersistentVolumeClaim read access (get/list/watch) for the finalizer's
PVC-cleanup check, and StorageClass management rights
(get/list/create/update/patch/delete) for JIT StorageClass creation
(IC-5). The installer exposes the target-cluster
kubeconfig Secret consumed by the operator (value shape per §9.1's
resolution). See §4.7.

## IC-7: `ocp_virt_vm` template contract change

**Requirements:** REQ-2

The published `ocp_virt_vm` template no longer creates, resolves storage
for, or deletes DataVolumes: `create_resources` drops the DataVolume
tasks, the per-disk StorageClass resolution, and the volume-ID
assertions; `delete_resources` drops DataVolume deletion and the
DataVolume label sweep; the top-level create playbook drops JIT storage
provisioning and tenant-StorageClass validation. The VM spec still
references DataVolumes by their existing names. ComputeClass template
authors who overrode `create_step_resources` must not recreate
DataVolumes — the disablement is part of the template's new published
version. See §4.1 and §8.

# 6. Alternatives Considered

*Note on REQ-2's coexistence guarantee:* the requirement that
non-VMaaS (CaaS/CSI) volumes keep the existing vendor-provisioner path produces no
new or modified interface — it is the absence of change on an existing
path (§4.1) and is verified through that path's existing surface.

**Volume controller derives placement from the ComputeInstance CR**
(the design's earlier shape). The Volume controller watches owned
Volume CRs, reads the owning CI CR for the VM namespace
(`status.virtualMachineReference.namespace`) and derives the
DataVolume name from the CR's `spec.diskVolumeIDs` map.
Pros: no new write paths; the CI CR is where placement first exists.
Cons: the Volume controller reads a resource that does not belong to
it; a CI-CR deletion racing volume deletion leaves the finalizer unable
to locate the DataVolume (orphaned storage); and a CI CR recreated
out-of-band changes the generated `vm-*` name, which would silently
duplicate DataVolumes under the new name. Rejected in favor of passing
placement in the Create call — the Volume CR is self-contained from
birth [User].

**CI controller stamps placement onto existing Volume records via the
API.** Registration (in fulfillment) creates volume records without
placement; the operator later writes the namespace and name into the
records through the Volume API, and the volume reconciler copies them
into the Volume CRs.
Pros: same self-contained Volume CR as the chosen design.
Cons: the placement makes an extra round trip (operator → database →
Volume CR) before the Volume controller can act, and volume records
exist for a while in an incomplete state. Rejected in favor of creating
the records once, complete, from the CI controller [User].

**Keep AAP as the DataVolume writer (via the networktask engine).**
Launch a DataVolume task as an AAP job from the Volume controller
through the existing `internal/networktask` engine, reusing AAP's
target-cluster credentials and the generic task playbook pattern.
Pros: no operator target-cluster access needed (resolves §9.1 outright);
reuses the proven job/result contract; the Ansible DV modules already
exist. Cons: provisioning remains outside a continuous reconcile loop —
jobs are one-shot, so status truthfulness (REQ-4) needs polling jobs or
a new feedback channel; REQ-2's "one path owned by the Volume API"
becomes "one path executed by AAP on the Volume API's behalf". This is a
viable fallback and the design's component contracts (Volume CR owner/
source/status, feedback mapping) are intentionally transport-agnostic
[User]. Rejection reason for the primary choice: the operator already
reconciles Volume CRs continuously; a job-based writer reintroduces the
polling problem that caused OSAC-7670.

**Fulfillment volume reconciler creates DataVolumes directly.**
Pros: provisioning sits next to the Volume record; no operator changes.
Cons: fulfillment holds only hub kubeconfigs today; the VM namespace
resolution lives in the operator (NetworkAttachment status); both would
be duplicated; and fulfillment would gain a second Kubernetes-writing
surface (target clusters), crossing its current hub-only boundary.
Rejected: duplicates placement logic and widens fulfillment's blast
radius for no structural gain.

**OCM-style spoke agent (ManifestWork).** A pull-model agent on every
target cluster applying manifests declared on the hub, with built-in
status feedback and Foreground garbage collection. Pros: no hub-held
target kubeconfigs; battle-tested cross-cluster GC semantics. Cons:
OSAC runs no agent on tenant target clusters; deploying and operating
one for a single resource type is a new platform component.
Rejected: disproportionate [Research: Domain 3].

**Do nothing (keep both paths).** Pros: zero work. Cons: OSAC-7670
remains (untruthful FAILED states), no ownership tracking, and the
foundation for OSAC-7318's attach/transfer capabilities cannot be built.
Rejected: this is the PRD's problem statement.

# 7. Observability and Monitoring

No new Prometheus metrics. New Kubernetes surfaces: the
`DataVolumeProvisioned` condition (informational; reasons `Created`,
`Adopted`, `CreateFailed`, `Deleting`) and events on the Volume CR
(`DataVolumeCreated`, `DataVolumeCreateFailed`, `DataVolumeDeleted`). The
existing feedback bridge, Volume `status.state`/`status.message`, and
ComputeInstance `Provisioned` condition reasons remain the
user-visible signals; the `VolumeRegistrationPending` /
`VolumeRegistrationFailed` reasons are replaced by
volume-provisioning reasons (`WaitingForDataVolume`,
`DataVolumeProvisioningFailed`).

# 8. Impact and Compatibility

- **Additive proto changes** (new `VolumeSpec.owner`/`disk_image`/`disk_key`/`supplied_hub`):
  non-breaking for existing clients; the
  CSI driver's CreateVolume flow (no ComputeInstance owner) is
  unaffected. Regenerate
  once via `make -C proto generate`.
- **No DB migration**; JSONB fields are additive. Existing rows render
  without owner.
- **CaaS/CSI volumes** keep the `VendorProvisioner` path unchanged —
  the branch condition is `spec.owner`, which is absent for them.
- **Removed surfaces:** the ComputeInstance CR's `spec.diskVolumeIDs`
  and fulfillment's disk-registration state machine
  (`status.volume_registration`) are removed — both are superseded by
  the owner field, the Create responses, and the owner query. The public
  `ComputeInstance.status.volumes` keeps its shape, with a new writer
  (the operator's CI-status path; the OSAC-6608 mask exclusion is
  reversed) and eventual-consistency semantics (§4.2).
- **AAP template versioning:** the `ocp_virt_vm` changes ship as a new
  published template version through the existing config-as-code
  pipeline; the deployment model is full install followed by CI creation
  (no rolling upgrade, no in-flight instances at cutover) [User], so no
  dual-path window exists. OSAC does not support in-place upgrades;
  within that constraint the change is additive (new CIs only [PRD:
  REQ-7]).
- **Supersession:** OSAC-6037's VMaaS physical-side-effect sections and
  its two-phase registration claim machine are superseded (replaced by
  idempotent Create plus level-triggered reconciliation, §4.6); its
  record-cleanup finalizer contract is retained, now owner-query based.
  The integration-testing documentation
  (`docs/INTEGRATION-TESTING.md` and the osac-aap/osac-operator
  touched-area maps) must be updated in the same PRs as the suite
  changes.
- **Out-of-band-created DataVolumes:** adoption is keyed on name +
  `osac.openshift.io/storage-volume-id` annotation, so a DV created by
  an older template run is adopted rather than duplicated.

# 9. Open Questions

## 9.1 How does the operator obtain target-cluster access under provider networking?

The operator's existing `--remote-cluster-kubeconfig` mechanism is
documented as incompatible with provider networking, while AAP jobs
receive the target kubeconfig via launch credentials today. The design
proposes an installer-supplied kubeconfig Secret consumed through the
remote-cluster client; whether the incompatibility is fundamental (e.g.
per-tenant target routing) or incidental needs verification.

- **Owner:** osac-operator maintainers (Roy Golan)
- **Impact:** §4.1 (target-location resolution); if unresolvable, the
  AAP-transport alternative in §6 becomes the primary path.

## 9.2 What is the scope of porting JIT StorageClass creation to Go?

`osac.service.storage_provider` (tier→StorageClass JIT for the `vmaas`
target, including backend-specific provisioning and block-encryption
passphrase handling) must be ported to the operator's storage
preparation. Which backend-specific behaviors are in this
feature's scope versus follow-up storage-team work?

- **Owner:** Storage team (Akshay Nadkarni)
- **Impact:** §4.1, IC-5; determines the size of the operator change
  and whether any tier backends need temporary exclusions.

## 9.3 Should `VolumeSpec.disk_image` be public, and what owner shape does OSAC-7318 expect?

This design makes `disk_image` private (the ComputeInstance's `disk_image`
is the user-facing surface) and `owner` a typed reference
(`type` + `reference`). OSAC-7318's
standalone-volume and DataSource work may require a public disk source and a
richer attachment record.

- **Owner:** OSAC-7318 outcome owner (Roy Golan) with API owners
- **Impact:** §4.2/§4.3; flipping `disk_image` to public later is additive,
  but aligning now avoids churn in the public type.

## 9.4 Do metering consumers need changes for DataVolume-backed volumes?

Volume status fields `state`, `vendor_volume_id`, and
`provisioned_size_gib` carry metering annotations; for VMaaS volumes,
`vendor_volume_id` will be unset and `provisioned_size_gib` derives from
the DataVolume. Confirm osac-metering's expectations for VMaaS disks.

- **Owner:** metering team
- **Impact:** §4.2 (`VolumeStatus` fields), §7; may require populating
  `provisioned_size_gib` from the DV's PVC request.

## 9.5 Is `owner.reference` the fulfillment record id or the resource name?

The architect-agreed owner shape (`type` + `reference`) does not pin
down what `reference` identifies. This design defines it as the
fulfillment record id (e.g. `ci-…`), for three reasons: the operator
resolves the owning CI CR by the
`osac.openshift.io/computeinstance-uuid` label, which carries the
fulfillment id — using the id keeps a single join key between the two
planes, and unlike the generated CR name (`vm-*`) it survives a CR
recreated out-of-band; fulfillment-side logic (cleanup, owner queries,
tenancy checks) keys on record ids; and the deterministic volume name
`ci-<ci-id>-<disk-key>` embeds the id, keeping idempotency independent
of CR naming. A tenant-facing name, if wanted for
readability in volume get/list, would be added alongside — id + name
pairs are the API's existing reference convention
(`DiskImageReference`, `StorageTierReference`).

- **Owner:** Storage team architect (owner-shape agreement thread)
- **Impact:** §4.2 field definition and the operator's owner-to-CR
  resolution (label lookup). Unchanged if id is confirmed; a
  name-based reference would break on CR recreation and require a
  fulfillment lookup hop in the operator.

---

## Provenance

Authored: draft @ design 0.15.0 - 922de34, workspace feat/OSAC-7749 @ 0e8e9f1f6 (87 behind origin/main)
Final: respond @ design 0.15.0 - 760cf64, workspace mark/7749/impl/volume-proto-fields @ 44ebb1406 (101 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"44ebb1406","source_repo_branch":"mark/7749/impl/volume-proto-fields","commits_behind_main":101,"commits_ahead_main":9,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","revise","revise","revise","revise","revise","revise","respond","revise","revise","revise","revise","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
