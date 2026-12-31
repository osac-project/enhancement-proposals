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
| TC-R1-02 | Invalid endpoint-set or attachment intent is rejected | IC-3 | medium |
| TC-R2-01 | Two tenants with identical CIDRs stay isolated, including ordinary egress | IC-1, IC-2 | critical |
| TC-R2-02 | Two tenants' disks on one shared worker stay isolated | IC-5 | critical |
| TC-R2-03 | Revoking one tenant's attachment does not disturb another | IC-2 | high |
| TC-R2-04 | A `StorageAttachment` is immutable | IC-2 | medium |
| TC-R2-05 | One failing endpoint set or attachment does not block another | IC-1, IC-2 | high |
| TC-R3-01 | Unrelated workloads proceed while the path is not ready | IC-4 | high |
| TC-R4-01 | Tenant workload cannot reach the management endpoint | — | critical |
| TC-R4-02 | Shared management endpoint operations stay tenant-scoped | — | high |
| TC-R5-01 | Network readiness is reported separately from storage setup | IC-4 | high |
| TC-R5-02 | Storage-dependent provisioning waits for the selected attachment | IC-4 | high |
| TC-R6-01 | Storage path uses no NATGateway or ExternalIP | IC-2 | medium |

## Test Cases

### R1: All nine service/backend combinations

##### Shared Preconditions

- Deployed OSAC with provider networking enabled and a Fabric Manager declaring `storage_isolation`.
- VAST, NetApp and Pure backends registered, all three coexisting in the same deployment.
- The provider has prepared and configured an endpoint set for each backend in use, and each tenant's
  attachment to its VirtualNetwork is authorized.

#### TC-R1-01: Tenant uses its assigned endpoint on each service/backend

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Steps:** 1. Prepare a `StorageEndpointSet` and authorized `StorageAttachment` per backend → 2. Create
the service workload → 3. Open the data connection and read/write data (BM host mount, CaaS PVC I/O, or
a VM guest mount over its routed tenant network) → 4. Attempt the other tenant's endpoint.

##### Expected Results

| Service / backend | Expected Result |
|---|---|
| BMaaS / VAST | Host mounts its tenant share and I/O succeeds; `nc -vz <other-tenant-vip> 2049` times out |
| BMaaS / NetApp | Blocked — block iSCSI has an IP data path, but the current shared-SVM profile lacks separate SVM routing contexts for overlapping VirtualNetworks (see gaps) |
| BMaaS / Pure | Blocked — Pure FlashBlade is initially unqualified for overlapping VirtualNetworks (see gaps) |
| CaaS / VAST | PVC binds and I/O succeeds; direct NFS from a pod to the other VIP times out |
| CaaS / NetApp | Blocked — block iSCSI has an IP data path, but the current shared-SVM profile lacks separate SVM routing contexts for overlapping VirtualNetworks (see gaps) |
| CaaS / Pure | Blocked — Pure FlashBlade is initially unqualified for overlapping VirtualNetworks (see gaps) |
| VMaaS / VAST | Guest NFS over the routed tenant network succeeds; the other VIP is unreachable from the guest |
| VMaaS / NetApp | Blocked — NetApp NFS is unsupported, and block iSCSI needs the separate SVM routing contexts the current shared-SVM profile lacks (see gaps) |
| VMaaS / Pure | Blocked — Pure FlashBlade is initially unqualified for overlapping VirtualNetworks (see gaps) |

Each row requires real storage I/O on the deployed stack. Orchestration or StorageClass creation alone
does not satisfy the row, and a routed guest check (not just same-subnet L2) is required.

#### TC-R1-02: Invalid endpoint-set or attachment intent is rejected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | medium | automated |

**Steps:** 1. Create a `StorageEndpointSet` with a non-canonical IPv4 CIDR → 2. Repeat with a canonical
VIP outside its subnet and with a VIP equal to its gateway → 3. Race two `StorageEndpointSet` creates
with overlapping prefix or addresses, using different VIPs → 4. Create a valid set and attach it, then
attempt to attach the same set to another VirtualNetwork and attempt an unauthorized tenant claim →
5. Retry the successful set and attachment create or reconciliation.

**Expected:** Steps 1–2 are rejected before any attachment or tenant path, naming the invalid CIDR,
VIP or gateway conflict; a gateway-clashing set never becomes Ready. In step 3 exactly one overlapping
set reserves space and fabric allocation; the other is rejected, naming the overlap, with no duplicate
VLAN or CIDR. Step 4 rejects the second and unauthorized attachments before an attachment job starts and
stores no second attachment; the first remains Ready. Step 5 returns the original VLAN and gateway, and
the original attachment without a second reservation or claim. Overlapping workload/VirtualNetwork
CIDRs remain allowed.

