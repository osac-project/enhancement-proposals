# Pure FlashBlade SecretsService transition test plan

## Overview

This plan traces four transition behaviors from the PRD and design to four interfaces. Manual refresh carries forward the original design's admin-triggered rotation. [PRD](prd.md) · [Transition design](secretsservice-transition/design.md) · [Original design](design.md) · [OSAC-8683](https://redhat.atlassian.net/browse/OSAC-8683)

| Requirement | Observable behavior |
| --- | --- |
| R1 | Authorized admin records an assignment. Tiers on the same backend share it. Access follows shared SecretsService permissions. |
| R2 | Structural assignment errors block before any FlashBlade call. AAP checks token authenticity at use; rejection causes no provisioning mutation and keeps onboarding not ready. |
| R3 | Trusted automation uses the assigned credential at execution. Refresh validates a candidate before writing and restores the prior token on guarded verification failure. Launch inputs, job history, provisioning responses, status, and logs omit token values. |
| R4 | The assignment preserves VMaaS and CLaaS workflows and the Pure CSI request contract. CLaaS can provision after manual rotation and revocation. |

Thirteen cases cover four requirements and four interfaces. Ten are critical and three are high priority. Eight are automated and five are manual. Execution is pending.

### Shared fixtures

Use the design's `flashblade-east` backend ID and `acme` assignment. Add `beta` on the same backend with Secret ID `019b0602-cc70-7e51-8000-000000000002`, Realm `beta-realm` and NFS address `beta-nfs.example.com`. Give Acme the `pure-nfs` and `pure-silver` tiers. Generate a distinct synthetic token for each record. In deployed tests use actual record IDs returned by Create and fresh fixture names.

## Test case index

| ID | Scenario | Interface | Tier and owner |
| --- | --- | --- | --- |
| TC-R1-01 | Protected preparation can be written and read by authorized identities | IC-1 | Component integration, Fulfillment DEV |
| TC-R1-02 | Two tiers share a record and a second tenant remains isolated | IC-1 | Unit, operator DEV |
| TC-R1-03 | Endpoint-only Pure backend registration is limited to NFS use | IC-1 | Component integration, Fulfillment DEV |
| TC-R2-01 | Invalid assignment blocks dispatch and partial onboarding recovers safely | IC-1, IC-2 | Envtest and Kind, operator and AAP DEV |
| TC-R2-02 | AAP rejects malformed or mismatched input before provider calls | IC-2, IC-3 | Unit and component integration, AAP DEV |
| TC-R3-01 | Trusted AAP jobs resolve the expected Secret without credential exposure | IC-2 | Contract, operator and AAP DEV |
| TC-R3-02 | Concurrent onboarding and retries keep runtime outputs isolated | IC-3 | Component integration, AAP DEV |
| TC-R3-03 | Refresh validates and safely restores the bound controller Secret | IC-4 | Unit and component integration, AAP DEV |
| TC-R3-04 | Authorized refresh reads the new token from deployed SecretsService | IC-4 | Contract, AAP DEV |
| TC-R4-01 | The provisioner uses the expected controller and CSI request shape | IC-3 | Envtest, operator DEV |
| TC-R4-02 | CLaaS tenant can create and mount a PVC | IC-3 | E2E, QE |
| TC-R4-03 | VMaaS tenant can boot and use an additional disk on Pure | IC-3 | E2E, QE |
| TC-R4-04 | Running CLaaS controller uses the rotated token | IC-4 | E2E, QE |

## Test cases

### R1 — Assignment and authorized access

#### TC-R1-01 — Protected preparation can be written and read by authorized identities

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | critical | automated |

**Preconditions.** The `system` tenant reports `VaultReady=True`. Configure separate admin, operator, AAP reader and ordinary tenant identities.

1. As the admin, create the Acme OPAQUE record in the default `system` project. Update the token and leave its ID unchanged.
2. As the operator, List by exact owner, project and name with limit 2, then Get the returned ID. With the installed AAP reader identity, make the corresponding private HTTP Get and List requests.
3. As the tenant, repeat List and Get through the public API.

