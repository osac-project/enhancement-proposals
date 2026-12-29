# Testplan — OSAC-8917

## Overview

- **Feature** OSAC-8917 — Support multiple SSH public keys at provisioning
- **Total test cases** 18
- **Requirements with cases** 4 of 5 published PRD stories. FR-4 covers the supported single-key layout. See Requirement Coverage Gaps for pre-feature Secrets.
- **Interface changes covered** 15 of 15 in the plan
- **Execution status** Design-phase plan. Execution paths and gaps are listed below.

FR-1 through FR-5 follow the order of the published PRD's Tenant User stories. Interface IDs refer to [API and Access Changes](design.md#api-and-access-changes). [Published PRD](prd.md)

## Test Case Index

Each test case ID counts once in the totals. Parameter variations are documented within each case.

| ID | Scenario | IC | Priority |
| --- | --- | --- | --- |
| TC-FR1-01 | VM first-boot login by Secret layout | IC-3, IC-4, IC-7, IC-8 | critical |
| TC-FR1-02 | Bare-metal first-boot login by provider | IC-5, IC-9, IC-10, IC-11 | critical |
| TC-FR1-03 | CaaS login on installed workers | IC-6, IC-12, IC-13, IC-14 | critical |
| TC-FR1-04 | VM workload Secret copy and retry | IC-3, IC-7, IC-8 | high |
| TC-FR1-05 | ConfigDrive provider metadata | IC-9, IC-10, IC-11 | high |
| TC-FR1-06 | CaaS launch, discovery and worker inputs | IC-6, IC-12, IC-13, IC-14 | high |
| TC-FR1-07 | Cross-tenant reference denied | IC-4, IC-5, IC-6 | critical |
| TC-FR1-08 | CaaS with no registered reference | IC-6, IC-12, IC-13, IC-14 | medium |
| TC-FR1-09 | Multi-key cluster template default | IC-6, IC-15 | medium |
| TC-FR1-10 | VM provisioning and cleanup enforce workload Secret ownership | IC-3, IC-7, IC-8 | high |
| TC-FR1-11 | Reference admission uses Secret metadata | IC-4, IC-5, IC-6, IC-15 | high |
| TC-FR2-01 | CLI and API accept the same layouts | IC-1 | high |
| TC-FR2-02 | Console registers separate key entries | IC-1 | medium |
| TC-FR3-01 | Invalid data rejects the complete create | IC-1 | critical |
| TC-FR3-02 | Invalid update leaves prior data usable | IC-2 | critical |
| TC-FR4-01 | Single-key layout remains usable | IC-3, IC-4, IC-5, IC-6, IC-8, IC-10, IC-11, IC-13, IC-14 | critical |
| TC-FR4-04 | Bare-metal reconcile reuses the materialized keys | IC-9 | high |
| TC-FR4-05 | VM role accepts an existing inline hub key | IC-7, IC-8 | high |

## Test Cases

### FR-1 — Each selected key grants first-boot access

For guest cases, generate independent test identities and register only their public keys. Use a fresh guest or worker for each provision. Use one explicit identity per SSH attempt, disable agent and password fallback, and verify the host identity through the test environment. Positive probes must execute a command and return the expected guest identity. Check rejection with an unlisted identity after a successful probe on the same endpoint. Store test private keys in the harness's temporary key directory and remove them during teardown. Keep key contents out of test output.

#### TC-FR1-01 — VM first-boot login by Secret layout

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-3, IC-4, IC-7, IC-8 | critical | automated |

##### Steps

1. Register the parametrized Secret and provision a Fedora VM with cloud-init `disable_root` enabled. Supply independent user data to verify that it still applies.
2. Wait for guest readiness. Verify the workload Secret contains one data entry per public-key record and the VM references it through `configDrive`.
3. Use the KubeVirt API tunnel to probe each submitted identity as the default guest user, then probe with unlisted Z.
4. Inspect the guest's root authorized-key records. For each submitted key, verify that its record carries the restrictions set by cloud-init's `disable_root` policy.

##### Expected Results

