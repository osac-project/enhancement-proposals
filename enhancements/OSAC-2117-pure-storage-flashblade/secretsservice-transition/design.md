---
title: pure-flashblade-secretsservice-transition
authors:
  - Zoltan Szabo
creation-date: 2026-12-09
last-updated: 2026-12-11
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

An admin's SecretsService assignment replaces Pure Realm pool checkout. The operator sends the validated assignment and Secret ID to AAP, which reads the token at execution. [Original design](../design.md) · [PRD](../prd.md)

## High-Level Design

The Cloud Infrastructure Admin prepares a dedicated Realm, scoped token, NFS server and export policy for the tenant. The Cloud Provider Admin registers the backend and tier and records that allocation. Tenants select tiers and use the resulting StorageClasses.

```mermaid
flowchart LR
    Admin["Cloud Provider Admin"] --> Catalog["Pure backend and NFS tier"]
    Admin --> Secrets["SecretsService assignment"]
    Catalog --> Operator["Operator validates tenant and backend"]
    Secrets --> Operator
    Operator -->|"Assignment fields and Secret ID"| AAP["Trusted Pure AAP job"]
    Secrets -->|"Token read at execution"| AAP
    AAP --> CLaaS["CLaaS controller, mounted Secret and routing"]
    AAP --> VMaaS["VMaaS StorageClasses and native CSI Secret"]
```

### Definitions

- **Realm** is the FlashBlade scope for a tenant's NFS resources and API token.
- **Assignment** is the SecretsService record for one tenant and registered backend.

### Guard Rails

1. Resolve one active assignment per tenant and backend and share it across that backend's tiers.
2. Validate the assignment before dispatch and validate again at the relevant AAP consumer before provider calls.
3. Keep the token in SecretsService and platform-controlled runtime Secrets.
4. Preserve runtime ownership, Realm and teardown order across repeat jobs.

## API and Access Changes