**Expected.** Create, Update and List return an empty data map. Operator List returns only the Acme ID. Operator Get returns the corrected `config.yaml` bytes. Reader Get returns HTTP 200 with the corrected bytes and reader List returns HTTP 403. Tenant List returns zero records and tenant Get returns `NotFound`.

#### TC-R1-02 — Two tiers share a record and a second tenant remains isolated

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

**Preconditions.** The controlled SecretsService contains both shared fixtures. The two Acme tiers have the same `backend_id`.

1. Resolve Acme's two tiers in one dispatch.
2. Independently resolve Beta's `pure-nfs` tier against the same backend.

**Expected.** Each dispatch makes one exact-address List and one Get by ID. Both Acme tiers share one map entry with `acme-realm` and the Acme Secret ID. Beta receives `beta-realm` and its own ID. Neither payload contains the other tenant's ID or either token.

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

**Preconditions.** The Acme fixture has one eligible NFS backend. Use a 5-second status poll and a fake clock for the operator's failed-job backoff. Record AAP launches and Secret updates.

1. Reconcile each variation independently. Inspect the resolver result, tenant status and recorded launches.

   | Fixture change | Resolver result or safe diagnostic |
   | --- | --- |
   | List returns zero items and total 0 | `NotFound`, missing `acme--flashblade-east` |
   | List returns two items at the expected address | `FailedPrecondition`, ambiguous assignment |
   | Get returns Beta's record for the listed Acme ID | `FailedPrecondition`, wrong ID or address |
   | Acme bundle sets `provider: vast` | `FailedPrecondition`, expected provider `pure` |
   | Acme bundle omits `credentials.token` | `FailedPrecondition`, missing `credentials.token` |
   | Acme CLaaS tier selections reference two distinct Pure backend IDs | CLaaS supports one Pure backend per tenant |

2. Use a missing-token assignment to trigger a terminal failure. Reconcile again at the same Secret ID and revision 1. Correct it to valid token A at revision 2. Make the first AAP read fail transiently, then advance the fake clock through the 2-minute base backoff. Let the retry create the controller Secret with token A, then fail a later setup stage.
3. Update only the token to invalid token B at revision 3. Verify the read-only auth check rejects it. Correct the same record to valid token C at revision 4 without changing the Tenant or manually reconciling it. Confirm the new version submits a launch within one status-poll interval, bypassing the remaining backoff. While that job runs, change the assignment to valid token D at revision 5 after AAP fetches C but before its final revision check. Confirm no overlapping launch occurs. After revision 4 terminates, verify it cannot report Ready and the operator submits revision 5 at the next poll. Inspect each launch, bundle, Secret and readiness condition.

**Expected.** Structural errors make zero FlashBlade calls and launches. The unchanged missing-token failure adds zero Vault reads and launches. Revision 2's transient read failure makes no FlashBlade call; the same config version retries after the 2-minute base backoff. That retry creates the controller Secret with token A, then fails later, leaving readiness false. Revision 3 makes one read-only auth request, no Secret write or provisioning mutation, and leaves token A in place. Revision 4 submits a launch within one poll interval after the revision change, bypassing remaining backoff. When the source advances during that running job, no overlapping launch occurs and revision 4 cannot report Ready. After it reaches a terminal state, the operator submits revision 5 at the next poll. AAP authenticates token D, updates only `APIToken`, reads the Secret back, and confirms the source revision before readiness becomes true. The Secret UID, route, Service and other fields stay unchanged. Errors identify tenant, backend and correction without a token.

#### TC-R2-02 — AAP rejects malformed or mismatched input before provider calls

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2, IC-3 | critical | automated |

**Preconditions.** The valid Acme job variables and record match the design example. Record mock FlashBlade requests and inventory Pure runtime objects before each case.

1. In Unit and Kind, omit `storage_backend_assignments` or use `019b0600-68c1-7ac5-9c4a-30f349af17da` as the map key while the tier still uses the Acme backend ID.
2. For each token-consuming branch, return a Secret named `beta--flashblade-east` or a Secret of type VALUE. Independently return `beta-realm` or `beta-nfs.example.com` from the Acme record.
3. Make the Acme launch and fresh bundle agree on `beta-realm` while the existing Acme runtime still uses `acme-realm`.
4. Repeat with the valid Acme record and omit the default-project and deletion fields from its metadata.
5. In Unit, reject `schema_version: 2`, an unknown key, a named project, a deleting Secret and `awx_job_launch_type=workflow`.

