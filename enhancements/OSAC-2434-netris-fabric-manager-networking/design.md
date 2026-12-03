---
title: netris-fabric-manager
authors:
  - dmanor@redhat.com
creation-date: 2026-11-08
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-2434
prd:
  - "prd.md"
see-also:
  - "/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md"
  - "/enhancements/OSAC-1433-unified-networking/design.md"
  - "/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md"
  - "/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md"
  - "/enhancements/OSAC-3664-agentless-vlan-fabric-manager/design.md"
  - "/enhancements/OSAC-1435-vmaas-networking/design.md"
  - "/enhancements/OSAC-1436-caas-networking/design.md"
  - "/enhancements/OSAC-1437-bmaas-networking/design.md"
  - "/enhancements/OSAC-1382-multi-fabric-east-west-networking/design.md"
replaces:
  - N/A
superseded-by:
  - N/A
---

# Netris Fabric Manager

## Summary

The Netris Fabric Manager is the Fabric Manager OSAC ships for fabrics run by a
Netris controller. It is the Ansible role `osac.templates.netris`, which
implements every Fabric task of the [network manager integration
contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md)
by calling the Netris controller API: a VirtualNetwork is a Netris VPC, a
Subnet a V-Net, external addresses are Netris IPAM reservations and NAT rules.
This is the manager design the contract asks for (§4.1): settings, network
types, documented no-ops, limits, prerequisites and hub permissions. See the
[PRD](prd.md) for the requirements.

It describes the desired state against the shared contract and CaaS flow. This
proposal aligns with the contract updates for OSAC-owned guest-ingress
allocation and serialized physical attachment tasks. The contract requires
capacity accounting for attached hosts waiting for DHCP; the Netris role does
not implement that check yet. NetworkClass status reports Netris's documented physical policy limit.
The manager also declares the capability `vm_dhcp`: on a Subnet whose VM
services (`vm_services`, contract §4.5) assign the gateway and DHCP
of VM interfaces to the fabric, Netris serves both. That is how a Netris
deployment gives VMs additional interfaces; the role does not implement these
duties yet.
The FabricDomain template input from BareMetalInstanceType remains a separate
follow-up; CaaS does not create FabricDomains.

## Motivation

The contract defines what a Fabric Manager does, and the [CUDN EVPN Kubernetes
Manager](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md)
and the [Agentless VLAN Fabric
Manager](/enhancements/OSAC-3664-agentless-vlan-fabric-manager/design.md) each
have a manager design. Netris has none, although the contract names it as the
manager OSAC ships (§4.1, §4.2), as the manager of OSAC's EVPN lab (§4.11), and
lists its deviations in its lab results (§4.9) and risks (§4.13). Those notes
are scattered across the contract and the installation guide.

