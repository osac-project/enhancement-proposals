---
title: storage-over-network-with-tenant-isolation
authors:
  - yonibettan@redhat.com
creation-date: 2026-12-14
last-updated: 2026-12-14
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8107
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-5073-storage-networking"
  - "/enhancements/OSAC-2872-storage-control-plane"
  - "/enhancements/OSAC-1433-unified-networking"
  - "/enhancements/OSAC-1433-network-manager-integration-contract-networking"
---

# Storage over network with tenant isolation

OSAC binds each tenant's assigned storage data endpoints to that tenant's VirtualNetworks through a
networking resource, and the networking controller makes only those reachable. Endpoints sit outside
workload CIDRs, so tenant DHCP cannot issue them, and access is scoped by tenant identity, not source
address. Array management stays provider-only, and a managed VM disk keeps its host-initiated
connection in the attachment's tenant context. See [PRD](prd.md) for requirements.

## High-Level Design

The tenant keeps its existing attachment and `VirtualNetwork`/`Subnet` addresses. A provider-owned
storage segment holds the tenant's endpoints. A `StorageAccess` binds one tenant VirtualNetwork to
one assigned endpoint set; its networking controller establishes scoped forward and return
reachability, reports readiness, and revokes it independently. The path admits only the assigned
destinations and storage ports, cannot be bypassed through ordinary egress, and does not depend on
tenant SecurityGroups. Because tenant CIDRs may overlap, both directions are keyed on the
VirtualNetwork's routing domain, never on the client address. A tenant may have several endpoint
sets from one or more backends; each `StorageAccess` covers only its own set.

![Backend-agnostic view: provider-only management and the three tenant storage paths](osac-8107-storage-networking.png)

![VAST/Netris worked example on one fabric](osac-8107-storage-fabric.png)

Both diagrams show who opens each connection and where isolation is enforced. Interactive versions:
[networking](osac-8107-storage-networking.html) and [fabric](osac-8107-storage-fabric.html).

### Definitions

- **Storage endpoint set**: the data addresses and ports one tenant may connect to for one backend,
  assigned by Storage; not the array management address.
- **`StorageAccess`**: an internal networking resource binding one tenant VirtualNetwork to one
  endpoint set. Revocable without replacing the VirtualNetwork, its Subnets, or a workload NIC.
- **Storage context**: the tenant-scoped network context of a host-initiated disk session.

### Path Explanations

- **BMaaS.** The host uses its single tenant NIC. Traffic to an assigned endpoint leaves its Subnet
  through the VirtualNetwork's routing domain, which admits only that tenant's endpoints; replies
  return in the same domain. The host never calls the management API. [Locked: D3]
- **CaaS.** Managed volume creation is provider-side: a trusted controller calls the array API on
  the tenant's behalf. The worker's CSI node plugin opens the data connection through the worker's
  tenant VirtualNetwork; a pod mounting an existing NFS share directly needs no management call.
  CSP-managed native CSI and OSAC CSI both start at the worker. [Locked: D4, D9]
- **VMaaS.** A guest NFS mount uses the VM's existing vNIC and VirtualNetwork. VMaaS creates the
  disk's DataVolume, and the deployment uses native CSI or OSAC CSI; in both, the shared worker's
  initiator opens the connection and KubeVirt presents a virtual disk. That session runs in the
  attachment's storage context, so it reaches only the requesting tenant's endpoints even when
  another tenant's VM shares the worker. [Locked: D1, D4]
- **Management API.** Authorized OSAC automation and storage controllers reach the API over a
  provider-only network and act within the requesting tenant's scope. A shared management endpoint
  is allowed; tenant reachability is not. [Locked: D4, D9]

### Roles and Handoff

- **Cloud Infrastructure Admin** reserves the storage address space in provider IPAM, lists it in
  `global.networking.excludedIpv4Cidrs`, and provides management reachability only to authorized
  provider components.
- **Cloud Provider Admin** registers the storage backend and tiers through the existing workflow.
- **OSAC Storage team** prepares the endpoints and supplies each tenant/backend association, the
  allowed endpoint set, and an identity stable across retries and cleanup.
- **OSAC Networking team** owns the network handoff and the `StorageAccess` contract; its
  controller automates provisioning, readiness, and revocation through the Fabric Manager.