| ID | Interface | Change | Access | Requirements |
| --- | --- | --- | --- | --- |
| IC-1 | StorageBackend, StorageTier, SecretsService | Allow endpoint-only Pure NFS. Fix the origin and mode for an endpoint-only backend ID. Reject switching an in-use backend to this mode. [Example](#admin-example) | Authorized Cloud Provider Admins write catalog and assignment records. The operator lists and gets the exact assignment. Tenant identities cannot read it. | R1, R2 |
| IC-2 | Operator → AAP launch and AAP → SecretsService | Add `osac_job_vars.storage_backend_assignments` keyed by the tier's `backend_id`. [Example](#aap-launch-example) | Grant Execute only to operator automation and trusted platform administrators. Disable credential prompting. The reader has private `Secrets/Get` access. The job checks the returned Secret against the tenant and backend selected by the operator. | R2, R3 |
| IC-3 | Runtime configuration and CSI | Reconcile Pure resources directly from the assignment. Keep controller routing and CSI requests. | Platform runtime identities can read the credential Secrets. Tenant users consume their StorageClasses. | R3, R4 |
| IC-4 | CLaaS credential refresh job | Take tenant name and backend ID. Update the token on the existing controller Secret. | Grant Execute only to trusted platform administrators. Disable credential prompting. The attached reader fetches the recorded assignment. | R2–R4 |

## Observability

Use existing storage readiness, AAP job status and events with redacted failure reasons.

## Security

Attach the existing `osac-fulfillment-secret-reader` only to token-reading templates. Its interim `Secrets/Get` grant spans tenants. Limit template, project, credential and runner administration to trusted platform identities. Use verified TLS and `no_log`. Keep tokens out of job inputs, results, logs and artifacts. Tenant identities cannot read assignments or runtime credentials. FlashBlade enforces the token's Realm scope.

As with VAST NFS, administrators own the vendor-side allocation. They assign each Realm on an array to one OSAC tenant. OSAC validates each assignment by its exact address. Two correctly addressed records that name the same Realm can both pass validation and share its storage scope. [VAST NFS preparation](https://github.com/osac-project/osac/blob/main/docs/storage/guides/tenant-onboarding.md#vast-nfs-preparation-for-claas)

## Scale

Resolve once per selected backend in each dispatch. Each affected job needs SecretsService access at execution. Failed tenant storage onboarding polls assignment metadata at the existing status interval.

## Upgrade and Compatibility

Start with fresh onboarding. Pause and drain Pure dispatch before updating or reverting the operator, AAP project, execution environment and reader attachment together. Resume once the direct templates match the operator. Updated playbooks reject a missing assignment map before provider access. Endpoint-only Pure uses the new map. Existing credential consumers retain `storage_backend_connections`.

## Deployment

Land after the Pure provider PRs. Use their `purestorage.flashblade` collection and `py-pure-client` dependency. Realm support requires Purity//FB 4.6.1+ with a compatible PX-CSI release. [VMaaS #1531](https://github.com/osac-project/osac/pull/1531) · [CLaaS #2957](https://github.com/osac-project/osac/pull/2957)

Storage DEV documents Pure registration, Realm ownership, preparation, network access, recovery, token refresh and cleanup. It also covers how tenants find and use Pure tiers. [Tenant onboarding guide](https://github.com/osac-project/osac/blob/main/docs/storage/guides/tenant-onboarding.md)

## Implementation

Fulfillment adds catalog validation. The operator reuses the VAST address lookup and builds the assignment map. AAP validates the assignment and reconciles the provider resources.

### Admin example

For tenant `acme`, register `flashblade-east` and associate an NFS tier using the returned backend ID.

```sh
osac create storagebackend --name flashblade-east \
  --provider pure --endpoint https://flashblade.example.com
PURE_BACKEND_ID=019b0600-68c1-7ac5-9c4a-30f349af17d9
osac create storagetier --name pure-nfs \
  --backend-id "$PURE_BACKEND_ID" --protocol NFS
```

As a Cloud Provider Admin, create the OPAQUE Secret with the `config.yaml` data key. Reserve `--` as the separator and keep the name within 63 characters. [VAST NFS naming rules](https://github.com/osac-project/osac/blob/main/docs/storage/guides/tenant-onboarding.md)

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

The operator validates the tier and backend and reuses VAST's exact-address lookup to find one active OPAQUE Secret. The operator and AAP token lookup check the ID, owner `system`, default project, name `<tenant>--<backend-name>`, active state and `config.yaml` key. Treat omitted default-project and deletion fields as their API zero values. Reject unknown schema fields or versions, empty tokens or Realms, and invalid endpoints.

The catalog provides the HTTPS management origin. Normalize it to a host and optional port for Pure. The bundle provides the NFS hostname or IP.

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
```

AAP takes the tenant from the existing resource context and selects the entry for the tier's backend ID. Match the fresh bundle's provider, Realm and NFS endpoint to that entry before using the token. Derive names such as `acme-realm::nfs-server` and `acme-realm::nfs-export` using the existing convention. [Preparation role](https://github.com/osac-project/osac/blob/2b855ff1ed74564e4e016058288466fa9796064e/osac-aap/collections/ansible_collections/osac/service/roles/pure_realm/tasks/main.yaml#L731-L739)

In the shared Pure preflight, require AAP's `awx_job_launch_type` to be `manual`, the value for fresh direct API launches. Apply the check only to branches that consume Pure assignments, including just-in-time VM class creation. A workflow wrapper needs equivalent replay protection before it can use this handoff.

### Runtime outputs

| Path | Outputs and consumers |
| --- | --- |
| CLaaS | Accept a single Pure backend per tenant and reject a second backend ID before Pure dispatch. Backend setup runs the per-tenant Portworx controller and Service on the hub and mounts `px-pure-secret-<hash>` in `osac-csi-backends`. The workload cluster runs the vendor node plugin. Keep `pure.json` fields `MgmtEndPoint`, `NFSEndPoint`, `APIToken` and `Realm`. Class creation checks the assignment against the hub routing record. That record supplies the controller endpoint, Realm, NFS server, policy and tenant UID hash. The provisioner sends CSI requests with empty Secrets maps. |
| VMaaS | Class creation and repair, including the compute instance template's just-in-time branch, read the token and reconcile a platform-only CSI Secret per tenant and backend. In a shared platform namespace, use tenant-specific Secret names and matching StorageClass references. |

Keep tenant and owner metadata on runtime outputs. Remove the CLaaS tenant-namespace credential copy and drop the token from the hub routing record once its consumers use the assignment. Teardown follows the provider's existing order and leaves the admin's source Secret for SecretsService to manage.

### CLaaS token refresh

Update `credentials.token` in place. Launch `refresh-pure-claas-credential` with `tenant_name=acme` and the registered `backend_id`. Allow only those survey fields and fresh direct launches. Serialize refresh jobs and complete each rotation before editing the source again.

Fresh onboarding records the backend name on the hub route and source ID on the controller Secret. Bind both to the full tenant UID and backend ID. Refresh verifies the active tenant, bindings and mounted Secret. Reuse Pure preflight with the recorded ID and the address derived from tenant and backend names. Match provider, Realm and NFS endpoint to the runtime.

Setup initializes `APIToken` only on Secret creation. Refresh pins the runtime Secret UID before fetching the source. Recheck route and source revisions before a conditional token-only patch. Retry version conflicts twice with backoff and revalidation on the original UID. Reject absent or changed bindings.

Keep the old token valid through refresh and verification. Qualify per-tenant Secret reload on PX-CSI 26.3.0. Verify FlashBlade audit attributes CSI operations to the replacement identity before and after revocation. [CLaaS provider defaults](https://github.com/osac-project/osac/blob/2b855ff1ed74564e4e016058288466fa9796064e/osac-aap/collections/ansible_collections/osac/templates/roles/pure_storage/defaults/main.yaml) · [Portworx reload behavior](https://docs.portworx.com/portworx-csi/faq#how-are-changes-to-purejson-reflected-in-the-kubernetes-cluster)

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the admin sees |
| --- | --- | --- | --- |
| Missing, ambiguous or invalid assignment | Skip dispatch. | Follow the tier to its backend. If `pure-nfs` points to `flashblade-east`, Acme's record is `acme--flashblade-east` in the default project of `system`. Correct the record and let the storage status poll retry. | Tenant storage readiness identifies the tenant, backend and required correction. |
| Stale job input or a different Realm on an existing runtime record | Stop before provider calls and preserve existing resources. | Include the Secret ID and Vault `data_revision` in the config version for failed tenant onboarding. Poll by exact address. Fetch the bundle and dispatch again after a valid revision changes that version. Fresh VM provisioning resolves the current assignment. | Tenant status and job events show the mismatch. |
| Missing or invalid routing record | Stop CSI dispatch. | Restore the routing record before retrying the volume request. | Volume provisioning reports a routing error. |
| Refresh fails | Preserve the controller and route. | Correct the record and start a fresh refresh. Verify CSI before revocation. | AAP reports the safe failure reason. |

### Gotchas

- Provisioning waits for the admin to prepare the Realm and its assignment.
- Update the management origin by draining jobs on the old backend and registering a replacement. The origin stays stable while jobs are queued.

## Validation Strategy

Unit and Envtest cover validation, dispatch, retry and CSI requests. Kind covers isolation and the runtime Secret update. Deployed AAP with Fulfillment and Vault verifies handoff and refresh permissions. Real-provider E2E checks CLaaS PVCs, token reload and VM disks. [Transition test plan](../testplan.md) · [Provider graduation criteria](../design.md#graduation-criteria)

## Alternatives

- **Password survey.** A deployed AAP 4.7.16 check showed that relaunch reuses the old token.
- **Store tokens as AAP credentials.** Create a credential for each tenant and backend and inject its token into the job. OSAC would sync the stored copy from SecretsService, attach the credential at launch, and clean it up.
- **Keep the Pure pool.** Its Lease serializes claims, but pool selection moves Realm allocation into onboarding and keeps a second configuration path.

## Tech debt management

| Deferred item | Jira | Cutover |
| --- | --- | --- |
| Owner-checked AAP reads from the tenant's reserved `system` project | [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308), [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415) | Core excludes the current reader. Verify owner-checked reads and cross-assignment denial before migrating records and removing the interim reader attachment. [Core change](https://github.com/osac-project/osac/pull/2773) |
| Realm deletion or token revocation at offboarding | [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560) | Realm administration stays with the provider. |
| Atomic reservation of preassigned storage scopes | No ticket yet | Discuss a shared guard across storage providers. The current flow relies on admin allocation and uses no Pure-specific Lease. |
| Automatic CLaaS token refresh | No ticket yet | Detect assignment revisions on ready tenants. Track the applied revision and report retries and status. |

## Open questions

None.

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ 789b85485
Final: revise @ design 0.17.0 - 88d2544, workspace main @ 845f56531 (5 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"845f56531","source_repo_branch":"main","commits_behind_main":5,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
