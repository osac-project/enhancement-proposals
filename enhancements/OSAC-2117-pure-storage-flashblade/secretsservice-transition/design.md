---
title: pure-flashblade-secretsservice-transition
authors:
  - Zoltan Szabo
creation-date: 2026-12-09
last-updated: 2026-12-18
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

Replace Realm pool checkout with an assignment managed by the Cloud Provider Admin for each tenant and backend. The operator passes its backend name, Secret ID and revision to AAP. AAP reads and checks the token before Pure writes. CLaaS and VMaaS keep their current runtime paths.

## High-Level Design

~~~mermaid
flowchart LR
    CSP["Cloud Provider Admin"] -->|"creates and deletes"| SS["SecretsService assignment\nTenant + backend"]
    SS -->|"assignment metadata"| OP["OSAC operator"]
    OP -->|"backend ID, backend name, Secret ID, revision"| AAP["AAP Pure job"]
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
- **Revision:** Source record revision used with its Secret ID to reject stale AAP results.

### Guard Rails

1. Resolve one assignment per tenant/backend and reuse it for that backend's tiers.
2. Validate the exact record and its metadata before provider writes.
3. Authenticate the token with one read-only Pure request before provisioning mutations.
4. Keep the existing tenant/backend operation lock across setup and teardown. It serializes those actions for one tenant/backend; it does not prevent duplicate Realm assignments.
5. Before updating the runtime Secret, confirm its UID and tenant/backend binding still match. If it was replaced or rebound, fail without overwriting it. Set Ready only if the assignment Secret ID and revision still match the job.
6. The Cloud Provider Admin assigns each Realm to only one tenant/backend at a time. OSAC does not detect duplicate assignments in 0.7; a provider-agnostic guard is deferred.
7. The Cloud Provider Admin owns source-record creation and deletion. AAP never deletes the source record.

## API and Access Changes

No public gRPC or tenant CRD API changes. StorageBackend and StorageTier shapes stay as defined by the Pure base feature.

| Interface | Change | Permissions |
| --- | --- | --- |
| Cloud Provider Admin → SecretsService | Create, update and delete one assignment per tenant/backend through the existing API. These writes validate record shape, not token validity. | Cloud Provider Admin controls source records. |
| Operator → SecretsService | Resolve the exact assignment by tenant owner, project and record name. | Trusted operator identity. Tenant identities cannot read assignments. |
| Operator → AAP | Add `storage_backend_assignments`, keyed by `backend_id`, with only `backend_name`, `secret_id` and `data_revision`. Never include the token or connection data. | Operator launches trusted Pure templates only. |
| AAP → SecretsService | Get the exact `secret_id` at job time. Check the returned ID, revision, record name and Pure configuration before provider access. | Trusted AAP templates read. Tenant identities cannot read assignments. |
| AAP → FlashBlade | Authenticate with one read-only request before existing provisioning writes. | Realm-scoped token. |
| AAP → CLaaS runtime Secret | Create the Secret on first setup. On retry, update only `APIToken` for the current assignment. | Platform AAP identity. Tenant identities cannot read it. |
| Assignment update → operator (stretch) | Use a generic OSAC event if it covers assignment changes; periodic reconciliation is the fallback. This design does not require a SecretsService-specific watch API. | Existing operator identity. |

Example of the new AAP assignment input:

~~~yaml
osac_job_vars:
  storage_tier_definitions:
    - name: pure-nfs
      provider: pure
      protocol: nfs
      backend_id: be-123
  storage_backend_assignments:
    be-123:
      backend_name: flashblade-east
      secret_id: sec-456
      data_revision: 12
~~~

Here, `be-123` is the catalog backend ID. The source record name is `<tenant>--<backend_name>`, using the OSAC tenant name and the registered StorageBackend name. For Acme, it is `acme--flashblade-east`; `backend_name` lets AAP check that name using the tenant already in its job context. Both name parts must be valid DNS labels, neither may contain the reserved `--`, and the combined name must be at most 63 characters, matching VAST. Reject unsupported names before lookup. `sec-456` is the SecretsService record ID, not a Kubernetes Secret name. `data_revision` identifies the record version.

The tier keeps `protocol: nfs`. `storage_backend_connections` stays backend-level. The assignment map contains only the reference metadata shown above. AAP gets the management endpoint from `storage_backend_connections` and reads the Realm, token and NFS endpoint from the SecretsService record.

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

The operator resolves the record by exact tenant owner, project and name. For 0.7, AAP uses the existing private `Secrets/Get` reader with verified TLS. It checks the returned ID, revision and name against the handoff and tenant/backend in its job context, then validates the Pure record type and configuration before use. Core's tenant-scoped, owner-checked read work is tracked in [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308) and [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415); use that access when it becomes available.