### R2: Data-path isolation

#### TC-R2-01: Two tenants with identical CIDRs stay isolated, including ordinary egress

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-2 | critical | automated |

**Steps:** 1. Give tenants A and B VirtualNetworks and Subnets with the same CIDR `10.200.0.0/20`,
and workloads with the same address `10.200.8.11` → 2. Prepare a distinct endpoint set on its own
storage VLAN and gateway and attach it to each tenant's VirtualNetwork → 3. From A's workload, connect
to A's endpoint and then to B's endpoint, inspecting replies at A's storage gateway → 4. Repeat from B,
inspecting B's storage gateway → 5. From A's workload, attempt both A's and B's storage endpoints through
A's ordinary default route with a NATGateway present on A's VirtualNetwork, and repeat from B → 6. While
both tenants have active connections, trigger an array failover and repeat steps 3 through 5.

**Expected:** Steps 3 and 4 reach only the tenant's own endpoint; replies return natively on that
tenant's storage VLAN and gateway even though both source addresses are identical, while the other
endpoint does not answer (timeout or reset). All four attempts in step 5 fail, and neither tenant's NAT
address reaches either endpoint; verify the probes use the default egress rather than the authorized
storage routes. No route from shared tenant egress reaches either endpoint.
Separately, B reaches B's own endpoint and reads its test data but cannot read A's test data through
B's endpoint, which checks the data-serving boundary rather than reachability alone. After the
failover in step 6, each tenant's traffic still returns natively on its own storage VLAN and gateway;
any wrong-VLAN return or fallback to ordinary egress fails the case. Physical CNode trunking and array
failover remain unqualified until this case runs.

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

#### TC-R2-03: Revoking one tenant's attachment does not disturb another

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

**Steps:** 1. Start continuous I/O for tenants A and B, each with an authorized attachment → 2. Delete
A's `StorageAttachment` → 3. While A's attachment reports `Deleting`, attempt a new authorized
attachment for the same set → 4. Observe A's attachment and B's I/O while A's tracked dependents are
removed; after cleanup completes, retry the new attachment → 5. Verify A's endpoints become unreachable,
B's I/O and a new B mount continue, and the new attachment reuses A's set VLAN and gateway without a
second reservation; delete that replacement and attempt to delete A's `StorageEndpointSet` while the
replacement is detaching → 6. After detachment completes, delete that set and observe its network
allocation released → 7. On a separate VirtualNetwork with an attachment, delete the VirtualNetwork and
observe the attachment finish before the routing domain is removed → 8. In component integration, stall
an attachment apply, accept its delete, release the apply and verify no late write restores the path.

**Expected:** Step 2 is accepted and reports `Deleting`; new references to A's attachment are refused
and the path stays for tracked users until they are gone, then revokes automatically without a second
delete. Direct, untracked NFS mounts may stop when the path is revoked. Step 3's new attachment is
rejected before an apply job starts because the set remains claimed while `Deleting`. After step 4
cleanup completes, retrying the new attachment succeeds and reuses the set's VLAN and gateway without
another reservation. In step 5 set deletion is rejected while the replacement is detaching; the set
keeps its reservation after detach. Step 6 releases the VLAN and gateway only after networking cleanup;
provider array cleanup is separate. In step 7 the VirtualNetwork delete waits for its attachment
cleanup and leaves the provider-owned set. Step 8 accepts the delete and completes cleanup only once
the stalled apply can no longer change the fabric, leaving the path removed. Other tenants' I/O is
unaffected throughout.

#### TC-R2-04: A `StorageAttachment` is immutable

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | medium | automated |

**Steps:** 1. With a prepared `StorageEndpointSet`, create an authorized `StorageAttachment` for a
VirtualNetwork → 2. Attempt to patch the projected attachment CR's spec → 3. Confirm the private API
exposes no spec update → 4. Delete and recreate the attachment with a different authorized set for the
same VirtualNetwork.

**Expected:** Step 2 is rejected by the documented Kubernetes immutability validation (`Invalid`, HTTP
422) and the stored object is unchanged. Step 3 finds no update method. Step 4 succeeds, and replacing
the attachment does not modify the VirtualNetwork, its Subnets, a workload NIC, or either set's VLAN and
gateway allocation.

#### TC-R2-05: One failing endpoint set or attachment does not block another

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-2 | high | automated |

##### Additional Preconditions

- One tenant with two VirtualNetworks, each attached to its own endpoint set, where one backend is made
  unavailable.