**Expected.** Invalid cases fail with the relevant field or mismatch named, zero FlashBlade requests, and zero new Pure runtime objects. Case 3 preserves the existing runtime's ownership and Realm. No failure contains token values. Omitted zero values in case 4 validate.

### R3 — Protected handoff

#### TC-R3-01 — Trusted AAP jobs resolve the expected Secret without credential exposure

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-2 | critical | manual |

**Preconditions.** The Acme and Beta fixtures exist in deployed Fulfillment and Vault. Configure an operator API identity, a platform AAP administrator and an ordinary AAP identity. Record AAP/playbook/EE revisions and confirm Pure storage templates use a 3600-second timeout.

1. Pause Pure dispatch for rollout and resume once the new templates match the operator. Run the storage backend, class and VM just-in-time paths for Acme.
2. From the trusted test launch, substitute Beta's Secret ID in the Acme job. As the ordinary identity, attempt launch, relaunch and editing.
3. Update Acme's token in place and relaunch its completed job as the administrator.
4. In the lab, hold a synthetic tenant's run at the controlled FlashBlade endpoint. The storage backend template serializes jobs. Queue another tenant. Use a 2-minute test override to verify AAP fails a timed-out job and starts the queued job; restore 3600 seconds. Separately cancel a held job through AAP and verify the queue advances.
5. Change only the queued tenant's Secret NFS endpoint. Release the first run and verify the queued job fails with the endpoint mismatch. Restore the valid endpoint and set a fresh token under the same ID. After the queued job is terminal, expect the operator to submit the current version at the next poll; AAP may queue its execution behind another active job. Inspect the provider recorder, AAP responses, job data, events and artifacts.

**Expected.** No assignment-format jobs launch during the pause. After resuming, they use only the updated templates. A cross-tenant ID and a native relaunch fail before provider calls or runtime writes. The fresh operator dispatch uses the corrected token. No token is visible in responses, launch and job data, output, events, artifacts, operator errors or status. The ordinary identity is denied launch, relaunch and editing.

#### TC-R3-02 — Concurrent onboarding and retries keep runtime outputs isolated

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | automated |

**Preconditions.** Acme and Beta have distinct admin-assigned Realms on `flashblade-east`. Use the shared fixtures and a clean Kind runtime with no pool configuration.

1. Start both tenant setup playbooks as separate Ansible processes against the same Kind API. After both finish, run class creation. Rerun setup and class creation for Acme.
2. In the VMaaS fixture, run Acme and Beta class creation as separate Ansible processes against the same Kind API. Reconcile Acme again through the class repair path.
3. Compare runtime resource names, references, metadata and protected credential values after both runs.
4. Tear down Acme's classes first and then its backend, using the documented teardown order.

**Expected.** Both tenants succeed. Routing records and StorageClasses carry their own `osac.openshift.io/tenant` and `osac.openshift.io/storage-backend-id` labels and retain their own projected `osac.openshift.io/owner-reference` where applicable. Each route points at its own controller and Realm-qualified server and policy. Each VMaaS class references a distinct platform Secret per tenant and backend. The mounted configuration for each tenant contains its own token, Realm and endpoints. Repeated runs leave Beta unchanged and add no duplicates. CLaaS creates no credential copy in a tenant namespace. Output and status omit credential values.

Each CLaaS controller Secret records its own source ID and its route records the canonical backend name. Teardown removes Acme's classes, runtime Secrets, route and controller resources. Beta's resources stay intact. The source lookup records zero assignment writes or deletes.

#### TC-R3-03 — Refresh validates and safely restores the bound controller Secret

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-4 | critical | automated |

**Preconditions.** Acme and Beta are onboarded. Their runtime Secrets store their source IDs and both routes identify `flashblade-east`. The Acme fixture has a new synthetic token under the same assignment ID. The controlled FlashBlade endpoint records read-only authentication requests and accepts or rejects supplied tokens.