| Layout | Expected result |
| --- | --- |
| Separate entries | The workload Secret has two values, one each for A and B. |
| One multiline entry | Run once with a comment on A and once without one. Both runs produce two workload Secret values, one each for A and B. |
| Mixed entries | The workload Secret has three values, one each for A, B, and C. |

In every run, each listed key authenticates independently as the default guest user, Z is denied, and user data still applies. The guest's root SSH policy covers every listed key.

#### TC-FR1-02 — Bare-metal first-boot login by provider

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-5, IC-9, IC-10, IC-11 | critical | automated |

##### Steps

1. On the selected provider, provision a fresh disk-image instance for each layout from TC-FR1-01 with separate user data.
2. Wait for the host's installed OS and check its authenticated identity.
3. Authenticate independently with each listed key and test denial for Z.

##### Expected Results

| Provider | Expected result |
| --- | --- |
| Metal3/Ironic | Every listed key authenticates on its installed instance for every layout. Z is denied and the independent user data applies. |
| OpenStack/Ironic | Every listed key authenticates on its installed instance for every layout. Z is denied and the independent user data applies. |

#### TC-FR1-03 — CaaS login on installed workers

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-6, IC-12, IC-13, IC-14 | critical | automated |

##### Steps

1. Provision a cluster with a worker in each of two NodeSets. Repeat for the separate, multiline and mixed layouts in TC-FR1-01.
2. Wait for all requested workers to join the guest cluster and become Ready. Map each installed node to its approved management SSH endpoint.
3. For every worker, authenticate as the supported worker user with each listed identity and then probe with Z.

##### Expected Results

- Each selected key runs a command on each installed worker as `core`. The worker identity agrees with the expected guest-cluster node.
- Z reaches the same SSH endpoint and receives public-key authentication denial. A connection error and a discovery environment login do not satisfy the test.

#### TC-FR1-04 — VM workload Secret copy and retry

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-3, IC-7, IC-8 | high | automated |

##### Steps

1. Run the VM playbook with a Fulfillment-backed SSH reference and a fixture response containing single-key and multiline values. Include CRLF, a blank line, and a tenant entry name that cannot be used as a Kubernetes data key.
2. Stop the first attempt after the workload Secret write and before VM creation. Change the fixture's data and retry the job.
3. Inspect the workload Secret and the resulting VM access credential.

##### Expected Results

- The lookup records a single GET for the selected ID on initial provisioning. The workload Secret has one value for each nonblank key line after trimming. Its generated names are distinct and follow the sorted source entry order and line order within each entry.
- Retry reuses the original Secret UID and bytes. The VM references that Secret through ConfigDrive and the source endpoint receives zero additional GETs.
- The source ID, tenant and owner identity match the requesting ComputeInstance. Job output omits the fixture values.

#### TC-FR1-05 — ConfigDrive provider metadata

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-9, IC-10, IC-11 | high | automated |

##### Steps

1. Supply a hub BareMetalInstance with a materialized two-key list. Include separate user data and, for OpenStack, an existing `sshKeys` input.
2. Run the selected adapter and inspect the emitted provider input.

##### Expected Results

| Adapter | Expected result |
| --- | --- |
| Metal3 | A single BareMetalHost metadata Secret contains both individual records under `metaData.public_keys`. The separate user-data reference remains usable. |
| OpenStack | The deploy request contains both registered records and the legacy list record in separate `meta_data.public_keys` values. User data is present in its existing field. |

#### TC-FR1-06 — CaaS launch, discovery and worker inputs

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-6, IC-12, IC-13, IC-14 | high | automated |

##### Steps

1. Use the full OSAC CaaS Kind harness with a registered mixed Secret and exercise a new cluster.
2. Observe the AWX launch record through a redacted fixture check, the HostedCluster's SSH Secret, the InfraEnv, and the cluster-owned child BareMetalInstance references.

##### Expected Results

- The launch carries all fixture key lines once in deterministic order. The HostedCluster's `id_rsa.pub` and InfraEnv SSH field hold the same LF-separated fixture lines without a final LF.
- Each child retains the cluster's canonical reference. The job and condition output omit key data.
- The simulator drives the cluster through provisioning. Installed-worker authentication is evaluated in TC-FR1-03.

