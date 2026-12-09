---
title: pure-flashblade-secretsservice-transition
authors:
  - Zoltan Szabo
creation-date: 2026-12-09
last-updated: 2026-12-09
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-2117
  - https://redhat.atlassian.net/browse/OSAC-8683
prd:
  - "../prd.md"
see-also:
  - "/enhancements/tenant-specific-storageclasses"
  - "/enhancements/OSAC-1110-storage-tier"
  - "/enhancements/OSAC-2872-storage-control-plane"
  - "https://redhat.atlassian.net/browse/OSAC-4221"
replaces:
  - N/A
superseded-by:
  - N/A
---

# Pure FlashBlade SecretsService transition

## Summary

For [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683), OSAC obtains the admin's pre-assigned realm from SecretsService and supplies it to the Pure AAP role. This companion supersedes the pool-based realm assignment and credential inputs in the [original FlashBlade design](../design.md) for the SecretsService flow. The existing VMaaS and CLaaS StorageClass and CSI paths consume the resulting runtime configuration. See the [PRD](../prd.md).

## Motivation

FlashBlade administrators prepare realms and issue realm-scoped tokens before onboarding. OSAC needs to select the exact assignment for the tenant and backend, handle invalid assignments before contacting FlashBlade, and pass the credential to the appropriate runtime controller. The VAST preparation resolver provides a working example of protected access to a tenant/backend record. Pure shares that access model and validates its own configuration.

### Goals

- Reuse the SecretsService access model and storage provider dispatch for the tenant's pre-assigned realm.
- Resolve one assignment per selected backend and share it across that backend's NFS tiers.
- Keep the existing VMaaS and CLaaS storage consumption, tenant isolation, StorageClass labels, and Pure CSI request contract.
- Fail an affected provisioning operation before FlashBlade access when assignment validation fails.

### Non-Goals