1. Run the Acme refresh with its tenant name and backend ID. Repeat it with the same source token.
2. Try a nonempty invalid token and return unauthorized from the read-only authentication request. Repeat with a wrong backend ID, Beta's source ID, a different Realm or NFS endpoint, a deleting tenant, a reused tenant name with a new UID, and a missing controller Secret.
3. Change the runtime Secret version before the first write. Verify the retry revalidates the original UID. Repeat with three version conflicts, deletion and a same-name replacement using a different UID.
4. Change the source revision or route after authentication but before the pre-write recheck. After a valid candidate is patched, change the source revision before post-patch verification and confirm guarded rollback restores the previous token. Then make the Kubernetes API read-back fail or return a Secret whose UID, `APIToken` or bindings do not match. Verify token comparisons use the `hmac.compare_digest` helper without logging values. Verify rollback with the same Secret UID and candidate still present; repeat after replacing the Secret or changing `APIToken` so the resource-version guard fails. Confirm the refresh job fails, the replacement stays untouched and `StorageBackendReady` is unchanged. Restore the last-known-good source token and rerun only after checking current Secret UID and bindings. Separately, finish a setup run that read the old token after a successful refresh.

**Expected.** A valid candidate gets one read-only auth request before the token-only patch. AAP reads back the same Secret UID, candidate token and tenant/backend/source bindings. Pre-auth assignment or route mismatches and missing Secrets cause zero FlashBlade calls. If a source or route revision changes after auth, allow that read-only request but no provisioning mutation. A stale pre-write check causes zero Secret writes. A source revision change after patch fails post-write verification and conditionally restores the prior token. An unauthorized candidate leaves the prior token in place. Three version conflicts exhaust the retry budget. A read-back failure rolls back only when UID and candidate-value checks pass; otherwise it leaves the Secret untouched and fails the job. The replacement Secret remains intact and `StorageBackendReady` stays unchanged. The admin checks UID/bindings/source revision and uses the last-known-good source token before a fresh refresh. A ready tenant stays `StorageBackendReady=True` after rejected auth or successful rollback. Incomplete onboarding stays not ready. Token comparisons use the constant-time helper. Late setup preserves the refreshed token. Beta's resources stay intact. FlashBlade receives no mutation. TC-R4-04 separately qualifies CSI reload; keep the old token valid until it passes.

#### TC-R3-04 — Authorized refresh reads the new token from deployed SecretsService

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-4 | critical | manual |

**Preconditions.** The deployed lab has the refresh template and reader attached. Acme has a ready CLaaS runtime fixture bound to its deployed SecretsService record. Use the authorized platform and ordinary AAP identities from TC-R3-01.

1. Update the source to a nonempty invalid token and launch a fresh refresh. Confirm it fails with no runtime Secret change. Then update the same record to a valid replacement token and launch a fresh refresh for Acme and its backend.
2. Attempt launch as the ordinary identity. As a platform admin, try supplying an extra Secret ID input and relaunching the completed job. Inspect job parameters, responses, events, logs and artifacts.

**Expected.** The invalid candidate fails during the read-only auth check before writing and leaves the prior runtime token intact. The AAP job status and events identify the tenant, backend and correction needed. The valid job reads through Fulfillment and Vault and updates only the bound runtime Secret. The ordinary launch and native relaunch cause zero writes. An extra input cannot replace the bound Secret ID. Neither token is visible in the inspected job surfaces.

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

#### TC-R4-03 — VMaaS tenant can boot, use a disk and rotate its token

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-3 | critical | manual |

**Preconditions.** Acme's assignment exists. The target VM cluster has no class mapping for `pure-nfs` or `pure-silver`. Use a bootable disk image, guest SSH access, distinct valid FlashBlade tokens for the same Realm, and an admin who can inspect the array audit.