**Steps:** 1. Leave set or attachment A pending or failing → 2. Create and use a workload backed by
set or attachment B → 3. While A is unready and B is ready, submit a `Volume`, a ComputeInstance and a
CaaS PVC that each select A → 4. Resolve A and retry each request → 5. Confirm B's I/O was unaffected
throughout.

**Expected:** Step 2 provisions and connects through B while A is not ready. A's condition reports its
own failure reason. In step 3 the `Volume` and ComputeInstance are rejected with `FAILED_PRECONDITION`
even though B is ready, while the PVC is admitted and stays `Pending`, as in TC-R5-02. Step 4 succeeds
once A is ready, and B's path and I/O are unchanged throughout.

### R3: Non-blocking onboarding

#### TC-R3-01: Unrelated workloads proceed while the path is not ready

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. Create a tenant and leave its selected `StorageAttachment` not ready → 2. Create a
ComputeInstance whose boot disk uses an unaffected tier, and a bare-metal instance on its tenant
network → 3. Create a ComputeInstance whose disk uses an affected tier.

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
3. Provision storage through the trusted hub CSI controller and observe successful management API
access; then create and delete a tenant attachment and repeat the hub check.

**Expected:** Steps 1 and 2 time out or are refused; no tenant path, including egress, reaches the
management address. Step 3 succeeds: the hub controller provisions storage and keeps management access
throughout the tenant attachment lifecycle.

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

**Steps:** 1. Complete storage onboarding but leave one selected `StorageAttachment` not ready → 2.
Read the management-cluster Tenant, the private Tenant API and the CLI output administrators already
use.

**Expected:** The network summary reports the attachment as not ready with a network reason while
`StorageReady` (and `StorageBackendReady`/`ClusterStorageReady`) keep their storage-setup meaning. The
tenant-facing message on the affected resource or PVC event distinguishes the network cause, names no
other tenant, and exposes no fabric identifiers or provider-only diagnostics.

#### TC-R5-02: Storage-dependent provisioning waits for the selected attachment

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. With the selected `StorageAttachment` not ready, create a `Volume`, a ComputeInstance
whose disk uses an affected tier, and a CaaS PVC → 2. Confirm another ready attachment for a different
set does not admit the request → 3. Complete the path and retry.

**Expected:** Step 1 is rejected with `FAILED_PRECONDITION` and the fixed message for the `Volume` and
the ComputeInstance; the PVC is admitted, stays `Pending`, and its provisioning event records the same
reason. Step 2 still waits. Step 3 succeeds.

### R6: No known bottleneck

#### TC-R6-01: Storage path uses no NATGateway or ExternalIP

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | medium | manual |

**Steps:** 1. Trace a tenant data connection on the deployed fabric → 2. Confirm the tenant
`NATGateway`'s address never appears at the array.

**Expected:** The array observes the workload's tenant address (BM/worker) or the tenant storage context
(managed disk), never the NAT address, and the path has no shared NAT hop. This is a guardrail check,
not throughput or connection-capacity evidence; R6 remains best effort with no numeric release gate.

## Execution evidence