SecretsService Create and Update validate record shape, not token validity. AAP authenticates before writes. Mark token-bearing values no_log. Keep tokens out of job variables, results, status, events and logs. Preserve tenant and owner metadata on runtime resources.

## Scale

Resolve the assignment once per backend. During onboarding, poll its Secret ID and revision because SecretsService does not notify the operator about assignment changes. Set Ready only if both still match the job. Refresh after Ready is stretch work: use a generic OSAC event if one covers assignment changes; periodic reconciliation is the fallback.

Pure AAP templates are single-flight with a 3600-second timeout; a timed-out run can hold the queue for up to an hour. Timeout and cancellation count as failed attempts and release the slot at completion. Raise the operation lock's stale threshold above 3600 seconds. Start retry backoff at `completedAt`. A changed Secret ID or revision waits for an active job, then bypasses remaining backoff.

## Upgrade and Compatibility

Start new onboarding with tenant/backend assignments. No volume migration is planned. Other providers keep using storage_backend_connections. Drain active Pure jobs before updating the operator, AAP project, execution environment and reader together.

## Deployment

Keep Pure dispatch paused while rolling out the operator, AAP project, execution environment and reader together. Resume after the deployed contract check passes.

## Implementation

- **New:** Operator resolution and AAP handoff for the Cloud Provider Admin's assignment. AAP reads the exact record and checks the token before provisioning.
- **Changed:** Replace dynamic Realm pool checkout and its Realm-claim Lease. Keep the separate tenant/backend operation lock. Preserve the CLaaS controller and VMaaS StorageClass/PX-CSI paths.
- **Docs:** Update the onboarding guide with assignment naming, ownership, network prerequisites, cleanup steps and how tenants find and use Pure tiers.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
| --- | --- | --- | --- |
| Assignment missing | Stop before provider calls. Keep storage not Ready. | Cloud Provider Admin creates the record. Reconciliation retries. | `NotFound` with redacted tenant/backend context. |
| Assignment name is invalid | Stop before SecretsService lookup and provider calls. Keep storage not Ready. | Cloud Provider Admin corrects the tenant or backend name. | `FailedPrecondition` with the violated naming rule. |
| Assignment mismatched or ambiguous | Stop before provider calls. Keep storage not Ready. | Cloud Provider Admin corrects the record. Reconciliation retries. | `FailedPrecondition` with redacted tenant/backend context. |
| Token rejected | Allow one read-only auth request. Make no provisioning or runtime Secret write. | Cloud Provider Admin replaces the token. | Redacted correction message. |
| Assignment Secret ID or revision changes during a job | Reject the stale result. Do not set Ready for the old ID and revision. | Submit the current assignment after the active job ends. | Ready remains false until the current ID and revision succeed. |
| AAP timeout or cancellation | Mark failure at completion and release the single-flight slot. | Retry using terminal-time backoff. | AAP failure with tenant/backend context. |
| Runtime Secret UID or tenant/backend binding changed | Fail without writing to the replaced or rebound Secret. | Inspect the current runtime resource. | Safe AAP failure. |

### Gotchas

- Assignment deletion stays in the Cloud Provider Admin's existing offboarding sequence; deletion alone does not trigger OSAC teardown. Current CLaaS teardown gets Realm details from the hub allocation Secret, removes controller resources, then deletes that Secret. This epic adds no ordering rule.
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
- **Add a provider-agnostic Realm Lease.** It could reject duplicate assignments across providers, but requires cross-provider coordination. Defer it; no issue currently tracks this guard.

## Tech debt management

| Deferred item | Jira | Reason |
| --- | --- | --- |
| Owner-checked AAP reads | [OSAC-5308](https://redhat.atlassian.net/browse/OSAC-5308), [OSAC-8415](https://redhat.atlassian.net/browse/OSAC-8415) | Replace the existing reader when Core's tenant-scoped, owner-checked access is available. |
| Realm cleanup and token revocation | [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560) | Still New under closed parent [OSAC-5015](https://redhat.atlassian.net/browse/OSAC-5015); confirm or rehome the tracking. |
| Automatic refresh after Ready (stretch) | None. Related: [OSAC-6222](https://redhat.atlassian.net/browse/OSAC-6222) tracks StorageBackend change triggers, not SecretsService updates. | No issue currently tracks SecretsService-triggered token refresh. Use a generic OSAC event if available; otherwise reconcile periodically. |
| Provider-agnostic Realm uniqueness guard | None | The Cloud Provider Admin assigns each Realm to one tenant/backend. OSAC does not enforce uniqueness in 0.7. |

## Open questions

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ 789b85485
Final: revise @ design 0.18.1 - 0e66d1b, workspace main @ cb24d415c (26 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.18.1","ai_workflows":"0e66d1b","source_repo":"cb24d415c","source_repo_branch":"main","commits_behind_main":26,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
