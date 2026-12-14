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

## Test Case Index

| ID | Scenario | IC | Priority |
|----|----------|----|----------|
| TC-R1-01 | Endpoint access per service and backend (parameterized, 9 rows) | IC-2 | critical |
| TC-R1-02 | Access intent outside the reserved range is rejected | IC-3 | medium |
| TC-R2-01 | Two tenants with identical CIDRs stay isolated | IC-1, IC-2 | critical |
| TC-R2-02 | Two tenants' disks on one shared worker stay isolated | IC-5 | critical |
| TC-R2-03 | Revoking one tenant's access does not disturb another | IC-2 | high |
| TC-R2-04 | A `StorageAccess` binding is immutable | IC-2 | medium |
| TC-R2-05 | One failing endpoint set does not block another | IC-1, IC-2 | high |
| TC-R3-01 | Unrelated workloads proceed while the path is not ready | IC-4 | high |
| TC-R4-01 | Tenant workload cannot reach the management endpoint | — | critical |
| TC-R4-02 | Shared management endpoint operations stay tenant-scoped | — | high |
| TC-R5-01 | Network readiness is reported separately from storage setup | IC-4 | high |
| TC-R5-02 | Storage-dependent create is gated while not ready | IC-4 | high |
| TC-R6-01 | Storage path uses no NATGateway or ExternalIP | IC-2 | medium |

## Test Cases

### R1: All nine service/backend combinations

##### Shared Preconditions

- Deployed OSAC with provider networking enabled and a `storageIsolation` Fabric Manager.
- VAST, NetApp, and Pure backends registered, all three coexisting in the same deployment.

#### TC-R1-01: Tenant uses its assigned endpoint on each service/backend

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | critical | automated |

**Steps:** 1. Register a tenant endpoint per backend → 2. Create the service workload → 3. Open
the data connection (guest mount, PVC I/O, or BM host mount) → 4. Attempt the other tenant's
endpoint.

##### Expected Results

| Service / backend | Expected Result |
|---|---|
| BMaaS / VAST | Host mounts its tenant share; `nc -vz <other-tenant-vip> 2049` times out |
| BMaaS / NetApp | Host connects to its assigned block endpoint; the other tenant's endpoint is unreachable |
| BMaaS / Pure | Host mounts its data VIP; other tenant's VIP is unreachable |
| CaaS / VAST | PVC binds and I/O succeeds; direct NFS from a pod to the other VIP times out |
| CaaS / NetApp | PVC binds and I/O succeeds; other tenant's endpoint is unreachable |
| CaaS / Pure | PVC binds and I/O succeeds; other tenant's data VIP is unreachable |
| VMaaS / VAST | Guest NFS mount succeeds; the other tenant's VIP is unreachable from the guest |
| VMaaS / NetApp | Guest mount or block attach succeeds; the other tenant's endpoint is unreachable |
| VMaaS / Pure | Guest NFS mount succeeds; the other tenant's data VIP is unreachable |

#### TC-R1-02: Endpoint outside the reserved range is rejected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | medium | automated |

**Steps:** 1. Create a `StorageAccess` whose endpoint set contains `203.0.113.0/28`, outside every
configured `excludedIpv4Cidrs` range → 2. Repeat with an endpoint set inside the reserved range.

**Expected:** Step 1 returns `INVALID_ARGUMENT` naming the endpoint CIDR; no resource is stored and
no fabric job starts. Step 2 returns the created resource.

### R2: Data-path isolation

#### TC-R2-01: Two tenants with identical CIDRs stay isolated

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-2 | critical | automated |

**Steps:** 1. Give tenant A and tenant B VirtualNetworks and Subnets with the same CIDR
`10.200.0.0/20` → 2. Register a distinct endpoint per tenant → 3. From A's workload, connect to
A's endpoint and then to B's endpoint → 4. Repeat from B's workload.

**Expected:** Each tenant connects to its own endpoint; the other tenant's endpoint does not
answer (timeout or reset). No route or policy grants the cross-tenant path.

#### TC-R2-02: Two tenants' disks on one shared worker stay isolated

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | manual |

##### Additional Preconditions

- Two ComputeInstances of different tenants scheduled on the same OpenShift worker, each with a
  managed block disk.

**Steps:** 1. From the worker, inspect the storage context of tenant A's disk session → 2. Attempt
to open a session from A's context to tenant B's endpoint → 3. Reattach A's disk to another worker
and repeat.

**Expected:** A's session reaches A's endpoint only; the attempt to B's endpoint does not answer
in A's context. After reattach, the new session uses A's context again. No shared host route
reaches either endpoint.

#### TC-R2-03: Revoking one tenant's access does not disturb another

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

