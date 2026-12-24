---
title: diskimage-pull-secret-references
authors:
  - Idit Gavra <igavra@redhat.com>
creation-date: 2026-11-10
last-updated: 2026-12-10
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7339
prd:
  - "prd.md"
see-also:
  - https://redhat.atlassian.net/browse/OSAC-7892
  - https://github.com/osac-project/osac/pull/2646
  - https://github.com/osac-project/osac/pull/2712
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
choice. AAP copies those credentials to the target cluster when it creates
the boot DataVolume. See [PRD](prd.md).

## Motivation

Admins need VMs from private-registry images without giving every tenant
user the registry password. DiskImage already holds the registry URL; this
design adds an optional pull-secret reference and freezes that choice when
the VM is accepted.

### Goals

- Optional `DiskImageSpec.pull_secret` (`SECRET_TYPE_PULL_SECRET`) via
  API / CLI / UI.
- Save the Secret choice (id or explicit empty + scope) when the VM
  request is accepted; project it onto the ComputeInstance CR for AAP.
- Copy credentials once to the target cluster (Secret + ServiceAccount)
  for the boot import; clear the OSAC Secret delete hold on private
  `PullSecretReady`, not on populate / `PROVISIONED`.
- Hide protected Secret identity from tenants who must not discover it.
- Block OSAC Secret delete while a DiskImage still references it, or
  while an accepted boot import still needs the cluster copy.

### Non-Goals

- Pull-secret on the VM or CatalogItem; install/tenant defaults;
  registry mirrors / CA trust / CaaS.
- Creating or rotating pull-secrets — this design only **references** an
  existing `SECRET_TYPE_PULL_SECRET` for private-registry images.