1. Request and start a VM with a 20 GiB boot disk on `pure-nfs` and a 2 GiB additional disk on `pure-silver`. Allow up to 15 minutes for class creation and guest boot.
2. Inspect the boot and additional DataVolumes for their resolved classes. Format and mount the empty additional disk and read back `pure-acme-vm` from `probe.txt`.
3. Update the source token. Rerun class create/repair for Acme and its backend; verify the native CSI Secret refresh without exposing its token. Keep the first FlashBlade token valid.
4. Create/attach a disk, write/read data and check the array audit under the replacement identity. Revoke the first token only after these checks pass, then repeat a disk operation.
5. Try to read the referenced CSI Secret as the tenant admin and workload identities. Delete the test VM and its volumes after verification.

**Expected.** The compute job creates both classes. The VM boots from its selected class and the additional disk returns the expected bytes. Class repair updates the bound CSI Secret. Disk use succeeds under the replacement identity after revocation, and the array audit confirms it. The authorized runtime can read the CSI Secret; both tenant identities are denied. If verification fails, keep the first token active, restore it in the source and rerun repair.

#### TC-R4-04 — Running CLaaS controller uses the rotated token

| Interface change | Priority | Automation |
| --- | --- | --- |
| IC-4 | critical | manual |

**Preconditions.** Acme's Pure NFS PVC qualifies under TC-R4-02. Record the controller pod UID and restart count. Use distinct FlashBlade test identities with valid tokens scoped to the same Realm. The lab admin can view array audit records. [FlashBlade audit API](https://code.purestorage.com/swagger/redoc/fb2.27-api-reference.html#tag/Audits)

1. Update the source record with the second token. Run the admin refresh and verify the runtime Secret changed with a protected assertion.
2. Create and delete a 20 GiB RWX PVC named `rotation-before` within the five-minute bounds in TC-R4-02. Confirm both operations in the array audit under the replacement identity.
3. Revoke the first token. Repeat with a new PVC named `rotation-after` and confirm the array audit shows the replacement identity. [FlashBlade REST sessions](https://code.purestorage.com/swagger/redoc/fb2.13-api-reference.html#section/REST-Authentication-and-Authorization)

**Expected.** Array audit shows both operations under the replacement identity after revocation. The controller pod UID and restart count stay the same. The route and StorageClasses stay intact. The provider removes the test volume.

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
| TC-R3-03 (Unit) | Extend `tests/unit/plugins/lookup/test_fulfillment_token.py` and add proposed `tests/unit/test_pure_storage_refresh.py`. From `osac-aap/`, run `uv run --group development pytest tests/unit`. | Synthetic records, controlled token authentication and runtime state. Check revision checks, constant-time token comparison and rollback guards. |
| TC-R3-03 (Kind) | Extend the pending `tests/integration/targets/pure_storage_setup/tasks/main.yml` and `pure_storage_multi_tenant/tasks/main.yml` targets from #2957. From `osac-aap/`, run `STORAGE_TESTS_ENABLED=true make test`. | Real Ansible and Kind API with fake SecretsService, FlashBlade auth and CSI fixtures. Checks version conflicts, token-only patch and conditional rollback. |
| TC-R3-04 | Follow the manual AAP contract procedure in a deployed lab with the refresh template installed. No shell working directory applies. No dedicated automated runner or Pure-specific runner ticket or owner is assigned. [AAP contract infrastructure](https://redhat.atlassian.net/browse/OSAC-4843) | Deployed AAP/EE, Fulfillment, Vault and hub Kubernetes. Synthetic tokens and fixture controller. |
| TC-R4-02, TC-R4-03, TC-R4-04 | Follow the manual QE procedures on a Pure-backed environment with matching templates, tiers and guest access. For rotation the lab admin must be able to issue and revoke tokens on a dedicated test Realm. Reuse cluster setup from `tests/e2e/storage/test_caas_cluster_storage.py` and disk setup from `tests/e2e/vmaas/sanity/test_compute_instance_storage_tier.py`. No shell working directory applies. No lab owner or dedicated follow-up ticket is assigned. | Real FlashBlade and vendor CSI, deployed OSAC stack, cluster and VM workload I/O. Only TC-R4-04 proves authenticated CSI after revocation. |

The test plan assumes distinct, admin-prepared Realms. Cross-record Realm reservation is future work for multiple providers, with no ticket yet. Review the onboarding guide update for the allocation and cleanup prerequisites.