#### TC-FR1-07 — Cross-tenant reference denied

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-4, IC-5, IC-6 | critical | automated |

##### Steps

1. Submit a new workload using the canonical ID of another tenant's multi-key Secret.
2. Inspect the response and list the submitting tenant's workloads.

##### Expected Results

| Workload | Expected result |
| --- | --- |
| ComputeInstance | `NotFound` with the generic missing-or-invisible message. No ComputeInstance is returned or listed. |
| BareMetalInstance | `NotFound` with the same message. No BareMetalInstance is returned or listed. |
| Cluster | `NotFound` with the same message. No Cluster is returned or listed. |

#### TC-FR1-08 — CaaS with no registered reference

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-6, IC-12, IC-13, IC-14 | medium | automated |

**Steps** Provision using a catalog entry with no registered SSH default and a configured provider default.

**Expected** The cluster provisions without a registered-key lookup. The launch omits the optional variable, the HostedCluster uses the provider default, and the InfraEnv has no registered key value.

#### TC-FR1-09 — Multi-key cluster template default

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-6, IC-15 | medium | automated |

##### Steps

1. Create a private cluster template with a tenant-scoped multi-key Secret default. Update the default to another eligible Secret.
2. Read the resulting template and create a cluster through that default.

##### Expected Results

- The template returns the updated canonical reference and the cluster uses that reference.
- When the same write references an out-of-scope Secret, the operation returns `NotFound` and the prior default remains.

#### TC-FR1-10 — VM provisioning and cleanup enforce workload Secret ownership

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-3, IC-7, IC-8 | high | automated |

##### Steps

1. Run the VM provisioning role with a reference and introduce the fixture condition.
2. Inspect the job result and namespace.
3. For the cleanup variants, submit deletion of the ComputeInstance and check the workload Secret after cleanup. Include a conflicting Secret that carries the API-ID label the sweep selects.
4. Exercise cleanup with a stale Secret read and verify the delete preconditions and subsequent ownership check.

##### Expected Results

| Fixture condition | Expected result |
| --- | --- |
| The selected ID resolves to another tenant | Job returns a sanitized tenant mismatch. No VM or workload Secret appears. |
| The selected ID resolves to another Secret type | Job returns a sanitized type mismatch. No VM or workload Secret appears. |
| A same-named Secret has a mismatched source | Provisioning reports a destination conflict, creates no VM, and leaves the Secret's UID and data intact. |
| A same-named Secret has a different owner UID or tenant, or lacks either annotation | Provisioning reports a destination conflict and creates no VM. Deleting the failed ComputeInstance leaves the Secret's UID and data intact, including when the API-ID label matches. |
| The workload Secret has matching owner and tenant annotations | Cleanup deletes it using its UID and resource version as preconditions. Repeating cleanup after deletion succeeds. |
| The inspected Secret changes or is replaced, and its current ownership differs | The stale delete fails its preconditions. Cleanup re-reads the Secret, leaves it in place, and gives a sanitized skip reason. |

#### TC-FR1-11 — Reference admission uses Secret metadata

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-4, IC-5, IC-6, IC-15 | high | automated |

##### Steps

1. Register a valid multiline Secret and reset the test Secret store's call recorder after creation.
2. Submit the selected operation using a tenant-scoped Secret name and check the resulting reference.

##### Expected Results

| Operation | Expected result |
| --- | --- |
| ComputeInstance create | The response contains the Secret's canonical ID. The admission step makes zero payload reads. |
| BareMetalInstance create | The response contains the Secret's canonical ID. The admission step makes zero payload reads. |
| Cluster create | The response contains the Secret's canonical ID. The admission step makes zero payload reads. |
| Cluster template create or default update | The resulting default contains the Secret's canonical ID. The admission step makes zero payload reads. |

### FR-2 — Register each supported Secret layout

#### TC-FR2-01 — CLI and API accept the same layouts

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | high | automated |

