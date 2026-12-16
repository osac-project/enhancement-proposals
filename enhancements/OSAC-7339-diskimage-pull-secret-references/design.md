---
title: diskimage-pull-secret-references
authors:
  - Idit Gavra <igavra@redhat.com>
creation-date: 2026-11-10
last-updated: 2026-12-06
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7339
prd:
  - "prd.md"
see-also:
  - https://redhat.atlassian.net/browse/OSAC-7749
  - https://github.com/osac-project/enhancement-proposals/pull/518
  - ../OSAC-7749-volume-api-vmass-provisioning/design.md
  - https://github.com/osac-project/enhancement-proposals/pull/574
  - https://redhat.atlassian.net/browse/OSAC-7892
  - https://github.com/osac-project/osac/pull/2646
replaces:
  - N/A
superseded-by:
  - N/A
---

# DiskImage Pull-Secret References

## Summary

DiskImages get an optional link to an existing pull-secret. When OSAC
accepts a VM from that image, it saves which Secret the image pointed at
(or that none was set). Later DiskImage edits do not change that saved
choice. When Storage creates the boot Volume as usual, OSAC passes the
saved choice along; the component that creates the DataVolume copies
those credentials to the target cluster. See [PRD](prd.md).

## Motivation

Admins need VMs from private-registry images without giving every tenant
user the registry password. DiskImage already holds the registry URL; this
design adds an optional pull-secret reference and freezes that choice when
the VM is accepted.

### Goals

- Optional `DiskImageSpec.pull_secret` (`SECRET_TYPE_PULL_SECRET`) via
  API / CLI / UI.
- Save the Secret choice (id or explicit empty + scope) when the VM
  request is accepted; pass it into the boot Volume when Storage creates
  that Volume.
- Copy credentials once to the target cluster (Secret + ServiceAccount)
  for the boot import; clear the OSAC Secret delete hold on private
  `PullSecretReady`, not on populate / `PROVISIONED`.
- Hide protected Secret identity from tenants who must not discover it.
- Block OSAC Secret delete while a DiskImage still references it, or
  while an accepted boot import still needs the cluster copy.

### Non-Goals

- Pull-secret on the VM or CatalogItem; install/tenant defaults; new
  secret create/rotate paths; registry mirrors / CA trust / CaaS.
