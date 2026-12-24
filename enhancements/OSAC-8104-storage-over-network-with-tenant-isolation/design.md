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

OSAC binds each tenant's assigned storage data endpoints to its VirtualNetworks through a private
Fulfillment resource, exposing only those reachable, scoped by tenant, VirtualNetwork and endpoint set
rather than source address. The array returns each connection natively on the storage VLAN and gateway
its request arrived through, including with overlapping client addresses, without storage translation
or ordinary-egress fallback; an unqualified backend profile is not enabled for isolated storage. Array
management stays provider-only, and a managed VM disk's host-initiated session stays in its
attachment's context. See [PRD](prd.md); `[PRD: Rn]` uses the list in [testplan.md](testplan.md).

## High-Level Design

The tenant keeps its attachment and `VirtualNetwork`/`Subnet` addresses; a provider-owned storage
segment holds its endpoints. `StorageAccess` is a private Fulfillment resource, a child of one
VirtualNetwork carrying one exclusive endpoint set and projected to a hub CR reconciled by the
networking controller. Networking reserves the handoff tag, storage subnet and gateway; Storage
configures the array to match. Both directions key on the routing domain, never the client address,
because tenant CIDRs overlap. The array returns traffic natively on the set's storage segment and
gateway, with no fallback to ordinary egress; reachability stops at assigned data addresses, without a
port allowlist, a tenant SecurityGroup dependency or a shared-egress route. Sets are never reused, and
array-side addresses are disjoint.

An internal storage-provider abstraction puts backend-specific array setup behind one interface, with
implementations for VAST tagged VIP pools and NetApp separate SVM routing contexts. It prepares
endpoints from the reserved handoff, reports the outcome to the `StorageAccess` controller and removes
only binding-owned state; the controller remains the sole status writer. The Fabric Manager owns the
switch path. Only backends and profiles that return traffic on the set's storage segment and gateway
qualify; Pure FlashBlade is initially unqualified for overlapping VirtualNetworks, leaving those PRD
combinations as a gap, and no non-overlapping address mode is added. VAST 5.4.1 loopback tests verified
NFSv4.1 and NVMe/TCP returns for overlapping client addresses on that build and datapath only;
physical CNode trunking and failover remain unqualified.

One interactive diagram, the [Netris worked example](osac-8107-storage-fabric.html), shows the native
storage VLAN path for a qualified backend.

### Definitions

- **Routing domain**: one VirtualNetwork's separate routing space (EVPN IP-VRF, Netris VPC).
- **Storage segment**: the L2 segment carrying one set's data addresses, tagged on the array trunk.
- **Endpoint set**: the data addresses one tenant may use for one backend; never management.
- **`StorageAccess`**: the private binding of one set to one VirtualNetwork; revocable alone.
- **Storage context**: the per-attachment scope of a host-initiated disk session, never a field here.
- **Assignment**: Storage's record of the set, tenant, VirtualNetwork and backend with a stable ID.

### Path Explanations

- **BMaaS.** A single tenant NIC; traffic leaves the Subnet through the routing domain that admits only
  that tenant's endpoints, and replies return in it. The host never calls management. [Locked: D4]
- **CaaS.** A trusted controller calls the array API for the tenant; the worker's CSI node plugin
  opens the data connection through its tenant VirtualNetwork. [Locked: D4, D9]
- **VMaaS, guest storage.** A guest NFS mount uses the VM's vNIC and VirtualNetwork; the Fabric
  Manager advertises the route into the VM-hosting cluster's domain over existing EVPN peering.
  [Locked: D1]
- **VMaaS, virtual disk.** The shared worker's initiator opens the DataVolume connection and KubeVirt
  presents a virtual disk; it must reach only that tenant's endpoints even on a shared worker. The
  node-side primitive stays open. [Locked: D1] [Clarify: R1.Q4]
- **Management API.** Authorized OSAC automation reaches the API on a provider-only path within the
  tenant's scope; a shared endpoint is allowed, tenant reachability is not. [Locked: D4, D9]

### Roles and Handoff

- **Cloud Infrastructure Admin** reserves storage space in provider IPAM, lists it in
  `global.networking.excludedIpv4Cidrs`, supplies each backend's data uplinks and pools, and scopes
  management reachability to provider components.
- **Cloud Provider Admin** registers backends and tiers and prepares tenant endpoints.
- **OSAC Storage team** supplies each assignment (tenant, VirtualNetwork, backend, set, stable ID),
  configures the array from the reserved handoff, and runs provider-side management operations.
- **OSAC Networking team** owns the handoff and `StorageAccess`; its controller reconciles, reports
  readiness and revokes.
- **Tenant Admin** uses ordinary VirtualNetworks and configures no storage routes.

The storage-setup flow ensures the binding: a managed request through its provisioning or CSI path,
and direct NFS through Storage's assignment workflow, so a tenant mount only needs the route to exist.

### Guard Rails

1. Canonical addresses inside the set's reserved subnet and an `excludedIpv4Cidrs` range only; that setting excludes, not allocates.
2. One set per binding and never bound twice; array-side prefixes and addresses never overlap, even within a tenant.
3. Scope is tenant, VirtualNetwork and set identity, never source CIDR alone; traffic returns on the set's segment and gateway, and only a qualified backend is enabled.
4. Reachability stops at assigned data addresses; no tenant path reaches management, including egress.
5. Shared tenant egress has no route to storage and providers must not add one.
6. The binding is immutable; replacing a set recreates it only, never the VirtualNetwork or a NIC.
7. One set's failure or revocation changes no other set's path or connection.
8. Only the selected binding's readiness gates provisioning; disk sessions use the attachment context.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · Storage assignment contract | Relied on, not added here. Must supply tenant, VirtualNetwork, backend, the exact data endpoints and a stable identity. It stays the only assignment source; the binding records the network effect. | Storage team and Cloud Provider Admin only. |
| IC-2 · Private `StorageAccess` binding, projected hub CR, `apply_storage_access` / `delete_storage_access`, `storage_isolation` | Added. One binding per VirtualNetwork and set; the networking controller owns CR status, feedback reports it, Fulfillment persists it; NetworkClass derives the capability. | Operator dispatches; Cloud Infrastructure Admin configures the manager. |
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