- **Tenant Admin** uses ordinary VirtualNetworks and Subnets and configures no storage routes.

OSAC reports storage-network readiness separately from storage setup, and only operations that need
the affected path wait. Deletion revokes access without disturbing other consumers, and cleanup
finishes before addresses or segments are reused.

### Guard Rails

1. An assigned endpoint CIDR must be canonical and inside a configured `excludedIpv4Cidrs` range.
2. Access is scoped by tenant, VirtualNetwork, and endpoint-set identity, never by source CIDR alone.
3. `StorageAccess` spec is immutable; changing the endpoint set is delete and recreate.
4. No tenant workload reaches a management endpoint, including through ordinary egress.
5. A host-initiated disk session uses its attachment's storage context with no shared-route fallback.
6. No storage path uses the VirtualNetwork's `NATGateway` or an `ExternalIP`/`ExternalIPAttachment`.
7. One endpoint set's failure or revocation changes no other set's path or existing connection.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · Storage endpoint-assignment contract (existing or planned Storage interface) | Relied on, not added here. Must expose the tenant/backend association, allowed endpoint CIDRs and ports, and a stable identity. No new Fulfillment resource duplicates it. | Storage team and Cloud Provider Admin only. |
| IC-2 · `StorageAccess` networking CRD, `apply_storage_access` / `delete_storage_access` tasks, `storageIsolation` capability | Added; one resource per VirtualNetwork and endpoint set, reconciled by its controller; NetworkClass records the derived capability. | Operator dispatches; Cloud Infrastructure Admin configures the manager. |
| IC-3 · `excludedIpv4Cidrs` validation for `StorageAccess` creates | Changed; an endpoint CIDR outside every configured range is `INVALID_ARGUMENT`. | Operator-controlled installation setting. |
| IC-4 · Tenant `StorageNetworkReady` condition and storage-dependent create gate | Added, distinct from `StorageReady`; a ComputeInstance whose disk uses an affected tier and a `Volume` create fail `FAILED_PRECONDITION` while that set is not ready, so a CaaS PVC stays Pending. | Same readers as existing storage readiness; no new tenant-wide view. |
| IC-5 · Data-session binding for managed disks | Changed; networking provides the tenant storage context and the active CSI node path uses it for the actual session. | Internal; `osac.backend`/`osac.protocol` routing unchanged. |

## Observability

`StorageAccess` conditions (`Ready`, reasons `Pending`, `Unsupported`, `Failed`, `Deleting`) and
their message are administrator-visible; the Tenant condition reuses that vocabulary with a
tenant-safe message. Where a resource already reports storage status, its network failure uses that
surface. Network-task `status.jobs` already exposes attempts and retry times, and warning events
name the rejected field or the missing capability.

## Security

Access is authorized by tenant, VirtualNetwork, and endpoint set, not address, so overlapping CIDRs
and address reuse cannot grant access. `StorageAccess` is internal, and the manager receives only
the assigned set. Management reachability is provider-only. The current VAST and Pure roles place a
management endpoint and token in the target cluster; the isolated model forbids that path, so
managed volume operations must run through trusted hub-side components. [Locked: D4, D9]

## Scale

Endpoint sets are per tenant and backend, so the object count is small. The first limits are the
array's per-tenant endpoint capacity (for example, VAST's roughly 2,000 VIPs across pools) and the
Fabric's routing-domain count. The design adds one path per VirtualNetwork and set, not per
workload. [Locked: D7]

## Upgrade and Compatibility

This adds one networking resource and one manager capability; no existing field changes meaning.
Deployments with provider networking enabled must upgrade the Fabric Manager to one declaring
`storageIsolation` before creating storage-dependent workloads; without it those creates fail
`FAILED_PRECONDITION`. Other workloads are unaffected, and there is no phase-1 migration. [Locked: D8]

## Deployment

The reserved range uses the existing `global.networking.excludedIpv4Cidrs`; no new required Helm
value is added. Per-cluster manager prerequisites and endpoint preparation are documented in the
installation guide, and tiers and templates are unchanged. [PRD: R7]

## Implementation

- **New:** `StorageAccess` CRD, its networking controller and validation, and `storageIsolation`
  with both fabric tasks in `networktask`, AAP role and contract text; Tenant
  `StorageNetworkReady` projection; the storage-context plumbing consumed by the active CSI path.