**Steps:** 1. Start continuous I/O for tenants A and B → 2. Delete A's `StorageAccess` and then
tenant A → 3. Observe B's I/O and a new mount.

**Expected:** A's delete completes after its dependents are gone; B's existing session continues
without interruption and a new B mount succeeds. A's endpoints become unreachable.

#### TC-R2-04: A `StorageAccess` binding is immutable

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | medium | automated |

**Steps:** 1. Create a `StorageAccess` → 2. Attempt to change its endpoint set or ports → 3. Delete
and recreate it with the new assignment.

**Expected:** Step 2 returns `INVALID_ARGUMENT` or `FAILED_PRECONDITION` and the stored object is
unchanged. Step 3 succeeds, and replacing the binding does not modify the VirtualNetwork or Subnet.

#### TC-R2-05: One failing endpoint set does not block another

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1, IC-2 | high | automated |

##### Additional Preconditions

- One tenant with two endpoint sets from different backends.

**Steps:** 1. Leave set A pending or failing → 2. Create and use a workload backed by set B → 3.
Resolve set A.

**Expected:** Step 2 provisions and connects through B while A is not ready. A's condition reports
its own failure reason, and resolving A does not change B's path or interrupt its I/O.

### R3: Non-blocking onboarding

#### TC-R3-01: Unrelated workloads proceed while the path is not ready

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. Create a tenant and leave its `StorageAccess` not ready → 2. Create a ComputeInstance
whose boot disk uses an unaffected tier, and a bare-metal instance on its tenant network → 3. Create
a ComputeInstance whose disk uses an affected tier.

**Expected:** Steps 1 and 2 succeed. Step 3 returns `FAILED_PRECONDITION` with the fixed
storage-not-ready message. The tenant's `StorageReady` value is unchanged by the network state.

### R4: Management isolation

#### TC-R4-01: Tenant workload cannot reach the management endpoint

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | critical | automated |

**Steps:** 1. From a VM guest, a CaaS pod, and a BM host, attempt a TCP connection to the array
management address and port → 2. Repeat after adding a NATGateway and using ordinary egress.

**Expected:** Every attempt times out or is refused. No tenant path, including egress, reaches the
management address.

#### TC-R4-02: Shared management endpoint operations stay tenant-scoped

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | high | automated |

**Steps:** 1. Use one shared management endpoint for tenants A and B → 2. Create and delete A's
volumes through OSAC → 3. Attempt an operation on B's volume with A's request.

**Expected:** A's operations affect only A's storage. The cross-tenant attempt is rejected and B's
volume is unchanged.

### R5: Readiness reporting

#### TC-R5-01: Network readiness is distinct from storage setup

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. Complete storage onboarding but leave one endpoint set not ready → 2. Read the Tenant
status and the CLI output administrators already use for storage readiness.

**Expected:** `StorageReady` is `True` while `StorageNetworkReady` is `False` with a network
reason. The message distinguishes the network cause from storage setup and names no other tenant.

#### TC-R5-02: Storage-dependent create is gated while not ready

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

**Steps:** 1. With the access not ready, create a `Volume`, a ComputeInstance whose disk uses an
affected tier, and a CaaS PVC → 2. Complete the path and retry.

**Expected:** Step 1 returns `FAILED_PRECONDITION` with the fixed storage-not-ready message for the
`Volume` and the ComputeInstance; the PVC stays `Pending` and its event records the same message.
Step 2 succeeds.

### R6: No known bottleneck

#### TC-R6-01: Storage path uses no NATGateway or ExternalIP

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | medium | manual |

**Steps:** 1. Trace a tenant data connection on the deployed fabric → 2. Confirm the tenant
`NATGateway`'s address never appears at the array.

**Expected:** The array observes the workload's tenant address (BM/worker) or the tenant storage
context (managed disk), never the NAT address. The path has no shared NAT hop.

## Requirement Coverage Gaps

- **R7 (documentation)**: satisfied by installation, tenant, and fabric-manager guide updates, not
  system behavior. No test case.
- **R2 return path for overlapping clients**: covered by TC-R2-01 and TC-R2-02 only when the
  fabric and array return traffic in the arriving segment; see design Open Question 2 and the
  vendor confirmation it requires.
- **NetApp rows in TC-R1-01**: the current NetApp profile is CSP-managed VMaaS only, with CaaS and
  BMaaS consumption planned. Those rows are dependencies of R1, not evidence that support exists
  today.
- **Endpoint assignment source (IC-1)**: the tests assume Storage supplies the tenant/backend
  assignment through an existing interface. Design Open Question 3 must be answered before
  TC-R1-01, TC-R2-01, and TC-R2-05 can be automated against a stable contract.
