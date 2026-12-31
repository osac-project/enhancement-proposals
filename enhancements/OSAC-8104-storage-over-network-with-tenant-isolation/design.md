---
title: storage-over-network-with-tenant-isolation
authors:
  - yonibettan@redhat.com
creation-date: 2026-12-14
last-updated: 2026-12-31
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

OSAC separates provider-prepared storage endpoints from their tenant attachment. A private Fulfillment
`StorageEndpointSet` lets the Cloud Provider Admin supply a backend, exact storage subnet and VIPs;
Networking reserves that segment and allocates its array-facing VLAN and gateway. A Tenant Admin then
requests a `StorageAttachment` to connect the prepared set to one VirtualNetwork. The array returns each
connection natively on the storage VLAN and gateway its request arrived through, including with
overlapping client addresses, without translation or ordinary-egress fallback; only qualified backend
profiles are enabled. Array management stays provider-only, and a managed VM disk's host-initiated
session stays in its attachment's context. See [PRD](prd.md); `[PRD: Rn]` uses the list in
[testplan.md](testplan.md).

## High-Level Design

The tenant keeps its `VirtualNetwork`/`Subnet` addresses; a provider-owned storage subnet holds each
endpoint set's exact addresses. Private Fulfillment `StorageEndpointSet` and `StorageAttachment`
resources project to hub CRs; Networking controllers alone reconcile them and write status. The Cloud
Provider Admin creates an unassigned set with backend, supplied subnet and exact VIPs, no tenant or
VirtualNetwork; Networking allocates a free array-facing VLAN and gateway and exposes no tenant path.
The provider configures the array from that handoff and makes the set available separately. The provider
prepares sets in advance; runtime disk and share creation reuses an existing set rather than allocating
a new set, VLAN, gateway or VIP. The Tenant Admin attaches an authorized set to one working
VirtualNetwork; Networking uses its existing routing domain, reaches only assigned VIPs and returns
traffic natively on the set's segment and gateway without ordinary-egress fallback, a port allowlist,
SecurityGroup dependency or shared-egress route. A set has at most one attachment at a time; a
`Deleting` attachment keeps the set claimed until fabric cleanup completes. Array-side addresses are
disjoint.

An internal storage-provider abstraction puts backend array preparation behind one interface, with VAST
tagged VIP pools and NetApp separate SVM routing contexts. The provider uses the allocated VLAN and
gateway and confirms array readiness separately; neither Networking CR's status represents array
readiness. The Fabric Manager owns switch mechanics; the shared contract fixes handoff, isolation and
cleanup. Networking owns fabric reachability but does not configure the array or a worker's storage
context; Storage configures the array and binds managed disk sessions to the selected attachment's
isolated worker context. Only backends returning traffic natively on the set's segment and gateway
qualify: VAST has scoped loopback CSI evidence, NetApp is documented and Storage-confirmed, and Pure
qualification remains open; details and lab boundaries are in [testplan.md](testplan.md).

One interactive diagram, the [Netris worked example](osac-8107-storage-fabric.html), shows the native
storage VLAN path for a qualified backend.

### Definitions

- **Routing domain**: one VirtualNetwork's separate routing space (EVPN IP-VRF, Netris VPC).
- **Storage segment**: the L2 segment carrying one set's data addresses, tagged on the array trunk.
- **Endpoint set**: one backend's supplied storage subnet and exact data addresses; no tenant or VirtualNetwork; never management.
- **`StorageEndpointSet`**: provider-owned Networking resource reserving a set's VLAN and gateway; no tenant access.
- **`StorageAttachment`**: tenant-requested Networking resource connecting one authorized set to one VirtualNetwork's existing routing domain; revocable alone.
- **Storage context**: the per-attachment scope of a host-initiated disk session, never a field here.
- **Entitlement**: Storage's or the provider's decision that a tenant may attach a set to a VirtualNetwork, with a stable identity.

### Path Explanations

- **BMaaS.** One tenant NIC; traffic leaves the Subnet through the routing domain admitting only attached
  endpoints, and replies return there. No management. [Locked: D4]
