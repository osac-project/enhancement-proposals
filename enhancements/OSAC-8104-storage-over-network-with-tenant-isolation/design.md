---
title: storage-over-network-with-tenant-isolation
authors:
  - yonibettan@redhat.com
creation-date: 2026-12-14
last-updated: 2026-12-24
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8107
  - https://redhat.atlassian.net/browse/OSAC-8104
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-5073-storage-networking"
  - "/enhancements/OSAC-2872-storage-control-plane"
  - "/enhancements/OSAC-1433-unified-networking"
  - "/enhancements/OSAC-1433-network-manager-integration-contract-networking"
---

# Storage over network with tenant isolation

OSAC binds assigned storage endpoints to VirtualNetworks through private Fulfillment `StorageAccess`,
with per-VirtualNetwork 1:1 translation on a dedicated storage path. Array management stays
provider-only; a managed disk's host session stays in its attachment context. See [PRD](prd.md);
`[PRD: Rn]` uses [testplan.md](testplan.md).

## High-Level Design

Tenants keep their addresses; a provider-owned segment holds each set's endpoints. A private
Fulfillment `StorageAccess`, child of one VirtualNetwork, binds one exclusive set and projects to a hub
CR. Networking reserves its tag, subnet, gateway and translated client prefix; Storage configures the
array and routes translated clients through the storage gateway. Proposed SoftGate maps each
`(tenant VRF, source IP)` 1:1 to a distinct array-facing address, preserving ports, and restores it
into that VRF on return. Only assigned VIPs are reachable; ordinary egress and management stay off the
path. Sets are never reused; active addresses are disjoint.

The [Netris worked example](osac-8107-storage-fabric.html) shows all views with the proposed
SoftGate/storage-VRF path; support remains unconfirmed.

### Definitions

- **Routing domain**: one VirtualNetwork's separate routing space (EVPN IP-VRF, Netris VPC).
- **Storage segment**: the L2 segment carrying one binding's data addresses, gateway in the storage VRF.
- **Endpoint set**: one tenant's data addresses for one backend; never management.
- **Translated prefix**: a binding's unique array-facing client range, distinct per VirtualNetwork.
- **`StorageAccess`**: the private binding of one set to one VirtualNetwork; revocable alone.
- **Storage context**: the per-attachment scope of a host-initiated disk session, never a field here.
- **Assignment**: Storage's set, tenant, VirtualNetwork and backend record with a stable ID.

### Path Explanations

- **BMaaS.** A single tenant NIC; its domain admits only that tenant's VIPs and routes through SoftGate
  1:1 translation; replies reverse into it. No management. [Locked: D4]
- **CaaS.** A trusted controller calls the array API; the worker CSI plugin opens data through its
  tenant network and storage translation. [Locked: D4, D9]
- **VMaaS, guest storage.** Guest NFS uses the VM vNIC/VirtualNetwork through storage translation; the
  Fabric Manager advertises the route to VM-hosting clusters over EVPN. [Locked: D1]
- **VMaaS, virtual disk.** The worker initiator opens the DataVolume connection and KubeVirt presents
  a virtual disk; it must reach only that tenant's endpoints on a shared worker. Node-side primitive
  open. [Locked: D1] [Clarify: R1.Q4]
- **Management API.** Authorized automation reaches the API provider-only within the tenant's scope;
  shared endpoints allowed, tenant reachability not. [Locked: D4, D9]

### Roles and Handoff

- **Cloud Infrastructure Admin** reserves storage and translation pools in provider IPAM, deploys and
  cables SoftGate servers, sets `global.networking.excludedIpv4Cidrs`, supplies uplinks/pools and
  scopes provider management.
- **Cloud Provider Admin** registers backends and tiers and prepares tenant endpoints.
- **OSAC Storage team** supplies assignments, configures the array from the handoff, routes translated
  clients through the storage gateway, and runs provider-side management.
