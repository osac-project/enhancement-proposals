# Pure FlashBlade SecretsService transition test plan

## Overview

This plan checks the 0.7 assignment and existing CLaaS/VMaaS paths. Refresh after onboarding is stretch work, not a release gate. The Cloud Provider Admin owns assignment creation and deletion. Deletion stays in its existing offboarding sequence and does not trigger OSAC teardown by itself. [PRD](prd.md) · [Transition design](secretsservice-transition/design.md) · [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683)

| Requirement | Observable behavior |
| --- | --- |
| R1 | Authorized admin records an assignment. Tiers on the same backend share it. Access follows shared SecretsService permissions. |
| R2 | Structural assignment errors block before any FlashBlade call. AAP checks token authenticity at use; rejection causes no provisioning mutation and keeps onboarding not ready. |
| R3 | Trusted AAP jobs read the assigned credential at execution. Invalid tokens fail before provisioning writes. Credential values stay out of job inputs, results, status and logs. |
| R4 | Assignment-based onboarding preserves the existing CLaaS and VMaaS paths and Pure CSI request contract. VMaaS PX-CSI credential sourcing is unchanged. |

### Interface changes

| ID | Change |
| --- | --- |
| IC-1 | Catalog and Cloud Provider Admin-managed tenant/backend assignments. |
| IC-2 | Operator-to-AAP reference handoff and AAP SecretsService reader. |
| IC-3 | Pure runtime setup, controller Secret and existing CSI paths. |
| IC-4 | Stretch: refresh CLaaS after an assignment update. |
| IC-5 | Operator terminal job status, timeout and retry timing. |

Ten cases cover the 0.7 release scope: seven automated and three manual. Three separate refresh cases remain stretch work. Execution is pending.

### Shared fixtures

Use the design's `flashblade-east` backend ID and `acme` assignment. Add `beta` on the same backend with Secret ID `019b0602-cc70-7e51-8000-000000000002`, Realm `beta-realm` and NFS address `beta-nfs.example.com`. Give Acme the `pure-nfs` and `pure-silver` tiers. Generate a distinct synthetic token for each record. In deployed tests use actual record IDs returned by Create and fresh fixture names.

## Test case index

The index gives each case's primary tier. Supporting lower-tier checks are listed separately under Execution and gaps.

| ID | Scenario | Interface | Tier and owner |
| --- | --- | --- | --- |
| TC-R1-01 | Protected preparation can be written and read by authorized identities | IC-1 | Component integration, Fulfillment DEV |
| TC-R1-02 | Two tiers share a record and a second tenant remains isolated | IC-1 | Unit, operator DEV |
| TC-R1-03 | Endpoint-only Pure backend registration is limited to NFS use | IC-1 | Component integration, Fulfillment DEV |
| TC-R2-01 | Invalid assignment blocks dispatch and partial onboarding recovers safely | IC-1, IC-2, IC-5 | Component integration, AAP DEV |
| TC-R2-02 | AAP rejects malformed or mismatched input before provider calls | IC-2, IC-3 | Component integration, AAP DEV |
| TC-R3-01 | Trusted AAP jobs resolve the expected Secret without credential exposure | IC-2 | Contract, operator and AAP DEV |
| TC-R3-02 | Concurrent onboarding and retries keep runtime outputs isolated | IC-3 | Component integration, AAP DEV |
| TC-R3-03 | Stretch: assignment update refreshes the CLaaS controller safely | IC-4 | Component integration, AAP DEV |
| TC-R3-04 | Stretch: deployed event and poll paths detect assignment updates | IC-4 | Contract, AAP DEV |
| TC-R4-01 | The provisioner uses the expected controller and CSI request shape | IC-3 | Envtest, operator DEV |
| TC-R4-02 | CLaaS tenant can create and mount a PVC | IC-3 | E2E, QE |
| TC-R4-03 | VMaaS JIT class repair preserves the existing Pure CSI credential path | IC-3 | E2E, QE |
| TC-R4-04 | Stretch: CLaaS CSI verifies a replacement token before revocation | IC-4 | E2E, QE |

## Test cases

### R1 — Assignment and authorized access