- **CaaS.** A trusted hub CSI controller calls the array API on the provider network for the tenant;
  the worker's CSI node plugin opens the data connection through its tenant VirtualNetwork.
  [Locked: D4, D9]
- **VMaaS, guest storage.** A guest NFS mount uses the VM's vNIC and VirtualNetwork; the Fabric
  Manager advertises the route into the VM-hosting cluster's domain over existing EVPN peering.
  [Locked: D1]
- **VMaaS, virtual disk.** The shared worker's initiator opens the DataVolume connection and KubeVirt
  presents a virtual disk to the guest; the guest VirtualNetwork does not carry this traffic. Networking
  supplies fabric reachability, and Storage/CSI binds the session to the selected attachment's isolated
  worker context. Attachment selection, worker-context provisioning/readiness and session cleanup stay
  open. [Locked: D1] [Clarify: R1.Q4]
- **Management API.** Authorized OSAC automation reaches the API on a provider-only path within tenant
  scope; a shared endpoint is allowed, tenant reachability is not. [Locked: D4, D9]

### Roles and Handoff

- **Cloud Infrastructure Admin** reserves storage space in provider IPAM, lists it in
  `global.networking.excludedIpv4Cidrs`, supplies backend data uplinks and tag ranges, scopes
  provider management, and makes the array management API reachable only from the hub's provider
  network (its default VLAN or provisioning network), never from tenant networks.
- **Cloud Provider Admin** registers backends/tiers, creates unassigned `StorageEndpointSet`s with exact
  subnet and VIPs in advance, configures/verifies the array from allocated VLAN/gateway, and makes each
  set available. Runtime disk or share creation reuses a set; it does not allocate another set, VLAN,
  gateway or VIP.
- **OSAC Storage team** owns entitlement, stable assignment identity, provider management, array
  configuration and managed-disk session binding to the selected attachment's isolated worker context;
  worker-context readiness and session cleanup remain open.
- **OSAC Networking team** owns both CRs and handoff; controllers reserve VLAN/gateway, reconcile fabric
  reachability, report network readiness and revoke attachments. Networking does not configure the
  array or a worker's storage context.
- **Tenant Admin** uses VirtualNetworks, requests `StorageAttachment` for a working VN and eligible set;
  no VLAN, gateway or route configuration.

The provider prepares and exposes sets in advance; the tenant claims an authorized set for a working VN.
Entitlement is enforced before attachment, and the tenant guide explains the workflow.

### Guard Rails

1. Canonical CIDR/VIPs; the provider supplies a storage-only subnet containing only the set's listed data VIPs and gateway, accepted unchanged; VIPs are inside it and not its gateway; `excludedIpv4Cidrs` excludes tenant allocation, not a storage allowlist.
2. Array-side prefixes/addresses of active sets never overlap, even within a tenant; validation and reservation are atomic. A set has at most one attachment at a time; a `Deleting` attachment keeps it claimed until fabric cleanup finishes and the attachment is gone.
3. Scope is tenant, VirtualNetwork and attachment identity, never source CIDR alone; traffic returns on the set's segment and gateway, and only a qualified backend is enabled.
4. Reachability stops at assigned data addresses; no tenant path reaches management, including egress.
5. Shared tenant egress has no route to isolated storage ranges; the provider installation keeps phase-1 NAT-to-storage routing away from them.
6. Attachment immutable; replacing it recreates it only, never the VirtualNetwork or NIC; a set cannot be deleted while attached.
7. One set's or attachment's failure or revocation changes no other path or connection.
8. Only the selected attachment's readiness gates provisioning; Storage/CSI binds disk sessions to the
   attachment's isolated worker context, not the guest VirtualNetwork or ordinary egress.