- **OSAC Networking team** owns handoff and `StorageAccess`; its controller allocates/revokes the
  handoff and prefix and reports readiness; the Fabric Manager installs routes/translations by binding
  ID.
- **Tenant Admin** uses ordinary VirtualNetworks and configures no storage routes.

Managed provisioning/CSI or Storage's direct-NFS assignment ensures the binding; a tenant mount only
needs the route.

### Guard Rails

1. Canonical addresses within the reserved subnet and an `excludedIpv4Cidrs` range only; that setting excludes, not allocates.
2. One set per binding, never bound twice; array prefixes, addresses and translated prefixes never overlap, even in one tenant.
3. Scope is tenant, VirtualNetwork and set identity, not source CIDR; translation uses that domain.
4. No tenant path reaches management, including egress; reachability stops at assigned data.
5. Egress and the storage VRF never route to each other; no many-to-one NAT or shared-route fallback; reverse translation is accepted only on the binding's storage path.
6. The binding is immutable; replacing a set recreates it only, never the VirtualNetwork or a NIC.
7. One set's failure or revocation changes no other set's path or connection.
8. Only the selected binding's readiness gates provisioning; disk sessions use the attachment context.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · Storage assignment contract | Relied on, not added here. Must supply tenant, VirtualNetwork, backend, the exact data endpoints and a stable identity. It stays the only assignment source; the binding records the network effect. | Storage team and Cloud Provider Admin only. |
| IC-2 · Private `StorageAccess` binding, projected hub CR, `apply_storage_access` / `delete_storage_access`, `storage_isolation` | Added. One binding per VirtualNetwork and set; networking reserves its translated prefix and the Fabric Manager programs SoftGate/storage VRF; the controller owns CR status, feedback reports it, Fulfillment persists it; NetworkClass derives capability. | Operator dispatches; Cloud Infrastructure Admin configures the manager. |
| IC-3 · Endpoint validation | Changed; a non-canonical address, one outside the set's reserved subnet and configured range, one equal to the set's gateway, or a set that reuses another active set's prefixes or addresses is rejected before any fabric job. Storage and Networking agree the subnet before the assignment is accepted. | Operator-controlled installation setting. |
| IC-4 · Readiness and provisioning gate | Added. The flow provisioning a managed resource waits while the stored status of the exact set selected for its tier, backend and VirtualNetwork is not ready; a PVC is admitted and may stay pending. Existing storage-setup conditions are unchanged and no tenant-wide view is added. | Existing storage readers; tenant-safe reasons only. |
| IC-5 · Data-session binding for managed disks | Changed; networking provides the tenant storage context and the active CSI node path uses it for the session. | Internal; `osac.backend`/`osac.protocol` routing unchanged. |

```yaml
# Illustrative StorageAccess (IC-2): one exclusive endpoint set bound to one
# VirtualNetwork. The owner-reference is the VirtualNetwork API ID, not a
# Kubernetes garbage-collection owner. Spec is immutable; changing the set is
# delete and recreate of this binding only.
apiVersion: osac.openshift.io/v1alpha1
kind: StorageAccess
metadata:
  name: tenant-a-vnet-prod-vast-set-1
  annotations:
    osac.openshift.io/tenant: tenant-a
    osac.openshift.io/owner-reference: vn-2f7c9a
spec:
  virtualNetwork: vn-2f7c9a
  endpointSet:
    backend: vast
    id: tenant-a-vast-set-1
    endpoints:
      - address: 192.0.2.10
      - address: 192.0.2.11
status:
  conditions:
    - type: Ready
      status: "True"
      reason: Ready
      message: Reachability established for the assigned endpoint set
```

## Observability

`StorageAccess` conditions (`Ready`; reasons `Pending`, `Unsupported`, `Failed`, `Deleting`),
network-task `status.jobs` and warning events are administrator-visible; the management-cluster Tenant
and private Tenant API show the summary to provider admins. Tenant-facing status names a safe reason on
the affected workload or volume, or a PVC provisioning event, with no fabric IDs or other tenants'
state. `StorageReady`, `StorageBackendReady` and `ClusterStorageReady` keep their meaning and are not
the binding signal. No new Prometheus metrics are added.