#### TC-R1-01 — Protected preparation can be written and read by authorized identities

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | critical | automated |

**Preconditions.** The `system` tenant reports `VaultReady=True`. Configure separate Cloud Provider Admin, operator, AAP reader and tenant identities. Use a disposable assignment separate from live test fixtures.

1. As the Cloud Provider Admin, create the OPAQUE record in the default `system` project. Update the token and leave its ID unchanged.
2. As the operator, List by exact owner, project and name with limit 2, then Get the returned ID. As the AAP reader, make the private Get and List requests and try to delete the record.
3. As the tenant, try List, Get and Delete through the public API.
4. As the Cloud Provider Admin, delete the disposable record.

**Expected.** Create, Update, List and Delete return an empty data map. Operator List returns only the expected ID; operator Get returns the corrected `config.yaml`. Reader Get succeeds, while reader List and Delete are denied. Tenant List is empty; Get returns `NotFound`; Delete is denied. Only the Cloud Provider Admin can remove the source record.

#### TC-R1-02 — Two tiers share a record and a second tenant remains isolated

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Preconditions.** The controlled SecretsService contains both shared fixtures. The two Acme tiers have the same `backend_id`.

1. Resolve Acme's two tiers in one dispatch.
2. Independently resolve Beta's `pure-nfs` tier against the same backend.

**Expected.** Each dispatch makes one exact-address List and one Get by ID. Both Acme tiers share one map entry with `backend_name`, `secret_id` and `data_revision`. Beta receives its own map entry and ID. Realm, token and NFS endpoint stay in each source record; neither AAP payload contains a token or the other tenant's ID.

#### TC-R1-03 — Endpoint-only Pure backend registration is limited to NFS use

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Preconditions.** No existing `flashblade-east` backend. Create a separate credential-bearing Pure backend with an attached NFS tier for comparison.

1. Create `flashblade-east` with `https://flashblade.example.com` and empty credentials. Create the NFS tier using its returned ID.
2. Try changing the origin to `https://replacement.example.com` and adding credentials. Try creating a BLOCK tier and changing the existing tier to BLOCK.
3. On the credential-bearing backend, try removing credentials. Then update its origin with credentials still configured.

**Expected.** The catalog accepts the endpoint-only backend and the NFS tier. It rejects the origin and mode changes and returns `InvalidArgument` for the incompatible association. Rejections leave the stored backend and tier intact. The credential-bearing mode accepts its endpoint update.

### R2 — Validation and recovery

#### TC-R2-01 — Invalid assignment blocks dispatch and partial onboarding recovers safely

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1, IC-2 | critical | automated |

**Preconditions.** Use an Acme CLaaS onboarding fixture with its assigned NFS backend. Set a 5-second status poll and fake clock. Record SecretsService List/Get calls, AAP launch/terminal times, relaunches and Secret updates.

1. Reconcile each variation independently. Inspect the resolver result, tenant status and recorded launches.

   | Fixture change | Resolver result or safe diagnostic |
   | --- | --- |
   | List returns zero items and total 0 | `NotFound`, missing `acme--flashblade-east` |
   | List returns two items at the expected address | `FailedPrecondition`, ambiguous assignment |
   | Get returns Beta's record for the listed Acme ID | `FailedPrecondition`, wrong ID or address |
   | Acme bundle sets `provider: vast` | `FailedPrecondition`, expected provider `pure` |
   | Acme bundle omits `credentials.token` | `FailedPrecondition`, missing `credentials.token` |
   | Tenant or backend name contains `--` | `FailedPrecondition`, reserved separator in assignment name |
   | Combined tenant/backend name exceeds 63 characters | `FailedPrecondition`, assignment name exceeds the SecretsService limit |

