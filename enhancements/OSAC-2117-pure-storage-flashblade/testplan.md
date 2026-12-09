# Pure FlashBlade SecretsService transition test plan

## Overview

This plan covers [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683) and the interface changes in the [transition design](secretsservice-transition/design.md). The PRD uses unnumbered requirements. The IDs below identify the four requirements changed by this revision.

| Requirement | Observable behavior |
| --- | --- |
| R1 | Authorized admin records an assignment. Tiers on the same backend share it. Access follows shared SecretsService permissions. |
| R2 | Missing, incomplete, ambiguous, or mismatched data blocks provisioning before any FlashBlade call. The admin can correct it and recover. |
| R3 | The operator passes the credential securely to AAP. Provisioning responses, status, logs, and job outputs omit credential values. |
| R4 | Onboarding through the assignment preserves the existing VMaaS and CLaaS workflows and Pure CSI request contract. |

Ten cases cover the four requirements and three interfaces. The cases are planned.

## Test case index

| ID | Scenario | Interface | Tier and owner |
| --- | --- | --- | --- |
| TC-R1-01 | Protected preparation can be written and read by authorized identities | IC-1 | Component integration, Fulfillment DEV |
| TC-R1-02 | Two tiers share a record and a second tenant remains isolated | IC-1 | Unit, operator DEV |
| TC-R1-03 | Endpoint-only Pure backend registration is limited to NFS use | IC-1 | Component integration, Fulfillment DEV |
| TC-R2-01 | Invalid assignment stops the affected dispatch and recovers after correction | IC-1, IC-2 | Envtest, operator DEV |
| TC-R2-02 | AAP rejects malformed or mismatched input before provider calls | IC-2, IC-3 | Component integration, AAP DEV |
| TC-R3-01 | Protected input reaches AAP without readback or output exposure | IC-2 | Contract, operator and AAP DEV |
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

**Steps.** Create and correct synthetic Pure preparation data as the authorized admin. List and get the expected record with the runtime identity. Repeat List and Get as an ordinary tenant.

**Expected.** Create, Update and List omit credential bytes. The runtime Get reads the corrected record. The tenant List omits it and tenant Get is denied without revealing the record. Exercise real Fulfillment, PostgreSQL, identity provider, and Vault.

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

**Steps.** Register an OSAC-managed Pure backend with an endpoint and without backend credentials. Associate an NFS tier. Try creating or modifying a tier so the same backend serves a non-NFS protocol.

**Expected.** The catalog accepts the endpoint-only backend and the NFS tier. The incompatible association returns `InvalidArgument` and leaves the previously stored backend and tier unchanged.

### R2 — Validation and recovery

#### TC-R2-01 — Invalid assignment stops dispatch and recovers after correction

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1, IC-2 | critical | automated |

**Steps.** Reconcile with a missing record and repeat with duplicate, wrong-address, wrong-provider, or incomplete records. Include a record that specifies a different realm from the existing runtime record. Correct only the SecretsService response and let the controller's status-poll requeue fire, with the catalog and Kubernetes inputs held unchanged.

**Expected.** While the record is invalid, tenant readiness reports a safe preparation error, the affected dispatch has zero AAP launches, and the reconcile result schedules the configured status-poll retry. An existing runtime record keeps its original realm. After correction, the retry launches with the selected tenant/backend and a safe payload. The status and error output omit the test token.

#### TC-R2-02 — AAP rejects malformed or mismatched input before provider calls

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2, IC-3 | critical | automated |

**Steps.** Run the Pure setup and class targets with the assignment missing, an invalid token input, or a backend key that differs from the selected tier.

**Expected.** The validation failure names the missing field or mismatch without exposing the synthetic token. The mock FlashBlade server records zero requests from the failed dispatch and Kubernetes has no new Pure runtime resources for it.

### R3 — Protected handoff

#### TC-R3-01 — Protected input reaches AAP without readback or output exposure

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2 | critical | manual |

**Steps.** Run both actual storage job templates with a synthetic sentinel token through each enabled launch path. Exercise successful and rejected launches and try to execute or relaunch with different tenant, backend, or endpoint inputs as an ordinary caller. Try an authorized relaunch after correcting or removing the preparation record for an onboarding attempt. For the Password survey candidate, pair a template with the survey enabled with an older incompatible playbook. Inspect job details, events, output, and artifacts as principals that can read those resources. Record the AAP release, template and playbook revisions, and caller roles. Use a protected test task that confirms the token reaches the authorized action without printing it.