## Security

OSAC-8104 requires tenant isolation **at the network level**, so reachability is a boundary. Tenants
may share client addresses, and an array rule keyed on address or credentials cannot separate them
once both reach an endpoint. Array authorization can protect data, but it cannot restore a boundary the
network does not provide. Networking limits reachability and shared egress; Storage ensures an endpoint
serves only the intended tenant and that no tenant-reachable endpoint serves management; the provider
keeps management separate. Current VAST, Pure and NetApp profiles can keep a management credential and
endpoint on the target cluster; moving them to the trusted provider side where needed is a Storage-owned
dependency, not work this document claims is done. [Locked: D4, D9]

## Scale

Each active set holds one handoff tag on applicable data uplinks, a subnet and gateway, data addresses
and a translated prefix until both sides confirm cleanup. Usable tags (802.1Q: 4094 IDs; pools may be
smaller), then provider IPAM/translation capacity and array endpoint capacity bound growth, which
follows VirtualNetworks and sets, not disks. [Locked: D7]

## Upgrade and Compatibility

This adds one private resource, its tasks and one capability; no field changes meaning. The manager
registers `storage_isolation` in the fixed capability list, and NetworkClass records derived
`status.storageIsolation`. A resolved NetworkClass cannot gain a capability in place: follow the
accepted drain-and-replace procedure and install the updated registration before the new class
resolves, or callers see `FAILED_PRECONDITION`. Disabled provider networking runs no new job or gate,
and there is no phase-1 tenant migration. [Locked: D8] [D16]

## Deployment