| Boundary | Tier and owner | Suite, file or procedure | Dependencies | Status |
|---|---|---|---|---|
| Endpoint-set and attachment validation, capability derivation, readiness projection, gate selection | [DEV] unit, Fulfillment + operator | `fulfillment-service` server suites; `osac-operator` `make test` | none | planned |
| Fabric task input/result and AAP role | [DEV] contract, Networking | `internal/networktask/wire_golden_test.go`, `tests/contract/network-task`, AAP `tests/unit/test_network_task_wire_contract.py` | shared goldens in one change | planned |
| Attachment lifecycle, detach/apply race, drain and parent-delete ordering (TC-R2-03/04) | [DEV] component integration, Networking | Kind suite under `osac-installer` (`SUITE=operator`) | Kind cluster, manager ConfigMap | planned |
| Nine combinations and coexistence (TC-R1-01) | [QE] E2E, Storage QE | `tests/e2e` storage journey, new per-backend cases | real VAST, NetApp iSCSI with separate SVM routing contexts, qualified Pure profile, fabric, workloads | blocked (NetApp shared-SVM contexts; Pure FlashBlade unqualified for overlapping VirtualNetworks; lab not confirmed) |
| Identical CIDRs, egress and management denial (TC-R2-01, TC-R4-01/02) | [QE] E2E, Networking QE | `tests/e2e/networking` + storage journey | Netris, real endpoints, NATGateway, array failover | planned |
| VAST native return with overlapping client addresses (TC-R2-01 return-path check) | [LAB] loopback appliance, Networking | isolated client and router namespaces on the VAST 5.4.1 loopback appliance; NFSv4.1 and NVMe/TCP reads to two tagged VIP pools | none | partial pass — `release-5-4-1-sp3-2209349` loopback datapath only; physical CNode trunking, failover and deployed OSAC not tested |
| VAST CSI node sessions on isolated worker paths | [LAB] loopback appliance, Storage/CSI | unmodified VAST CSI v2.6.8 block node plugin in two isolated worker namespaces; concurrent stage/publish, distinct markers, retry, path interruption/restore, unstage-one | pre-created volume mappings and test worker networking; no OSAC controllers | lab pass (node-session scope) — concurrent staging and publish, distinct capacities and markers, failure with A's path down while B remained readable, and fresh A sessions after restore; unstage left NVMe controllers connected; no automatic failover, physical CNode qualification, or full TC-R2-02/OSAC pass |
| NetApp Trident iSCSI worker paths | [DESIGN] Storage confirmation, Storage | ONTAP IPspace documentation and Storage-team confirmation; no lab run | exact Trident configuration and qualified lab profile | confirmed for design feasibility — stock Trident supports separate iSCSI paths on one worker including reconnect; not lab-tested and the current shared-SVM profile is not qualified |
| Pure FlashArray best-effort validation | [LAB] Storage/Networking | available FlashArray, stock PX-CSI, isolated clients/VNs; block and, if supported, NFS checks | access and firmware with separate NFS paths | pending — results apply only to tested protocol/firmware; a block pass does not prove NFS-backed disk isolation; FlashBlade equivalence remains an assumption pending confirmation |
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
- **Array return path for overlapping clients**: TC-R2-01 and TC-R2-02 depend on each backend profile
  returning traffic natively on the storage VLAN and gateway the request arrived through, with no
  storage translation or ordinary-egress fallback; only qualified profiles are enabled. VAST 5.4.1
  loopback passed NFSv4.1 and NVMe/TCP with identical client addresses on that build and datapath, and
  the VAST CSI node loopback fixture kept two tenants' NVMe/TCP sessions on isolated worker paths;
  physical CNode trunking, failover and deployed OSAC remain unqualified. ONTAP IPspaces document
  separate SVM routing contexts; the current shared-SVM profile does not provide them. Pure
  qualification remains open: FlashArray may provide protocol-specific evidence, but FlashBlade NFS
  return and PX-CSI same-worker isolation remain unconfirmed; no non-overlapping address mode is added.
- **NetApp iSCSI worker-path feasibility**: Storage-team confirmation says stock Trident supports
  separate iSCSI paths for two tenants on one worker, including reconnect. This is design feasibility
  confirmation, not lab evidence or qualification of the current shared-SVM profile; exact Trident
  configuration and verification are deferred to implementation.
- **Pure validation pending**: FlashArray can provide best-effort lab evidence for the tested protocol
  and firmware; a block pass does not prove NFS-backed disk isolation, and FlashBlade equivalence remains
  a design assumption pending confirmation. Overlapping-IP NFS return and PX-CSI same-worker remount
  isolation remain unverified.
- **NetApp rows in TC-R1-01**: NetApp block iSCSI provides an IP data path (NetApp NFS is unsupported
  by the current profile), and ONTAP documents separate SVM routing contexts; the current shared-SVM
  profile lacks those contexts, so these rows remain blocked on a qualified profile rather than on
  absence of an IP path. Stock Trident worker-path isolation is confirmed for design feasibility, not
  lab-tested.
- **Endpoint entitlement source (IC-1)**: the cases assume Storage or the provider authorizes which
  prepared endpoint sets a tenant may attach to a VirtualNetwork with a stable identity. Until that
  source is confirmed, TC-R1-01, TC-R2-01 and TC-R2-05 cannot be automated against a stable contract.
- **Native CSI provisioning gate**: OSAC CSI can gate through Fulfillment; the equivalent point for
  native vendor CSI is not confirmed, so the CaaS rows are not proven for that path.
- **Shared-worker automation**: the outcome assertions are automatable, but the node-side mechanism
  inspection remains manual until IC-5 is settled. The VAST loopback CSI fixture is scoped lab evidence
  for isolated node sessions only; full deployed TC-R2-02, attachment selection/handoff, worker-context
  lifecycle and live migration remain open. Live migration is not covered by reattach.
- **Clustered native-client backends** (for example a POSIX client talking to every backend server) do
  not fit the endpoint-set model and are outside the PRD's current backend scope.