2. Use a missing-token assignment to trigger a terminal failure. Reconcile again at the same Secret ID and revision 1. Correct it to valid token A at revision 2. Make the first AAP read fail transiently. Verify the operator records `completedAt` and does not retry the same version before 2 minutes after that time. Advance the fake clock and let the retry create the Secret with token A before a later setup failure. Repeat terminal timing with an AAP timeout and admin cancellation.
3. Update only the token to invalid token B at revision 3. Verify the read-only auth check rejects it. Correct the same record to valid token C at revision 4 without changing the Tenant or manually reconciling it. Confirm the new version submits a launch within one status-poll interval, bypassing the remaining backoff. While that job runs, test two source changes independently after AAP fetches C: update the same record to revision 5, and replace it with a new Secret ID at the same revision as C. Confirm neither change starts an overlapping job. After the revision-4 job terminates, verify it cannot report Ready; the operator submits the current ID and revision at the next poll. For the replacement case, confirm that the new ID bypasses the remaining backoff even though its revision is unchanged. Inspect each launch, source record, runtime Secret and readiness condition.

**Expected.** Unsupported composite names fail before SecretsService List/Get. Structural errors make zero FlashBlade calls and AAP launches. Missing-token input fails without provider mutations or a runtime Secret write. Revision 2's transient read failure makes no FlashBlade call; the same config version retries 2 minutes after `completedAt`. Timeout and cancellation also set `completedAt` and use terminal-time backoff. The retry creates the controller Secret with token A, then fails later, leaving readiness false. Revision 3 makes one read-only auth request, no Secret write or provisioning mutation, and leaves token A in place. Revision 4 submits a launch within one status-poll interval after the revision change, bypassing remaining backoff. If either the source revision changes or the assignment is replaced during that job, no overlapping launch occurs and the old ID/revision cannot report Ready. After it reaches a terminal state, the operator submits the current ID and revision at the next poll; an ID-only replacement also bypasses remaining backoff. AAP reads the current record, authenticates its token, updates only `APIToken`, reads the Secret back, and the operator confirms that both source ID and revision still match before readiness becomes true. The Secret UID, route, Service and other fields stay unchanged. Errors identify tenant, backend and correction without a token.

#### TC-R2-02 — AAP rejects malformed or mismatched input before provider calls

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2, IC-3 | critical | automated |

**Preconditions.** The Acme job variables contain only the fields in the design example, and the referenced SecretsService record is valid. Record mock FlashBlade requests and inventory Pure runtime objects before each case.

1. In Unit and Kind, omit `storage_backend_assignments` or use `019b0600-68c1-7ac5-9c4a-30f349af17da` as the map key while the tier still uses the Acme backend ID.
2. For each token-consuming branch, return a record named `beta--flashblade-east`, a record of type VALUE, a stale `data_revision`, or a Pure config with a missing token or NFS endpoint.
3. Return an Acme-named record whose Pure config has `storage_tenant: beta-realm` while the existing Acme runtime is bound to `acme-realm`.
4. Repeat with the valid Acme record and omit the default-project and deletion fields from its metadata.
5. In Unit, reject `schema_version: 2`, an unknown key, a named project, a deleting Secret and `awx_job_launch_type=workflow`.

**Expected.** Invalid cases fail with the relevant field or mismatch named, zero FlashBlade requests, and zero new Pure runtime objects. Case 3 preserves the existing runtime's ownership and Realm. No failure contains token values. Omitted zero values in case 4 validate.

### R3 — Protected handoff

#### TC-R3-01 — Trusted AAP jobs resolve the expected Secret without credential exposure

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2 | critical | manual |

**Preconditions.** The Acme and Beta fixtures exist in deployed Fulfillment and Vault. Configure operator, platform AAP and ordinary AAP identities. Record AAP/playbook/EE revisions. Confirm the 3600-second job timeout is below the operation-lock stale threshold.

1. Pause Pure dispatch for rollout and resume once the new templates match the operator. Run the storage backend, class and VM just-in-time paths for Acme.
2. From the trusted test launch, substitute Beta's Secret ID in the Acme job. As the ordinary identity, attempt launch, relaunch and editing.
3. In the lab, test queue release with separate fixtures. Hold Beta's job at the controlled FlashBlade endpoint and queue Acme's job. Use a 2-minute test timeout to verify the timed-out job fails and Acme starts; restore 3600 seconds. Wait for Acme's job to finish and the queue to drain. Reset the fixture, hold Beta again, queue Acme, cancel Beta through AAP, and verify Acme starts. Wait for Acme's job to finish and the queue to drain before step 4.
4. Start a new held Beta job. Dispatch Acme's storage job and confirm it is queued. After operator dispatch but before AAP fetches the assignment, change Acme's NFS endpoint in SecretsService and advance `data_revision`. Release the held Beta job and verify Acme's queued job rejects the stale handoff before provider calls. Restore valid config under the same Secret ID with a new revision. After the stale job is terminal, expect the operator to dispatch the current ID and revision at the next poll. Inspect the provider recorder, AAP responses, job data, events and artifacts.

