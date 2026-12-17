---
title: pure-flashblade-secretsservice-transition
authors:
  - Zoltan Szabo
creation-date: 2026-12-09
last-updated: 2026-12-17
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

Replace Realm pool checkout with an assignment managed by the Cloud Provider Admin for each tenant and backend. The operator passes its metadata to AAP. AAP reads and checks the token before Pure writes. CLaaS and VMaaS keep their current runtime paths.

## High-Level Design

~~~mermaid
flowchart LR
    CSP["Cloud Provider Admin"] -->|"creates and deletes"| SS["SecretsService assignment\nTenant + backend"]
    SS -->|"assignment metadata"| OP["OSAC operator"]
    OP -->|"backend ID, Secret ID, revision"| AAP["AAP Pure job"]
    AAP -->|"read token at execution"| SS
    AAP -->|"read-only auth"| FB["FlashBlade"]
    AAP --> CL["Existing CLaaS controller path"]
    AAP --> VM["Existing VMaaS StorageClass path"]
    VM --> PX["Existing PX-CSI credential Secret\nunchanged by this epic"]
~~~

The Cloud Provider Admin records the tenant's Realm and token once per backend. All Pure tiers on that backend use the same assignment.

| Runtime path | 0.7 behavior |
| --- | --- |
| CLaaS | Keep the hub controller, mounted px-pure-secret and routing. Keep the current Pure CSI request shape. |
| VMaaS | Keep the current StorageClass and PX-CSI credential path. Do not create a tenant-scoped PX-CSI Secret from the assignment. |

### Definitions

- **Realm:** FlashBlade scope for a tenant's NFS resources and token.
- **Assignment:** SecretsService record for one tenant and registered backend.
- **Backend ID:** ID of the registered StorageBackend. **Secret ID:** ID of its SecretsService record.
- **Revision:** Source record revision used to reject stale AAP results.

### Guard Rails

1. Resolve one assignment per tenant/backend and reuse it for that backend's tiers.
2. Validate the exact record and its metadata before provider writes.
3. Authenticate the token with one read-only Pure request before provisioning mutations.
4. Keep the existing tenant/backend operation lock across setup and teardown. It serializes that work.
5. Never overwrite a replacement runtime Secret. Only the current assignment revision can set Ready.
6. The Cloud Provider Admin owns source-record creation and deletion. AAP never deletes the source record.

## API and Access Changes

No public gRPC or tenant CRD API changes. StorageBackend and StorageTier shapes stay as defined by the Pure base feature.

| Interface | Change | Permissions |
| --- | --- | --- |
| Cloud Provider Admin → SecretsService | Create, update and delete one assignment per tenant/backend through the existing API. These writes validate record shape, not token validity. | Cloud Provider Admin controls source records. |
| Operator → SecretsService | Resolve the exact assignment by tenant owner, project and record name. Pass its ID, revision and required metadata to AAP. | Trusted operator identity. Tenant identities cannot read assignments. |
| Operator → AAP | Add `storage_backend_assignments`, keyed by `backend_id`. Include Realm, endpoints, Secret ID and revision. Never include the token. | Operator launches trusted Pure templates only. |
| AAP → SecretsService | Get the exact Secret ID at job time. Check its metadata and token. | Trusted AAP templates read. Tenant identities cannot read assignments. |
| AAP → FlashBlade | Authenticate with one read-only request before existing provisioning writes. | Realm-scoped token. |
| AAP → CLaaS runtime Secret | Create the Secret on first setup. On retry, update only `APIToken` for the current revision. | Platform AAP identity. Tenant identities cannot read it. |
| Assignment update → operator (stretch) | Detect token updates through generic events and periodic reconciliation. Deletion does not trigger teardown. Add no SecretsService watch API. | Existing operator identity. |

Example AAP input:

~~~yaml
osac_job_vars:
  storage_tier_definitions:
    - name: pure-nfs
      provider: pure
      protocol: nfs
      backend_id: be-123
  storage_backend_assignments:
    be-123:
      provider: pure
      backend_name: flashblade-east
      realm_name: acme-realm
      mgmt_endpoint: flashblade.example.com
      nfs_endpoint: nfs.example.com
      secret_id: sec-456
      data_revision: 12
~~~

Here, `be-123` is the catalog backend ID. `sec-456` points to the SecretsService record. It is not a Kubernetes Secret name. For Acme, the source record is named `acme--flashblade-east`.

The tier keeps `protocol: nfs`. `storage_backend_connections` stays backend-level. `storage_backend_assignments` binds each backend ID to the tenant's Realm, Secret ID and revision. AAP gets the connection fields it needs in the assignment map, then reads the token from SecretsService.

The record's `config.yaml` data:

~~~yaml
schema_version: 1
provider: pure
storage_tenant: acme-realm
credentials:
  token: "<realm-scoped-token>"
endpoints:
  data: nfs.example.com
~~~


## Observability

Use existing storage readiness, AAP status and events. Include tenant, backend and correction details. Never log credential values.

## Security