##### Steps

1. For the selected layout, submit equivalent data through public gRPC and the existing CLI under distinct names. Use repeated `--from-file=NAME=PATH` flags as needed.
2. Read each Secret through the authorized public Get and compare values byte for byte.

##### Expected Results

| Layout | Expected result |
| --- | --- |
| Two tenant-named entries without `public_key` | Both clients return success. Get returns both names and their original values. |
| One multiline `public_key` entry with CRLF and a trailing newline | Both clients return success. Get preserves the original value. |
| One tenant-named multiline entry plus a separate key | Both clients return success. Get preserves both names and values. |

#### TC-FR2-02 — Console registers separate key entries

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | medium | manual |

##### Steps

1. Use the existing console form to enter one key in `public_key` and another under a tenant-chosen name via **Add key**, then submit.
2. Read the saved Secret by ID through the public `Secrets.Get` with an authorized tenant identity.

##### Expected Results

- Get returns `public_key` and the tenant-named entry. Both values match their submitted bytes.
- The Secret appears in the tenant Secret list and is selectable in the existing provisioning flow.

### FR-3 — Reject malformed new Secret data without disclosing values

#### TC-FR3-01 — Invalid data rejects the complete create

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-1 | critical | automated |

##### Steps

1. Send a create request with a valid key and the selected invalid input. Use synthetic, recognizably different fixture values.
2. Check the response, captured errors and Get/List results.

##### Expected Results

| Invalid input | Expected result |
| --- | --- |
| Invalid line before a valid key in one entry | `InvalidArgument` identifies invalid key material. No Secret is visible and the invalid line is absent from errors. |
| Invalid line after a valid key in one entry | `InvalidArgument` identifies invalid key material. No Secret is visible and the invalid line is absent from errors. |
| Unrelated populated entry | `InvalidArgument` identifies invalid key material. No Secret is visible and both values are absent from errors. |
| Empty or whitespace-only entry | `InvalidArgument` indicates an entry needs a key. Repeat with an empty map and verify `InvalidArgument`. No Secret is visible. |
| Standalone comment alongside a good key | `InvalidArgument` identifies invalid key material. No Secret is visible and the comment text is absent from errors. |
| Authorized-key options alongside a good key | `InvalidArgument` identifies unsupported record syntax. No Secret is visible and option text is absent from errors. |
| Certificate record alongside a good key | `InvalidArgument` identifies unsupported record syntax. No Secret is visible and the submitted record is absent from errors. |

#### TC-FR3-02 — Invalid update leaves prior data usable

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-2 | critical | automated |

##### Steps

1. Replace a valid Secret's data with a mixed valid and invalid map through an explicit data update mask.
2. Read the Secret, then perform a valid multi-key update and read the resulting data.

##### Expected Results

- The rejected update returns `InvalidArgument`, omits values, and leaves the original map byte for byte.
- The valid update stores the complete new map and replaces the prior data. The response uses the existing update representation.

### FR-4 — Reuse registered Secrets in the supported single-key layout

#### TC-FR4-01 — Single-key layout remains usable

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-3, IC-4, IC-5, IC-6, IC-8, IC-10, IC-11, IC-13, IC-14 | critical | automated |

##### Steps

1. Register a Secret containing one key in `public_key`, then reference it to provision a workload.
2. Probe with that identity and a separate unlisted identity after the guest is ready.

##### Expected Results

| Workload | Expected result |
| --- | --- |
| VMaaS | The listed key logs in to the VM. The unlisted key is denied. |
| BMaaS Metal3 | The listed key logs in to the disk-image instance. The unlisted key is denied. |
| BMaaS OpenStack | The listed key logs in to the disk-image instance. The unlisted key is denied. |
| CaaS | The listed key logs in as `core` on each installed worker. The unlisted key is denied. |

#### TC-FR4-04 — Bare-metal reconcile reuses the materialized keys

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-9 | high | automated |

**Steps** Reconcile a BareMetalInstance with a previously populated key list while its source read is unavailable.