9. Deletion wins over in-flight apply; detach preserves set VLAN/gateway; set delete releases them after attachment cleanup.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · Endpoint entitlement | Relied on, not added here. Identifies which prepared sets a tenant may attach to which VirtualNetwork with a stable identity; Storage or the provider decides, and Fulfillment enforces it before attachment creation. | Storage/provider admins; Fulfillment. |
| IC-2 · Private `StorageEndpointSet` and `StorageAttachment`, projected hub CRs, `prepare_storage_endpoint_set` / `release_storage_endpoint_set`, `apply_storage_attachment` / `delete_storage_attachment`, `storage_isolation` | Added. A set has at most one attachment; a `Deleting` attachment keeps it claimed until fabric cleanup completes; only Networking controllers reconcile and report status; Fulfillment persists and projects; NetworkClass derives the capability. | Operator dispatches; Cloud Infrastructure Admin configures the manager. |
| IC-3 · Endpoint validation | Changed; rejects non-canonical CIDR/VIPs, VIP outside subnet or at gateway, overlapping active sets, or unauthorized attachment before fabric work. Set creation has no tenant/VN; manager allocates VLAN/gateway for supplied CIDR, never another. `excludedIpv4Cidrs` excludes tenant allocation, not a storage allowlist; the provider supplies a storage-only subnet containing only listed data VIPs and gateway. | Provider/Fulfillment admission. |
| IC-4 · Readiness and provisioning gate | Added. Provisioning waits while the exact selected `StorageAttachment` status for its tier, backend and VirtualNetwork is not ready; a PVC may stay pending. Existing storage-setup conditions remain unchanged; no tenant-wide view. | Existing storage readers; tenant-safe reasons only. |
| IC-5 · Data-session binding for managed disks | Changed; Storage/CSI binds a managed-disk session to the selected attachment's isolated worker context; Networking supplies the fabric path and does not create the worker context. Selection/handoff, worker-context readiness and session cleanup remain open. | Internal; `osac.backend`/`osac.protocol` routing unchanged. |

```yaml
# Illustrative StorageEndpointSet (IC-2): provider-prepared and unassigned.
# Networking allocates its VLAN and gateway; array readiness is separate.
apiVersion: osac.openshift.io/v1alpha1
kind: StorageEndpointSet
metadata:
  name: vast-set-a
spec:
  backend: vast-array-1
  ipv4Cidr: 192.0.2.0/27
  endpoints:
    - address: 192.0.2.10
    - address: 192.0.2.11
status:
  allocatedVlan: 301
  gateway: 192.0.2.1
---
# Illustrative StorageAttachment (IC-2): tenant-scoped claim of one prepared
# set for one VirtualNetwork. The owner-reference is the VirtualNetwork API
# ID, not a Kubernetes garbage-collection owner. Spec is immutable.
apiVersion: osac.openshift.io/v1alpha1
kind: StorageAttachment
metadata:
  name: vn-x-vast-set-a
  annotations:
    osac.openshift.io/tenant: tenant-x
    osac.openshift.io/owner-reference: vn-x-id
spec:
  virtualNetwork: vn-x-id
  endpointSet: vast-set-a
status:
  conditions:
    - type: Ready
      status: "True"
      reason: Ready
      message: Network path connected
```

## Observability

`StorageEndpointSet` status reports allocated VLAN and gateway. Both resources' conditions (`Ready`;
`Pending`, `Unsupported`, `Failed`, `Deleting`), network-task `status.jobs` and warnings are
admin-visible; management-cluster Tenant and private Tenant API show the provider-admin summary. Neither
`Ready` means array configuration or observed I/O. Tenant-facing status names a safe reason on the
workload, volume or PVC event, with no fabric IDs or other tenants' state. `StorageReady`,
`StorageBackendReady` and `ClusterStorageReady` keep their meaning, not the attachment signal. No new
Prometheus metrics are added.

## Security

OSAC-8104 requires tenant isolation **at the network level**; tenants may share client addresses, and
an array rule keyed on address or credentials cannot separate them once both reach an endpoint. Array
authorization protects data but cannot restore a missing network boundary. Storage or the provider
decides which set a tenant may attach to a VirtualNetwork; Fulfillment enforces entitlement before
attachment, then Networking limits reachability and shared egress. The provider admin makes the array
management API reachable only from the hub's provider network (its default VLAN or provisioning
network), never from tenant networks or ordinary egress; CSI controllers run on the hub network and
worker node plugins use only data endpoints. Storage ensures assigned data endpoints serve only the
intended tenant. [Locked: D4, D9]