**Expected.** An authorized job uses the assigned token. The exact sentinel is absent from job and relaunch responses, output, events, artifacts, and operator errors or status. Unauthorized launches and reassignment attempts produce no provider calls. After a record change, an authorized relaunch uses the current assignment or stops before contacting FlashBlade.

For the Password survey candidate, a missing protected field or incompatible playbook blocks launch before the token is sent. Check the supported maximum answer size. If scoped lookup is selected, verify the launch contains only the assignment reference and that AAP resolves the current authorized record. A missing, mismatched, or unauthorized reference blocks provider access.

#### TC-R3-02 — Repeated AAP actions materialize stable runtime outputs without the pool

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | automated |

**Steps.** Run setup and class creation for two tenants with different assignments and two tiers sharing one backend. Set the management address on the backend and supply `storage_tenant`, `credentials.token`, and `endpoints.data` in the preparation record. Use the default realm naming convention and omit `options`, realm pool and claim Leases. Repeat the actions.

**Expected.** Each tenant has only its own runtime controller configuration and named StorageClasses. A protected assertion confirms that the mounted token, realm, catalog management address, and NFS endpoint match the inputs. The routing output contains the controller endpoint and the realm-qualified `nfs-server` and `nfs-export` names. Replay creates no duplicate resources. CLaaS creates no copy of the realm token in a tenant namespace. Output and status omit credential values.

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

**Steps.** Prepare a tenant/backend assignment and select Pure NFS tiers for a VM's boot and additional disks. Start the VM and write and read a test file on the additional disk. Attempt to read the referenced CSI Secret using the tenant admin and workload identities.

**Expected.** The VM boots, each disk uses its tenant-resolved Pure StorageClass, and the read returns the written bytes from the additional disk. The CSI Secret is available to the authorized runtime and access is denied for both tenant identities.

## Execution and gaps

| Cases | Existing suite or planned execution | Boundary evidence |
| --- | --- | --- |
| TC-R1-01, TC-R1-03 | Extend the deployed SecretsService case in `fulfillment-service/it/it_vast_storage_secrets_test.go` or its shared fixture and the deployed storage catalog suite. From `fulfillment-service/`, use `make -C ../osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` after installing the documented Kind dependencies, with the Vault backend enabled. | Real deployed Fulfillment and backend, synthetic credentials, no FlashBlade. |
| TC-R1-02, TC-R2-01, TC-R4-01 | From `osac-operator/`, use `make test`. Extend the resolver/controller suite and the Pure vendor provisioner tests from #2957. | Controlled SecretsService and AAP for unit/Envtest cases, real Envtest API and etcd where applicable, recording CSI endpoint for request shape. No deployed AAP or Portworx. |
| TC-R2-02, TC-R3-02 | From `osac-aap/`, use `STORAGE_TESTS_ENABLED=true make test` after the provider PRs land. Extend `pure_storage_setup`, `pure_storage_ensure_sc`, and `pure_storage_multi_tenant`. | Real Ansible and Kind Kubernetes APIs, mock FlashBlade. Any substitute controller does not establish Portworx readiness or deployed job input protection. |
| TC-R3-01 | Deployed AAP contract run is required. No qualifying automated runner is identified. Confirm the AAP environment and launch paths under design OQ-1. | Real AAP and execution environment, synthetic token, controlled provider behavior. |
| TC-R4-02, TC-R4-03 | Proposed QE cases. For cluster storage use `tests/e2e/storage/test_caas_cluster_storage.py` as the setup and cleanup reference. For VM disks use the deployed `tests/e2e/vmaas/` suite and its guest fixtures. Run the selected cases from the monorepo root after providing a Pure-backed environment with the matching templates, tier, and guest access. The final test selection and environment owner are open. | Real FlashBlade and vendor CSI, deployed OSAC stack, cluster or VM workload I/O. Existing storage setup cases do not establish mount or guest I/O coverage. |

The Pure component suites depend on the provider PRs. Use fresh tenant onboarding fixtures for the transition. Review the admin documentation with the proposal.
