---
title: pure-flashblade-secretsservice-transition
authors:
  - Zoltan Szabo
creation-date: 2026-12-09
last-updated: 2026-12-16
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-2117
  - https://redhat.atlassian.net/browse/OSAC-8683
prd: "../prd.md"
see-also:
  - "/enhancements/tenant-specific-storageclasses"
  - "/enhancements/OSAC-1110-storage-tier"
  - "/enhancements/OSAC-2872-storage-control-plane"
  - "https://redhat.atlassian.net/browse/OSAC-4221"
---

# Pure FlashBlade SecretsService transition

A SecretsService assignment replaces Pure Realm pool checkout. The operator passes its ID, revision and routing fields to AAP. AAP reads and authenticates the token before configuring CLaaS or VMaaS. CLaaS rotation uses an on-demand refresh job. [Original design](../design.md) · [PRD](../prd.md)

## High-Level Design

Admins prepare the tenant's Realm, scoped token, NFS server and export policy. Cloud Provider Admins register the backend and tier, then record the Realm assignment. Tenants select tiers and use the resulting StorageClasses.

```mermaid
flowchart LR
    Admin["Cloud Provider Admin"] --> Catalog["Pure backend and NFS tier"]
    Admin --> Secrets["SecretsService assignment"]
    Catalog --> Operator["Operator validates tenant and backend"]
    Secrets --> Operator
    Operator -->|"Secret ID, revision and routing"| AAP["Trusted Pure AAP job"]
    Secrets -->|"Token read at execution"| AAP
    AAP --> CLaaS["CLaaS controller, mounted Secret and routing"]
    AAP --> VMaaS["VMaaS StorageClasses and native CSI Secret"]
```

### Definitions

- **Realm** is the FlashBlade scope for a tenant's NFS resources and API token.
- **Assignment** is the SecretsService record for one tenant and registered backend.

### Guard Rails

1. Resolve one active assignment per tenant and backend and share it across that backend's tiers.
2. Validate the assignment before dispatch and again in AAP before FlashBlade provisioning or mutation. Token authentication uses a separate read-only request.
3. Keep tokens in SecretsService and platform runtime Secrets. Mark transient AAP values `no_log`.
4. Preserve runtime ownership, Realm and teardown order across repeat jobs.

## API and Access Changes