- **Changed:** NetworkClass capability derivation and gates; `osac-aap` vendor roles so a tenant
  cluster needs no management API; `osac-operator` vendor provisioners for NetApp and Pure, which
  R1 requires and the registry does not implement yet.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Manager lacks `storageIsolation` | `StorageAccess` not ready; storage-dependent creates rejected | Install or upgrade a capable manager | `FAILED_PRECONDITION` naming the missing capability |
| Task fails retryably | Retries with existing backoff; condition pending | Automatic | Rejected create with a retryable reason |
| `StorageAccess` deleted while in use | Delete waits for the dependency guard | Remove dependents first | Delete rejected with `FAILED_PRECONDITION` |
| Wrong return path with overlapping CIDRs | Connection is accepted, replies are dropped | Provider fixes the segment path | I/O timeout on one tenant only |

### Gotchas

- `excludedIpv4Cidrs` guards OSAC allocations only: it programs no DHCP or routes, does not check
  Cluster pod/service CIDRs, and a storage range cannot be a tenant `Subnet`, which must sit inside
  its VirtualNetwork CIDR.
- A VirtualNetwork created after its tenant's endpoint sets must also receive their access.
- A CaaS worker that is itself a VM uses its tenant vNIC for PVC data and the host path for its own
  VM disk: two different sessions.
- VMaaS keeps creating DataVolumes; OSAC CSI registration is triggered by the resulting PVC. Do not
  gate on a Volume field that the native CSI path never reads.

## Validation Strategy

Unit: access-intent validation (canonical, inside a reserved range, immutable binding), capability
derivation, readiness projection, create gates. Component integration: apply and remove access per
VirtualNetwork and endpoint set, including one created afterwards, plus delete ordering. Contract:
manager task input/result, AAP role, wire goldens. E2E on real backends: the nine combinations,
identical tenant CIDRs, two tenants' VMs on one worker, denied management reachability, and
readiness gating. [PRD: R1, R2, R4, R5] Cases are in [testplan.md](testplan.md).

## Alternatives

- **Phase-1 NAT path.** Needs no new API, but every tenant shares one NAT address per
  VirtualNetwork, so it cannot isolate tenants. Rejected. [PRD: R2]
- **Peer tenant VirtualNetworks to a shared storage VPC.** Overlapping CIDRs would merge into one
  reachable set. Rejected.
- **Per-tenant second NIC or storage VLAN.** BMaaS multi-NIC is out of scope and VMs would need a
  second attachment. Rejected. [Locked: D5]
- **A Fulfillment endpoint resource or new `VirtualNetwork` fields.** Storage already owns the
  tenant/backend assignment, so a second lifecycle would duplicate the source of truth; network
  fields would also replace an immutable VirtualNetwork on every change. Rejected.
- **Array exports, credentials, or volume mappings only.** Leaves the network path shared, which
  the PRD rejects. Rejected. [Locked: D1, D4]

## Tech debt management

None.

## Open questions

### 1. Which node-side primitive binds a managed disk session to a tenant storage context?

**Owner:** VMaaS/CSI and Networking. **Impact:** IC-5 and the shared-worker E2E case. The
requirement is fixed; candidates are a per-attachment VRF/routing table, a per-attachment network
namespace, or endpoint-scoped policy on the initiator.

### 2. Do all three arrays return traffic in the segment/VRF the request arrived on when client CIDRs overlap?

**Owner:** Storage team with the array vendors. **Impact:** R2 and the nine-combination matrix.
Vendor documentation covers tenant selection by VIP pool, IPspace, and data VIP but not this
return-path behavior.

### 3. Which existing Storage interface supplies the tenant/backend endpoint assignment?

**Owner:** Storage team. **Impact:** IC-1 and the `StorageAccess` inputs. The VAST preparation
bundle proves a per-tenant data address exists; no committed multi-vendor contract was found.

---

## Provenance

Authored: draft @ design 0.14.0 - 70405a6, workspace main @ 0f8cf13cd
Final: revise @ design 0.14.0 - 70405a6, workspace main @ b582e7f57

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.14.0","ai_workflows":"70405a6","source_repo":"b582e7f57","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":172,"main_ref":"main","phases":["draft","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