- Changing who creates Volumes or DataVolumes
  ([OSAC-7749](https://redhat.atlassian.net/browse/OSAC-7749) /
  [EP #518](https://github.com/osac-project/enhancement-proposals/pull/518)).

## Proposal

1. Add optional `DiskImageSpec.pull_secret` (`SecretReference`).
2. On VM accept, fulfillment saves **id or explicit empty + scope** on
   private ComputeInstance state (not a tenant create field).
3. The operator still creates the boot Volume later via
   `Volumes.Create` ([#518](https://github.com/osac-project/enhancement-proposals/pull/518)).
   On that Create, fulfillment stamps the CI’s saved Secret choice onto
   the boot Volume. It does **not** re-read `DiskImage.pull_secret`.
   Placement and idempotency stay with Storage
   ([#574](https://github.com/osac-project/enhancement-proposals/pull/574)
   is open and unmerged; it proposes `AlreadyExists` for duplicate Create).
   This design does not depend on that proposal or assume a second call
   fills anything in.
4. The component that creates the DataVolume reads the chosen Secret from
   fulfillment (`Secrets.Get`) and copies the credentials directly to the
   target cluster (Secret + ServiceAccount). HUB-backed **source** Secrets
   still work via Get; there is no intermediate hub handoff Secret.
5. The DataVolume creator checks that the target Secret and ServiceAccount
   belong to this boot and the account lists that Secret, then sends private
   Ready feedback. Fulfillment records private `PullSecretReady` and releases
   this boot's OSAC delete hold. The creator waits until fulfillment has
   recorded Ready before creating the DV with `serviceAccountName`.
   Sending feedback alone is not enough. Job/DV failure later must not undo Ready.

### Workflow Description

**Actors:** Cloud Provider Admin or Tenant Admin (DiskImage); Tenant User
(ComputeInstance create); fulfillment-service; osac-operator; Volume
controller; CDI.

```mermaid
sequenceDiagram
    participant Admin
    participant User
    participant FS as fulfillment-service
    participant Op as osac-operator
    participant VC as Volume controller
    participant Target as target cluster

    Admin->>FS: Set DiskImage.spec.pull_secret
    User->>FS: ComputeInstance create
    FS->>FS: Accept: save Secret choice on CI
    Op->>FS: Volumes.Create (boot)
    FS->>FS: Stamp saved choice onto boot Volume
    FS->>Op: Project Volume CR
    VC->>FS: DiskImages.Get (registry URL only)
    alt Explicit none
        VC->>Target: Create public-image DataVolume without credentials
    else Saved Secret reference
        VC->>FS: Secrets.Get (saved Volume choice)
        VC->>Target: Create or reuse target Secret + ServiceAccount
        VC->>Target: Verify both belong to this boot and the account lists that Secret
        VC->>FS: Report private PullSecretReady through Volume feedback
        FS->>FS: Record private PullSecretReady and release this boot's delete hold
        Note over VC: Wait until fulfillment has recorded private PullSecretReady
        VC->>Target: Create DataVolume with serviceAccountName
    else Missing saved choice
        VC->>VC: Wait without creating a DataVolume
    end
```

**Compatibility (pre-Storage DV path):** while AAP still creates the DV,
use the same saved CI choice (projected on the CI CR) with the same Get /
target Secret+SA / Ready rules. Drop that path when the Volume controller
owns DV create.

### API Extensions

| Field | Type | Required | Description |
|---|---|---|---|
| `DiskImageSpec.pull_secret` | `SecretReference` | No | Existing `SECRET_TYPE_PULL_SECRET`. Empty / cleared = no image-level Secret. |

```proto
SecretReference pull_secret = 8; // DiskImageSpec; confirm number at gen time
```

Same DiskImage Create / Get / List / Update APIs. Validation reuses
existing `SecretReference` checks. Updating `pull_secret` affects only
**new** VMs.

**Persistence:** `pull_secret` in existing `disk_images.data` JSONB.
At VM acceptance, fulfillment saves the reference (id + scope) or
explicit none, never Secret bytes. It passes that saved choice to the
boot Volume when Storage normally creates it, without choosing again.
Extend Secret delete-protection triggers
(same idea as migration 111) for DiskImage refs and pending boot copies.
No new business tables.

**CLI / UI:** set, change, or clear `pull_secret` on DiskImage; only list
Secrets the caller may discover. Clear removes the DiskImage link only.

**Errors:** malformed / missing / wrong type / undiscoverable →
`InvalidArgument` (generic “not found”; do not distinguish hidden vs
missing). Marked-deleting → existing `FailedPrecondition` mapping.
Tenant image-download failures stay generic (no Secret id in text).

### Who may do what

- Set / change / clear `pull_secret`: DiskImage write + may select that
  Secret (for set/change).
- Create ComputeInstance: may use the DiskImage; no Secret discover/read
  required.
- Create / Get / List / Update / CLI describe: omit `pull_secret` entirely
  when the caller cannot discover that Secret.
- List rejects CEL filters on `spec.pull_secret` (and nested paths) with
  `InvalidArgument`.

### Guard Rails

1. **Accept-time save.** Choose the Secret when the VM is accepted. A
   later DiskImage edit must not change an already-accepted boot import.
2. **Pass-through on Volume Create.** Fulfillment copies the CI’s saved
   choice onto the boot Volume. Never re-select from DiskImage. Do not
   create the Volume early just to hold the choice; operator Create timing
   stays as in #518. If duplicate Create returns `AlreadyExists`, as
   proposed in #574, adopt the existing record — do not create a second
   Volume or overwrite the saved Secret.
3. **DiskImage read is for URL only.** At DV create: read the registry URL
   from the DiskImage; use the pull secret already saved on the boot
   Volume.
4. **Explicit empty vs missing.** Explicit empty → public path (no Get,
   no target Secret/SA, no hold). Nonempty id → Get + Secret/SA + Ready
   before DV. Missing → wait; not the public path.
5. **When credentials are copied.** First successful `Secrets.Get` +
   target Secret write copies bytes. After the target Secret exists,
   retries reuse that copy; do not re-Get the OSAC Secret and do not
   re-select from DiskImage.
6. **Delete hold.** A separate OSAC request to delete the original Secret
   stays blocked for this boot from VM acceptance until fulfillment records
   private `PullSecretReady` after the DataVolume creator verifies the
   target Secret+SA as above.
   Creating or retrying the Volume leaves the same block in place, with
   no gap or extra hold. Other independent guards, including active
   DiskImages, still apply. Keep Ready private (TC-L5-02). Do not wait
   for populate / `PROVISIONED` or keep a hold for the VM's lifetime.
7. **Node pull.** Target Secret is `kubernetes.io/dockerconfigjson`; SA
   lists it; DV uses `spec.serviceAccountName` (needs **CDI ≥ v1.65.0**).
   Do not use DataVolume `secretRef` for this path.

Ready does not delete anything. Provisioning only reads the separately
managed original Secret. This feature's cleanup removes only its temporary
copy on the target cluster, not the original Secret.

### Code touch points

| Place | Change |
|---|---|
| `disk_image_type.proto` | `pull_secret` |
| DiskImage servers | Validate / clear / redact / reject List filters |
| CI accept path | Save id/empty + scope; start delete hold |
| `Volumes.Create` (fulfillment) | Stamp saved choice from owning CI onto boot Volume |
| Volume CR / private fields | Saved choice; private Ready |
| Volume controller | URL from DiskImage; Secret from Volume; Get; Secret+SA; Ready; DV |
| Volume feedback | Fulfillment records private Ready → clear this boot's hold |
| DB triggers (extend mig. 111) | DiskImage refs + pending boot copy |
| AAP (pre-Storage only) | Same rules from CI CR until Volume owns DV |

## UX Alignment

| UI / surface | Proto / CR | Notes |
|---|---|---|
| DiskImage `pull_secret` | `DiskImageSpec.pull_secret` | Omit if viewer cannot discover Secret |
| (private CI / boot Volume) | Saved id or empty + scope | Accept save → Volume stamp |
| (private) | `PullSecretReady` | Hold release only; not tenant-visible |

### Implementation Details/Notes/Constraints

Proto field number `8` is proposed (`uefi_support` uses `7`); confirm at
generation time.

### Security Considerations

Omit undiscoverable `pull_secret` on DiskImage responses. Keep
`PullSecretReady` private. Platform handoff fields are not tenant
discovery paths. Trusted Get callers must use only the saved id, check
scope + type, and keep id/bytes out of ordinary logs and job vars.

### Failure Handling and Recovery

| What happens | What we do |
|---|---|
| DiskImage `pull_secret` changed after accept | Accepted VM keeps saved choice; new VMs use the new value |
| OSAC Secret contents change before target write | First successful Get + target write uses current contents of the saved id |
| Contents change / source deleted after target exists | Retries reuse the target copy only |
| Mid-copy restart (Secret written, SA/Ready missing) | Adopt existing target Secret; create SA if needed; set Ready (TC-L8-04) |
| Target Secret/SA missing after Ready | Generic provision error — do not re-Get or re-select from DiskImage |

### RBAC / Tenancy

Same as “Who may do what.” Target-cluster Secret/SA stay in the DV
namespace; tenants have no cluster API access to them.

### Observability and Monitoring

Reuse existing generic provision failure status for tenants. Operator
logs may use correlation ids without secret ids or bytes.

### Risks and Mitigations

- Live DiskImage lookup for credentials → save at accept; stamp onto
  Volume; Volume uses saved choice for Secret, DiskImage for URL only.
- Hold until populate / `PROVISIONED` → release on private Ready.
- Second `Volumes.Create` used to “finish” the record → do not rely on it;
  #574 proposes `AlreadyExists` for duplicates. First Create must carry
  the saved choice.

### Drawbacks

Touches DiskImage, CI accept state, Volume Create stamping, Secret
delete triggers, and VMaaS boot import. Needs CDI ≥ v1.65.0 on supported
targets.

## Alternatives (Not Implemented)

- Re-read `DiskImage.pull_secret` at DV create → post-accept edits leak in.
- Create the boot Volume at VM accept to hold the choice → changes #518
  ownership/timing.
- Keep the choice only on CI and have the Volume controller read the CI CR
  → forbidden by #518.
- Bytes in job vars; intermediate hub handoff Secret; DataVolume
  `secretRef` with node pull; tenant-visible Ready; hold for whole VM life.

## Test Plan

See [testplan.md](testplan.md). Critical cases must stay aligned with the
Guard Rails above (especially TC-L8-02: target Secret+SA and
`PullSecretReady` before source delete).

**Graduation:** planned critical cases green at their matrix tiers;
supported VMaaS targets run CDI ≥ v1.65.0 (or documented backport); List
rejects `spec.pull_secret` filters; Create / Get / List / Update omit
undiscoverable refs.

## Upgrade / Downgrade Strategy

No field → same as today. Enable nonempty pull-secrets only after target
wiring works. Finish in-flight copies before rollback.

## Version Skew Strategy

If the DV creator cannot `Secrets.Get` the saved id or cannot create
target Secret/SA, stop the boot import that needs credentials — do not
create a DV that would pull without them. Public (explicit empty) images
keep today’s path. Treat nonempty `CDIConfig.status.imagePullSecrets` as
unsupported for private-registry DiskImages (note only; HCO defaults are
empty).

## Support Procedures

Look at stuck “copy still needed” boots and generic image-download
failures. Do not dump secret contents.

## Infrastructure Needed

Volume controller (or AAP on the pre-Storage path) can call Fulfillment
`Secrets.Get` for the saved id and create dockerconfigjson Secret +
ServiceAccount in the DataVolume namespace. No new fulfillment tables.
