# Testplan — OSAC-8107

## Overview

- **Feature:** OSAC-8104 — Storage over network with tenant isolation
- **Total test cases:** 21 (one parameterized case contributes 9 rows)
- **Requirements covered:** 6 of 7 (R7 is documentation-only; see gaps)
- **Interface changes covered:** 5 of 5

Requirement IDs are local to this testplan because the PRD states requirements as bullets:

- **R1** coverage: nine service/backend combinations, backends coexist
- **R2** data-path isolation, including connections opened on the tenant's behalf
- **R3** unrelated workloads and onboarding proceed while the path is not ready
- **R4** management isolation, tenant-scoped OSAC operations
- **R5** network and storage readiness reported distinctly
- **R6** no known throughput/connection bottleneck as a release gate
- **R7** installation, tenant, and fabric-manager documentation

Cases describe required behavior. See [Execution evidence](#execution-evidence) for the tier, owner,
suite or procedure, dependencies and status of each boundary; a planned case is not evidence that a
run happened.

## Test Case Index

| ID | Scenario | IC | Priority |
|----|----------|----|----------|
| TC-R1-01 | Endpoint access per service and backend (parameterized, 9 rows) | IC-2 | critical |
| TC-R1-02 | Access intent outside the reserved range or overlapping another set is rejected | IC-3 | medium |
| TC-R2-01 | Overlapping CIDRs across tenants and within a tenant stay isolated, including ordinary egress | IC-1, IC-2 | critical |
| TC-R2-02 | Two tenants' disks on one shared worker stay isolated | IC-5 | critical |
| TC-R2-03 | Revoking one tenant's access does not disturb another | IC-2 | high |
| TC-R2-04 | A `StorageAccess` binding is immutable | IC-2 | medium |
| TC-R2-05 | One failing endpoint set does not block another | IC-1, IC-2 | high |
| TC-R3-01 | Unrelated workloads proceed while the path is not ready | IC-4 | high |
| TC-R4-01 | Tenant workload cannot reach the management endpoint | — | critical |
| TC-R4-02 | Shared management endpoint operations stay tenant-scoped | — | high |
| TC-R5-01 | Network readiness is reported separately from storage setup | IC-4 | high |
| TC-R5-02 | Storage-dependent provisioning waits for the selected binding | IC-4 | high |
| TC-R6-01 | Storage path uses dedicated 1:1 translation, not NATGateway or ExternalIP | IC-2 | medium |

## Test Cases

### R1: All nine service/backend combinations

##### Shared Preconditions

- Deployed OSAC with provider networking enabled and a Fabric Manager declaring `storage_isolation`.
- VAST, NetApp and Pure backends registered, all three coexisting in the same deployment.
- Storage has supplied a per-tenant assignment for each backend and VirtualNetwork in use.

#### TC-R1-01: Tenant uses its assigned endpoint on each service/backend

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Steps:** 1. Register a tenant endpoint per backend → 2. Create the service workload → 3. Open the
data connection and read/write data (BM host mount, CaaS PVC I/O, or a VM guest mount over its routed
tenant network) → 4. Attempt the other tenant's endpoint.

##### Expected Results

| Service / backend | Expected Result |
|---|---|
| BMaaS / VAST | Host mounts its tenant share and I/O succeeds; `nc -vz <other-tenant-vip> 2049` times out |
| BMaaS / NetApp | Blocked — the current NetApp profile has no IP data path (see gaps) |
| BMaaS / Pure | Host mounts its data VIP and I/O succeeds; other tenant's VIP is unreachable |
| CaaS / VAST | PVC binds and I/O succeeds; direct NFS from a pod to the other VIP times out |
| CaaS / NetApp | Blocked — the current NetApp profile has no IP data path (see gaps) |
| CaaS / Pure | PVC binds and I/O succeeds; other tenant's data VIP is unreachable |
| VMaaS / VAST | Guest NFS over the routed tenant network succeeds; the other VIP is unreachable from the guest |
| VMaaS / NetApp | Blocked — the current NetApp profile has no IP data path (see gaps) |
| VMaaS / Pure | Guest NFS over the routed tenant network succeeds; the other VIP is unreachable |

Each row requires real storage I/O on the deployed stack. Orchestration or StorageClass creation alone
does not satisfy the row, and a routed guest check (not just same-subnet L2) is required.

#### TC-R1-02: Access intent outside the reserved range or overlapping another set is rejected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | medium | automated |

**Steps:** 1. Create a `StorageAccess` whose endpoint set contains an address outside every configured
`excludedIpv4Cidrs` range → 2. Repeat with an address equal to the set's reserved gateway → 3. Create a
set whose prefix or address overlaps an active set's array-side space, using a different VIP → 4. Bind an
endpoint set that is already bound to a different VirtualNetwork of the same tenant → 5. Repeat with a
valid, disjoint, unbound set.

**Expected:** Steps 1–4 are rejected before any fabric job starts, naming the offending address, the
gateway conflict, the overlapping set, or the existing binding, and store no second binding. Step 5
creates the binding. Overlapping workload/VirtualNetwork CIDRs remain allowed, and a retry of an existing
binding is not treated as a second assignment.

### R2: Data-path isolation

#### TC-R2-01: Overlapping CIDRs across tenants and within a tenant stay isolated, including ordinary egress

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-2 | critical | automated |

**Steps:** 1. Give tenants A and B VirtualNetworks and Subnets with the same CIDR `10.200.0.0/20`;
separately give one tenant two VirtualNetworks and Subnets with that same CIDR, each bound to a
different endpoint set → 2. From each workload, connect from an explicit test source port to its own
endpoint and then attempt the other peer's endpoint → 3. Repeat the cross-tenant attempt through A's
ordinary default route with a NATGateway present on A's VirtualNetwork.

**Expected:** Every workload reaches only its own endpoint; the other endpoints do not answer (timeout
or reset). Each VirtualNetwork maps clients 1:1 to a distinct translated address with source ports
unchanged, including between the same tenant's overlapping VirtualNetworks; replies return to the
correct VirtualNetwork before and after array failover. Step 3 also does not answer, and the array
never observes A's ordinary NAT address for a storage endpoint. No route from shared tenant egress
reaches any storage endpoint. Separately, B reaches B's own endpoint and reads its test data but cannot
read A's test data through B's endpoint, which checks the data-serving boundary rather than
reachability alone.

#### TC-R2-02: Two tenants' disks on one shared worker stay isolated

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | manual |

##### Additional Preconditions

- Two ComputeInstances of different tenants scheduled on the same OpenShift worker, each with a
  managed block disk.

**Steps:** 1. Read the disk I/O path on the deployed worker and assert A reaches A's endpoint only → 2.
Attempt to open a session from A's context to tenant B's endpoint → 3. Reattach A's disk to another
worker and repeat → 4. Separately inspect the node-side mechanism that binds the session to A's
context.

**Expected:** Steps 1–3 are asserted automatically where the environment allows: A's I/O succeeds, the
attempt on B's endpoint does not answer in A's context, and after reattach the new session again
reaches only A's endpoint. Step 4 is a manual inspection because the node-side primitive is still an
open dependency; it is not a pass criterion until that design is settled. No shared host route reaches
either endpoint. Live migration is a separate case, not covered by reattach.

#### TC-R2-03: Revoking one tenant's access does not disturb another

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

**Steps:** 1. Start continuous I/O for tenants A and B → 2. Delete A's `StorageAccess` → 3. Observe A's
binding and B's I/O while A's tracked dependents are removed → 4. Delete tenant A → 5. Observe B's I/O
and a new B mount → 6. On a separate VirtualNetwork with a binding, delete the VirtualNetwork and observe
the child binding finish before the routing domain is removed.

**Expected:** Step 2 is accepted and reports `Deleting`; new references to A's binding are refused and
the path stays for tracked users until they are gone, after which it is revoked automatically without a
second delete. B's existing session continues uninterrupted and a new B mount succeeds; A's endpoints
become unreachable. The tag, subnet and addresses are released for reuse only after both fabric and
array cleanup complete. Direct, untracked NFS mounts may stop when the path is revoked. In step 6 the
VirtualNetwork delete waits for its `StorageAccess` children, and any other tenant's I/O is unaffected.

#### TC-R2-04: A `StorageAccess` binding is immutable

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | medium | automated |

**Steps:** 1. Create a `StorageAccess` → 2. Attempt to patch the projected CR's spec → 3. Confirm the
private API exposes no spec update → 4. Delete and recreate the binding with a different assignment.

**Expected:** Step 2 is rejected by the documented Kubernetes immutability validation (`Invalid`, HTTP
422) and the stored object is unchanged. Step 3 finds no update method. Step 4 succeeds, and replacing
the binding does not modify the VirtualNetwork, its Subnets or a workload NIC.

#### TC-R2-05: One failing endpoint set does not block another

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-2 | high | automated |

##### Additional Preconditions

- One tenant with two VirtualNetworks, each bound to its own endpoint set, where one backend is made
  unavailable.

**Steps:** 1. Leave set A pending or failing → 2. Create and use a workload backed by set B → 3. While A
is unready and B is ready, submit a `Volume`, a ComputeInstance and a CaaS PVC that each select A → 4.
Resolve set A and retry each request → 5. Confirm B's I/O was unaffected throughout.

**Expected:** Step 2 provisions and connects through B while A is not ready. A's condition reports its
own failure reason. In step 3 the `Volume` and ComputeInstance are rejected with `FAILED_PRECONDITION`
even though B is ready, while the PVC is admitted and stays `Pending`, as in TC-R5-02. Step 4 succeeds
once A is ready, and B's path and I/O are unchanged throughout.

### R3: Non-blocking onboarding

#### TC-R3-01: Unrelated workloads proceed while the path is not ready

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. Create a tenant and leave its `StorageAccess` not ready → 2. Create a ComputeInstance
whose boot disk uses an unaffected tier, and a bare-metal instance on its tenant network → 3. Create a
ComputeInstance whose disk uses an affected tier.

**Expected:** Steps 1 and 2 succeed. Step 3 is rejected with `FAILED_PRECONDITION` and the fixed
storage-network-not-ready message. The tenant's `StorageReady`, `StorageBackendReady` and
`ClusterStorageReady` values are unchanged by the network state.

### R4: Management isolation

#### TC-R4-01: Tenant workload cannot reach the management endpoint

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | critical | automated |

**Steps:** 1. From a VM guest, a CaaS pod and a BM host, attempt a TCP connection to the array
management address and port → 2. Repeat through each workload's ordinary egress with a NATGateway →
3. While the binding is created and then deleted, confirm a trusted provider controller still reaches
the management API.

**Expected:** Steps 1 and 2 time out or are refused; no tenant path, including egress, reaches the
management address. Step 3 shows trusted management access unaffected by the tenant binding lifecycle.

#### TC-R4-02: Shared management endpoint operations stay tenant-scoped

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | high | automated |

**Steps:** 1. Use one shared management endpoint for tenants A and B → 2. Create and delete A's volumes
through OSAC → 3. Attempt an operation on B's volume with A's request.

**Expected:** A's operations affect only A's storage. The cross-tenant attempt is rejected and B's
volume is unchanged.

### R5: Readiness reporting

#### TC-R5-01: Network readiness is distinct from storage setup

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. Complete storage onboarding but leave one endpoint set not ready → 2. Read the
management-cluster Tenant, the private Tenant API and the CLI output administrators already use.

**Expected:** The network summary reports the binding as not ready with a network reason while
`StorageReady` (and `StorageBackendReady`/`ClusterStorageReady`) keep their storage-setup meaning. The
tenant-facing message on the affected resource or PVC event distinguishes the network cause, names no
other tenant, and exposes no fabric identifiers or provider-only diagnostics.

#### TC-R5-02: Storage-dependent provisioning waits for the selected binding

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. With the selected binding not ready, create a `Volume`, a ComputeInstance whose disk uses
an affected tier, and a CaaS PVC → 2. Confirm another ready binding for a different set does not admit
the request → 3. Complete the path and retry.

**Expected:** Step 1 is rejected with `FAILED_PRECONDITION` and the fixed message for the `Volume` and
the ComputeInstance; the PVC is admitted, stays `Pending`, and its provisioning event records the same
reason. Step 2 still waits. Step 3 succeeds.

### R6: No known bottleneck

#### TC-R6-01: Storage path uses dedicated 1:1 translation, not NATGateway or ExternalIP

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | medium | manual |

**Steps:** 1. Trace a tenant storage connection, including its storage-side path, on the deployed
fabric → 2. Confirm the tenant `NATGateway`/`ExternalIP` address never appears at the array → 3.
Compare the array-observed source addresses and ports for two overlapping VirtualNetworks and check
that each binding has its own 1:1 mapping.

**Expected:** The array observes each client's binding-specific translated address and the original
source port, never an ordinary `NATGateway`/`ExternalIP` address. The reverse mapping returns traffic
only on the binding's storage path; there is no many-to-one port pool, shared NAT hop or fallback to
ordinary egress. Throughput and failover qualification remain required and are not evidence already
collected; this case proves neither capacity nor a numeric release gate, so R6 remains best effort.

## Execution evidence

| Boundary | Tier and owner | Suite, file or procedure | Dependencies | Status |
|---|---|---|---|---|
| Intent validation, capability derivation, readiness projection, gate selection | [DEV] unit, Fulfillment + operator | `fulfillment-service` server suites; `osac-operator` `make test` | none | planned |
| Fabric task input/result and AAP role | [DEV] contract, Networking | `internal/networktask/wire_golden_test.go`, `tests/contract/network-task`, AAP `tests/unit/test_network_task_wire_contract.py` | shared goldens in one change | planned |
| Binding lifecycle, drain and parent-delete ordering (TC-R2-03/04) | [DEV] component integration, Networking | Kind suite under `osac-installer` (`SUITE=operator`) | Kind cluster, manager ConfigMap | planned |
| Nine combinations and coexistence (TC-R1-01) | [QE] E2E, Storage QE | `tests/e2e` storage journey, new per-backend cases | real VAST, NetApp IP path, Pure, fabric, workloads | blocked (NetApp IP path; lab not confirmed) |
| Overlapping CIDRs, egress and management denial (TC-R2-01, TC-R4-01/02) | [QE] E2E, Networking QE | `tests/e2e/networking` + storage journey | Netris, dedicated storage VRF and SoftGate path, real backends, NATGateway | blocked (SoftGate storage-domain support unconfirmed) |
| Storage-only 1:1 translation, port preservation and failover (TC-R2-01, TC-R6-01) | [DEV] fabric check + [QE] E2E, Networking QE | proposed Fabric Manager/SoftGate cases; `tests/e2e/networking` + storage journey | dedicated storage VRF and SoftGate path, real backends, failover | blocked (SoftGate storage-domain support unconfirmed) |
| Routed VM guest reachability (TC-R1-01 VMaaS rows) | [QE] lab check, Networking | Netris lab procedure with `cudn_evpn` | Netris, EVPN peering, VM hosting | planned (interop unverified) |
| Shared-worker disk sessions (TC-R2-02) | [QE] E2E + manual inspection | `tests/e2e` VMaaS flow + node inspection | host-side mechanism (open) | blocked (IC-5 mechanism) |
| Tenant-safe readiness surfaces (TC-R5-01/02) | [DEV] integration + [QE] UI/CLI check | Fulfillment/operator suites; CLI check | none | planned |
| Documentation (R7) | Documentation owner | installation, tenant and fabric-manager guides | none | planned |

Existing storage E2Es prove orchestration and StorageClass setup, not a mounted-workload I/O boundary.
Commands and working directories belong with the owning suite guides (`docs/testing/e2e.md`,
`docs/INTEGRATION-TESTING.md`); they are not restated here as executed evidence.

## Requirement Coverage Gaps

- **R7 (documentation)**: satisfied by installation, tenant and fabric-manager guide updates, not by
  system behavior. No test case.
- **Storage-only 1:1 translation (SoftGate proposed)**: TC-R2-01 and TC-R6-01 depend on a dedicated
  storage VRF and SoftGate configuration that keeps bidirectional 1:1 mappings out of ordinary egress.
  Netris documents the translated side of its standard NAT service in the System VPC, not this storage
  path. Confirm that support before automation; many-to-one PAT or fallback to ordinary egress does not
  meet these cases.
- **NetApp rows in TC-R1-01**: the current NetApp profile has no IP data path, so CaaS, BMaaS and guest
  NFS rows are a dependency of R1 rather than evidence that support exists today.
- **Storage assignment source (IC-1)**: the cases assume Storage supplies the VirtualNetwork-scoped
  assignment with a stable identity. Until Storage confirms the handoff, TC-R1-01, TC-R2-01 and
  TC-R2-05 cannot be automated against a stable contract.
- **Native CSI provisioning gate**: OSAC CSI can gate through Fulfillment; the equivalent point for
  native vendor CSI is not confirmed, so the CaaS rows are not proven for that path.
- **Shared-worker automation**: the outcome assertions are automatable, but the node-side mechanism
  inspection remains manual until IC-5 is settled; live migration is not covered by reattach.
- **Clustered native-client backends** (for example a POSIX client talking to every backend server) do
  not fit the endpoint-set model and are outside the PRD's current backend scope.