- Redesigning how AAP authenticates to Fulfillment `Secrets.Get` (already
  delivered by [OSAC-7892](https://redhat.atlassian.net/browse/OSAC-7892));
  this design only uses that path.

## Proposal

1. Add optional `DiskImageSpec.pull_secret` (`SecretReference`).
2. On VM accept, fulfillment saves **id or explicit empty + scope** on
   private ComputeInstance state (not a tenant create field).
3. The ComputeInstance reconciler projects the retained id (+ scope) onto
   the CI CR as a fulfillment Secret reference (same shape as
   `userDataFulfillmentSecretRef`).
4. **osac-operator** starts AAP. Operator does **not** `Secrets.Get`
   pull-secret bytes and does **not** create target Secret / SA / DV.
5. **AAP `ocp_virt_vm`** calls Fulfillment `Secrets.Get` with the saved
   id, creates the target dockerconfigjson Secret and ServiceAccount
   (`imagePullSecrets`), verifies both belong to this boot, creates the
   DataVolume with `pullMethod: node` and `serviceAccountName`, then
   reports private Ready feedback. Fulfillment records private
   `PullSecretReady` and releases this boot's OSAC delete hold. AAP does
   **not** wait for fulfillment to record Ready before creating the DV;
   hold release is for delete safety and may complete while the DV is
   already running. Job/DV failure later must not undo Ready. There is
   no intermediate hub handoff Secret.

### Workflow Description

**Actors:** Cloud Provider Admin or Tenant Admin (DiskImage); Tenant User
(ComputeInstance create); fulfillment-service; osac-operator; AAP; CDI.

```mermaid
sequenceDiagram
    participant Admin
    participant User
    participant FS as fulfillment-service
    participant Op as osac-operator
    participant AAP as AAP ocp_virt_vm
    participant Target as target cluster

    Admin->>FS: Set DiskImage.spec.pull_secret
    User->>FS: ComputeInstance create
    FS->>FS: Accept: save Secret choice on CI
    FS->>Op: Project CI CR with fulfillment Secret ref
    Op->>AAP: Start AAP job
    alt Explicit none
        AAP->>Target: Create public-image DataVolume without credentials
    else Saved Secret reference
        AAP->>FS: Secrets.Get (saved CI choice)
        AAP->>Target: Create or reuse target Secret + ServiceAccount
        AAP->>Target: Verify both belong to this boot
        AAP->>Target: Create DataVolume with serviceAccountName
        AAP->>FS: Report private PullSecretReady
        FS->>FS: Record Ready and release this boot's delete hold
    else Missing saved choice
        AAP->>AAP: Wait without creating a DataVolume
    end
```

DiskImage is still read for the registry URL at DV create; the pull-secret
id comes only from the accept-time CI choice.

### API Extensions

| Field | Type | Required | Description |
|---|---|---|---|
| `DiskImageSpec.pull_secret` | `SecretReference` | No | Existing `SECRET_TYPE_PULL_SECRET`. Empty / cleared = no image-level Secret. |

```proto
SecretReference pull_secret = 10; // DiskImageSpec
```

Same DiskImage Create / Get / List / Update APIs. Validation reuses
existing `SecretReference` checks. Updating `pull_secret` affects only
**new** VMs.

**Persistence:** `pull_secret` in existing `disk_images.data` JSONB.
At VM acceptance, fulfillment saves the reference (id + scope) or
explicit none, never Secret bytes. Extend Secret delete-protection
triggers (same idea as migration 111) for DiskImage refs and pending
boot copies. No new business tables.

**CLI / UI:** set, change, or clear `pull_secret` on DiskImage; only list
Secrets the caller may discover. Clear removes the DiskImage link only. When
the reference is visible, the UI and CLI render its name. When it is redacted
but `status.pull_secret_set` is true, the UI renders a non-linking
“configured” state and the CLI reports that a pull secret is set, without a
Secret id, name, project, or tenant. The UI does not preselect a hidden Secret
in an editor or treat the presence bit as selection permission.

**Errors:** malformed / missing / wrong type / undiscoverable →
`InvalidArgument` (generic “not found”; do not distinguish hidden vs
missing). Marked-deleting → existing `FailedPrecondition` mapping.
Tenant image-download failures stay generic (no Secret id in text).

### Who may do what

- Set / change / clear `pull_secret`: DiskImage write + may select that
  Secret (for set/change).
- Create ComputeInstance: may use the DiskImage; no Secret discover/read
  required.
- Create / Get / List / Update / CLI describe: omit `pull_secret` when
  the caller cannot discover that Secret. `status.pull_secret_set` is
  true in that case, with no id or name. It is false when no pull secret
  is stored.
- List rejects CEL filters on `spec.pull_secret` (and nested paths) and
  on `status.pull_secret_set` with `InvalidArgument`. The presence bit is
  computed on the response and is not stored.

### Guard Rails

1. **Accept-time save.** Choose the Secret when the VM is accepted. A
   later DiskImage edit must not change an already-accepted boot import.
2. **CI CR projection.** Fulfillment projects the saved id (+ scope) onto
   the CI CR for AAP. Never re-select from DiskImage for credentials.
3. **DiskImage read is for URL only.** At DV create: registry URL from
   DiskImage; pull secret from the accept-time CI choice.
4. **Explicit empty vs missing.** Explicit empty → public path (no Get,
   no target Secret/SA, no hold). Nonempty id → Get + Secret/SA + DV +
   Ready feedback. Missing → wait; not the public path.
5. **When credentials are copied.** First successful `Secrets.Get` +
   target Secret write copies bytes. After the target Secret exists,
   retries reuse that copy; do not re-Get the OSAC Secret and do not
   re-select from DiskImage.
6. **Delete hold.** A separate OSAC request to delete the original Secret
   stays blocked for this boot from VM acceptance until fulfillment
   records private `PullSecretReady` after AAP verifies the target
   Secret+SA. Ready feedback does not gate DataVolume create. Keep Ready
   private (TC-L5-02). Do not wait for populate / `PROVISIONED` or keep
   a hold for the VM's lifetime.
7. **Node pull.** Target Secret is `kubernetes.io/dockerconfigjson`; SA
   lists it; DV uses `spec.serviceAccountName` (needs **CDI ≥ v1.65.0**).
   Do not use DataVolume `secretRef` for this path.

Ready does not delete anything. Provisioning only reads the separately
managed original Secret. This feature's cleanup removes only its temporary
copy on the target cluster, not the original Secret.

### Code touch points

| Place | Change |
|---|---|
| `disk_image_type.proto` | `pull_secret`; output-only `status.pull_secret_set` |
| DiskImage servers | Validate / clear / redact / reject List filters |
| CI accept path | Save id/empty + scope; start delete hold |
| CI reconciler | Project retained id onto CI CR (fulfillment Secret ref) |
| AAP `ocp_virt_vm` | `Secrets.Get`; target Secret+SA; DV; Ready feedback |
| Operator / feedback | Record private Ready → clear this boot's hold |
| DB triggers (extend mig. 111) | DiskImage refs + pending boot copy |

## UX Alignment

| UI / surface | Proto / CR | Notes |
|---|---|---|
| DiskImage `pull_secret` | `DiskImageSpec.pull_secret`, `DiskImageStatus.pull_secret_set` | Show the reference only when discoverable. Otherwise render a non-linking “configured” state when `pull_secret_set` is true; never prefill the hidden reference or expose its identity. |
| (private CI) | Saved id or empty + scope | Accept save; projected on CI CR |
| (private) | `PullSecretReady` | Hold release only; not tenant-visible |

### Implementation Details/Notes/Constraints

`pull_secret` uses field number `10`, after `sha256_digest` (`8`) and
`minimum_boot_volume_size_gib` (`9`).

### Security Considerations

Omit undiscoverable `pull_secret` on DiskImage responses, and set
output-only `status.pull_secret_set` so the response still says a secret
is stored. That flag carries no id or name. Keep `PullSecretReady`
private. Do not copy it onto tenant-visible ComputeInstance status. The CI CR fulfillment Secret ref is a platform
handoff (same idea as `userDataFulfillmentSecretRef`), not a tenant
discovery path. Trusted Get callers must use only the saved id, check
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

- Live DiskImage lookup for credentials → save at accept; AAP uses saved
  CI choice for Secret, DiskImage for URL only.
- Hold until populate / `PROVISIONED` → release on private Ready.
- Secret bytes in job vars → retained id on CI CR; AAP `Secrets.Get`.

### Drawbacks

Touches DiskImage, CI accept state, CI CR projection, Secret delete
triggers, and AAP boot import. Needs CDI ≥ v1.65.0 on supported targets.

## Alternatives (Not Implemented)

- Re-read `DiskImage.pull_secret` at DV create → post-accept edits leak in.
- Wait for fulfillment to record Ready before creating the DV → Ready is
  a delete-hold signal, not a DV create gate.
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

If AAP cannot `Secrets.Get` the saved id or cannot create target
Secret/SA, stop the boot import that needs credentials — do not create a
DV that would pull without them. Public (explicit empty) images keep
today’s path. Treat nonempty `CDIConfig.status.imagePullSecrets` as
unsupported for private-registry DiskImages (note only; HCO defaults are
empty).

## Support Procedures

Look at stuck “copy still needed” boots and generic image-download
failures. Do not dump secret contents.

## Infrastructure Needed

AAP can call Fulfillment `Secrets.Get` for the saved id and create
dockerconfigjson Secret + ServiceAccount in the DataVolume namespace
(same capability already used for user-data; see OSAC-7892). No new
fulfillment tables.
