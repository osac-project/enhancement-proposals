---
title: diskimage-pull-secret-references
authors:
  - Idit Gavra <igavra@redhat.com>
creation-date: 2026-11-10
last-updated: 2026-03-06
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7339
prd:
  - "prd.md"
see-also:
  - https://redhat.atlassian.net/browse/OSAC-7749
  - https://github.com/osac-project/enhancement-proposals/pull/518
  - ../OSAC-7749-volume-api-vmass-provisioning/design.md
  - https://redhat.atlassian.net/browse/OSAC-7892
  - https://github.com/osac-project/osac/pull/2646
replaces:
  - N/A
superseded-by:
  - N/A
---

# DiskImage Pull-Secret References

## Summary

DiskImages get an optional link to an existing pull-secret. When someone
creates a VM from that image, OSAC saves which pull-secret the image had
at that time. If there is one, OSAC copies it to the cluster when it
creates the DataVolume. Changing the DiskImage later does not change
already-created VMs. See [PRD](prd.md).

## Motivation

Admins need VMs from private-registry images without giving every tenant
user the registry password.

A DiskImage is where the image source lives (including a private registry
URL). To download that image, the cluster needs matching pull credentials.
Those credentials already exist in OSAC as pull-secrets, but the DiskImage
cannot point at them. So OSAC cannot attach registry login to the image
the VM is built from. This design adds that reference on DiskImage.

The PRD also requires saving that reference when the VM is created, so a
later DiskImage edit does not change credentials for a VM that was
already accepted.

### Goals

- Add an optional **reference** to an existing pull-secret on DiskImage
  (API / CLI / UI).
- When a VM is created, save which Secret the DiskImage referenced (if
  any) on that VM.
- If a Secret was referenced, copy its contents to the cluster once when
  creating the DataVolume.
- Do not let tenants see a provider pull-secret they are not allowed to
  see.
- Block deleting that Secret while a DiskImage still references it, or
  while a new VM still needs it before the cluster copy is done.
- After the cluster copy is done, a running VM must not keep that Secret
  undeletable.

### Non-Goals