Each active set uses one handoff tag on the applicable data uplinks, a reserved subnet and gateway, and
its data addresses, held until both sides confirm cleanup. Usable configured tags are the first limit
(802.1Q allows 4094 IDs; real pools can be smaller), then provider IPAM and array endpoint capacity.
Growth follows VirtualNetworks and sets, not disks. [Locked: D7]

## Upgrade and Compatibility

This adds one private resource, its tasks and one capability; no field changes meaning. The manager
registers `storage_isolation` in the fixed capability list, and NetworkClass records derived
`status.storageIsolation`. A resolved NetworkClass cannot gain a capability in place: follow the
accepted drain-and-replace procedure and install the updated registration before the new class
resolves, or callers see `FAILED_PRECONDITION`. Disabled provider networking runs no new job or gate,
and there is no phase-1 tenant migration. [Locked: D8] [D16]

## Deployment

The reserved range reuses `global.networking.excludedIpv4Cidrs`; the new operator-supplied values
(per-backend array data uplinks, allowed tag range, storage address pools) are non-secret Fabric
Manager settings delivered through the existing manager channel, and tiers and templates are
unchanged. Prerequisites and verification are in the installation, tenant and fabric-manager guides.
[PRD: R7]

## Implementation

- **New:** the private `StorageAccess` API, its reconciler and validation; the projected hub CR with
  tenant and owner-reference annotations; `storage_isolation` with both fabric tasks in
  `networktask`, the AAP role and contract text; the internal storage-provider abstraction with VAST and
  NetApp implementations; the per-binding readiness gate; the storage-context plumbing consumed by the
  active CSI path.
- **Changed:** NetworkClass capability derivation and gates; manager registration and settings;
  `osac-operator` vendor provisioners for NetApp and Pure, which R1 requires and the registry does
  not implement yet. Fabric tasks carry the reserved handoff and own state by binding ID.

### Fabric task contract

Both tasks use the accepted manager envelope, with the private binding as `resource.id`. They receive
the tenant and VirtualNetwork, backend, assigned data addresses and the reserved tag, subnet and
gateway; array uplinks come from the manager's settings. The input is stored once and reused.

| Task | Must do |
|---|---|
| `apply_storage_access` | Configure the reserved segment on every eligible array data uplink and advertise the assigned addresses only in the selected routing domain, leaving management and ordinary egress untouched. A rerun for the same ID completes partial work without allocating again; success means fabric configuration is applied, not that tenant I/O was observed. |
| `delete_storage_access` | Remove only fabric state owned by that ID, including partial state; already absent is success and incomplete cleanup retries. Array-side reservations stay until Storage confirms cleanup. Neither task adds a typed output beyond the manager's existing success or `osac_error`. |

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Manager lacks `storage_isolation` | Binding not ready; provisioning waits | Drain, replace the NetworkClass, install a capable manager | `FAILED_PRECONDITION` naming the capability |
| Task fails retryably | Retries with the existing backoff; condition pending | Automatic | Provisioning waits, retryable reason |
| Binding deleted with tracked dependents | Accepted, reports `Deleting`, blocks new references, keeps the path | None; cleanup completes automatically | Pending delete; untracked mounts may lose access |
| Wrong return path with overlapping clients | Connection is accepted, replies are dropped | Fix that segment's array return routing; do not fall back to ordinary egress | I/O timeout on one tenant only |

### Gotchas

- `excludedIpv4Cidrs` programs no DHCP or routes, ignores Cluster pod/service CIDRs, and a storage range
  cannot be a tenant `Subnet`, which must sit inside its VirtualNetwork CIDR.
- A VirtualNetwork created after Storage assigned its set gets its own binding then; sets are not
  pre-bound.
- A CaaS worker that is itself a VM uses its tenant vNIC for PVC data and the host path for its disk.
- Direct NFS mounts are invisible to the dependency guard, so revoking a binding stops them.
- A VirtualNetwork delete is gated by its workloads; Fulfillment then deletes its `StorageAccess`
  children and waits before removing the routing domain.
- VMaaS keeps creating DataVolumes; do not gate on a Volume field the native CSI path never reads.

## Validation Strategy

Unit: intent and assignment validation (canonical, reserved, disjoint and unbound-before sets, one
source), capability derivation, readiness projection, gate selection. Component integration: apply,
attest and remove a binding, a VirtualNetwork created afterwards, drain, revoke and parent-delete
ordering, and the task contract by stable ID. Contract: task input/result goldens, AAP role, wire
compatibility. E2E on real backends: the nine combinations and coexistence, overlapping CIDRs and
identical client addresses across tenants and within one tenant with native storage-VLAN returns
before and after failover, ordinary egress denial, routed guest reachability, shared-worker disk
sessions, management denial and gating. Qualification requires a supported return path; current VAST,
NetApp and Pure coverage is recorded in [testplan.md](testplan.md). The Storage assignment interface
and native CSI gate point need Storage confirmation. [PRD: R1, R2, R4, R5]

## Alternatives

- **Phase-1 NAT path.** A shared NAT address per VirtualNetwork cannot isolate tenants at the network
  level, and software NAT caps throughput and flows and forbids jumbo frames, RDMA and pre-4.1 NFS.
  Rejected. [PRD: R2]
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
