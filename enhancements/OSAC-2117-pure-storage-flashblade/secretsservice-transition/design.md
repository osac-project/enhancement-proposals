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

The operator provisions Pure NFS from an admin's Realm assignment in SecretsService. The assignment replaces pool checkout in the [original FlashBlade design](../design.md). The operator sends the validated fields and a Secret ID to AAP. AAP reads the token at execution. [PRD](../prd.md)

## High-Level Design

The Cloud Infrastructure Admin prepares the Realm, token, NFS server and export policy. The Cloud Provider Admin registers the backend and tier and records the assignment. Tenants select tiers and use the resulting StorageClasses.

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
5. Assign each Realm to one tenant per FlashBlade array.

## API and Access Changes

| ID | Interface | Change | Who uses it | Requirements |
| --- | --- | --- | --- | --- |
| IC-1 | StorageBackend and StorageTier APIs, SecretsService | Allow endpoint-only OSAC-managed Pure backends for NFS. Fix the management origin and mode for the lifetime of an endpoint-only backend ID. Reject switching an in-use Pure backend to endpoint-only mode. Record assignments through existing SecretsService operations. [Example](#admin-example) | Cloud Provider Admin and operator | R1, R2 |
| IC-2 | Operator → AAP launch | Add `osac_job_vars.storage_backend_assignments` keyed by the tier's `backend_id`. Entries contain the assignment fields and Secret ID. [Example](#aap-launch-example) | Operator and trusted AAP templates | R2, R3 |
| IC-3 | Runtime configuration and CSI | Reconcile Pure resources directly from the assignment. Remove pool checkout and leases from this flow. Keep controller routing and CSI requests. | Platform controllers and CSI | R3, R4 |

## Observability

Use existing storage readiness, AAP job status and events with redacted failure reasons.

## Security

Reuse the existing `osac-fulfillment-secret-reader` credential and extend the lookup's optional metadata checks. Its private `Secrets/Get` grant spans tenants. Attach it to trusted templates that read the token. Restrict execution to operator automation and administration of the templates, projects, credentials and runners to trusted platform identities.

Tenant identities cannot read assignment records or runtime credentials. Use verified TLS and `no_log` for credential-bearing tasks. Keep the value out of launch inputs, outputs, records, logs and artifacts. FlashBlade enforces the token's Realm scope.

## Scale

Resolve once per selected backend in each dispatch. Each affected job needs SecretsService access at execution. Failed tenant storage onboarding polls assignment metadata at the existing status interval.

## Upgrade and Compatibility

Start with fresh onboarding. Pause and drain Pure dispatch before updating or reverting the operator, AAP project, execution environment and reader attachment together. Resume once the direct templates match the operator. Updated playbooks reject a missing assignment map before provider access. Endpoint-only Pure uses the new map. Existing credential consumers retain `storage_backend_connections`.

## Deployment

Land after the Pure provider PRs. Use their `purestorage.flashblade` collection and `py-pure-client` dependency. Realm support requires Purity//FB 4.6.1+ with a compatible PX-CSI release. [VMaaS #1531](https://github.com/osac-project/osac/pull/1531) · [CLaaS #2957](https://github.com/osac-project/osac/pull/2957)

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
| CLaaS | Backend setup reconciles the per-tenant Portworx controller, Service and mounted `px-pure-secret-<hash>` in `osac-csi-backends`. Keep the `pure.json` fields `MgmtEndPoint`, `NFSEndPoint`, `APIToken` and `Realm`. The hub routing record supplies controller endpoint, Realm, NFS server and policy, and tenant UID hash. Class creation checks the assignment against that routing record. The provisioner sends its existing CSI requests with empty Secrets maps. |
| VMaaS | Class creation and repair, including the compute instance template's just-in-time branch, read the token and reconcile a platform-only CSI Secret per tenant and backend. In a shared platform namespace, use tenant-specific Secret names and matching StorageClass references. |

Keep tenant and owner metadata on runtime outputs. Remove the CLaaS tenant-namespace credential copy and drop the token from the hub routing record once its consumers use the assignment. Teardown follows the provider's existing order and leaves the admin's source Secret for SecretsService to manage.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the admin sees |
| --- | --- | --- | --- |
| Missing, ambiguous or invalid assignment | Skip dispatch. | Correct the record. The storage status poll re-resolves it. | Tenant storage readiness identifies the tenant, backend and required correction. |
| Stale job input or a different Realm on an existing runtime record | Stop before provider calls and preserve existing resources. | Include the Secret ID and Vault `data_revision` in the config version for failed tenant onboarding. Poll by exact address. Fetch the bundle and dispatch again after a valid revision changes that version. Fresh VM provisioning resolves the current assignment. | Tenant status and job events show the mismatch. |
| Missing or invalid routing record | Stop CSI dispatch. | Restore the routing record through the existing provider reconcile. | Volume provisioning reports a routing error. |

### Gotchas

- Provisioning waits for the admin to prepare the Realm and its assignment.
- Update the management origin by draining jobs on the old backend and registering a replacement. The origin stays stable while jobs are queued.
- Check or correct the exact Secret address from the affected tier and backend. The source Secret stays under the admin's management after teardown.

## Validation Strategy

Unit and Envtest cases cover address validation, dispatch, requeue and CSI requests. Deployed Fulfillment, Vault and AAP verify the reference handoff and access. Pure Kind suites check runtime reconciliation. Real-provider E2E checks a CLaaS PVC and VMaaS boot and additional disks. [Transition test plan](../testplan.md) · [Provider graduation criteria](../design.md#graduation-criteria)

## Alternatives

- **Password survey.** The edge-17 AAP 4.7.16 check showed native replay reuses the old value.
- **AAP credential per assignment.** Requires credential reconciliation, cleanup and multi-backend dispatch changes.

## Tech debt management

| Deferred item | Jira | Cutover |
| --- | --- | --- |
| Owner-checked AAP reads from the tenant's reserved `system` project | [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308), [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415) | Core created the projects and excluded the existing reader. Wire owner-checked authorization for storage jobs. Verify same-assignment access and cross-assignment denial, then migrate the records and remove the interim storage-template attachment. [Core change](https://github.com/osac-project/osac/pull/2773) |
| Realm allocation and revocation | [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560) | Realm administration stays with the provider. |

## Open questions

Confirm how the provider prevents two admin records from assigning one Realm during concurrent onboarding.

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ 789b85485
Final: revise @ design 0.17.0 - 88d2544, workspace main @ 845f56531

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"845f56531","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