This design collects them and states the behavior the Netris manager must
have for every workload service: VMs with `cudn_evpn` and, on their additional
interfaces, with
[`openperouter_evpn`](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md),
bare-metal servers, CaaS clusters and Ethernet east-west domains. Most of it is
implemented on osac `main`; [Implementation status](#implementation-status)
lists what is not, so each gap has one place to be tracked.

## Goals

- Implement every Fabric task of the contract against the Netris controller
  API, with no Netris-specific code in the operator or fulfillment service.
- Key every Netris object by the OSAC API ID in its name, and refuse to read
  for use, change or delete an object whose Netris tenant, site or VPC does
  not prove it is OSAC's.
- Let Netris allocate the VNIs and addresses it owns (VPC VNI, V-Net VXLAN
  ID, IPAM reservations), so OSAC keeps no range of its own for them.
- Ship in OSAC's `osac-aap` image with an installer-rendered registration, so
  a provider supplies only settings and credentials.
- Serve the gateway and DHCP of VM interfaces on every Subnet whose VM
  services assign them to the fabric (capability `vm_dhcp`), so a deployment
  on Netris can offer VMs additional interfaces.

## Non-Goals

- SecurityGroup enforcement on the fabric: the SecurityGroup tasks and the
  SecurityGroup bind of every attachment are documented no-ops.
- Per-VirtualNetwork DNS (contract §4.8).
- Network types other than `evpn`, and IPv6.
- Managing the Netris controller, switches, SoftGates, or the EVPN peering
  between the fabric and the EVPN endpoints of the VM-hosting clusters.

## Proposal

The Netris manager is one Ansible role run by OSAC's generic network-task
playbook (contract §4.3). Each task reads `osac_job_vars`, talks to the Netris
controller with the vendored `netris.controller` collection, and publishes only
`osac_result` or `osac_error`. It creates no hub (Kubernetes) objects.

```mermaid
flowchart LR
  OP[OSAC operator] -->|osac-task job, osac_job_vars| AAP[AAP job pod<br/>osac-aap image]
  AAP -->|include_role osac.templates.netris| ROLE[Netris role]
  ROLE -->|REST, session cookie| NC[Netris controller]
  NC --> SW[Leaf switches]
  NC --> SG[SoftGates: NAT]
  ROLE -->|osac_result / osac_error| OP
  OP -->|Kubernetes tasks| K8S[Kubernetes Managers on the VM-hosting cluster]
  SW <-->|EVPN: MAC-VRF 0:l2_vni, IP-VRF 0:l3_vni| HUB[EVPN endpoints on the cluster nodes]
```

The diagram shows that OSAC never talks to Netris outside a job, and that the
Netris role and the Kubernetes Managers (`cudn_evpn`, and `openperouter_evpn`
when the deployment selects it) never talk to each other: OSAC passes the VNIs
Netris returns to the Kubernetes Manager of the VirtualNetwork, and the two
sides meet only in the EVPN control plane between the leaves and the cluster's
EVPN endpoints.

### Workflow Description

#### Installation

1. The Cloud Infrastructure Admin sets `global.networking.fabricManager:
   netris` and, for VMs, `k8sManager: cudn_evpn`; to offer VMs additional
   interfaces, also `additionalK8sManager: openperouter_evpn`.
2. The installer renders the immutable registration ConfigMap
   `osac-network-fabric-manager-netris` (contract §4.2) [Codebase:
   osac-installer/charts/osac/templates/networking/netris-registration.yaml]:

   ```yaml
   data:
     name: netris
     ansible_role: osac.templates.netris
     network_types: evpn
     capabilities: eastWestEthernet,security_group_icmp,security_group_physical_noop,vm_dhcp
   ```

   `vm_dhcp` says that Netris serves DHCP, and answers `query_dhcp_lease`,
   for VM interfaces on Subnets whose VM services assign DHCP to the fabric
   ([Gateway and DHCP](#gateway-and-dhcp)). A NetworkClass that selects a
   Kubernetes Manager with `vm_dhcp: fabric`, as `openperouter_evpn` is,
   resolves only with it.
3. The admin puts the [settings](#settings) into
   `aap.instanceGroups.networkFulfillment.config` and `.secret`.
4. The admin completes the [installation prerequisites](#installation-prerequisites).
5. The NetworkClass resolves and becomes READY. No provider image is built:
   the role ships in `osac-aap`.

#### Tenant network lifecycle

1. A VirtualNetwork create runs `create_virtual_network`: the role creates the
   VPC `osac-vn-<id>` and, inside it, the IPAM allocation `osac-vn-<id>` over
   `spec.ipv4Cidr`, then returns `backend_id` (the VPC ID) and, with
   `network_type: evpn`, the VPC's VNI as `l3_vni`.
2. A Subnet create runs `create_subnet`: with `network_type: evpn`, the role
   checks that the VPC still has the recorded `l3Vni`. It creates the IPAM
   subnet and the V-Net `osac-sn-<id>` in the VPC, with the gateway on
   `gateway_ipv4`; with `vm_services` in the input, the V-Net's gateway and
   DHCP follow it ([Gateway and DHCP](#gateway-and-dhcp)). With
   `network_type: evpn`, it returns the V-Net's VXLAN ID
   as `network_segment.l2_vni`; without a network type it returns no
   segment. For the VirtualNetwork's first Subnet, `cudn_evpn` builds the
   hub network with both VNIs, and that Subnet owns it. In its phase 1 it
   builds none for the other Subnets, so VMs run only on the owner Subnet
   and a VM attachment on another Subnet fails ([contract — `cudn_evpn`
   limit](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#410-task-reference)).
   Bare-metal servers work on every Subnet, and routing between Subnets
   works for them. VMs on several Subnets wait until `cudn_evpn` lifts the
   limit. A VirtualNetwork whose Kubernetes Manager is `openperouter_evpn`
   has no such limit: that manager builds a network for every Subnet, VM
   interfaces attach on each, and Netris routes between them in the VPC.
3. Deletes run in reverse: the V-Net, then the IPAM subnet; the IPAM
   allocation, then the VPC. Netris frees each VNI when its object is deleted.

#### VMs (overlay attachments)

`vm_services.dhcp` in the task input says who serves DHCP for the VM
interface, and the role does what it says (contract §4.10). It never sees the
VirtualNetwork's interface role or the name of its Kubernetes Manager.

**VM DHCP by the Kubernetes Manager** (`dhcp: kubernetes`; with `cudn_evpn`,
every VM primary interface). The Fabric
overlay `apply_network_attachment` and its delete are documented no-ops:
`cudn_evpn` attaches the VM, gives it its address and enforces its
SecurityGroups on the cluster. The fabric learns the VM's MAC and IP from the
cluster's EVPN routes.

**VM DHCP by the fabric** (`dhcp: fabric`; with `openperouter_evpn`, every VM
additional interface). The input has `interface.mac_address`, the MAC OSAC
assigned to the interface, and no `interface.ipv4_address`; the apply runs
before the VM exists.

1. `apply_network_attachment` checks everything that can fail before its
   first write: the Subnet's V-Net is OSAC's, `physical_ipv4_cidrs` is not
   empty, and the DHCP range ([Gateway and DHCP](#gateway-and-dhcp)) still
   has an address for the MAC: the MAC already holds one on the V-Net (a
   rerun, or an interface that already has its lease), or the range has a
   free address, counted as for a physical attachment. A full range is a
   final error with no write.
2. It makes sure V-Net DHCP is on over the range, as the physical apply does.
   Netris DHCP then gives the interface an address of the range at the
   guest's first request, as it does for a bare-metal server; the V-Net has
   one DHCP server, so every interface on it gets a distinct address. This
   DHCP part is never a no-op (contract §4.10). It moves no port, because the Kubernetes Manager attached the
   interface, and the SecurityGroup bind is a documented no-op, because the
   Kubernetes Manager enforces the groups.
3. `query_dhcp_lease`, which OSAC runs once the VM is running, is the same
   read as for a bare-metal server, with `target.kind: ComputeInstance`: the
   IPAM host of `osac-sn-<id>` whose MAC is `interface.mac_address`, which
   Netris records when the guest takes its lease. None or several is retryable. OSAC records the result in the
   NetworkAttachment's `status.dhcpLease` and reports it as the interface's
   address; it never changes Ready.
4. `delete_network_attachment`, which runs after the VM is gone, removes the
   MAC's IPAM host on `osac-sn-<id>`, which releases the address. Missing
   objects are a success. It moves no port.

#### Bare-metal servers (physical attachments)

1. BMaaS creates the NetworkAttachment after the host is provisioned on the
   provisioning V-Net (`NETRIS_BM_PROVISIONING_VNET`).
2. `apply_network_attachment` checks everything that can fail before its first
   write: the Subnet's V-Net is OSAC's, `physical_ipv4_cidrs` is not empty,
   the host is a Netris server, `interface.name` is one of its ports, and the
   range still has an address for the MAC (contract §4.10): the MAC already
   has an IPAM host on the V-Net, the host already has a port on the V-Net (a
   retry after the move), or the DHCP range ([Gateway and
   DHCP](#gateway-and-dhcp)) has a free address: its size minus every IPAM
   host on the V-Net and minus one for each server with a port on the V-Net
   that has no IPAM host yet. A full range is a final error with no write.
   The count assumes one address per attached host ([Gateway and
   DHCP](#gateway-and-dhcp) says why it holds; [Risks](#risks-and-mitigations)
   covers a host that takes more).
3. It makes sure V-Net DHCP is on over the physical range (`create_subnet`
   already turned it on), takes every port of the host off the provisioning
   V-Net, waits `NETRIS_PORT_SETTLE_SECONDS`, and
   adds `interface.name` to the Subnet's V-Net.
4. `query_dhcp_lease` reads the IPAM hosts of `osac-sn-<id>` and returns the
   one whose MAC matches; none or several is retryable.
5. `delete_network_attachment` returns every fabric port of the host (every
   port not in a Server Cluster) to the provisioning V-Net and deletes the IPAM host of `interface.mac_address`
   on `osac-sn-<id>`, which releases its address (contract §4.10).

#### External addresses

| Task | Netris object | Behavior |
|---|---|---|
| `create_external_ip_pool` | IPAM allocation `osac-pool-<id>` and common subnet `osac-pool-<id>-common` over the pool CIDR | The common subnet is required: Netris blackholes the return traffic of a `/32` nat address that no common subnet covers. |
| `create_external_ip` | IPAM subnet `osac-eip-<id>`, purpose `nat`, `/32` | First free eligible address; a rerun returns the same address. Netris rejects an overlapping `/32`, so two parallel allocations in one pool cannot take one address; the loser retries inside the task. Full pool is final. |
| `attach_external_ip` | DNAT rule `osac-eipa-<id>`, protocol all, `<external>/32` → `<destination>/32` | In the VPC of the destination VirtualNetwork, or in `NETRIS_MGMT_VPC_ID` for `provider_management`. It must also serve hairpin traffic that reaches the ExternalIP through a VirtualNetwork's NATGateway (contract §4.10); [Risks](#risks-and-mitigations). |
| `create_nat_gateway` | SNAT rule `osac-natgw-<id>`, VirtualNetwork CIDR → `<external>/32` | In the VirtualNetwork's VPC. |

The IPAM objects are outside the VPC and the NAT rules inside it; the SoftGates
run the rules. Deletes find the object by its name and refuse a mismatch with
the stored input ([Ownership](#ownership)): a NAT rule whose addresses differ, a pool object whose CIDR
differs, or an ExternalIP `/32` that is outside the pool CIDR, not purpose
`nat`, or of another tenant or site. The ExternalIP input has no address, so
its delete never compares one; a create that stopped before its result is
released the same way, by name.

#### Cluster ingress addresses

The Subnet's LB VIP range (`ipam.lb_vip_ipv4_cidrs`) is not Netris's.
OSAC assigns each Cluster its ingress address from that range, and guest
MetalLB in L2 mode announces it from whichever worker runs the ingress. The
V-Net carries the address's ARP and traffic like any other host on the
segment, and Netris DHCP never hands it out, because it lies outside
`physical_ipv4_cidrs`. The Netris manager creates nothing for it.

The manager's only duty is the contract §4.9 one: carry the address to
whichever worker port answers ARP for it, and never drop it as a spoofed
source.

#### Ethernet east-west domains

`create_fabric_domain` creates or updates the Netris Server Cluster
`osac-fd-<id>` in the VirtualNetwork's VPC with exactly `spec.servers`, and
returns its ID as `backend_id`. The delete removes it.

The Server Cluster template follows the [FabricDomain admin guide](https://github.com/osac-project/osac/blob/main/docs/guides/admin/fabric-domains.md#configure-hardware-bindings):
the operator maps each server's Netris host name to its BareMetalInstanceType
(`fabricDomainInventory`), and the type's `fabric_bindings.ethernet_ew.netris`
is the template ID. Every server of the domain must resolve to the same
template, because one Server Cluster has one template; otherwise the operator
blocks the domain before any task runs. The operator passes that template to
`create_fabric_domain`, and the role uses it as is. Today the task input has
only `spec.type` and `spec.servers` (contract §4.10), so the role still takes
the one distinct template of `NETRIS_RESOURCE_CLASS_MAP` (Implementation
status).

### API Extensions

No OSAC API, CRD or proto changes. The manager uses the contract's inputs and
typed results only. Its interfaces are:

- The registration ConfigMap above (contract §4.2).
- The [settings](#settings) in `network-fulfillment-ig` (contract §4.3).
- The Netris objects it creates, named by [object naming](#object-naming),
  which a Cloud Infrastructure Admin sees in the Netris console.

## UX Alignment

No UI change. Tenants use the shared networking pages and wizards; the only
Netris-specific behavior a tenant observes is that SecurityGroups filter VMs
and not bare-metal servers, which the installation guide states.

### Implementation Details/Notes/Constraints

#### Object naming

Every name is built in one place from API IDs, so a delete finds its objects
by name with no lookup table [Codebase: osac-aap/.../plugins/filter/netris_contract.py].

| OSAC resource | Netris object | Name |
|---|---|---|
| VirtualNetwork | VPC; IPAM allocation (purpose `common`) | `osac-vn-<id>` |
| Subnet | V-Net; IPAM subnet (purpose `common`) | `osac-sn-<id>` |
| ExternalIPPool | IPAM allocation; IPAM subnet (purpose `common`) | `osac-pool-<id>`, `osac-pool-<id>-common` |
| ExternalIP | IPAM subnet `/32` (purpose `nat`) | `osac-eip-<id>` |
| ExternalIPAttachment | NAT rule (DNAT) | `osac-eipa-<id>` |
| NATGateway | NAT rule (SNAT) | `osac-natgw-<id>` |
| FabricDomain | Server Cluster | `osac-fd-<id>` |

#### Ownership

All objects live in one Netris tenant (`NETRIS_TENANT_ID`) and site
(`NETRIS_SITE_ID`); tenant isolation comes from VPCs, not Netris tenants. The
Netris tenant is OSAC's alone ([prerequisite](#installation-prerequisites)), so
an object in it with an OSAC name was created by OSAC, also after a lost
response or a rerun. Before it writes, a task proves an object with its name is OSAC's: same Netris tenant,
same site, and, for a V-Net or Server Cluster, the VPC of the VirtualNetwork.
An object with the name that fails the proof, or whose owner Netris does not
report, is a final error and is never changed or deleted. A delete also
refuses an object whose immutable fields (CIDR, NAT addresses, purpose)
differ from the stored input.

#### Network type and VNIs

- The manager declares only `evpn`; any other `network_type` fails as final.
- Netris allocates both VNIs: the VPC's VNI is the `l3_vni`, the V-Net's
  VXLAN ID the `l2_vni`. There is no OSAC VNI range (contract §4.9). A VNI
  that is missing or 0 right after create is retryable (Netris has not
  assigned it yet); one outside 1–16777215 is final.
- With `network_type: evpn`, `create_subnet` fails as final when the VPC's
  VNI differs from the recorded `virtual_network.status.l3Vni`: the VPC was
  replaced outside OSAC.
- Route targets `0:<l2_vni>` and `0:<l3_vni>`, and the other §4.9 fabric
  duties Netris exposes no field for, are
  [installation prerequisites](#installation-prerequisites); no task sets
  them.
- VNIs and both results do not depend on `vm_services`: Netris allocates and
  returns them the same way for every VirtualNetwork and Subnet.

#### Gateway and DHCP

- Without a network type, the V-Net gateway is `gateway_ipv4/<prefix>`.
- V-Net DHCP serves only `physical_ipv4_cidrs`: from the first physical
  address (or the address after the gateway, if the gateway is in the range)
  to the last physical address (or the address before broadcast, if the range
  ends the Subnet). It never reaches the overlay or LB VIP ranges.
- With `evpn`, the V-Net also serves `gateway_ipv4`, so bare-metal servers
  have a local gateway. It uses Netris's own MAC address, while
  OVN-Kubernetes serves the same address to VMs with `0a:58` followed by the
  four bytes of `gateway_ipv4`. Routed traffic can therefore see two gateway
  MAC addresses for one address, which contract §4.9 accepts when the
  manager design states it, as here. Same-Subnet traffic does not depend on
  it, and the lab suites pass with it.
- `vm_services` (contract §4.5) says who serves the gateway and DHCP
  of VM interfaces on the Subnet. The role reads it in `create_subnet` and in
  the attachment tasks, and derives it from nothing else. Without the key, or
  with `gateway: kubernetes` and `dhcp: kubernetes`, the other bullets of this
  section are the whole behavior.
- With `vm_services.gateway: fabric`, the V-Net gateway is the Subnet's only
  gateway: no Kubernetes Manager serves `gateway_ipv4`, so there is one
  gateway MAC address, and Netris routes the Subnet from the V-Net into the
  VPC, to the VirtualNetwork's other Subnets. The V-Net routes only packets
  whose source address is inside the Subnet's CIDR (contract §4.9), because
  the cluster side checks only the source MAC on such a Subnet. Netris
  exposes no field for that check, so it is an
  [installation prerequisite](#installation-prerequisites).
- With `vm_services.dhcp: fabric`, OSAC lays the Subnet out with the plan's
  overlay and LB VIP shares added to the fabric share (contract §4.8):
  `overlay_ipv4_cidrs` and `lb_vip_ipv4_cidrs` are empty and
  `physical_ipv4_cidrs` covers the whole Subnet. The range rule
  above then makes V-Net DHCP serve it from the address after the gateway,
  and VM interfaces are its clients. With `default_route: false`, DHCP offers
  the address and the prefix and no router option, so the guest gets no
  default route through the interface; with `true` it offers `gateway_ipv4`
  as router, as it does for bare-metal servers. Netris offers no classless
  static routes (the contract allows them and OSAC passes none), so with
  `default_route: false` a guest has the on-link route only and reaches
  another Subnet of the VirtualNetwork through `gateway_ipv4` with a route it
  adds itself.
- V-Net DHCP is always on, with or without `evpn`: `create_subnet` turns it
  on over `physical_ipv4_cidrs` and it stays on until the Subnet is deleted.
  A rerun of `create_subnet` turns it back on if it drifted off. With empty
  `physical_ipv4_cidrs` the V-Net has no DHCP, and an attachment that needs
  Fabric DHCP fails as final: a physical one ("no fabric address range for
  bare-metal DHCP") and an overlay one with `mac_address` ("no fabric address
  range for VM DHCP").
- On a Subnet whose VM DHCP is the Kubernetes Manager's (`vm_services.dhcp:
  kubernetes`; with `cudn_evpn`, every VM primary interface), VMs never
  reach Netris DHCP: OVN-Kubernetes answers a VM's DHCP request
  inside the logical switch, so the request never leaves the node. Netris
  DHCP therefore answers only hosts on fabric ports, and every DHCP client on
  the V-Net is a host OSAC attached: only physical attachment tasks add ports
  to the V-Net, and provider devices use static addresses
  ([prerequisites](#installation-prerequisites)). It serves
  `physical_ipv4_cidrs` to any such MAC, because the vendored Netris
  collection has no per-MAC host reservation; this is a documented deviation
  from contract §4.8 ("answers only MACs of physical attachments"). The
  address plan keeps the two servers apart: Netris hands out only the
  physical range and OVN-Kubernetes only the overlay range.
- On a Subnet with `vm_services.dhcp: fabric`, VM interfaces do reach Netris
  DHCP: no DHCP server answers them on the node, their requests reach the
  V-Net over EVPN, and Netris is the only DHCP server on the segment. Netris
  serves them as it serves bare-metal servers: range DHCP over
  `physical_ipv4_cidrs`, with the same documented deviation (it answers any
  client on the V-Net). This holds:
  - Who can ask: the Kubernetes Manager lets a VM interface send only from
    the MAC OSAC assigned to it, and only physical attachment tasks add
    ports to a V-Net, so every DHCP client on the V-Net is still an
    interface OSAC attached.
  - Which address: Netris chooses it at the interface's first request and
    records it as the MAC's IPAM host on `osac-sn-<id>`. The role never
    deletes that IPAM host while the attachment exists, and while it exists
    the address is out of the free pool. The MAC does not change for the
    attachment's life, so a lease renewal, a guest reboot, a VM restart and a
    live migration all ask with the same MAC.
  - Not ensured, as for bare-metal servers: that an interface holds one
    address only (a guest can ask with several client identifiers), and
    that the MAC gets the same address again after its lease ran out while
    the VM was stopped. Not yet ensured: that an attachment applied before
    its guest asked still finds a free address (Netris has no object for
    it, so the capacity check cannot count it).
    [Implementation status](#implementation-status) and
    [Risks](#risks-and-mitigations) track them.
- DNS: Netris DHCP hands out the resolver of the Netris default DHCP option
  set, which the provider configures at installation (default `8.8.8.8`).
  OSAC passes no DNS setting. Netris hands it out on every V-Net, also to a
  VM interface whose `vm_services.default_route` is false, where contract
  §4.8 advises a Fabric DHCP to offer no DNS servers so that the guest keeps
  the resolver of its primary interface. This is a documented deviation: such
  a guest also learns the installation's resolver.

#### Bare-metal port moves

- Fabric ports are the host's ports that are not in a Server Cluster; the
  apply takes all of them off the provisioning V-Net and puts only
  `interface.name` on the Subnet, and the delete returns all of them.
- Changing a V-Net's ports rewrites its whole port list. Every attachment
  changes the shared provisioning V-Net, so the operator runs at most one
  physical attachment task at a time per Fabric Manager (contract §4.7), not
  just per Subnet; the Lease releases when AAP reports the job terminal.
- A host that Netris does not know yet is retryable; a port name the host
  does not have is final.

#### Error classification

Every task runs in `block`/`rescue`. Final (`retryable: false`): invalid input,
an object that is not OSAC's, a refused CIDR (HTTP 400, 409, 422 on an IPAM
create, usually an overlap) except an ExternalIP `/32` overlap with a parallel
allocation, which the task retries and then reports as retryable, a full
pool or range, a replaced VPC, an
unsupported network type. Retryable: a missing or malformed setting, a
missing parent object, a VNI not yet assigned, a host not yet registered, no
lease yet, and every other failure (transport, HTTP 5xx). Messages carry the
step name and a sanitized provider detail, never the response body, the
session cookie or the module arguments.

#### Settings

Read from the job pod environment (ConfigMap and Secret
`network-fulfillment-ig`, contract §4.3). A missing or malformed required
setting is retryable with a message naming it.

| Setting | Where | Needed by |
|---|---|---|
| `NETRIS_CONTROLLER_URL` | config | Every task; an `http(s)` URL (`https` in production) |
| `NETRIS_USERNAME` | config | Every task |
| `NETRIS_PASSWORD` | secret | Every task |
| `NETRIS_SITE_ID`, `NETRIS_TENANT_ID` | config | Every task; positive integers |
| `NETRIS_MGMT_VPC_ID` | config | DNAT to `provider_management` destinations |
| `NETRIS_BM_PROVISIONING_VNET` | config | Physical attachments |
| `NETRIS_RESOURCE_CLASS_MAP` | config | FabricDomains, until the task input carries the template: JSON object, resource class → `{server_cluster_template_id}` |
| `NETRIS_VALIDATE_CERTS` | config | Optional, `"true"` (default) or `"false"` |
| `NETRIS_CA_BUNDLE` | config | Optional, PEM CA bundle of the controller; the task writes it to a file inside the job (contract §4.3) |
| `NETRIS_PORT_SETTLE_SECONDS` | config | Optional, default `15` |

#### Documented no-ops

- `create_security_group` and `delete_security_group`, also on rule updates.
- The SecurityGroup bind and unbind of every attachment, physical included.
- The overlay `apply_network_attachment` and `delete_network_attachment` of
  an interface whose DHCP is the Kubernetes Manager's. With
  `vm_services.dhcp: fabric` only their SecurityGroup bind and unbind are
  no-ops ([VMs](#vms-overlay-attachments)).

The manager declares `security_group_icmp`, because every SecurityGroup rule
is a no-op for it. Its physical SecurityGroup tasks and binds succeed without
applying policy, so bare-metal servers and CaaS workers are unfiltered. The
contract records the physical no-op in NetworkClass status and derives the
blocked-port conformance skip from that status; every other check still runs.
Neither `cudn_evpn` nor `openperouter_evpn` declares `security_group_icmp`, so
with a Kubernetes Manager selected the NetworkClass still rejects ICMP rules.

#### Installation prerequisites

The provider prepares, before the first install:

- The Netris tenant and site OSAC uses, and a controller user for it. The
  tenant is OSAC's alone: the provider creates no objects in it, so an
  object there with an OSAC name is OSAC's ([Ownership](#ownership)).
- EVPN peering between the leaves and every EVPN endpoint of every
  VM-hosting cluster (contract §4.12). Each selected Kubernetes Manager's
  design names its endpoints: `cudn_evpn` has one on every node, and a
  deployment that also selects `openperouter_evpn` has a second one on every
  VM-capable node, with its own BGP sessions and its own VTEP address. For
  each cluster and each manager, the provider agrees with the Cloud
  Infrastructure Admin on the AS, the BGP addresses and the VTEP CIDR, and
  routes each VTEP CIDR in the underlay; VTEP CIDRs do not overlap across
  clusters or across managers. The cluster side is the `evpn` values of the
  OSAC installation; the fabric side is manual provider work, repeated for
  each cluster and each node added.
- Route targets `0:<l2_vni>` and `0:<l3_vni>` imported and exported on the
  leaves and SoftGates for every VNI Netris assigns (contract §4.9). Netris
  exposes no route-target field, so this is fabric configuration outside the
  objects OSAC creates.
- The other contract §4.9 duties, confirmed on the fabric: VXLAN on UDP 4789
  with ingress replication; MAC/IP advertisement of hosts behind physical
  ports, withdrawn when a port leaves; an underlay that carries frames of at
  least 1550 bytes, with MTU 1500 (or none) in Netris DHCP; and VPC VNIs and
  V-Net VXLAN IDs from pools that do not overlap (OSAC fails a duplicate VNI
  as final).
- For Subnets whose VM services assign the gateway and DHCP to the fabric (a
  deployment that selects `openperouter_evpn`), also confirmed on the fabric:
  the V-Net's gateway and DHCP reach VM interfaces through the EVPN peering,
  on the leaves that peer with each cluster's EVPN endpoints, also while the
  V-Net has no member port; and the V-Net gateway routes only packets whose
  source address is inside the Subnet's CIDR (contract §4.9).
- The provisioning V-Net with every bare-metal host's ports on it, and every
  host registered as a Netris server with the port names its
  BareMetalInstanceType uses.
- The management VPC for `provider_management` DNAT, and SoftGates that run
  NAT for tenant VPCs.
- Upstream routing of every ExternalIPPool CIDR to the SoftGates, from
  wherever the provider exposes external addresses (contract §4.10).
- The Netris default DHCP option set with the installation's DNS resolver.
- Static addresses, each with a Netris IPAM host, for every provider device
  on a Subnet (router ports beyond the gateway, appliances); they never use
  DHCP on a Subnet's V-Net.
- The private range Netris reserves (default `10.0.0.0/8`) in
  `global.networking.excludedIpv4Cidrs`, with tenant defaults outside it.
- Server Cluster templates for east-west domains, set as
  `fabric_bindings.ethernet_ew.netris` on the BareMetalInstanceTypes and
  mapped to hosts in `fabricDomainInventory` ([FabricDomain admin guide](https://github.com/osac-project/osac/blob/main/docs/guides/admin/fabric-domains.md#configure-hardware-bindings)).

#### Hub permissions

None. The role creates no Kubernetes objects; it uses only the Netris API.

#### Implementation status

Checked against osac `main` at `dbcde0d75` (2026-11-10); the VM-services rows
("VM DHCP capability registration", "VM services in `create_subnet`",
"Overlay apply and delete with `mac_address`",
"`query_dhcp_lease` for a VM", "Fabric gateway and DHCP for VM interfaces",
"DHCP server replies from VM interfaces", "Second EVPN endpoint" and "OSAC
inputs for VM services") at `5943fc4e4` (2026-12-02). Netris declares
`vm_dhcp` in this design; until the VM-services rows are closed, additional
VM interfaces are not supported on Netris deployments. Everything above is
implemented except:

| Gap | Desired behavior (section) | Today |
|---|---|---|
| Cluster ingress tasks | No `reserve_cluster_ingress_ip` or `release_cluster_ingress_ip` task file; the Fabric task set has 19 tasks ([Cluster ingress addresses](#cluster-ingress-addresses)) | The role reserves and releases `osac-ci-<id>` IPAM reservations, and the ClusterOrder controller calls both tasks ([osac#2151](https://github.com/osac-project/osac/pull/2151)). [osac#2286](https://github.com/osac-project/osac/pull/2286) removes the task files; the controller's calls and the reservation naming also have to go. |
| EVPN V-Net DHCP | On from `create_subnet` over `physical_ipv4_cidrs`; a rerun turns it back on ([Gateway and DHCP](#gateway-and-dhcp)) | Off on a Subnet with `evpn` until the first physical attachment turns it on; a rerun of `create_subnet` leaves it as it is. Changed by [osac#2286](https://github.com/osac-project/osac/pull/2286). |
| Physical no-op capability registration | The Netris registration declares `security_group_physical_noop`, allowing NetworkClass status and conformance to represent unfiltered physical ports. | The current installer ConfigMap has only `eastWestEthernet,security_group_icmp`; add the capability before claiming capability-derived skips or `baremetal`/`cluster` conformance under the revised contract. |
| Port-move serialization | The operator runs at most one physical attachment AAP job per Fabric Manager and starts the next after the prior job is terminal ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)). | Current operator does not yet serialize physical jobs; Netris rewrites the whole V-Net port list. |
| DHCP capacity check | The Fabric Manager counts every attached host without a confirmed lease as consuming a physical address; a full range fails apply before any write ([contract §4.10](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#410-task-reference)). | Not implemented in the Netris role on osac `main`; it does not count IPAM hosts, ports, or pending leases before writing. |
| Attachment delete | Returns every fabric port of the host and deletes the MAC's IPAM host ([Bare-metal servers](#bare-metal-servers-physical-attachments)) | Returns only `interface.name` and keeps the IPAM host, which keeps counting against the range. |
| Settings | A missing or malformed setting is retryable ([Settings](#settings)); a PEM CA bundle comes from `NETRIS_CA_BUNDLE` | A malformed or ambiguous `NETRIS_RESOURCE_CLASS_MAP` is final; the CA comes only from a file inside the job image (`NETRIS_CA_PATH`), so a private CA needs a custom image. |
| Ownership proof | Same Netris tenant, site and VPC ([Ownership](#ownership)) | The proof compares the VPC and tenant only, not the site. |
| Pool delete | Refuses a pool object whose CIDR differs from the stored input ([External addresses](#external-addresses)) | Deletes by name without comparing the CIDR. |
| BMaaS end to end | BMaaS runs the contract's attachment tasks | The bare-metal fulfillment operator still calls a removed job template, so bare metal on Netris fails before the attachment. |
| VM DHCP capability registration | The Netris registration declares `vm_dhcp` ([Installation](#installation)). | The installer ConfigMap has only `eastWestEthernet,security_group_icmp`, so a NetworkClass that selects `openperouter_evpn` fails to resolve. Add the capability with the VM-services rows below. |
| VM services in `create_subnet` | The role reads `vm_services`; with `default_route: false` V-Net DHCP offers no router option ([Gateway and DHCP](#gateway-and-dhcp)). | The role ignores the key. The V-Net gateway, and DHCP over `physical_ipv4_cidrs`, already cover the folded range. Netris fills the router option from the V-Net gateway, and the vendored `netris.controller.vnet` role sets only the DHCP switch and range, so the guest gets a second default route. It needs a way to leave the option out per V-Net; none is verified. The same lack keeps the DNS deviation. |
| Overlay apply and delete with `mac_address` | Capacity check and DHCP repair at apply; the delete removes the MAC's IPAM host ([VMs](#vms-overlay-attachments)). | Every overlay apply and delete is a no-op. The vendored `netris.controller.ipam` role cannot delete an IPAM host, the same lack as "Attachment delete". |
| `query_dhcp_lease` for a VM | Returns the IPAM host of `interface.mac_address` for an overlay interface with `target.kind: ComputeInstance` ([VMs](#vms-overlay-attachments)). | Final error "query_dhcp_lease needs a physical interface". |
| Fabric gateway and DHCP for VM interfaces | The V-Net gateway and DHCP reach VM interfaces on a V-Net without a member port, and the gateway routes only sources inside the Subnet ([Installation prerequisites](#installation-prerequisites)). | Not verified in the lab. A probe V-Net without a member port appeared on no leaf or SoftGate (contract §4.9 lab results), and no source check is configured. |
| DHCP server replies from VM interfaces | On a V-Net whose VM DHCP is the fabric's, the fabric drops DHCP server replies sent from VM interfaces (for example DHCP snooping), because the Kubernetes Manager may not be able to (contract §4.10). | No Netris setting for DHCP snooping or a trusted DHCP server on a V-Net is known, and the role configures none; not verified in the lab. A VM whose SecurityGroups allow egress to UDP 68 can answer other VMs' DHCP requests on the Subnet. |
| Second EVPN endpoint | The leaves peer with every EVPN endpoint of each VM-hosting cluster ([Installation prerequisites](#installation-prerequisites)). | The lab peers only with `cudn_evpn`'s endpoints; its automation configures no second endpoint. |
| OSAC inputs for VM services | OSAC sends `vm_services`, sends `interface.mac_address` on an overlay interface, and runs `query_dhcp_lease` for a ComputeInstance target (contract §4.10). | Not on osac `main`; the contract and the VMaaS design own them ([OSAC-6121](https://redhat.atlassian.net/browse/OSAC-6121)). |
| FabricDomain template | The template from the servers' BareMetalInstanceType binding, passed in the task input ([Ethernet east-west domains](#ethernet-east-west-domains)) | The BareMetalInstanceType API has `fabric_bindings`, but the operator does not read `fabricDomainInventory` or resolve the template yet; the contract input has only `spec.type` and `spec.servers`, and the role takes the one distinct template of `NETRIS_RESOURCE_CLASS_MAP` (more than one is final). Follow-up: the contract input field and the operator change, with the east-west work ([OSAC-1382](https://redhat.atlassian.net/browse/OSAC-1382)), whose design still puts `template_id` on NetworkClass. |

### Security Considerations

- Credentials come only from the Secret `network-fulfillment-ig`; they never
  appear in `osac_job_vars`, results, errors or logs. Netris reads that return
  the session use `no_log`.
- TLS verification is on unless `NETRIS_VALIDATE_CERTS` is exactly `"false"`.
- The ownership proof keeps a task from adopting or deleting a Netris object
  of the provider or of another VirtualNetwork that happens to have the name.
- One Netris user can change every OSAC object in the Netris tenant; the
  instance group is the trust boundary (contract §4.3).
- On a Subnet with `vm_services.gateway: fabric` the cluster side checks only
  a VM interface's source MAC. The V-Net gateway's source-address check
  ([Gateway and DHCP](#gateway-and-dhcp)) is what keeps such a VM from
  sending routed traffic with an address outside its Subnet; inside the
  Subnet, the SecurityGroups its Kubernetes Manager enforces still apply.

### Failure Handling and Recovery

- Every task is idempotent by API ID: a rerun finds its objects by name and
  creates only what is missing; a V-Net whose gateway or DHCP differs from the
  plan is updated with its full body.
- A task stopped midway leaves named objects that its rerun or delete finds.
- Deletes treat a missing object as deleted, and delete children before
  parents (V-Net before IPAM subnet, allocation before VPC).
- A delete starts only after AAP reports a cancelled create of the resource
  ended (contract §4.7), so no write of that create lands after the delete.
- Netris refuses to delete an allocation that still holds reservations; OSAC
  deletes the children first and retries the delete.
- An overlay apply with `mac_address` writes only a DHCP repair of the V-Net
  and the MAC's reservation, and a rerun keeps both. A guest that never asks
  for an address leaves `query_dhcp_lease` retryable ("no DHCP lease for the
  interface MAC address yet"); the NetworkAttachment stays Ready, the VM is
  not Ready, and the interface has no address in status.

### RBAC / Tenancy

- No OSAC RBAC change.
- OSAC tenants map to no Netris tenant; every object is in `NETRIS_TENANT_ID`.
  Isolation between VirtualNetworks, also of one OSAC tenant, comes from one
  VPC per VirtualNetwork, so overlapping CIDRs are allowed.
- `osac_job_vars.tenant` is not used for authorization.
- Bare-metal servers and cluster workers have no SecurityGroup filtering on
  Netris; every VM interface is filtered by its Kubernetes Manager.

### Observability and Monitoring

- Task outcomes and messages appear in the resource's `status.jobs` and
  `Ready` condition, with the AAP job ID (contract §4.7).
- `backend_id` puts the Netris VPC and Server Cluster IDs in
  `status.backendNetworkId` and `status.backendId`.
- A NAT task is Ready when Netris accepted the configuration, not
  when traffic flows; traffic is checked by the E2E suites.
- The lease `query_dhcp_lease` returns is in the NetworkAttachment's
  `status.dhcpLease`, for a VM interface as for a bare-metal server; its job
  entry holds the diagnostic while there is none.

### Risks and Mitigations

| Risk | Mitigation |
|---|---|
| The leaves do not import `0:<VNI>`, so routed traffic between Subnets fails while every task succeeds. The lab automation configures the hub side only, and no suite yet routes a VM to bare metal on another Subnet. | Installation prerequisite; the inter-Subnet E2E case (TC-R4-02). |
| Netris builds a V-Net on a switch only where it has a member port, so a VPC can lack a path on some leaves. | Routed cases in the E2E suites; prerequisite peering on every leaf with hub nodes. |
| A Netris controller upgrade changes VNIs or API fields. | VNI check on every `create_subnet`; the vendored collection pins the API it uses. |
| The Netris role does not currently count physical DHCP capacity, and attached hosts may take more than one address (bridged guests, extra MACs). | Implement and test the contract's pre-write capacity check; until then, a late host may wait for a lease (`query_dhcp_lease` retryable) after earlier hosts consume the range. Netris has no per-MAC reservation to prevent multiple addresses. |
| Netris NAT does not serve hairpin traffic (from a VirtualNetwork through its NATGateway to an ExternalIP); CaaS workers reach their hosted API this way. | Not yet verified in the lab; the `cluster` conformance profile checks it. |
| A manager-wide physical-attachment Lease serializes N worker moves while the Netris provisioning V-Net is shared. | At the default `NETRIS_PORT_SETTLE_SECONDS=15`, N attachments require at least N × 15 seconds of settle time, plus AAP job overhead, retries, and capacity checks. CaaS `clusterReady` (90 minutes) and BMaaS `bareMetalReady` (60 minutes) remain configured timeouts, not validated large-Cluster guarantees. The lab budgets the Cluster template's worker count plus one probe host; that is a test-fixture requirement, not evidence of large-cluster capacity. Measure the full queue before claiming large-cluster performance. |
| A physical task is cancelled after Netris has accepted a whole-V-Net port-list update. | The request may complete after the next serialized task and overwrite its port list. | Known late-write limitation; no backend fence is claimed. Revision/ETag fencing may be considered as later hardening. |
| Return traffic of NAT addresses blackholes without the pool's common subnet. | The pool create makes it; the pool is not Ready until both objects exist. |
| Netris has no verified way to leave the router option out of a V-Net's DHCP, so a VM gets a default route through an additional interface as well as through its primary one. | Implementation status gap. Until it is closed the conformance scenario for additional interfaces (contract §4.11) fails on its no-default-route check, so the service is not claimed. |
| A V-Net with only VM interfaces has no member port, and Netris builds a V-Net on a switch only where it has one, so its gateway and DHCP may exist on no leaf and the interfaces get no address. | Installation prerequisite; verify in the lab before the capability is registered (TC-R12-05). |
| Netris range DHCP has no per-MAC reservation, for VM interfaces as for bare-metal servers. An interface can take several addresses, attachments applied before their guests ask are not counted, and a VM stopped longer than the lease time may come back with another address while OSAC shows the recorded one. | Accepted as for bare metal: the contract asks for range DHCP, not a reservation. The capacity check for attachments without a lease is an Implementation status gap. TC-R12-06 records the address after a long stop. |
| The V-Net gateway routes packets whose source is outside the Subnet, so a VM can send routed traffic with a spoofed source from an interface the cluster checks by MAC only. | Installation prerequisite; TC-R12-07. Traffic inside the Subnet stays under the SecurityGroups the Kubernetes Manager enforces. |

### Drawbacks

- One Netris tenant holds every OSAC object, so the Netris console shows all
  tenants' networks together; names carry API IDs, not tenant names.
- Without fabric SecurityGroups, a bare-metal server's only filter is the
  host itself.
- A VM interface served by Netris DHCP gets its address only when its guest
  asks: an interface whose guest runs no DHCP client has no address, in the
  guest and in OSAC.

## Alternatives (Not Implemented)

| Alternative | Why not |
|---|---|
| One Netris tenant per OSAC tenant. | Netris tenants are permission scopes, not isolation; VPCs isolate. It would need a Netris admin user and tenant lifecycle in OSAC. |
| An OSAC VNI range with the VNI passed to Netris. | Netris allocates VNIs itself; a second allocator would have to match Netris's. |
| Enforce SecurityGroups with Netris ACLs on bare-metal ports. | Decided against. |
| Look up objects by stored Netris IDs instead of names. | Needs a store; the contract keys state by API ID, and names carry it. |
| Netris L4 load balancer for the cluster ingress address. | Guest MetalLB in L2 mode serves it; the V-Net only carries it. |
| Netris keeps the cluster ingress reservations (as IPAM entries or a hub ConfigMap). | Pure bookkeeping on the Fabric side: the fabric needs nothing for the address, and OSAC already owns the range and every Cluster on the Subnet. |

## Test Plan

[testplan.md](testplan.md) lists the cases. Summary:

### Unit Tests

`osac-aap/tests/unit/test_netris_*.py` (pytest): input and settings checks,
names, gateway and DHCP plans (with and without `vm_services`), VNI checks,
ownership picks, the attachment plan of an overlay interface with a MAC, NAT
and pool plans, the ExternalIP allocator (first free address, overlap retry,
full pool, foreign object), result shaping.

### Integration Tests

`osac-aap/tests/integration/targets/netris_fabric` runs the real role through
the generic playbook against a fake Netris controller: the lifecycle of all
Fabric tasks, reruns, deletes with faults (404, 400, 500), ownership refusals,
attachment port moves and DHCP, VM services in `create_subnet`, the overlay
apply and delete with a MAC, the lease query for a VM, ExternalIP, NAT and
FabricDomain.

### E2E Tests

On the osac-test-infra Netris lab: `tests/e2e/networking/vmaas/` (`/test
vmaas-netris`), `tests/e2e/networking/bmaas/` (`/test bmaas-netris`),
`tests/e2e/networking/stretched/` (VM and bare metal on one Subnet), and the
contract's conformance task tests and profiles (§4.11) with Netris as the lab
Fabric Manager. The VMaaS suite gains the additional-interface cases (address
through the lease, no default route, address kept, source check), and the
conformance run on the Netris lab also selects the profile `vm_additional`,
which the `vm_dhcp` capability and the lab's `additional_k8s_manager` allow.

## Graduation Criteria

The Netris manager is supported for a workload service when the conformance
suite reports it `conformant` with that service's profile (`vm`, `baremetal`,
`cluster`), contract §4.11. VM additional interfaces are supported when that
report's `vm_additional` profile passed: its task tests and its scenario.

## Upgrade / Downgrade Strategy

Fresh installations only, as for all networking (Unified — Upgrade and
Downgrade Strategy). Objects are found by name, so a newer role manages
objects an older one created with the same names. The registration is
immutable; changing it means deleting and recreating it. A deployment whose
READY NetworkClass resolved without `vm_dhcp` gains it, and an additional
Kubernetes Manager, only by
[replacing the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass).

## Version Skew Strategy

The role ships in the `osac-aap` image of the release, so it always matches
the operator's contract version. The vendored `netris.controller` collection
fixes the Netris API calls; a Netris controller version is supported when the
conformance suite passes against it.

## Support Procedures

- Detect: a networking resource stays `Ready=False` with the task's message in
  `status.jobs`; the AAP job log has the failed step.
- A setting message ("Missing or malformed setting in
  network-fulfillment-ig") is fixed in the Helm values and a rollout; OSAC
  retries.
- An ownership refusal means a Netris object with an OSAC name exists outside
  OSAC; remove or rename it in Netris, then delete and recreate the resource.
- A delete stuck on a mismatch means the Netris object was changed by hand;
  restore its fields in Netris, and OSAC's retry completes the delete.
- A VM additional interface without an address: read the `query_dhcp_lease`
  entry in its NetworkAttachment's `status.jobs`. "No DHCP lease for the
  interface MAC address yet" means the guest has not asked (the image must
  run a DHCP client on every interface) or the V-Net's DHCP does not reach
  the cluster's EVPN endpoints
  ([prerequisites](#installation-prerequisites)); check the V-Net's DHCP and
  its IPAM hosts in the Netris console.

## Infrastructure Needed

The osac-test-infra Netris lab (`infra/netris`) with bare-metal hosts, used by
the `vmaas-netris` and `bmaas-netris` suites. For VM additional interfaces the
lab also needs `openperouter_evpn`'s cluster prerequisites and the leaves'
peering with its EVPN endpoints.

---

## Provenance

Authored: respond @ design 0.15.0 - 87d14ea, workspace main @ 74c7c4fb3
Phases: revise, revise, revise, revise, revise, revise, revise, respond, respond, respond, respond, respond, respond

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"87d14ea","source_repo":"74c7c4fb3","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":true} -->
