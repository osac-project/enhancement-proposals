# Pure FlashBlade SecretsService transition test plan

## Overview

This plan covers [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683) and the interface changes in the [transition design](secretsservice-transition/design.md). The PRD uses unnumbered requirements. The IDs below identify the four requirements changed by this revision.

| Requirement | Observable behavior |
| --- | --- |
| R1 | Authorized admin records an assignment. Tiers on the same backend share it. Access follows shared SecretsService permissions. |
| R2 | Missing, incomplete, ambiguous, or mismatched data blocks provisioning before any FlashBlade call. The admin can correct it and recover. |
| R3 | Trusted automation uses the assigned credential at execution. Launch inputs, job history, provisioning responses, status, and logs omit the value. |
| R4 | Onboarding through the assignment preserves the existing VMaaS and CLaaS workflows and Pure CSI request contract. |

Ten cases cover the four requirements and three interfaces. Seven are critical and three are high priority. Seven are automated and three are manual. Execution of these cases is pending.

## Test case index

| ID | Scenario | Interface | Tier and owner |
| --- | --- | --- | --- |
| TC-R1-01 | Protected preparation can be written and read by authorized identities | IC-1 | Component integration, Fulfillment DEV |
| TC-R1-02 | Two tiers share a record and a second tenant remains isolated | IC-1 | Unit, operator DEV |
| TC-R1-03 | Endpoint-only Pure backend registration is limited to NFS use | IC-1 | Component integration, Fulfillment DEV |
| TC-R2-01 | Invalid assignment stops the affected dispatch and recovers after correction | IC-1, IC-2 | Envtest, operator DEV |
| TC-R2-02 | AAP rejects malformed or mismatched input before provider calls | IC-2, IC-3 | Unit and component integration, AAP DEV |
| TC-R3-01 | Trusted AAP jobs resolve the expected Secret without credential exposure | IC-2 | Contract, operator and AAP DEV |
| TC-R3-02 | Repeated AAP actions materialize stable runtime outputs without the pool | IC-3 | Component integration, AAP DEV |
| TC-R4-01 | The provisioner uses the expected controller and CSI request shape | IC-3 | Envtest, operator DEV |
| TC-R4-02 | CLaaS tenant can create and mount a PVC | IC-3 | E2E, QE |
| TC-R4-03 | VMaaS tenant can boot and use an additional disk on Pure | IC-3 | E2E, QE |

## Test cases

### R1 — Assignment and authorized access

#### TC-R1-01 — Protected preparation can be written and read by authorized identities

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | critical | automated |

**Steps.** Create and correct synthetic Pure preparation data as the authorized admin. Resolve the record with the operator's List and Get. Use the interim AAP reader for Get by ID and verify List is denied. Repeat List and Get as an ordinary tenant.

**Expected.** Create, Update and List omit credential bytes. The operator and AAP reader Get return the corrected data. The tenant List omits the record and tenant Get is denied without revealing it. Exercise real Fulfillment, PostgreSQL, identity provider, and Vault.

#### TC-R1-02 — Two tiers share a record and a second tenant remains isolated

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Steps.** Resolve two NFS tiers on one backend for tenant A. Supply a different assignment for tenant B on the same backend.

**Expected.** The recorded SecretsService calls resolve one exact assignment per tenant/backend for the dispatch. Both A tiers receive A's validated configuration. B's data is absent from A's results.

#### TC-R1-03 — Endpoint-only Pure backend registration is limited to NFS use

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Steps.** Register an OSAC-managed endpoint-only Pure backend and an NFS tier. Try changing the origin, adding credentials, and creating or updating a non-NFS association. On an in-use credential-bearing backend, try removing credentials and then updating its endpoint.

**Expected.** The catalog accepts the endpoint-only backend and the NFS tier. It rejects the origin and mode changes and returns `InvalidArgument` for the incompatible association. Rejections leave the stored backend and tier intact. The credential-bearing mode accepts its endpoint update.

### R2 — Validation and recovery

#### TC-R2-01 — Invalid assignment stops dispatch and recovers after correction

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1, IC-2 | critical | automated |

**Steps.** Reconcile with missing, duplicate, wrong-address, wrong-provider, and incomplete records. Include a different Realm on an existing runtime record. In a second run, return a terminal AAP assignment rejection after a valid dispatch. Correct only SecretsService, advancing the Vault revision or replacing the ID, and trigger the scheduled reconcile with the catalog and Kubernetes inputs unchanged.

**Expected.** Invalid preparation reports a safe error with zero new AAP launches. A failed job with unchanged assignment metadata requeues at the configured interval without another Vault read or AAP launch. Corrected data triggers exactly one fresh dispatch with the canonical ID and no token. Existing runtime ownership and Realm stay intact. Status and errors omit the token.

#### TC-R2-02 — AAP rejects malformed or mismatched input before provider calls

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2, IC-3 | critical | automated |

**Steps.** Exercise shared validation in AAP unit tests. Run setup and class targets with an older launch missing the map, a wrong backend key, the wrong Secret address or type, or a fresh bundle with a different Realm or NFS endpoint. Include valid metadata with omitted default-project and deletion fields.

**Expected.** Omitted zero values validate. Malformed inputs produce a safe missing-field or mismatch reason. Failed dispatches make zero requests to mock FlashBlade and create no Pure runtime resources.

### R3 — Protected handoff

#### TC-R3-01 — Trusted AAP jobs resolve the expected Secret without credential exposure

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2 | critical | manual |

**Steps.** Follow the rollout pause and resume procedure. Launch the deployed setup, class and VM just-in-time paths with the documented map. Try a second tenant's ID. Use an ordinary AAP identity to attempt execution, relaunch and editing. Update the assigned Secret, relaunch a completed job as a privileged caller, then dispatch afresh through the operator. Inspect responses, job data and artifacts. Record the deployed revisions and caller roles.