Check the record owner against the tenant already in the AAP job context. Verify its ID, project, name, type, key, provider, Realm, endpoints and revision. Use the current private `Secrets/Get` reader with verified TLS. Restrict the reader to trusted templates. Owner-checked reads remain follow-up work under OSAC-5308.

SecretsService Create and Update validate record shape, not token validity. AAP authenticates before writes. Mark token-bearing values no_log. Keep tokens out of job variables, results, status, events and logs. Preserve tenant and owner metadata on runtime resources.

## Scale

Resolve the assignment once per backend. Poll its revision during onboarding because SecretsService has no watch. After Ready, automatic refresh is stretch work using generic events with periodic reconciliation as fallback.

Pure AAP templates run one job at a time with a 3600-second timeout. Raise the operation lock's stale threshold above 3600 seconds. Timeout and cancellation count as failed attempts and release the AAP slot. Start retry backoff at `completedAt`. A changed revision waits for an active job, then bypasses remaining backoff.

## Upgrade and Compatibility

Start new onboarding with tenant/backend assignments. No volume migration is planned. Other providers keep using storage_backend_connections. Drain active Pure jobs before updating the operator, AAP project, execution environment and reader together.

## Deployment

VMaaS Pure support in PR #1531 is merged. CLaaS support in PR #2957 is still open and must land before this transition. Pause Pure dispatch until the operator, AAP project, execution environment and reader match.

## Implementation

- **New:** Operator resolution and AAP handoff for the Cloud Provider Admin's assignment. AAP reads the exact record and checks the token before provisioning.
- **Changed:** Replace dynamic Realm pool checkout and its Realm-claim Lease. Keep the separate tenant/backend operation lock. Preserve the CLaaS controller and VMaaS StorageClass/PX-CSI paths.
- **Docs:** Update the onboarding guide with assignment naming, ownership, network prerequisites, cleanup steps and how tenants find and use Pure tiers.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
| --- | --- | --- | --- |
| Assignment missing | Stop before provider calls. Keep storage not Ready. | Cloud Provider Admin creates the record. Reconciliation retries. | `NotFound` with redacted tenant/backend context. |
| Assignment mismatched or ambiguous | Stop before provider calls. Keep storage not Ready. | Cloud Provider Admin corrects the record. Reconciliation retries. | `FailedPrecondition` with redacted tenant/backend context. |
| Token rejected | Allow one read-only auth request. Make no provisioning or runtime Secret write. | Cloud Provider Admin replaces the token. | Redacted correction message. |
| Assignment revision advances during a job | Reject stale results. Do not set Ready for the old revision. | Submit the latest revision after the active job ends. | Ready remains false until current revision succeeds. |
| AAP timeout or cancellation | Mark failure at completion and release the single-flight slot. | Retry using terminal-time backoff. | AAP failure with tenant/backend context. |
| Runtime Secret was replaced | Do not overwrite a different UID or binding. | Inspect the current runtime resource. | Safe AAP failure. |

### Gotchas

- Cloud Provider Admin owns source-record creation and deletion. Assignment deletion stays in its existing offboarding sequence. Deleting the record alone does not trigger OSAC teardown.
- Current CLaaS teardown gets Realm details from the hub allocation Secret, removes controller resources, then deletes that Secret. This epic adds no new ordering rule or live-assignment dependency.
- Follow the current Cloud Provider Admin process used for VAST Realm assignment. The operation lock protects setup and teardown. It does not reserve Realms.
- VMaaS keeps its current PX-CSI credential source. This epic does not derive a tenant Secret from the assignment.
- For refresh, keep the old token until the active CLaaS CSI consumer verifies the replacement.

## Validation Strategy

- **Unit and Envtest:** Exact lookup, metadata checks, stale revisions and terminal-time retry backoff.
- **AAP component integration (Kind):** Invalid assignments make no provider calls. Check tenant isolation, runtime references and token redaction.
- **Deployed contract:** Verify AAP reader permissions and operator-to-AAP handoff.
- **Manual real-provider E2E:** Create and mount CLaaS PVCs. Boot VMaaS and use an additional Pure disk.

## Alternatives

- **Extend storage_backend_connections.** One map is simpler, but mixes connection details with Secret IDs and revisions.
- **Give AAP a credential per assignment.** This avoids a SecretsService read but duplicates credential synchronization and lifecycle.
- **Add a shared Realm Lease.** It could enforce uniqueness, but requires cross-provider coordination. Defer it.

## Tech debt management

| Deferred item | Jira | Reason |
| --- | --- | --- |
| Owner-checked AAP reads | OSAC-5308, OSAC-8415 | Replace the interim reader after Core adds owner checks. |
| Realm cleanup and token revocation | OSAC-8560 | Cloud Provider Admin manages provider-side Realm cleanup. |
| Automatic refresh after Ready (stretch) | OSAC-6222 | Use generic events and periodic reconciliation after initial onboarding. |

## Open questions

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ 789b85485
Final: manual-edit [manual] @ design 0.18.1 - 0e66d1b, workspace main @ cb24d415c (26 behind origin/main)

> Context changed between draft and manual-edit.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.18.1","ai_workflows":"0e66d1b","source_repo":"cb24d415c","source_repo_branch":"main","commits_behind_main":26,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
