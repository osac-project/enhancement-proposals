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

Admins own Realm allocation and assign each Realm to one tenant per array, as for VAST NFS. OSAC validates the exact Secret address, but two records naming one Realm can both pass and share its scope. [VAST NFS preparation](https://github.com/osac-project/osac/blob/main/docs/storage/guides/tenant-onboarding.md#vast-nfs-preparation-for-claas)

## Scale

Resolve once per backend per dispatch. Without a Kubernetes watch, the operator polls assignment metadata while onboarding is incomplete. Include the Secret ID and `data_revision` in the config version and AAP inputs. Retry failed Pure onboarding jobs at the existing 2-minute base, doubling to a 30-minute cap; change the backend failure guard, which otherwise waits for an external trigger. A changed version bypasses backoff, but does not cancel or overlap a running job. Keep Ready false and submit the latest version after the active job terminates. The AAP template runs one storage job at a time, so unrelated tenants can queue behind it. Set Ready only when the successful job version matches the current assignment. Ready tenants use explicit refresh.

## Upgrade and Compatibility

Start with fresh onboarding. Drain Pure jobs before updating or reverting the operator, AAP project, execution environment and reader together. Resume when versions match. Pure templates require the assignment map. Existing consumers keep `storage_backend_connections`.

## Deployment

Land after VMaaS #1531 and CLaaS #2957. Use `purestorage.flashblade` and `py-pure-client`. Realms require Purity//FB 4.6.1+ and compatible PX-CSI. [VMaaS PR](https://github.com/osac-project/osac/pull/1531) · [CLaaS PR](https://github.com/osac-project/osac/pull/2957)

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

The operator and AAP verify the exact Secret ID, `system` owner, default project, name, active state and `config.yaml` key. Reject unknown schema fields or versions, empty tokens or Realms, and invalid endpoints. Omitted project and deletion fields use API defaults.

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

SecretsService Create and Update validate assignment shape, not token authenticity, and make no FlashBlade call. The CSP owns the source token and corrects it if rejected. At AAP apply time, structurally invalid or mismatched assignments stop before any FlashBlade call. For a structurally valid assignment, AAP authenticates the token with one read-only request to the recorded management endpoint and Realm before provisioning mutations or replacing the runtime token. Rejection leaves the runtime unchanged and returns a redacted, actionable failure for the CSP or administrator.

Require `awx_job_launch_type: manual` on every Pure path, including just-in-time VM class creation. Workflow wrappers need equivalent replay protection.

### Runtime outputs

| Path | Outputs and consumers |
| --- | --- |
| CLaaS | Allow one Pure backend ID per tenant. Backend setup creates a per-tenant Portworx controller and Service on the hub, mounting `px-pure-secret-<hash>` in `osac-csi-backends`. Keep `pure.json` fields `MgmtEndPoint`, `NFSEndPoint`, `APIToken` and `Realm`. Hub routing supplies endpoint, Realm, server, policy and tenant UID hash. CSI requests use empty Secrets maps. |
| VMaaS | Class creation and repair, including just-in-time VM class creation, reconcile a platform-only CSI Secret per tenant/backend. Shared namespaces use tenant-specific Secret names and StorageClass references. |

Keep tenant and owner metadata on runtime outputs. Remove the CLaaS tenant-namespace copy and hub token after consumers use the assignment. Teardown follows provider order and leaves the source Secret to SecretsService.

### CLaaS token refresh

Update `credentials.token`, then launch `refresh-pure-claas-credential` with tenant and backend ID. Accept only those fields and fresh direct launches. Serialize jobs and finish each rotation before editing the source again.

Bind the hub route and controller Secret to the full tenant UID, backend ID and source ID. AAP checks the active tenant, mounted Secret, route, Realm, NFS endpoint and source revision.

Use `hmac.compare_digest` in a `no_log` helper for every `APIToken` equality check. Do not compare tokens with ordinary string equality.

For incomplete onboarding, AAP checks that the fetched revision matches the dispatch, then authenticates the token with a read-only request. It creates the controller Secret only after authentication. On retry, pin the existing Secret UID and update only `APIToken`. Read the Secret back and recheck the assignment revision before provisioning or success. If the revision changed, fail the job. The operator keeps readiness false and dispatches the current version. It reports Ready only when the successful job version matches the current assignment.

Ready tenants use explicit refresh. Pin the original Secret UID. Recheck route and source revisions, then authenticate the candidate with one read-only request before patching. Retry version conflicts twice with backoff. After the patch, read the Secret back and verify its UID, token and bindings. Recheck the source revision. If verification fails, restore the old token only when the original UID still holds the candidate, using a resource-version conditional patch. Otherwise leave the Secret untouched and report a redacted failure. Keep the old token in a `no_log` value through read-back. On auth rejection, the CSP corrects the source token and reruns refresh; the prior runtime token stays active.

Patch `px-pure-secret-<hash>` in place. Do not restart the controller. QE qualifies Secret reload on PX-CSI 26.3.0 by creating and deleting a PVC and checking the FlashBlade audit before revoking the old token. If the check fails, the CSP restores the last known-good source token and the admin reruns refresh.

### Failure Handling and Recovery

| Failure | Behavior and recovery | What the admin sees |
| --- | --- | --- |
| Missing or structurally invalid assignment | Skip before FlashBlade calls. Correct the exact Secret and let status polling detect the change. | Readiness names tenant, backend and required correction. |
| Rejected token or transient AAP failure | Keep runtime unchanged on rejection. Retry failed onboarding at the existing backoff. A changed revision launches immediately. | Redacted AAP/readiness error identifies tenant, backend and correction. |
| Assignment revision changes during AAP | Do not report Ready. The operator dispatches the current version. A stale revision before authentication causes zero FlashBlade calls. If it changes after auth but before the write, allow only the read-only call and no Secret write or provider mutation. If it changes after the write, onboarding stays not ready and retries the current version. | Readiness remains false with the changed-assignment reason. |
| Invalid routing record | Stop CSI dispatch. Restore routing before retrying the volume request. | Volume provisioning reports a routing error. |
| Refresh auth or read-back fails | Reject before writing or conditionally restore the old token. A ready tenant remains Ready after rejected auth or successful rollback. Keep the old token valid through QE CSI checks. | AAP reports a redacted failure. If QE fails, CSP restores the prior source token and the admin reruns refresh. |

### Gotchas

- Provisioning waits for the admin to prepare the Realm and its assignment.
- Update the management origin by draining jobs on the old backend and registering a replacement. The origin stays stable while jobs are queued.

## Validation Strategy

Unit and Envtest cover validation and retry. Kind covers isolation and Secret updates. Deployed AAP verifies handoff and permissions. Real-provider E2E checks CLaaS PVCs, CSI token reload and VM disks. [Transition test plan](../testplan.md) · [Provider graduation criteria](../design.md#graduation-criteria)

## Alternatives

- **Password survey.** A deployed AAP 4.7.16 check showed relaunch reuses the old token.
- **AAP credentials.** Per-assignment credentials isolate tokens but require duplicate sync and lifecycle management. The reference-only handoff keeps SecretsService authoritative and avoids job token inputs. Its interim cost is cross-tenant `Secrets/Get`, restricted to trusted Pure templates until OSAC-5308 adds owner-checked reads.
- **Pure pool.** A Lease serializes claims but moves Realm allocation into onboarding and keeps a second configuration path.

## Tech debt management

| Deferred item | Jira | Cutover |
| --- | --- | --- |
| Owner-checked AAP reads from the tenant's reserved `system` project | [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308), [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415) | Core excludes the current reader. Verify owner-checked reads and cross-assignment denial before migrating records and removing the interim reader attachment. [Core change](https://github.com/osac-project/osac/pull/2773) |
| Realm deletion or token revocation at offboarding | [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560) | Realm administration stays with the provider. |

## Open questions

Should a provider-agnostic Lease reserve Realm assignments? This remains a team discussion. The design follows VAST's administrative assignment. Automatic refresh is out of scope. Ready tenants use the explicit job.

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ 789b85485
Final: revise @ design 0.17.0 - 3bf4464, workspace main @ cb24d415c

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"cb24d415c","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