`global.networking.excludedIpv4Cidrs` remains the reserved range. The Cloud Infrastructure Admin also
reserves the translation pool and deploys and cables SoftGate servers. Non-secret Fabric Manager
settings add array data uplinks, tag range, storage address and translation pools to the existing
manager channel; tiers and templates are unchanged. Proposed SoftGate storage VRF support is
unconfirmed; see [Validation Strategy](#validation-strategy). Guides cover prerequisites and
verification. [PRD: R7]

## Implementation

- **New:** the private `StorageAccess` API, its reconciler and validation; the projected hub CR with
  tenant and owner-reference annotations; `storage_isolation` with both fabric tasks in
  `networktask`, the AAP role and contract text; the per-binding readiness gate; the storage-context
  plumbing consumed by the active CSI path.
- **Changed:** NetworkClass capability derivation and gates; manager registration and settings;
  `osac-operator` vendor provisioners for NetApp and Pure, which R1 requires and the registry does
  not implement yet. Fabric tasks carry the reserved handoff and own state by binding ID.

### Fabric task contract

Both tasks use the accepted manager envelope, with the private binding as `resource.id`. Input:
tenant and VirtualNetwork, backend, assigned data addresses, reserved tag, subnet, gateway and
translated prefix; storage routing domain and array uplinks come from manager settings. Input is
stored once and reused.

| Task | Must do |
|---|---|
| `apply_storage_access` | Configure the reserved segment on eligible array data uplinks. In the dedicated storage VRF, admit only the binding's assigned VIPs from its tenant VRF and install SoftGate's scoped bidirectional 1:1 translations/routes; leave management and ordinary egress untouched. A rerun completes partial work without reallocating; Ready requires both directions configured, not observed I/O. |
| `delete_storage_access` | Remove only state owned by that ID, including partial mappings, routes and segment; already absent is success and incomplete cleanup retries. Array reservations stay until Storage confirms cleanup. Neither task adds typed output beyond existing success or `osac_error`. |

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Manager lacks `storage_isolation` | Binding not ready; provisioning waits | Drain, replace the NetworkClass, install a capable manager | `FAILED_PRECONDITION` naming the capability |
| Task fails retryably | Retries with the existing backoff; condition pending | Automatic | Provisioning waits, retryable reason |
| Binding deleted with tracked dependents | Accepted, reports `Deleting`, blocks new references, keeps the path | None; cleanup completes automatically | Pending delete; untracked mounts may lose access |
| Storage translation unavailable | Binding not ready; provisioning waits | Confirm and restore the dedicated storage VRF and SoftGate mappings | Retryable wait; no egress fallback |

### Gotchas

- `excludedIpv4Cidrs` programs no DHCP or routes, ignores Cluster pod/service CIDRs, and a storage range
  cannot be a tenant `Subnet`, which must sit inside its VirtualNetwork CIDR.
- Per-client 1:1 translation is scoped by binding and tenant VRF; duplicate clients never share an
  array-facing address or source-port pool.
- The array routes replies to the translated address through the storage gateway; it needs no
  per-VirtualNetwork routing table.
- A VirtualNetwork created after Storage assigned its set gets its own binding then; sets are not
  pre-bound.
- A CaaS worker that is itself a VM uses its tenant vNIC for PVC data and the host path for its disk.
- Direct NFS mounts are invisible to the dependency guard, so revoking a binding stops them.
- A VirtualNetwork delete is gated by its workloads; Fulfillment then deletes its `StorageAccess`
  children and waits before removing the routing domain.
- VMaaS keeps creating DataVolumes; do not gate on a Volume field the native CSI path never reads.

## Validation Strategy

Unit: intent, assignment and translation validation (canonical, reserved, disjoint and unbound-before
sets, distinct per-VirtualNetwork prefixes, one source), capability derivation, readiness projection,
gate selection. Component integration: apply, attest and remove a binding, a later VirtualNetwork,
drain, revoke and parent-delete ordering, task mappings/routes by stable ID. Contract: task input/result
goldens, AAP role, wire compatibility. E2E on real backends: nine combinations/coexistence, overlapping
CIDRs across and within tenants with distinct translated addresses, preserved ports and correct-VRF
returns before and after failover, egress and management denial, routed guest reachability,
shared-worker disk sessions and gating. Proposed SoftGate storage-side configuration is not yet
supported: Netris documents standard NAT's translated side in the System VPC. Confirm a dedicated
storage routing domain before implementation; no many-to-one PAT fallback. Lab validation then proves
isolation, protocol compatibility, throughput and failover. The Storage assignment interface and
native CSI gate point need Storage confirmation. [PRD: R1, R2, R4, R5] Cases are in
[testplan.md](testplan.md).

## Alternatives

- **Phase-1 shared NAT path.** Many-to-one NAT per VirtualNetwork cannot isolate tenants at network
  level, and software NAT caps throughput and flows and forbids jumbo frames, RDMA and pre-4.1 NFS.
  Rejected; proposed storage-only 1:1 translation preserves distinct client addresses and ports on a
  dedicated path. [PRD: R2]
- **Peer tenant VirtualNetworks to a shared storage VPC, or a per-tenant second NIC.** Overlapping
  CIDRs would merge into one reachable set, and BMaaS multi-NIC is out of scope. Rejected. [D5]
- **A second assignment source or array exports only.** A duplicate endpoint resource or new
  `VirtualNetwork` fields would compete with IC-1, and array rules alone leave the path shared, which
  the PRD rejects. Rejected. [Locked: D1, D4]

## Tech debt management

None.

## Open questions

---

## Provenance

Authored: draft @ design 0.14.0 - 70405a6, workspace main @ 0f8cf13cd
Final: respond @ design 0.14.0 - 70405a6, workspace feat/OSAC-8828 @ 7df4bf7c6

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.14.0","ai_workflows":"70405a6","source_repo":"7df4bf7c6","source_repo_branch":"feat/OSAC-8828","commits_behind_main":0,"commits_ahead_main":232,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