**Expected.** Assignment-format jobs launch only on updated templates. The cross-tenant ID and native relaunch stop before provider calls. The fresh operator dispatch uses the corrected assignment, with the token absent from responses, launch and job data, output, events, artifacts, operator errors and status. Ordinary callers cannot execute, relaunch or edit these templates. The validation runs with the interim reader's current grant.

#### TC-R3-02 — Repeated AAP actions materialize stable runtime outputs without the pool

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | automated |

**Steps.** Run setup and class creation for two tenants with different assignments and two tiers sharing one backend. Set the management address on the backend and supply `storage_tenant`, `credentials.token`, and `endpoints.data` in the preparation record. Use the default realm naming convention and omit `options`, realm pool and claim Leases. Repeat the actions.

**Expected.** Each tenant has its own runtime controller configuration and named StorageClasses. Both VMaaS tenants share the backend and reference distinct CSI Secrets containing their respective assignments. Protected assertions verify the token, Realm, management address and NFS endpoint. Routing contains the controller endpoint and the Realm-qualified `nfs-server` and `nfs-export` names. Repeated runs create no duplicates. CLaaS creates no credential copy in a tenant namespace. Output and status omit credentials.

### R4 — Existing service and CSI behavior

#### TC-R4-01 — The provisioner uses the expected controller and CSI request shape

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | high | automated |

**Steps.** Use the post-transition runtime record for a tenant in the existing provisioner test. Create and delete a volume, then repeat with a missing runtime record.

**Expected.** The recording tenant endpoint receives the existing Pure NFS create parameters and the delete's original vendor volume ID. Both CSI Secrets maps are empty. A missing runtime record produces a routing error with zero CSI calls.

#### TC-R4-02 — CLaaS tenant can create and mount a PVC

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | manual |

**Steps.** Prepare a tenant/backend assignment and onboard a Pure NFS cluster tier. Create and mount a PVC, write and read a test file, then delete the PVC.

**Expected.** The assigned StorageClass appears, the PVC binds, the read returns the written bytes, and cleanup runs against that tenant's realm. Tenant admins and workload identities cannot read the platform controller credential, including for their own tenant. A second tenant cannot consume the first tenant's NFS allocation.

#### TC-R4-03 — VMaaS tenant can boot and use an additional disk on Pure

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | manual |

**Steps.** Prepare an assignment for a tenant with no class mapping for the selected Pure tiers. Request a VM with Pure boot and additional disks. Confirm the compute job creates the missing classes. Start the VM and write and read a test file on the additional disk. Attempt to read the CSI Secret as the tenant admin and workload identities.

**Expected.** The VM boots, each disk uses its tenant-resolved Pure StorageClass, and the read returns the written bytes from the additional disk. The CSI Secret is available to the authorized runtime and access is denied for both tenant identities.

## Execution and gaps

| Cases | Existing suite or planned execution | Boundary evidence |
| --- | --- | --- |
| TC-R1-01, TC-R1-03 | Extend `fulfillment-service/it/it_vast_storage_secrets_test.go`, `it_storage_backend_ownership_test.go` and `it_public_storage_tiers_test.go`. From `fulfillment-service/`, run `make -C ../osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` with the documented Kind dependencies and Vault enabled. | Real deployed Fulfillment, PostgreSQL, identity provider and Vault. Synthetic credentials. |
| TC-R1-02 | Extend the operator resolver unit tests alongside `internal/controller/vast_nfs_config.go`. From `osac-operator/`, run `make test`. | Controlled SecretsService responses. |
| TC-R2-01, TC-R4-01 | Extend operator storage controller Envtest and the Pure provisioner request tests from #2957. From `osac-operator/`, run `make test` with the documented Envtest assets. | Real Envtest API and etcd, controlled SecretsService and AAP, recording CSI endpoint. |
| TC-R2-02 (unit) | Extend AAP validation, auth and tenant/backend mapping tests. From `osac-aap/`, run `uv run --group development pytest tests/unit`. | Synthetic bundle, launch and SecretsService fixtures. |
| TC-R2-02 (integration), TC-R3-02 | From `osac-aap/`, run `STORAGE_TESTS_ENABLED=true make test` after the provider PRs land. Extend `pure_storage_setup`, `pure_storage_ensure_sc` and `pure_storage_multi_tenant`. | Real Ansible and Kind Kubernetes APIs, mock FlashBlade and test controller fixtures. |
| TC-R3-01 | Manual contract run against edge-17 or an equivalent deployed VMaaS lab after the provider and transition templates are installed. Launch through the platform gateway with the operator identity and exercise the playbook and permissions above. Working directory is inapplicable. Execution pending. | Real operator, AAP, execution environment, Fulfillment and Vault. Synthetic records and controlled FlashBlade endpoint. The edge-17 lookup probe used a synthetic playbook and establishes only the existing lookup mechanics. |
| TC-R4-02, TC-R4-03 | Manual QE runs following the steps above on a Pure-backed environment with matching templates, tiers and guest access. Reuse cluster setup from `tests/e2e/storage/test_caas_cluster_storage.py` and disk setup from `tests/e2e/vmaas/sanity/test_compute_instance_storage_tier.py`. Working directory is inapplicable. The environment owner and follow-up ticket are open. | Real FlashBlade and vendor CSI, deployed OSAC stack, cluster and VM workload I/O. Existing setup cases establish setup only. |

The Pure component suites depend on the provider PRs. Use fresh tenant onboarding fixtures for the transition. Review the admin documentation with the proposal.