## Scale

Each active endpoint set reserves one handoff tag on the applicable data uplinks, a storage subnet and
gateway, and its data addresses; an attachment adds no VLAN. Reservations live until the set is deleted
and network cleanup completes. Usable configured tags are the first limit (802.1Q allows 4094 IDs; real
pools can be smaller), then provider IPAM and array endpoint capacity. Growth follows endpoint sets and
attachments, not disks. [Locked: D7]

## Upgrade and Compatibility

This adds two private resources, their tasks and one capability; no field changes meaning. The manager
registers `storage_isolation` in the fixed capability list, and NetworkClass records derived
`status.storageIsolation`. A resolved NetworkClass cannot gain a capability in place: follow the
accepted drain-and-replace procedure and install the updated registration before the new class
resolves, or callers see `FAILED_PRECONDITION`. Disabled provider networking runs no new job or gate,
and there is no phase-1 tenant migration. [Locked: D8] [D16]

## Deployment

The storage address space reuses `global.networking.excludedIpv4Cidrs`, which keeps tenant
VirtualNetworks out of it and does not allocate subnets; no pool API or VirtualNetwork flag is added.
It is not a storage allowlist: the provider admin supplies a storage-only subnet containing only the
listed data VIPs and gateway (no management or replication interfaces), keeps isolated storage ranges
out of ordinary tenant egress, and makes the array management API reachable only from the hub's
provider network. Phase-1 NAT-to-storage routing does not apply to isolated storage ranges. Non-secret
Fabric Manager settings for array data uplinks and allowed tag ranges use the existing manager channel,
and tiers and templates are unchanged. Prerequisites and verification are in the installation, tenant
and fabric-manager guides. [PRD: R7]

## Implementation

- **New:** the private `StorageEndpointSet` and `StorageAttachment` APIs, reconcilers and validation;
  projected hub CRs with tenant and owner-reference annotations on the attachment; `storage_isolation`
  with four fabric tasks in `networktask`, the AAP role and contract text; the internal
  storage-provider abstraction with VAST and NetApp implementations; the per-attachment readiness gate;
  the storage-context plumbing consumed by the active CSI path.
- **Changed:** NetworkClass capability derivation and gates; manager registration and settings;
  `osac-operator` vendor provisioners for NetApp and Pure, which R1 requires and the registry does
  not implement yet. Fabric tasks carry the set handoff or attachment ID and own state by stable ID.

### Fabric task contract

All tasks use the accepted manager envelope; set tasks key by `StorageEndpointSet` ID and attachment
tasks by `StorageAttachment` ID. Prepare receives backend, supplied subnet and exact VIPs, with no
tenant or VirtualNetwork, and returns the allocated VLAN and gateway for set status. Attachment
receives the set ID, stored handoff, tenant, VirtualNetwork and VIPs; array uplinks and settings come
from the manager. Input is stored once and reused.

| Task | Must do |
|---|---|
| `prepare_storage_endpoint_set` | Reserve a free array-facing VLAN and gateway for the supplied subnet, record and return them by set ID; reruns reuse them and never choose another CIDR. No array setup or tenant path; gateway may activate on attach. |
| `release_storage_endpoint_set` | Remove only state owned by that set ID and release its VLAN/gateway after attachment cleanup; absent succeeds, failures retry. Provider array cleanup is separate. |
| `apply_storage_attachment` | Connect the set to the VirtualNetwork's existing routing domain and configure its gateway and both paths to the exact VIPs on every eligible data uplink; leave management and ordinary egress untouched. Rerun completes partial work without reallocating or restoring deleted state; success means configured, not I/O observed. |
| `delete_storage_attachment` | After deletion is accepted, stop applies and wait until outstanding work cannot change the fabric; remove only attachment paths and disconnect the gateway, keeping set reservation and claim until cleanup completes. Absent succeeds; failures retry; no late apply restores the path. |

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Manager lacks `storage_isolation` | Set or attachment not ready; provisioning waits | Drain, replace the NetworkClass, install a capable manager | `FAILED_PRECONDITION` naming the capability |
| Task fails retryably | Retries with the existing backoff; condition pending | Automatic | Provisioning waits, retryable reason |
| Attachment deleted with tracked dependents | Accepted, reports `Deleting`, blocks new references, keeps the path | None; cleanup completes automatically | Pending delete; untracked mounts may lose access |
| Set delete while attachment exists or detaches | Rejected until attachment cleanup completes | Finish attachment deletion, then delete set | Delete rejected |
| Wrong return path with overlapping clients | Connection is accepted, replies are dropped | Fix that segment's array return routing; do not fall back to ordinary egress | I/O timeout on one tenant only |