- FlashBlade S3/object storage, FlashArray block storage, and Pure Fusion orchestration.
- Shared realm-pool management, realm creation or deletion, and a new admin UI.
- New credential lifecycle or rotation semantics. Realm offboarding remains in [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560). Stable volume/backend association remains in [OSAC-8271](https://redhat.atlassian.net/browse/OSAC-8271).

## Proposal

Use the existing system-owned OPAQUE preparation Secret convention for an authorized tenant/backend pair. The operator resolves the selected NFS tiers and passes validated assignment data to AAP. AAP validates each dispatch input before provisioning, materializes the existing Pure runtime outputs, and creates the requested StorageClasses. The per-tenant Portworx controller consumes its mounted credential and the volume provisioner consumes its routing record.

### Workflow Description

#### Cloud Infrastructure Admin: Backend Registration

1. Prepare a FlashBlade realm, its NFS resources and endpoints, and the realm-scoped credential.
2. Register a Pure backend and associate NFS tiers with it through the existing storage catalog workflow.
3. Provide the assignment to the authorized Cloud Provider Admin for that tenant. The admin records it through SecretsService before tenant storage onboarding.

#### Cloud Provider Admin: Tenant Onboarding

1. The admin creates or corrects the protected tenant/backend preparation record.
2. The operator resolves the tenant's selected NFS tiers through the storage catalog. It validates the record for every Pure backend in the dispatch before sending that dispatch to AAP.
3. The existing backend setup job consumes the assignment and reconciles the per-tenant controller, its startup Secret, Service, and hub runtime record. AAP records the endpoint after controller readiness.
4. The existing cluster storage job creates the requested tier StorageClasses and each runtime CSI Secret that the provider path requires. Its dispatch receives the validated assignment through the same contract. Setup and class creation use the existing service targets and remain idempotent.

#### Cloud Provider Admin: Tenant Offboarding

Use the provider's existing cluster and backend teardown after dependent workloads are removed. Remove owned StorageClasses, runtime Secrets, and controller resources in their existing order. Teardown leaves the admin's SecretsService record under the shared credential lifecycle. Realm deletion or revocation belongs to [OSAC-8560](https://redhat.atlassian.net/browse/OSAC-8560).

#### Tenant Admin / Tenant User: Storage Consumption

Starting state: Tenant onboarding is complete. StorageClasses are visible on the workload cluster.

1. The Tenant Admin or User discovers available StorageClasses through the OSAC console (which reads `Tenant.status.storageClasses` from the public API), or via `kubectl get storageclass -l osac.openshift.io/tenant=<tenant-name>`.

2. The user creates PVCs referencing the Pure-backed StorageClass. The `CreateVolume` request reaches the Pure controller on the hub through the storage control plane (OSAC CSI driver → Volume CR → osac-operator Volume controller → Pure vendor CSI controller), which provisions NFS volumes within the tenant's Realm on FlashBlade.

#### Error Handling

A missing, incomplete, ambiguous, or conflicting assignment blocks the affected dispatch before it can contact FlashBlade. The operator reports a safe storage preparation error that identifies the tenant/backend and corrective action. On a later reconciliation it reads the record again. An AAP validation error likewise stops the affected provider role before side effects. Provider errors retain the existing retry behavior and expose a safe failure reason.

### API Extensions

The draft uses the current storage catalog and SecretsService RPCs. Current `StorageBackendSpec` validation and the Fulfillment backend server require credentials for OSAC-managed Pure. Extend the existing endpoint-only registration behavior to Pure, and allow associations without backend credentials only for Pure NFS tiers. Keep the endpoint required. Apply the provider and protocol guard to create and update paths and prevent a credential-mode change from invalidating existing tier associations. Preserve the existing validation for credential-bearing backends. The final change must be checked against the landed provider stack.

| Interface | Changed surface | Requirement |
| --- | --- | --- |
| IC-1 | Admin registers an endpoint-only backend for Pure NFS and creates or corrects one protected preparation record through the existing APIs and CLI. Operator resolves the exact record from the selected tenant and backend. | R1 assignment and authorized access, R2 validation |
| IC-2 | Operator launches the existing storage jobs with tenant/tier inputs, assignment metadata, and a protected token input. | R2 safe failure, R3 protected handoff |
| IC-3 | Pure AAP actions consume the assignment and reconcile the existing runtime Secrets, routing record, Service, and classes. | R3 protected handoff, R4 service and CSI continuity |

### Implementation Details/Notes/Constraints

#### SecretsService preparation record

Reuse the address convention from the [VAST resolver](https://github.com/osac-project/osac/pull/2615). The protected OPAQUE Secret is owned by `system` in its default project, named `<tenant>--<registered-backend>`, and contains one `config.yaml` document. Validate name components with the existing VAST rules and resolve by exact owner, project and name. Require exactly one active result, fetch by canonical ID, and revalidate the returned address, type, ID, and deletion state. This lookup uses the trusted tenant and backend resolved from the catalog. The registered backend ID remains the dispatch join key.

Use the common bundle fields from the [VAST preparation workflow](https://github.com/osac-project/osac/pull/2615). The Pure provider validates its payload and maps it to the existing runtime fields.

| Field | Type and source |
| --- | --- |
| `schema_version`, `provider` | Integer `1` and string `pure`. Reject unknown versions, fields, and providers. |
| `storage_tenant` | Nonempty FlashBlade realm name. Maps to the provider's runtime `realm_name`. |
| `credentials.token` | Nonempty opaque realm-scoped token. Maps to the provider's `api_token`. Preserve the value byte-for-byte and keep parser errors free of payload fragments. |
| `endpoints.data` | FlashBlade NFS address as a hostname or IP without a URL scheme. Maps to the provider's `nfs_endpoint`. |

Use the selected `StorageBackend.endpoint` for the management address, as in the HLD. Validate it as an HTTPS origin and normalize it to the format the Pure runtime consumes as `mgmt_endpoint`. Keep credentials, URL paths, queries, and fragments out of the endpoint. The initial Pure bundle has no `options` field. The provider needs NFS server and policy names at runtime. For realms prepared with the existing naming convention, derive the qualified names in the provider role. See OQ-2 for custom preparation.

```yaml
schema_version: 1
provider: pure
storage_tenant: example-realm
credentials:
  token: "<realm-scoped-token>"
endpoints:
  data: nfs.example.com
```

Select the record only for an OSAC-managed Pure NFS tier with an eligible registered backend. Resolve its credentials through the preparation record and keep it out of the legacy backend-wide password lookup. Validate structural mismatches locally, including the wrong provider, backend, Secret address, or invalid endpoint format. The infrastructure administrator is responsible for issuing a token and endpoint for the assigned realm. FlashBlade enforces token scope when the controller authenticates.

#### Operator-to-AAP job parameters

VAST NFS and Pure share the SecretsService preparation workflow. In the [VAST NFS wiring](https://github.com/osac-project/osac/pull/2683), the operator supplies delegated credentials on CSI volume requests, outside the AAP job. The [Pure provisioner](https://github.com/osac-project/osac/blob/2b855ff1ed74564e4e016058288466fa9796064e/osac-operator/internal/controller/pure_vendor_provisioner.go#L123-L145) sends empty CSI Secrets maps. Its Portworx controller reads the realm token from a mounted startup Secret that AAP writes during onboarding. That write is why Pure needs a protected way for the job to obtain the token.

Reuse `osac_job_vars.resource` and `osac_job_vars.storage_tier_definitions`. The draft adds `osac_job_vars.storage_backend_assignments`, keyed by the same opaque `backend_id` as the tier entries. This map carries the noncredential fields for the selected Pure backends. Dispatch selects only the entry for its verified backend and checks that the assignment belongs to the selected provider. Reuse the backend eligibility constraints shipped by the provider PRs.

If the operator supplies the token at launch, the proposed mechanism is one top-level AAP job-template input declared as a Password survey field, `osac_storage_assignment_tokens`. The operator supplies the answer programmatically as a JSON-encoded string representing a map keyed by backend ID. AAP parses it under `no_log`, validates the expected keys and assignment before invoking the Pure role, and omits the token from ordinary variables, task results, and artifacts. The operator marks secret-bearing launches sensitive for safe error handling. Use the protected input for setup and for StorageClass creation when a runtime Secret needs the credential. A job that can retrieve the exact assignment through a suitably scoped SecretsService identity could instead receive a reference.

Red Hat documents encryption and API protection for password survey fields. The selected OSAC launch and execution paths still need a deployed check, including job detail retrieval, relaunch, events and stdout. See [AAP secret handling](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/secure-con_controller_secret_handling) and OQ-1.

#### Pure runtime outputs and CSI

Preserve the mounted `pure.json` contract for the per-tenant Portworx controller. Its `FlashBlades` entry uses the existing `MgmtEndPoint`, `NFSEndPoint`, `APIToken`, and `Realm` fields. Keep tokens in platform-controlled runtime Secrets. The [VMaaS StorageClass in #1531](https://github.com/osac-project/osac/blob/7e86e8ef0d0c58075c663ef654b748d6c1ab1918/osac-aap/collections/ansible_collections/osac/templates/roles/pure_storage/tasks/ensure_storage_class.yaml#L190-L201) references a backend-scoped CSI Secret. Preserve that consumer and verify that the current Secret placement restricts access to the platform. If tenant identities can read the Secret, use a protected namespace and update the existing StorageClass references. The [CLaaS StorageClass in #2957](https://github.com/osac-project/osac/blob/2b855ff1ed74564e4e016058288466fa9796064e/osac-aap/collections/ansible_collections/osac/templates/roles/pure_storage/tasks/ensure_storage_class.yaml#L194-L206) leaves those references empty. Its volume provisioner calls the Portworx controller that reads the mounted Secret. Omit the additional CLaaS copy unless a separate consumer is identified.

Preserve the hub runtime record identity and labels expected by tenant storage reconciliation and `PureVendorProvisioner`. It supplies `realm_name`, `nfs_server`, `nfs_policy`, `csi_controller_endpoint`, and `tenant_uid_hash`. The provisioner continues to send the existing CSI NFS parameters and vendor volume ID to the intended controller, with empty CSI Secrets maps. Keep credential material in the protected startup and service-specific runtime Secrets. The hub routing record can omit credential fields once the StorageClass action and other consumers have been moved to the validated assignment input. The provider role does not need a checkout record, shared realm pool, or claim Lease in the SecretsService flow.

#### VolumeSnapshotClass Creation

The transition retains the provider's existing snapshot policy for realm-backed storage. Snapshot support is outside this change.

#### Instance Group Configuration

Keep the existing storage catalog and provisioning configuration for enabling Pure NFS tiers. The tenant/backend assignment is managed through SecretsService. The provider job consumes the operator's resolved tier mapping.

#### Ansible Collection Vendoring

The `purestorage.flashblade` collection (v1.26.0+) must be added to `osac-aap/collections/requirements.yml` and vendored into the `vendor/` directory. Its Python dependency `py-pure-client` must be added to the execution environment's Python requirements.

### Security Considerations

Authorize assignment creation and correction through the existing protected system-project SecretsService path. Use the selected realm token exclusively. Keep the token out of provisioning responses, status, events, logs, and unprotected job inputs. A request to read the protected Secret directly follows the existing SecretsService permissions. Inherit the current TLS validation and runtime credential access requirements.

### Failure Handling and Recovery

| Failure | Behavior |
| --- | --- |
| Missing, ambiguous, malformed or mismatched record | Report preparation unavailable before launch and requeue at the existing `StorageReconciler.StatusPollInterval`. Re-read the record on retry so a correction in SecretsService alone resumes provisioning. |
| AAP input missing or inconsistent | Stop the affected Pure action before FlashBlade requests. Report the failed validation without values. |
| Assignment specifies a different realm than the existing backend runtime record | Preserve the runtime resources and block the affected operation. Report the mismatch so the admin can restore the original assignment. |
| Controller setup, class writes, or FlashBlade operation fails | Use the provider's existing retry and ownership checks. The next run reconciles the same assignment and owned resources. Preserve working resources belonging to another tenant. |
| Runtime record missing or invalid | The provisioner surfaces the routing failure before dialing the vendor controller. |

### RBAC / Tenancy

The existing Cloud Provider Admin can manage authorized preparation records. The operator's existing SecretsService identity resolves the selected assignment. Tenant users, tenant admins, and workload identities cannot retrieve system preparation records or platform runtime credentials. Keep existing tenant/backend attribution on runtime records and StorageClasses. The admin assigns each FlashBlade realm to one consuming OSAC tenant. During provider review, confirm whether existing protections detect conflicting admin assignments during new onboarding.

### Observability and Monitoring

Use existing storage readiness conditions, AAP job tracking, and events. Expose safe reasons for preparation and input validation failures. A synthetic token must remain absent from logs, job details, relaunch responses, artifacts, and provisioning responses.

### Risks and Mitigations

- A token supplied at launch requires protected treatment by the deployed AAP template. Verify the complete real-controller launch surface before enabling that path.
- Prepared realms may use NFS names that differ from the provider defaults. Use the preparation convention for derivation and settle how to handle custom names in OQ-2.

### Drawbacks

The admin prepares an explicit record before onboarding can succeed. The protected job input also adds a contract to maintain across the operator and AAP configuration.

## Alternatives (Not Implemented)

- **Fleet-wide pool checkout.** Automates realm selection and introduces allocation state and shared pool administration. The PRD specifies an admin-assigned realm.
- **AAP credential object injection.** A custom credential type can inject a protected runtime variable. It would require a scoped credential binding and an ownership and cleanup model while preserving SecretsService as the source. Compare it if a password survey cannot protect all supported launch paths. [AAP custom credential types](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/secure-assembly_controller_custom_credentials)
- **Fetch by Secret reference inside AAP.** Keeps the token outside the launch payload. Requires a bounded runtime authorization model and must preserve the epic's validation and handoff guarantees.
- **Ordinary extra vars for the token.** AAP job retrieval includes extra vars and task-only redaction does not cover that surface.

## Open Questions

### OQ-1 — Protected AAP launch input

**Owner:** Operator and AAP maintainers.
**Impact:** Determines launch serialization and template configuration.

Confirm whether to pass a protected token at launch or use a scoped SecretsService lookup in the job. For a launch-time token, verify that the Password survey field works for both storage jobs and every enabled trigger that invokes the Pure role. Limit token-bearing launches to trusted operator identities. Verify who can execute or retrieve those jobs. Require relaunch to use the current authorized assignment or fail before provider access, including after a change of tenant, backend, endpoint, or credential. Check the maximum answer size and identify a template-to-playbook compatibility signal that the operator can verify before sending a token. A failed protection check requires choosing and validating another protected mechanism before implementation is accepted.

### OQ-2 — NFS resource naming

**Owner:** Storage team and Pure provider maintainers.
**Impact:** Determines whether Pure needs any provider-specific options for non-default realm preparation.

The [realm preparation role](https://github.com/osac-project/osac/blob/2b855ff1ed74564e4e016058288466fa9796064e/osac-aap/collections/ansible_collections/osac/service/roles/pure_realm/tasks/main.yaml#L731-L739) qualifies the configured server and policy names with the realm name. Its [defaults](https://github.com/osac-project/osac/blob/2b855ff1ed74564e4e016058288466fa9796064e/osac-aap/collections/ansible_collections/osac/service/roles/pure_realm/defaults/main.yaml#L23-L29) produce `<realm>::nfs-server` and `<realm>::nfs-export`. The design assumes onboarding derives the same names using the existing preparation workflow. Confirm with the Pure provider maintainer that this is sufficient to keep both names out of the Secret.

## Test Plan

The [transition test plan](../testplan.md) maps requirements R1–R4 to IC-1–IC-3 and identifies tested boundaries.

### Unit Tests

Cover exact lookup, authorization inputs, invalid assignments, token redaction, and job payload validation. Reuse controller and wire-format fixtures.

### Integration Tests

Use deployed Fulfillment and Vault for authorization and retrieval. Use the Pure Kind targets for role behavior against Kubernetes with a mock FlashBlade endpoint. Verify protected inputs against deployed AAP and exercise the resulting runtime records through the existing Pure CSI controller path.

### E2E Tests

Provision a cluster PVC and a VM-backed disk through their existing service paths, using an admin-supplied assignment. Use a deployed Pure environment for the complete storage path and tenant-isolation checks.

## Graduation Criteria

The [original FlashBlade design](../design.md#graduation-criteria) defines provider graduation. Validate the transition's protected AAP launch and Pure runtime contract through the cases in the [transition test plan](../testplan.md).

## Upgrade / Downgrade Strategy

Deliver the transition after [PR #1531](https://github.com/osac-project/osac/pull/1531) and [PR #2957](https://github.com/osac-project/osac/pull/2957). Pure is still in development. The rollout assumes fresh tenant onboarding with an admin-prepared SecretsService record and has no pool-backed tenant migration.

## Version Skew Strategy

Deploy the operator and AAP job templates with a compatible playbook revision before enabling the transition. Before sending a token, the operator verifies the template declares the expected password survey field and fails the affected launch safely if the field is missing or incompatible. Include mixed-version coverage for a survey and playbook from different revisions in OQ-1. Preserve the existing provisioner-to-CSI wire contract and deployed CSI version requirements.

## Support Procedures

- Check tenant storage readiness and the selected backend or tier.
- Check the protected record's address, active state, and required fields using authorized SecretsService access.
- Inspect the AAP launch and controller readiness using safe job status and output. After correcting the configuration, verify the next reconciliation resumes the same assignment.

## Infrastructure Needed

- **`purestorage.flashblade` Ansible collection:** Must be added to `osac-aap/collections/requirements.yml` and vendored. Requires `py-pure-client` Python SDK in the execution environment.
- **AAP and FlashBlade test environments:** Use a deployed AAP controller for the protected launch checks. Use a FlashBlade-backed environment for end-to-end data plane checks and the mock FlashBlade endpoint for component tests.
- **Pure CSI runtime:** Use the provider PRs’ deployed controller and service-specific node wiring for contract verification.
- **Minimum FlashBlade version:** Purity//FB 4.6.1+ required for Realm support with PX-CSI.

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ 789b85485
Final: revise @ design 0.17.0 - 49da173, workspace main @ 789b85485 (1 behind origin/main)

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"49da173","source_repo":"789b85485","source_repo_branch":"main","commits_behind_main":1,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