- Pull-secret on the VM or on CatalogItem.
- Default pull-secrets for the whole install or tenant.
- New ways to create/rotate secrets.
- Registry mirrors, CA trust, CaaS.
- Volume API ownership of DataVolume create / VMaaS volume provisioning
  ([OSAC-7749](https://redhat.atlassian.net/browse/OSAC-7749) /
  [EP #518](https://github.com/osac-project/enhancement-proposals/pull/518)) —
  that design is separate; it does not define pull-secret wiring.

### Relationship to Volume API (OSAC-7749)

See also
[OSAC-7749 volume API design](../OSAC-7749-volume-api-vmass-provisioning/design.md)
([OSAC-7749](https://redhat.atlassian.net/browse/OSAC-7749) /
[EP #518](https://github.com/osac-project/enhancement-proposals/pull/518),
merged). That design moves VMaaS DataVolume create to the operator Volume
controller. It treats DiskImage as the source of truth for image-pull
configuration and **explicitly defers** private-registry pull-secret and
ServiceAccount handling to this design (OSAC-7339). Until this lands,
7749 supports public-registry images only.

This design therefore still owns: `DiskImageSpec.pull_secret`, the
create-time Secret id saved on the ComputeInstance, projecting that id
onto the CI CR as a non-tenant-visible fulfillment Secret reference
(same shape as `userDataFulfillmentSecretRef`), target Secret/SA copy,
`serviceAccountName` / node-pull wiring on the boot DataVolume, and the
OSAC Secret delete hold (`PullSecretReady`). 7749 changes **who creates
the target Secret+SA and boot DataVolume** (Volume controller, not AAP);
create-time **retained selection** (Secret id) and target-byte snapshot
semantics below are unchanged.

**Why CI retains the selection (not Volume):** 7749 copies a
`DiskImageReference` onto Volume and does a **live** `DiskImages.Get` for
the registry URL. It explicitly defers pull-secret/SA to this design and
has no retained Secret-id field. Moving retained selection onto Volume
requires a follow-up co-design; until then, `prepareCreate` on
ComputeInstance is when the VM is accepted.

**Handoff contract with Volume controller (required when 7749 is active):**

1. **Do not** re-read `DiskImage.pull_secret` when creating the boot
   DataVolume. A later DiskImage edit must not change credentials for an
   already-accepted ComputeInstance.
2. **Who creates target Secret+SA after 7749:** the **Volume controller**
   (same ownership as DV create) materialises the per-VM target
   dockerconfigjson Secret + ServiceAccount by calling Fulfillment
   `Secrets.Get` with the **create-time retained OSAC Secret id** (from CI
   private state / CR fulfillment Secret ref). It does **not** re-read
   DiskImage. Multi-disk Volumes for the same VM **reuse one** target
   Secret+SA (same naming / SA as today’s AAP path). Until Volume owns
   DV create, **AAP** still creates Secret+SA+DV in one job (point 6) and
   is the component that calls `Secrets.Get`.
3. Wire `spec.serviceAccountName` on each boot DataVolume to that SA.
4. If the target Secret and ServiceAccount are not ready yet, wait or
   stop — do not create a DataVolume that would pull without credentials,
   and do not re-read the DiskImage for its current `pull_secret`.
5. `PullSecretReady` still means “target Secret+SA exist” (OSAC
   delete-hold release only). Volume populate / DV Ready is independent
   and must not gate that hold.
6. Pre-7749 path: AAP creates Secret+SA+DV together; retained-selection and Ready
   semantics are the same. **Creator of target Secret/SA does
   `Secrets.Get`** (AAP pre-7749; Volume post-7749). Operator does not
   fetch pull-secret bytes for handoff.

## Proposal

1. Add `DiskImageSpec.pull_secret` (`SecretReference` to
   `SECRET_TYPE_PULL_SECRET`).
2. On ComputeInstance create request, `prepareCreate` saves that Secret’s
   **OSAC id** in private ComputeInstance state (fulfillment DB / private
   proto — not a public create field).
3. The fulfillment ComputeInstance **reconciler** projects that retained id
   onto the CI CR as a fulfillment Secret reference (same shape as
   `userDataFulfillmentSecretRef` — id only, not tenant-readable as a
   Secret discovery path). Do **not** put Secret **bytes** in job vars.
4. **osac-operator** starts provisioning. Operator does **not**
   `Secrets.Get` pull-secret bytes for handoff and does **not** create
   target Secret/SA/DV.
5. **Target credentials + DV (pre-7749):** **AAP** calls Fulfillment
   `Secrets.Get` with the retained id ([OSAC-7892](https://redhat.atlassian.net/browse/OSAC-7892)
   / least-privilege Secrets.Get, same lookup style as
   `fulfillment_secret_data` for user-data) and **creates** on the
   target: K8s Secret + ServiceAccount + DataVolume (pull wiring in the
   same job). **Post-7749:** the **Volume controller** does the same
   `Secrets.Get` + target Secret/SA + boot DataVolume (one SA shared
   across multi-disk); AAP no longer owns that DV create. **Creator of
   the target Secret/SA is who calls `Secrets.Get`.**
6. When target credentials exist, Operator sets `PullSecretReady`
   (status condition); feedback clears the **OSAC Secret** delete hold
   (not after populate / `PROVISIONED`).

### Who does what (provision)

| Component | Role |
|---|---|
| fulfillment API | Validate DiskImage `pull_secret`; save OSAC Secret id in private CI state at VM create; reject List filters on `spec.pull_secret` |
| fulfillment ComputeInstance reconciler | Project retained OSAC Secret id onto CI CR as fulfillment Secret ref |
| **osac-operator** | Start AAP (pre-7749); set `PullSecretReady` (OSAC delete guard only). Does **not** `Secrets.Get` pull-secret bytes; does **not** create Secret/SA/DV on the target |
| **AAP `ocp_virt_vm` (pre-7749)** | `Secrets.Get` retained id; **create** (and later **delete**) target K8s Secret + ServiceAccount + DataVolume, including pull-method wiring, in one job |
| **Volume controller (post-7749)** | `Secrets.Get` retained id; create target Secret+SA + boot DataVolume(s) with `serviceAccountName`; do not re-read DiskImage |
| CDI | Node pull using that ServiceAccount |

### Workflow Description

**Actors:** Cloud Provider Admin or Tenant Admin (DiskImage);
Tenant User (ComputeInstance create request — an Admin doing this still
acts as a user); fulfillment-service, osac-operator, AAP, CDI.

```mermaid
sequenceDiagram
    participant Admin
    participant User
    participant FS as fulfillment-service
    participant Op as osac-operator
    participant AAP as AAP ocp_virt_vm
    participant Target as target cluster

    Admin->>FS: Set DiskImage.spec.pull_secret
    User->>FS: ComputeInstance create request
    FS->>FS: prepareCreate saves OSAC Secret id in private CI state
    FS->>Op: Project CI CR with fulfillment Secret id ref
    Op->>AAP: Start AAP job
    AAP->>FS: Secrets.Get retained id
    AAP->>Target: Create K8s Secret + ServiceAccount
    AAP->>Target: Create DataVolume pullMethod node
    Op->>Op: Set PullSecretReady=True on CR status
    Op->>FS: Feedback clears OSAC delete hold for this VM
    Target->>Target: CDI node pull / retries
```

Diagram is the **pre-7749** path (AAP `Secrets.Get` + creates target
Secret+SA+DV). **Post-7749:** Volume controller performs the same
`Secrets.Get` and creates those objects; AAP no longer owns DV create.
`PullSecretReady` semantics are unchanged. Pattern for the id on the CR
matches `userDataFulfillmentSecretRef` ([OSAC-7892](https://redhat.atlassian.net/browse/OSAC-7892)):
hand the retained OSAC Secret **id** via the CR for the creator to
`Secrets.Get`; do not put Secret **bytes** in job vars, and do not add a
separate extra_var for bytes. `PullSecretReady` only releases the OSAC
Secret delete guard.

### API Extensions

This enhancement adds **one optional field** on the existing DiskImage.
No new gRPC service, no new resource type.

**New field** on `DiskImageSpec`
(`proto/private/osac/private/v1/disk_image_type.proto`):

| Field | Type | Required | Description |
|---|---|---|---|
| `pull_secret` | `SecretReference` | No | Points at an existing Secret of type `SECRET_TYPE_PULL_SECRET`. Empty / cleared = this image has no pull-secret. |

```proto
// Added to existing DiskImageSpec (alongside source_type, source_ref, …):
SecretReference pull_secret = 8;
```

Same DiskImage Create / Get / List / Update APIs as today (public and
private). Validation reuses the existing `SecretReference` checks and
requires type `SECRET_TYPE_PULL_SECRET`.

A DiskImage is a catalog entry (URL + settings). Creating or updating it
does **not** download the registry image. The image is pulled later when
someone creates a VM from that DiskImage. Updating `pull_secret` only
affects **new** VMs; VMs already created keep the Secret id they saved at
create time.

**Persistence (fulfillment DB):** DiskImage already lives in the
`disk_images` table with a JSONB `data` column (standard OSAC entity
pattern). `pull_secret` is stored inside that `data` blob with the rest
of `DiskImageSpec`. No new table for the field — only a proto field in
existing JSONB. A small DB migration **is** still needed to extend the
Secret delete-protection triggers (same idea as migration 111); see
Database Migration below.

**Not a public API change on ComputeInstance create:** when a VM is
created, fulfillment saves the DiskImage’s OSAC Secret id in **private**
ComputeInstance state (`prepareCreate` — private proto field and/or
JSONB `data`). Tenants do not set that on the create request. That id is
so later DiskImage edits do not change that VM, for the creator’s
`Secrets.Get`, and for the OSAC delete guard.

**Credential snapshot boundary:**

| Stage | What is retained / snapshotted | Live OSAC Secret contents |
|---|---|---|
| `prepareCreate` commit (**retained selection**) | **OSAC Secret id** (which Secret) | May still change until first successful target write |
| First successful `Secrets.Get` + target Secret write | **Credential bytes** on the target Secret | Ignored for this VM afterward |
| After target Secret exists (incl. retries / Volume DV create) | Target Secret/SA copy | Must **not** be re-fetched; DiskImage must **not** be re-read |

So: create-time **retained selection** locks **which** Secret; first
successful target write snapshots **bytes**. TC-L4-04 / retry cases
follow that boundary (not “always live OSAC contents while the source
still exists”).

**CR fulfillment Secret ref (like user-data):** a non-tenant-visible
fulfillment Secret **id** on the CI CR (same shape as
`userDataFulfillmentSecretRef`). Exact Go/JSON name follows existing CR
style. Empty when the DiskImage had no `pull_secret`. AAP / Volume
controller use this id for `Secrets.Get`.

**New ComputeInstance condition (status, for hold release):**

| Condition | When True | Purpose |
|---|---|---|
| `PullSecretReady` (`COMPUTE_INSTANCE_CONDITION_TYPE_PULL_SECRET_READY`) | Target-cluster dockerconfigjson Secret + ServiceAccount for this VM exist | Clear “copy still needed”; stop blocking **OSAC** Secret delete for this VM |

Today’s feedback already syncs `PROVISIONED`, `READY`, `NETWORK_READY`,
etc. There is **no** DV-specific or credentials-copied condition — add
this one on **status** (proto enum + CR condition). Do **not** reuse
`PROVISIONED` (too late for the hold).

**Scope of this condition:** OSAC Secret delete guard only. Tenants may
see `PullSecretReady` on the VM (like other conditions). That only shows
a pull-secret was used — not which one or its contents. That is OK.

Flow: AAP (pre-7749) or Volume controller (post-7749) creates target
Secret+SA → osac-operator sets `PullSecretReady` on the CR status →
feedback `Update` + `Signal` → OSAC Secret delete guard no longer treats
this VM as needing the copy. Pre-7749, the create job may create
DataVolume in the same playbook, so Operator may not see “Secret only”
vs “DV object created”; still do not wait for populate or `PROVISIONED`.

**CLI / UI:** set, change, or clear `pull_secret` on a DiskImage (create
and update). Only list Secrets the caller may discover. CLI adds
`create diskimage --pull-secret …` and a dedicated
`update diskimage --pull-secret …` / `--clear-pull-secret` (there was no
general DiskImage update command before). Clear removes the DiskImage’s
link to the **OSAC** Secret; it does not delete that OSAC Secret, and it
does not delete target cluster copies.

**Errors:** DiskImage write uses existing Secret-reference codes:
malformed / missing / wrong type / undiscoverable (including
inaccessible in the caller’s scope) → `InvalidArgument` with the same
generic “not found” style as other Secret refs (do **not** distinguish
hidden vs nonexistent via `PermissionDenied`). Marked-deleting →
`FailedPrecondition` where that mapping already exists. Image download
failure for a tenant stays a generic error (no Secret id in the text).

### Who may do what

- Set / change / clear `pull_secret`: DiskImage write + may select that
  Secret (for set/change).
- Create ComputeInstance: may use the DiskImage; does **not** need Secret
  read/discover.
- If a caller can use the DiskImage but cannot discover that Secret, any
  response that returns the DiskImage (Create / Get / List / Update, and
  CLI describe) omits `pull_secret` entirely (do not show an empty shell
  or a bare id). DiskImages Delete returns an empty response today, so
  there is nothing to redact there.
- List **rejects** CEL filters that reference `spec.pull_secret` (and
  nested paths) with `InvalidArgument`, so membership cannot disclose a
  hidden reference. Redaction alone is not enough.

### How the secret gets to the cluster

**What “node pull” means:** today’s root DataVolume already sets
`pullMethod: node`. That means the **node’s container runtime** pulls the
registry image (like a Pod image pull), not CDI’s importer using
DataVolume `secretRef`. For a private registry, the node needs
credentials the same way a Pod does: a Kubernetes Secret of type
`kubernetes.io/dockerconfigjson` (key `.dockerconfigjson` — same shape
OSAC already stores for `SECRET_TYPE_PULL_SECRET`), listed on a
ServiceAccount as `imagePullSecrets`, and the DataVolume points at that
ServiceAccount with `spec.serviceAccountName` ([CDI docs](https://github.com/kubevirt/containerized-data-importer/blob/main/doc/datavolumes.md)).
`DataVolume.spec.serviceAccountName` requires **CDI ≥ v1.65.0** (upstream
PR [#4056](https://github.com/kubevirt/containerized-data-importer/pull/4056)).
Older CDI ignores that field, so node pull would not use the SA.

Baseline today
[`create_resources.yaml`](https://github.com/osac-project/osac-aap/blob/main/collections/ansible_collections/osac/templates/roles/ocp_virt_vm/tasks/create_resources.yaml):
`docker://…` + `pullMethod: node`, no credentials.

**Credential handoff (retained id → target), then target objects:**

1. Fulfillment reconciler reads the **private** saved OSAC Secret id and
   sets the CI CR fulfillment Secret **id** ref (like
   `userDataFulfillmentSecretRef`). The reconciler does **not**
   `Secrets.Get` for this path — the target creator does.
2. **Pre-7749:** Operator starts AAP. AAP reads the retained id from the CR
   (may arrive inside the serialized CR, not as a separate extra_var for
   bytes). AAP calls Fulfillment `Secrets.Get` (OSAC-7892) and **creates
   on the target**:
   dockerconfigjson Secret; ServiceAccount with `imagePullSecrets` (e.g.
   `osac-diskimage-pull-<ci-id>`); root DataVolume with `pullMethod:
   node` and `spec.serviceAccountName`. Do **not** put Secret **bytes**
   in job vars.
3. **Post-7749:** Volume controller calls the same `Secrets.Get` with the
   retained id and creates the same target Secret+SA + boot DataVolume(s)
   with `serviceAccountName` (one SA shared across multi-disk). AAP no
   longer owns that DV/Secret/SA create. Volume must **not** re-read
   DiskImage.
4. Operator sets `PullSecretReady=True` on status when target
   credentials exist (pre-7749 create job may also have created the
   DataVolume in the same playbook). Do **not** wait for DataVolume
   Ready / populate / `PROVISIONED`. That condition clears the **OSAC**
   delete hold only.

**Lifetimes:**

| Object | Lifetime |
|---|---|
| OSAC pull-secret | Delete-guarded until `PullSecretReady` (and while DiskImages still ref it) |
| Target K8s Secret + SA | Pre-7749: AAP deletes in `delete_resources.yaml` with other per-VM objects. Post-7749: Volume controller owns create/delete of those objects with the boot DV lifecycle |

Do not use DataVolume `secretRef` for this path. Operator does not create
Secret/SA/DV on the target (AAP pre-7749 or Volume post-7749 owns
workload-cluster objects / pull wiring).

**Namespace:** create the target Secret/SA in the same namespace as the
root DataVolume. Tenants have no target-cluster access, so they cannot
read that Kubernetes Secret via the cluster API. OSAC API still omits
`pull_secret` from callers who must not discover that Secret.

### Code touch points

| Place | Change |
|---|---|
| `proto/private/osac/private/v1/disk_image_type.proto` | Add `pull_secret` |
| `proto/.../compute_instance_type.proto` (private) | Private field for create-time OSAC Secret id; `PullSecretReady` condition enum |
| operator CRD | Fulfillment Secret id ref (like `userDataFulfillmentSecretRef`); `PullSecretReady` status condition |
| `private_disk_images_server.go` + `disk_image_pull_secret.go` | Validate / clear `pull_secret`; omit it on Create / Get / List / Update responses when caller cannot discover the Secret; **reject** List filters on `spec.pull_secret` |
| `private_compute_instances_server.go` (`prepareCreate`) | Save OSAC Secret id from DiskImage into private CI state (**provision** slice; not DiskImage API-only) |
| fulfillment ComputeInstance controller | Project retained id onto CI CR fulfillment Secret ref |
| DB migration extending mig. 111 triggers | Block OSAC Secret delete while a DiskImage refs it; later: also while a VM still needs the cluster copy; FOR SHARE on write |
| `computeinstance_feedback_controller.go` | Sync `PullSecretReady` like existing conditions |
| osac-operator ComputeInstance controller | Start AAP (pre-7749); set `PullSecretReady` (OSAC guard); no pull-secret `Secrets.Get` handoff |
| AAP `ocp_virt_vm` (pre-7749) | `Secrets.Get` retained id; **create** target Secret+SA+DV; **delete** target Secret+SA on VM delete |
| Volume controller (post-7749) | `Secrets.Get` retained id; create/delete target Secret+SA with boot DV(s); do not re-read DiskImage |

`Create` only records the choice. Cluster copy runs in the provision path.

#### Server Implementation

No new gRPC server. Extend the existing DiskImage and ComputeInstance
servers (and Secret delete protection).

**`private_disk_images_server.go`** + **`disk_image_pull_secret.go`**
(and public DiskImages server as needed):

- On Create / Update: if `spec.pull_secret` is set, resolve and validate
  it with the shared Secret-reference helpers — same pattern as other
  `SecretReference` fields. Require `SECRET_TYPE_PULL_SECRET`.
- Empty / cleared `pull_secret` is valid (public image; no registry
  login). Clear only when the update explicitly clears the field (field
  mask). If the update does not mention `pull_secret`, keep what is
  already stored — including when the caller cannot see that Secret
  (so editing another field cannot wipe a hidden pull-secret).
- On Create / Get / List / Update (and CLI describe): if the caller
  cannot discover the Secret, omit `pull_secret` from the response
  entirely (any RPC that returns the DiskImage). DiskImages Delete
  returns empty today — no object to redact.
- On List: reject CEL filters that reference `spec.pull_secret` (and
  nested paths) with `InvalidArgument` so membership cannot disclose a
  hidden reference.

**`private_compute_instances_server.go`**:

- In `prepareCreate` (via `CreateWithCandidatePreparation`): read the
  DiskImage used for this VM; if it has `pull_secret`, save that Secret’s
  id on the ComputeInstance private state in the DB. If it has none, save
  none.
- Do not re-read DiskImage later for this choice. Create-time value wins.
- Concurrent Secret delete / DiskImage clear must not produce an accepted
  VM whose saved id no longer matches a usable Secret: perform the
  DiskImage read, private-state write, and Secret-row `SELECT … FOR SHARE`
  (via the existing `check_secret_ref_exists`-style trigger on the CI
  insert that sets the id) in the **same DB transaction** that commits
  the ComputeInstance. Soft-delete of that Secret takes `FOR UPDATE` on
  the Secret row **before** dependent lookups, so it either waits for
  this create and then fails existence, or this create waits for the
  delete and then fails — never both commit.
- Also lock or revalidate the DiskImage in the same create transaction
  (DiskImage then Secret), so create vs image update/delete yields one
  complete selection (TC-L4-02).

**Fulfillment ComputeInstance controller + CR projection:**

- Private CI state already holds the create-time **OSAC** Secret id from
  `prepareCreate`. Do **not** re-read `DiskImage.pull_secret` (create-time
  value wins).
- Project that id onto the CI CR as a fulfillment Secret reference (same
  pattern as `UserDataFulfillmentSecretRef`). Empty when there was no
  pull-secret.
- AAP (pre-7749) or Volume (post-7749) use that id for `Secrets.Get`.
  Operator does not fetch pull-secret bytes for handoff.

**Secret delete protection (DB triggers, extend mig. 111):**

- **DiskImage (this API work):** reject OSAC Secret delete while any
  active DiskImage still has that id in `spec.pull_secret`.
- **VM copy hold (later provision work):** also reject delete while any
  ComputeInstance still needs the cluster copy for its saved Secret id
  (`PullSecretReady` not True / equivalent private flag). After
  Ready, that VM no longer blocks delete. Target K8s copies still live
  until the VM is deleted; Ready only unblocks deleting the **OSAC**
  Secret.

**Feedback / condition:**

- Add CR condition type `PullSecretReady` and proto enum
  `COMPUTE_INSTANCE_CONDITION_TYPE_PULL_SECRET_READY`.
- `computeinstance_feedback_controller` maps it like `PROVISIONED` /
  `READY` (status Update field mask + Signal).
- osac-operator sets True after target credentials exist (AAP create job).
  Same playbook may create Secret+SA and DataVolume together — Operator
  may not observe them as separate steps; still do not wait for populate /
  `PROVISIONED`. Leave False / unset until then. VMs with no pull-secret
  never need the hold.

#### Database Migration

No new business tables or columns (JSONB `data` as today). **Do** extend
the existing Secret reference / delete-protection triggers (same pattern
as `111_add_secret_delete_protection_trigger.up.sql`):

| Data | Storage |
|---|---|
| `DiskImage.spec.pull_secret` | Existing `disk_images.data` JSONB |
| Per-VM saved Secret id + “copy still needed” | Existing `compute_instances.data` JSONB (private) |
| OSAC Secret bytes | Unchanged: Vault / HUB storage backend |
| Target credentials | K8s dockerconfigjson Secret + SA on target (AAP pre-7749; Volume post-7749) |

**Race with Secret delete (reuse existing mechanism):**

- On DiskImage (and later ComputeInstance) insert or update that **sets
  or changes** a Secret id: `check_secret_ref_exists`-style trigger —
  `SELECT … FOR SHARE` on the active Secret row so a concurrent
  soft-delete cannot commit first. If the update does **not** change the
  Secret id, skip that existence check (so a later update does not fail
  just because the OSAC Secret was already deleted after Ready).
- On Secret soft-delete: `check_secret_not_in_use`-style trigger — reject
  while any active DiskImage references the id, or (later) any
  ComputeInstance still needs the cluster copy for that id.
- Add JSONB indexes on those id paths (same style as
  `clusters_pull_secret_secret`).

Do not invent a separate locking API; extend these triggers for
`disk_images` first, then `compute_instances` when VM save/hold lands.

## UX Alignment

| UI / surface | Proto / CR | Notes |
|---|---|---|
| DiskImage `pull_secret` | `DiskImageSpec.pull_secret` | Omit the whole field if the viewer cannot discover that Secret |
| (not tenant UI) | Private CI saved OSAC Secret id | Saved at VM create; later DiskImage edits do not change it; delete guard |
| (CR only) | Fulfillment Secret id ref | Retained OSAC Secret **id** for AAP / Volume `Secrets.Get` (like `userDataFulfillmentSecretRef`) |

### Implementation Details/Notes/Constraints

Proto field number `8` is assigned (`uefi_support` already uses `7`);
confirm at generation time if parallel DiskImageSpec changes land.

### Security Considerations

- Tenants must not learn a protected OSAC pull-secret’s id or value via
  the OSAC API (omit `pull_secret` on Create / Get / List / Update when
  they cannot discover that Secret).
- The retained OSAC Secret id on the CI CR is a platform handoff (same idea
  as `userDataFulfillmentSecretRef`); tenants must not discover protected
  Secrets through that path.
- Tenants do not have access to the target cluster, so the per-VM
  Kubernetes Secret/SA is not tenant-readable via the cluster API.
- Do not put Secret **bytes** in AAP job vars. The retained Secret **id** may
  travel inside the serialized ComputeInstance CR in
  `osac_job_vars.resource` (same as `userDataFulfillmentSecretRef`) so AAP
  / Volume can call `Secrets.Get`. Do not add a separate extra_var for
  bytes.
- Do not log secret bytes in normal AAP/job output.

### Failure Handling and Recovery

| What happens | What we do |
|---|---|
| DiskImage pull-secret changed after VM create | Old VM keeps its **retained selection** (saved id). New VMs use the new image value. |
| OSAC Secret contents changed **before** first successful target write | First successful `Secrets.Get` + target Secret write uses **current** contents of the retained Secret id. |
| OSAC Secret contents changed **after** target Secret exists | Ignored for that VM; retries and Volume DV create reuse the **target** copy only. |
| Delete OSAC Secret while a DiskImage still points at it | Reject delete. |
| Delete OSAC Secret after `PullSecretReady`, no DiskImage left | Allow delete. Running VM / in-flight DV populate does not block it. |
| Target Secret/SA create fails | Keep “copy still needed”; retry same retained id (may still `Secrets.Get` until target exists); do not re-read DiskImage |
| Target credentials created, DataVolume or download fails later | OSAC hold already cleared (or clearable once credentials exist); retry **reuses existing target credentials** and must **not** require the OSAC Secret to still exist; existing provision failure handling on the cluster |
| Reconcile after target Secret already exists | Reuse the target Secret; do **not** require another OSAC `Secrets.Get` |
| Target Secret/SA missing **after** `PullSecretReady` (manual delete, GC race) | Fail the VM with a generic provision error — do **not** re-`Secrets.Get` the OSAC id (it may already be deleted) and do **not** re-read DiskImage |

### RBAC / Tenancy

Same as above under “Who may do what.” Platform objects on the cluster
keep normal tenant labels without exposing the OSAC Secret id.

### Observability and Monitoring

Reuse existing provision failure status for tenants (generic text).
Operator logs may use correlation ids without secret ids or bytes.

### Risks and Mitigations

- Only storing the link on DiskImage → also save it on the VM at create.
- Waiting for image download / `PROVISIONED` before allowing OSAC Secret
  delete → clear the hold on `PullSecretReady` (target Secret+SA)
  instead.
- Putting Secret **bytes** in AAP job vars → put the retained Secret
  **id** on the CI CR (like `userDataFulfillmentSecretRef`); AAP / Volume
  call `Secrets.Get` (OSAC-7892).

### Drawbacks

- Changes DiskImage, VM private state, Secret delete, VMaaS provision,
  and adds a new ComputeInstance condition + feedback mapping.
- Needs a confirmed CDI/CNV ServiceAccount pull pattern first.

## Alternatives (Not Implemented)

- Look up DiskImage pull-secret only when provisioning runs → DiskImage
  edits could change an already-accepted VM (no retained selection).
- Put Secret **bytes** in AAP job vars → leak / wrong handoff.
- Store the retained Secret id only on Volume (no CI private field) →
  not decided in OSAC-7749; Volume today live-Gets DiskImage for URL and
  has no retained-id field. Keep CI retained selection until a Volume
  co-design lands.
- Operator creates target Secret/SA/DV → AAP (pre-7749) or Volume
  (post-7749) owns workload objects on the target; keep Operator off that
  path (Operator also should not `Secrets.Get` pull-secret bytes just to
  hand them off).
- Use DataVolume `secretRef` with node pull → wrong CDI pattern; use
  ServiceAccount instead.
- Block Secret delete for the whole VM lifetime → against the PRD.
- New fulfillment table just for this flow → put the saved Secret id and
  “copy still needed” state on the VM instead.
- Clear the hold on `PROVISIONED` or DataVolume Ready → simpler reuse of
  today’s status, but too late (storage/image already progressing).

## Test Plan

See [testplan.md](testplan.md). Align tests with this doc: release the
OSAC delete hold when `PullSecretReady` becomes True (Secret + SA
on cluster); do not wait for DataVolume Ready or `PROVISIONED`; cluster
retries stay on the cluster.

**Graduation (measurable):** planned critical cases in
[testplan.md](testplan.md) green at their matrix tiers; supported VMaaS
targets run CDI ≥ v1.65.0 (or documented backport); G1/G3 closed so
deployed private-registry e2e can run; List rejects `spec.pull_secret`
filters and Create / Get / List / Update omit undiscoverable refs.

## Upgrade / Downgrade Strategy

No field → same as today. Turn on nonempty pull-secrets only after cluster
wiring works. Finish in-flight copies before rolling back.

## Version Skew Strategy

If AAP (pre-7749) or the Volume controller (post-7749) cannot
`Secrets.Get` the retained id or cannot create the target Secret/SA,
fail the VM that needs a pull-secret. Do not create the DataVolume
without credentials.

**CDI / CNV:** nonempty `pull_secret` requires a target CDI that supports
`DataVolume.spec.serviceAccountName` (**CDI ≥ v1.65.0**, or an OpenShift
CNV channel that backports that API). Confirm each supported VMaaS target
meets that bar before enabling the feature. On an older CDI (no field),
fail closed for VMs that need a pull-secret — do not create a DataVolume
that would pull without credentials. Public images (empty `pull_secret`)
stay on today’s path and do not need that field.

This design does not use `CDIConfig.imagePullSecrets` (that is for CDI’s
own images). A nonempty cluster `CDIConfig` can still interfere with SA
image-pull wiring on some importer paths; OSAC does not set it, and
standard HCO defaults leave it empty. Treat nonempty
`CDIConfig.status.imagePullSecrets` as unsupported for private-registry
DiskImages — note only, not a blocker for the default path.

## Support Procedures

Look at stuck “copy to cluster not done” VMs and generic image-download
failures. Do not dump secret contents.

## Infrastructure Needed

Ability for AAP (pre-7749) or the Volume controller (post-7749) to call
Fulfillment `Secrets.Get` and create a dockerconfigjson Secret and
ServiceAccount for the root-disk import in the DataVolume namespace. No
new fulfillment DB tables.