### Gotchas

- `excludedIpv4Cidrs` excludes tenant ranges without DHCP, routes or subnet allocation; a storage range
  cannot be a tenant `Subnet`, which must sit inside its VirtualNetwork.
- A new VirtualNetwork gets no storage access; its tenant claims a prepared endpoint set, and a direct
  mount does not trigger setup. VirtualNetwork deletion waits for attachment cleanup and leaves the set.
- A CaaS worker that is itself a VM uses its tenant vNIC for PVC data and the host path for its disk.
- Direct NFS mounts are invisible to the dependency guard, so revoking an attachment stops them.
- VMaaS keeps creating DataVolumes; do not gate on a Volume field the native CSI path never reads.

## Validation Strategy

Unit: endpoint-set and attachment validation (canonical CIDR/VIPs, provider storage-range check, gateway
conflict, atomic overlap reservation and idempotent retries, entitlement and one attachment with the
`Deleting` claim held, delete winning over apply), capability derivation, readiness projection, gate
selection. Component
integration: prepare/release a set, attach/detach a path, VirtualNetwork delete ordering, drain, revoke,
and task contract by stable ID. Contract: task input/result goldens, AAP role, wire compatibility. E2E
on real backends: nine combinations and coexistence, overlapping CIDRs and identical client addresses
across and within tenants with native storage-VLAN returns before and after failover, ordinary egress
denial, routed guest reachability, shared-worker disk sessions, management denial and gating.
Qualification requires a supported return path; current VAST lab evidence and NetApp/Pure status are in
[testplan.md](testplan.md), and the loopback CSI fixture does not replace deployed OSAC validation.
Endpoint entitlement, exact attachment selection/handoff, provisioning gate, native CSI point,
worker-context lifecycle and live migration remain open. [PRD: R1, R2, R4, R5]

## Alternatives

- **Phase-1 NAT path.** A shared NAT address per VirtualNetwork cannot isolate tenants at the network
  level, and software NAT caps throughput and flows and forbids jumbo frames, RDMA and pre-4.1 NFS.
  Rejected. [PRD: R2]
- **Peer tenant VirtualNetworks to a shared storage VPC, or a per-tenant second NIC.** Overlapping
  CIDRs would merge into one reachable set, and BMaaS multi-NIC is out of scope. Rejected. [D5]
- **A second entitlement source or array exports only.** A parallel claim source or new
  `VirtualNetwork` fields would compete with IC-1, and array rules alone leave the path shared, which
  the PRD rejects. Rejected. [Locked: D1, D4]

## Tech debt management

None.

## Open questions

- **Attachment selection/handoff (IC-5):** how Fulfillment selects and carries the exact authorized `StorageAttachment` to the worker CSI node.
- **Worker storage-context lifecycle:** how OSAC provisions/verifies the context and retires sessions
  left after unstage; Storage/CSI owns this, not Networking.
- **Live migration:** how the destination worker gets the tenant storage context before migration;
  reattach does not cover it.

---

## Provenance

Authored: draft @ design 0.14.0 - 70405a6, workspace main @ 0f8cf13cd
Final: respond @ design 0.14.0 - 70405a6, workspace caas-agentless-smoke @ 6b437be70

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.14.0","ai_workflows":"70405a6","source_repo":"6b437be70","source_repo_branch":"caas-agentless-smoke","commits_behind_main":0,"commits_ahead_main":342,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