**Expected.** No assignment-format jobs launch during the pause. After resuming, they use only the updated templates. A cross-tenant ID fails before provider calls or runtime writes because its record name does not match the tenant and `backend_name` in the job context. A stale revision fails before provider calls. The fresh operator dispatch passes only the current `secret_id`, `backend_name` and `data_revision`; AAP reads the corrected token and endpoint from SecretsService. No token is visible in responses, launch and job data, output, events, artifacts, operator errors or status. The ordinary identity is denied launch, relaunch and editing.

#### TC-R3-02 — Concurrent onboarding and retries keep runtime outputs isolated

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | automated |

**Preconditions.** Acme and Beta have distinct admin-assigned Realms on `flashblade-east`. Use the shared fixtures and a clean Kind runtime with no pool configuration.

1. Start Acme and Beta setup playbooks as separate Ansible processes against the same Kind API. After setup, run class creation and rerun Acme setup.
2. Hold Acme setup while launching teardown for the same tenant/backend. Confirm the operation lock prevents interleaving. Let setup finish, then let teardown complete and retry teardown to check idempotent cleanup.
3. Re-run Acme setup after the teardown retry and wait for its runtime resources to be recreated. In the VMaaS fixture, run Acme and Beta class creation as separate processes, then repeat Acme class creation to check it is idempotent.
4. Compare resource names, references, metadata and protected credentials while Acme's resources exist. Clean up Acme's classes and backend after the comparison.

**Expected.** Both tenants succeed and remain isolated. Setup and teardown for the same tenant/backend never interleave. Beta remains unaffected. Routing and StorageClasses carry tenant/backend labels and owner references where applicable. VMaaS keeps its existing StorageClass and PX-CSI credential references. The Acme re-onboarding after teardown recreates one resource set without duplicates. CLaaS creates no tenant-namespace credential copy. Output and status omit credentials.

Each CLaaS controller Secret records its own source ID and its route records the canonical backend name. Teardown removes Acme's classes, runtime Secrets, route and controller resources. Beta's resources stay intact. The source lookup records zero assignment writes or deletes.

### R4 — Existing service and CSI behavior

#### TC-R4-01 — The provisioner uses the expected controller and CSI request shape

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | high | automated |

**Preconditions.** Acme's routing record in `osac-system` points at `pure-csi-abc123.osac-csi-backends.svc:50051` and contains `acme-realm::nfs-server` and `acme-realm::nfs-export`. The recorded CSI Create responds with `pure-vol-123`.

1. Reconcile a 20 GiB volume on `pure-nfs` with protocol NFS and access mode RWX.
2. Delete the volume and reconcile to completion.
3. In a fresh fixture without the routing record, repeat creation.

**Expected.** The tenant endpoint receives CreateVolume with 21474836480 required bytes, `backend=pure_file`, `pure_nfs_server=acme-realm::nfs-server`, `pure_nfs_policy=acme-realm::nfs-export`, `pure_fb_hard_limit_enabled=true`, mount type `nfs`, and access `MULTI_NODE_MULTI_WRITER`. The Volume reports `Ready` with vendor ID `pure-vol-123`. DeleteVolume carries that ID. Both Secrets maps are empty. Without routing, the Volume reports `Failed` with `VendorProvisioned=False` and calls neither CSI method.

#### TC-R4-02 — CLaaS tenant can create and mount a PVC

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | manual |

**Preconditions.** Acme and Beta each have a workload cluster ready and a tenant-specific StorageClass resolved from `pure-nfs`.