**Expected** The existing key list remains identical on the hub CR, the provider sees the selected list, and the Secret reader receives no call.

#### TC-FR4-05 — VM role accepts an existing inline hub key

| Interface Change | Priority | Automation |
| --- | --- | --- |
| IC-7, IC-8 | high | automated |

**Steps** Run the VM role against an existing ComputeInstance with only the legacy inline `spec.sshKey` populated.

**Expected** The VM receives the existing ConfigDrive credential with the single key, and the Fulfillment lookup is unused. The new workload Secret carries the ComputeInstance UID and tenant annotations.

## Required execution boundaries

Commands below identify existing harnesses to extend. Cases introduced by this feature are planned.

The deployed test baseline covers three environments.

- VMaaS uses KubeVirt and the Fedora cloud-init image from the VM SSH regression.
- BMaaS uses Metal3/Ironic with the Fedora Cloud disk image. Include the OpenStack/Ironic path where that provider is supported.
- CaaS uses OpenShift 4.22 with RHCOS and two NodeSets. Include 4.20 where it supports this provisioning path.

| Cases | Tier and owner | Harness and command | Dependencies and prerequisites |
| --- | --- | --- | --- |
| TC-FR2-01, TC-FR3-01, TC-FR3-02 | Unit and component integration · Fulfillment DEV | Extend [server validation](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/fulfillment-service/internal/servers/private_secrets_server_test.go) and [CLI lifecycle](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/fulfillment-service/it/it_cli_ssh_key_lifecycle_test.go). From Fulfillment run `ginkgo run --timeout 10m internal/servers`. In the prepared installer dev environment run `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment` from root. | Unit suite uses server fixtures and a real PostgreSQL test process where required. Integration uses deployed CLI, Fulfillment, Vault, PostgreSQL and identity services. Provider provisioning is outside these cases. |
| TC-FR1-07, TC-FR1-09, TC-FR1-11 | Unit · Fulfillment DEV | Extend the existing server suite for ComputeInstance, BMI and Cluster reference admission, cluster template defaults and verify metadata-only reference admission. Run the existing HUB Secret Get specs as separate regression checks. Use the same Fulfillment `ginkgo` command above. [Server suite](https://github.com/osac-project/osac/tree/09ce83c6edbe4ce3f419296e4f42ca8330978510/fulfillment-service/internal/servers) | Existing server data fixtures, mocked Secret store and HUB fetcher. The production Vault path is exercised by the Fulfillment integration rows. |
| TC-FR1-04, TC-FR1-10, TC-FR4-05 | Component integration · AAP DEV | Extend the existing `compute_instance_create` target. From `osac-aap/` run `make test` in its disposable Kind test environment. [VM target](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/osac-aap/tests/integration/targets/compute_instance_create/README.md) | Real Ansible and Kubernetes API with ComputeInstance and VM objects. Synthetic HTTPS identity and Fulfillment endpoints. KubeVirt controllers and VM boot are omitted. |
| TC-FR1-05 | Component integration · AAP DEV | Extend the existing `bmaas_metal3` target and add a recording OpenStack deploy fixture to the AAP integration harness. From `osac-aap/` run `make test`. [Target registration](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/osac-aap/tests/integration/run_tests.sh) | Metal3 target uses Kind and a BMH fixture API. The proposed OpenStack fixture records the module input. Real Ironic behavior requires the deployed provider row. |
| TC-FR1-06, TC-FR1-08 | Envtest and component integration · operator and AAP DEV | Extend [ClusterOrder](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/osac-operator/internal/controller/clusterorder_controller_test.go), [worker key flow](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/osac-operator/internal/controller/baremetalworker/sshkey_flow_test.go) and the [CaaS Kind suite](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/tests/integration/caas/README.md). Use `make test` from `osac-operator/`. From root run `make -C tests/integration/caas run` after that harness's documented setup. | Envtest uses real API/etcd and controlled Fulfillment and AAP clients. CaaS Kind runs real Fulfillment, operator, BMF and AWX with simulated external providers. AWX must fetch the tested playbook revision. No installed guest runs in either. |
| TC-FR4-04 | Unit · Fulfillment DEV | Extend [BMI reconcile tests](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/fulfillment-service/internal/controllers/baremetalinstance/baremetalinstance_reconciler_function_test.go). From `fulfillment-service/` run `go test ./internal/controllers/baremetalinstance`. | Controlled Secret client and CR fixtures. Provider serialization and guest behavior use their own rows. |
| TC-FR2-02 | E2E · QE | Manual console scenario as written. | Deployed console and Fulfillment API with a tenant identity, a compatible catalog and test key files. |
| TC-FR1-01, TC-FR4-01 VM variants | E2E · VMaaS QE | Extend [guest access regression](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/tests/e2e/vmaas/regression/ssh_key_registry/test_guest_access.py). From root run `uv run pytest -n 0 tests/e2e/vmaas/regression/ssh_key_registry/`. | Deployed Fulfillment, AAP, KubeVirt, supported cloud-init image and a verified `OSAC_VM_KUBECONFIG`. Use the suite's virtctl tunnel. TC-FR1-01 also needs authorized test access to inspect the guest's root SSH policy. A skip of the guest assertion leaves the case unverified. |
| TC-FR1-02, TC-FR4-01 BM variants | E2E · BMaaS QE | Proposed extension to [BMaaS lifecycle](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/tests/e2e/bmaas/sanity/test_baremetal_instance_lifecycle.py), using a per-identity version of the [existing BM SSH helper](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/tests/e2e/networking/bmaas/bmi_ssh.py). From root the existing suite entry is `uv run pytest -n 0 tests/e2e/bmaas/sanity/test_baremetal_instance_lifecycle.py`. | Deployed Fulfillment, BMF, AAP and each supported real provisioning provider. Requires a cloud-init disk image, capacity and approved guest SSH routes. The suite currently lacks the per-identity guest assertions. |
| TC-FR1-03, TC-FR4-01 CaaS variants | E2E · CaaS QE | Proposed extension to [two-NodeSet regression](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/tests/e2e/caas/regression/test_cluster_node_sets.py). From root the existing entry is `uv run pytest -n 0 tests/e2e/caas/regression/test_cluster_node_sets.py::test_cluster_create_with_two_node_sets`. | Deployed AAP, HyperShift, Assisted Installer and installed workers. Requires verified worker-to-management endpoint mapping and a route to SSH. The current worker readiness assertions do not exercise guest SSH. |

Use the existing service readiness polling for the provisioning phase. Once the guest is reported ready, the proposed SSH check retries transport/readiness failures every 10 seconds for up to 10 minutes, with a 15-second connection timeout. After the first authenticated guest-identity response, remaining identities must pass their independent probes within the same bound. A completed negative probe must return public-key denial. These are harness bounds for first-boot assertions. [Integration testing policy](https://github.com/osac-project/osac/blob/09ce83c6edbe4ce3f419296e4f42ca8330978510/docs/INTEGRATION-TESTING.md)

## Gaps

### Requirement Coverage Gaps

- FR-4 covers the supported single-key format. The published PRD also describes pre-feature Secrets with unrelated data. That upgrade scenario has no planned test case. TC-FR4-02 and TC-FR4-03 are retired.
- FR-5 is documentation-only. Review the Secret guide for the supported layouts and write-time validation.

### Interface Change Coverage Gaps

All 15 interface changes have planned cases. The BMaaS OpenStack adapter recorder and deployed BMaaS and CaaS SSH paths need fixture and environment work. Access to installed-worker endpoints remains unresolved. The BMaaS real-provider test ownership is tracked under [OSAC-4843](https://redhat.atlassian.net/browse/OSAC-4843). No feature-specific QE follow-ups exist in this draft.

## Summary

| Metric | Count |
| --- | --- |
| Total test cases | 18 |
| Critical | 7 |
| High | 8 |
| Medium | 3 |
| Low | 0 |
| Automated | 17 |
| Manual | 1 |
| Requirements with test cases | 4 / 5 |
| Interface changes with test cases | 15 / 15 |