| ID | Interface | Change | Access | Requirements |
| --- | --- | --- | --- | --- |
| IC-1 | StorageBackend, StorageTier, SecretsService | Allow endpoint-only Pure NFS. Fix the origin and mode for an endpoint-only backend ID. Reject switching an in-use backend to this mode. [Example](#admin-example) | Authorized Cloud Provider Admins write catalog and assignment records. The operator lists and gets the exact assignment. Tenant identities cannot read it. | R1, R2 |
| IC-2 | Operator → AAP launch and AAP → SecretsService | Add `osac_job_vars.storage_backend_assignments` keyed by tier `backend_id`, with the assignment revision. [Example](#aap-launch-example) | Grant Execute only to operator automation and trusted platform administrators. Disable prompting. The reader has private `Secrets/Get`. AAP checks the Secret against the selected tenant and backend. | R2, R3 |
| IC-3 | Runtime configuration and CSI | Reconcile Pure resources directly from the assignment. Keep controller routing and CSI requests. | Platform runtime identities can read the credential Secrets. Tenant users consume their StorageClasses. | R3, R4 |
| IC-4 | CLaaS credential refresh job | Take tenant name and backend ID. Update the token on the existing controller Secret. | Grant Execute only to trusted platform administrators. Disable credential prompting. The attached reader fetches the recorded assignment. | R2–R4 |

## Observability

Use existing storage readiness, AAP job status and events. Include the tenant, backend and correction needed. Never include credential values.

## Security

Attach `osac-fulfillment-secret-reader` only to trusted token-reading templates. Restrict AAP template, project, credential and runner administration. Use verified TLS and `no_log`. Keep tokens out of job inputs, results, logs and artifacts. Tenant identities cannot read assignments or runtime Secrets. FlashBlade scopes each token to its Realm.

Realm uniqueness follows VAST NFS administration: CSP assigns each array Realm to one tenant. OSAC checks the exact Secret address but does not detect duplicate Realm assignments. Two tenants can share one Realm's scope. A provider-agnostic Lease remains a future team discussion. [VAST NFS preparation](https://github.com/osac-project/osac/blob/main/docs/storage/guides/tenant-onboarding.md#vast-nfs-preparation-for-claas)

## Scale

Resolve once per backend. Poll assignment metadata during onboarding because SecretsService has no watch. Include Secret ID and `data_revision` in the config version and AAP inputs. Route failed Pure onboarding jobs through the existing 2-minute to 30-minute backoff. The current backend guard otherwise waits for an external trigger. A revision change bypasses backoff but waits for any active job to terminate. Keep Ready false and submit the latest version after it ends. Pure storage templates run one job at a time and time out at 3600 seconds. AAP fails timed-out jobs and releases the slot. A platform admin cancels a job that remains active. Set Ready only for a matching version. Ready CLaaS tenants use explicit refresh. VMaaS uses class create/repair.

## Upgrade and Compatibility

Start with fresh onboarding. Drain Pure jobs before updating or reverting the operator, AAP project, execution environment and reader together. Resume when versions match. Pure templates require the assignment map. Existing consumers keep `storage_backend_connections`.

## Deployment

Land after VMaaS #1531 and CLaaS #2957. Use `purestorage.flashblade` and `py-pure-client`. Realms require Purity//FB 4.6.1+ and compatible PX-CSI.

Storage DEV documents registration, Realm preparation, network requirements, recovery and cleanup. The guide also shows tenants how to use Pure tiers. [Tenant onboarding guide](https://github.com/osac-project/osac/blob/main/docs/storage/guides/tenant-onboarding.md)

## Implementation

Fulfillment validates the catalog. The operator reuses VAST's address lookup and builds the assignment map. AAP validates it and reconciles Pure resources.

### Admin example

Register `flashblade-east` and its NFS tier using the returned backend ID.

```sh
osac create storagebackend --name flashblade-east \
  --provider pure --endpoint https://flashblade.example.com
PURE_BACKEND_ID=019b0600-68c1-7ac5-9c4a-30f349af17d9
osac create storagetier --name pure-nfs \
  --backend-id "$PURE_BACKEND_ID" --protocol NFS
```

Create an OPAQUE Secret in the `system` tenant's default project. Name it `<tenant>--<backend-name>` (63 characters maximum) and use the `config.yaml` data key. [VAST NFS naming rules](https://github.com/osac-project/osac/blob/main/docs/storage/guides/tenant-onboarding.md)

```sh
osac --tenant system --project '' create secret \
  --name acme--flashblade-east --type opaque --from-file=config.yaml=./config.yaml
```

```yaml
schema_version: 1
provider: pure
storage_tenant: acme-realm
credentials:
  token: "<realm-scoped-token>"
endpoints:
  data: nfs.example.com
```

The operator and AAP verify Secret ID, `system` owner, default project, name, active state and `config.yaml` key. Reject unknown fields or versions, empty tokens or Realms, and invalid endpoints. Omitted project and deletion fields use API defaults.

The catalog supplies the HTTPS management host and optional port. The bundle supplies the NFS hostname or IP.

### AAP launch example

This excerpt omits the existing resource and QoS fields.

```yaml
osac_job_vars:
  storage_tier_definitions:
    - name: pure-nfs
      protocol: nfs
      provider: pure
      backend_id: "019b0600-68c1-7ac5-9c4a-30f349af17d9"
  storage_backend_assignments:
    "019b0600-68c1-7ac5-9c4a-30f349af17d9":
      provider: pure
      backend_name: flashblade-east
      realm_name: acme-realm
      mgmt_endpoint: flashblade.example.com
      nfs_endpoint: nfs.example.com
      secret_id: "019b0601-1079-7a77-849d-74cd9a92300a"
      data_revision: 12
```

AAP selects by tier `backend_id`. It checks the returned Secret ID, revision, provider, Realm and NFS endpoint against the dispatch. Derive names such as `acme-realm::nfs-server` and `acme-realm::nfs-export`. [Preparation role](https://github.com/osac-project/osac/blob/2b855ff1ed74564e4e016058288466fa9796064e/osac-aap/collections/ansible_collections/osac/service/roles/pure_realm/tasks/main.yaml#L731-L739)

SecretsService Create and Update validate assignment shape, not token authenticity. They make no FlashBlade calls. CSP owns the source token and corrects it if rejected. At AAP apply time, malformed or mismatched assignments stop before FlashBlade. For a valid assignment, AAP makes one read-only authentication request to the recorded endpoint and Realm. Successful authentication permits provisioning mutations or runtime Secret updates. Rejection leaves runtime unchanged and reports a redacted, actionable failure.

Require `awx_job_launch_type: manual` on every Pure path, including just-in-time VM class creation. Workflow wrappers need equivalent replay protection.

### Runtime outputs

| Path | Outputs and consumers |
| --- | --- |
| CLaaS | Allow one Pure backend ID per tenant. Backend setup creates a per-tenant Portworx controller and Service on the hub, mounting `px-pure-secret-<hash>` in `osac-csi-backends`. Keep `pure.json` fields `MgmtEndPoint`, `NFSEndPoint`, `APIToken` and `Realm`. Hub routing supplies endpoint, Realm, server, policy and tenant UID hash. CSI requests use empty Secrets maps. |
| VMaaS | Class creation and repair, including just-in-time VM class creation, reconcile a platform-only CSI Secret per tenant/backend. Shared namespaces use tenant-specific Secret names and StorageClass references. |

Keep tenant and owner metadata on runtime outputs. Remove the CLaaS tenant-namespace copy and hub token after consumers use the assignment. Teardown follows provider order and leaves the source Secret to SecretsService.

### CLaaS token refresh

Update `credentials.token`, then launch `refresh-pure-claas-credential` with tenant and backend ID. Accept only these fields and fresh direct launches. Serialize refresh jobs and finish one rotation before changing the source again.

Bind the hub route and controller Secret to tenant UID, backend ID and source ID. AAP checks the active tenant, Secret, route, Realm, NFS endpoint and source revision. Compare tokens only with `hmac.compare_digest` in a `no_log` helper.

For incomplete onboarding, AAP checks the dispatch revision and authenticates the token read-only before creating the controller Secret. Retries pin its UID and change only `APIToken`. Read-back and a final source-revision check gate provisioning and success. A stale job fails. The operator keeps Ready false and submits the current version after it terminates. Only a matching version can set Ready.

Ready tenants use explicit refresh. Pin the original Secret UID. Recheck route and source revisions. Authenticate the candidate read-only, then patch only the token. Retry conflicts twice. Read back UID, token and bindings. Recheck source revision. If verification fails, restore the old token only when the original UID still holds the candidate. Otherwise leave the Secret untouched and fail the AAP job. The manual refresh job does not change `StorageBackendReady`. The admin verifies the current UID, bindings and source revision, corrects the source to last-known-good, then starts a fresh refresh. AAP revalidates the current Secret. Never overwrite a replacement. Rejected auth leaves the runtime token active. CSP corrects the source and reruns.

Patch `px-pure-secret-<hash>` in place. Do not restart the controller. QE verifies reload on PX-CSI 26.3.0 by creating/deleting a PVC and checking the FlashBlade audit before revoking the old token. If QE fails after read-back succeeds, CSP restores the last-known-good source token and the admin reruns refresh. A failed read-back/rollback requires checking current Secret UID and bindings first.

### VMaaS token rotation

After updating the source token, an admin reruns class create/repair for each affected tenant/backend. The job refreshes that VMaaS CSI Secret. Keep the old FlashBlade token valid until Secret read-back, VM disk I/O and the array audit confirm the new identity for every affected pair. If verification fails, restore the source token and rerun repair. Revoke the old token only after all pairs pass.

### Failure Handling and Recovery

| Failure | Behavior and recovery | What the admin sees |
| --- | --- | --- |
| Invalid assignment | Stop before Pure. Correct the assignment. | Ready=False names correction. |
| Rejected token | No runtime write. CSP corrects source and retries. | Redacted AAP failure. |
| Transient onboarding failure | Same-version backoff is 2 to 30 minutes. Changed revision bypasses backoff after active job ends. | Tenant/backend reason. |
| Revision changes during a job | No Ready. Submit current version after termination. Pre-auth mismatch: zero calls. After auth, before write: read-only only. | Ready=False with revision reason. |
| Invalid route | Block CSI call. Repair route. | Volume error. |
| Refresh auth rejection | No write. Ready stays unchanged. CSP corrects source. | Redacted AAP failure. |
| Read-back/rollback failure | Roll back only for pinned UID/candidate. Otherwise leave Secret, fail job and keep readiness unchanged. Verify UID/bindings/revision and restore last-known-good. | Redacted failure. Old token stays active. |
| QE reload failure | Restore source and rerun the relevant consumer path. Keep old token until QE passes. | QE/AAP failure. |

### Gotchas

- Provisioning waits for the admin to prepare the Realm and its assignment.
- Update the management origin by draining jobs on the old backend and registering a replacement. The origin stays stable while jobs are queued.

## Validation Strategy

Unit and Envtest cover validation and retry. Kind covers isolation and Secret updates. Deployed AAP verifies handoff and permissions. Real-provider E2E checks CLaaS PVCs, CSI token reload and VM disks. [Transition test plan](../testplan.md) · [Provider graduation criteria](../design.md#graduation-criteria)

## Alternatives

- **Password survey.** AAP 4.7.16 relaunch reused the old token.
- **AAP credentials.** They isolate tokens but require duplicate sync. The reader keeps SecretsService authoritative and avoids token inputs. Cross-tenant `Secrets/Get` remains until OSAC-5308 adds owner-checked reads.
- **Pure pool.** A Lease serializes claims but moves Realm allocation into onboarding and adds a second configuration path.

## Tech debt management

| Deferred item | Jira | Cutover |
| --- | --- | --- |
| Owner-checked AAP reads from reserved `system` project | [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308), [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415) | After core lands, verify owner checks, migrate records and remove the interim reader. [Core change](https://github.com/osac-project/osac/pull/2773) |
| Realm deletion or token revocation at offboarding | [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560) | CSP owns provider-side Realm administration. |

## Open questions

Lease remains a future team discussion. Realm assignment follows VAST's administrative model. Automatic refresh is out of scope. CLaaS uses explicit refresh. VMaaS uses class create/repair.

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ 789b85485
Final: revise @ design 0.17.0 - 3bf4464, workspace main @ cb24d415c

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"cb24d415c","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