1. For each tenant, create a 20 GiB RWX PVC from the assigned class. Wait up to 5 minutes for each PVC to bind and mount in its workload.
2. In Acme's mount, write `pure-acme` to `isolation.txt`. Check that Beta's mount has no `isolation.txt`, write `pure-beta` there, then read both files.
3. As the tenant admin and workload identities, attempt to read the platform controller credential. Delete both PVCs and wait up to 5 minutes for backend volume cleanup.

**Expected.** Each PVC binds to its tenant's class and each file returns only its own bytes. The platform credential is inaccessible to both tenant identities. Cleanup removes each test allocation from the correct Realm.

#### TC-R4-03 — VMaaS JIT class repair preserves the existing Pure CSI credential path

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | manual |

**Preconditions.** Acme's assignment and tier definitions exist. In an isolated VMaaS fixture, the requested Pure tiers are absent from `tenant_storage_classes` and their generated StorageClasses are missing. Keep the existing PX-CSI Secret and record its references. No workload uses these classes. Use a bootable disk image and guest SSH access.

1. Request and start a VM with a 20 GiB boot disk on `pure-nfs` and a 2 GiB additional disk on `pure-silver` through `playbook_osac_create_compute_instance.yml`. The missing class mappings send the request through its just-in-time `ensure_storage_class` path, which recreates the classes. Allow up to 15 minutes for class repair and guest boot.
2. Verify the recreated classes keep the recorded PX-CSI Secret references. Confirm no tenant-scoped PX-CSI Secret was created from the SecretsService assignment.
3. Inspect both DataVolumes, mount the additional disk and read back `pure-acme-vm` from `probe.txt`.
4. Try to read the referenced CSI Secret as the tenant admin and workload identities. Delete the test VM and its volumes after verification.

**Expected.** The normal VMaaS create path repairs both missing classes and preserves their existing PX-CSI Secret references. The VM boots from its selected class and the additional disk returns the expected bytes. The authorized runtime can read the CSI Secret; both tenant identities are denied. Rotation or creating a tenant-scoped PX-CSI Secret from the assignment is outside this case and epic.

### Stretch cases (not 0.7 gates)

These follow-up checks do not gate the release.

| ID | Check | Boundary |
| --- | --- | --- |
| TC-R3-03 | Component integration (Kind): Events and periodic reconciliation detect assignment updates. AAP authenticates before patching; rollback requires matching Secret UID, resource version, candidate and bindings. | AAP DEV |
| TC-R3-04 | Deployed contract: assignment updates refresh CLaaS without an admin launch or token exposure. A delete event does not trigger teardown. | AAP contract |
| TC-R4-04 | Manual E2E: verify CLaaS CSI works with the replacement before revoking the old token; controller does not restart. | QE lab |

## Execution and gaps

| Cases | Existing suite or planned execution | Boundary evidence |
| --- | --- | --- |
| TC-R1-01, TC-R1-03 | Extend `fulfillment-service/it/it_vast_storage_secrets_test.go`, `it_ingress_separation_test.go`, `it_storage_backend_ownership_test.go` and `it_public_storage_tiers_test.go`. From `fulfillment-service/`, run `make -C ../osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` with Kind dependencies, Vault and the installed AAP reader identity. | Real deployed Fulfillment, PostgreSQL, identity provider and Vault. Synthetic credentials. |
| TC-R1-02 | Extend the operator resolver unit tests alongside `internal/controller/vast_nfs_config.go`. From `osac-operator/`, run `make test`. | Controlled SecretsService responses. |
| TC-R2-01, TC-R4-01 | Extend `osac-operator/internal/controller/storage_controller_test.go` and the proposed `osac-operator/internal/controller/pure_vendor_provisioner_integration_test.go`. From `osac-operator/`, run `make test` with Envtest assets. [Provider PR #2957](https://github.com/osac-project/osac/pull/2957) | Real Envtest API and etcd, controlled SecretsService and AAP, recording CSI client. |
| TC-R2-02 (unit) | Extend AAP lookup coverage in `tests/unit/plugins/lookup/test_fulfillment_token.py` and tenant mapping in `tests/unit/test_compute_instance_jit_storage_target.py`. From `osac-aap/`, run `uv run --group development pytest tests/unit`. | Synthetic bundle, launch and SecretsService fixtures. |
| TC-R2-02 (Kind), TC-R3-02 | From `osac-aap/`, run `STORAGE_TESTS_ENABLED=true make test` after the provider PRs land. Proposed additions to `tests/integration/targets/pure_storage_setup/tasks/main.yml`, `pure_storage_ensure_sc/tasks/main.yml` and `pure_storage_multi_tenant/tasks/main.yml` under the same targets directory. Use `tests/integration/targets/compute_instance_create/` for the VM branch. [VMaaS #1531](https://github.com/osac-project/osac/pull/1531) · [CLaaS #2957](https://github.com/osac-project/osac/pull/2957) | Real Ansible and Kind API, mock FlashBlade, a recording fake SecretsService lookup, fixture CSI resources and VM/DV CRDs. Deployed AAP, Fulfillment, Vault and vendor I/O are outside this fixture. |
| TC-R2-01 (Kind) | Extend the `pure_storage_setup` and `pure_storage_multi_tenant` targets from #2957. From `osac-aap/`, run `STORAGE_TESTS_ENABLED=true make test`. | Real Ansible and Kind API with fake SecretsService and FlashBlade auth. Prove an incomplete retry updates the existing controller token before readiness and a rejected candidate leaves it unchanged. |
| TC-R3-01 | Manual contract run through the AAP gateway in a deployed lab. Install the transition playbooks and reader, then use the storage backend, cluster storage and compute instance templates. No shell working directory applies. No dedicated automated runner or Pure-specific runner ticket or owner is assigned. [AAP contract infrastructure](https://redhat.atlassian.net/browse/OSAC-4843) | Real operator, AAP, execution environment, Fulfillment and Vault. Synthetic records and controlled FlashBlade endpoint. The earlier lookup check used a synthetic playbook. |
| TC-R3-03 (stretch, Unit) | Extend `tests/unit/plugins/lookup/test_fulfillment_token.py` and add proposed `tests/unit/test_pure_storage_refresh.py`. From `osac-aap/`, run `uv run --group development pytest tests/unit`. | Synthetic records, controlled token authentication and runtime state. Check revision checks and conditional rollback. |
| TC-R3-03 (stretch, Kind) | Extend the pending `tests/integration/targets/pure_storage_setup/tasks/main.yml` and `pure_storage_multi_tenant/tasks/main.yml` targets from #2957. From `osac-aap/`, run `STORAGE_TESTS_ENABLED=true make test`. | Real Ansible and Kind API with fake SecretsService, FlashBlade auth and CSI fixtures. Check version conflicts and conditional rollback. |
| TC-R3-04 (stretch) | Follow the deployed AAP contract procedure with generic event support and periodic reconciliation. No shell working directory applies. No dedicated runner or Pure-specific owner is assigned. [AAP contract infrastructure](https://redhat.atlassian.net/browse/OSAC-4843) | Deployed AAP/EE, Fulfillment, Vault and hub Kubernetes. Synthetic tokens and fixture controller. |
| TC-R4-02, TC-R4-03 | Follow the manual Pure procedure in `osac-aap/tests/manual/pure/` ([OSAC-5016](https://redhat.atlassian.net/browse/OSAC-5016)) on a Pure-backed environment. Reuse setup steps from `tests/e2e/storage/test_caas_cluster_storage.py` and `tests/e2e/vmaas/sanity/test_compute_instance_storage_tier.py`. These existing E2E cases cover orchestration, not CSI mount or guest I/O. No Pure lab owner is assigned. | Real FlashBlade, vendor CSI, deployed OSAC, workload PVCs and guest disk I/O. |
| TC-R4-04 (stretch) | Follow the manual Pure procedure in `osac-aap/tests/manual/pure/` ([OSAC-5016](https://redhat.atlassian.net/browse/OSAC-5016)). The lab admin issues and revokes tokens on a dedicated test Realm. No Pure lab owner is assigned. | Real CLaaS CSI operation and array audit after replacement, before old-token revocation. |

OSAC adds no Realm uniqueness guard. Update the onboarding guide with allocation and cleanup prerequisites.
