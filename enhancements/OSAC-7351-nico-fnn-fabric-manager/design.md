---
title: nico-edge-manager-networking
authors:
  - danmanor
creation-date: 2026-12-29
last-updated: 2026-12-30
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7351
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-1433-network-manager-integration-contract-networking"
  - "/enhancements/OSAC-1433-unified-networking"
  - "/enhancements/OSAC-1437-bmaas-networking"
  - "/enhancements/OSAC-7195-nico-bmaas-integration"
---

# Tenant networking on NICo servers

OSAC gets a new, optional network manager: the **Edge Manager**. "Edge" means the server edge: the DPU, where a server joins the network. It is not the leaf switch or the internet gateway. NICo is the first Edge Manager, and builds tenant networks on the DPUs. Netris stays the Fabric Manager: switches, gateway, NAT and external IPs. NICo networks have no shared L2, so the design also defines a routed (`l3`) Subnet. This version covers BMaaS only, not clusters or VMs.

## High-Level Design

```mermaid
flowchart LR
  OSAC -->|"(1) create network"| Netris[Netris<br/>Fabric Manager]
  Netris -->|"(2) VNI"| OSAC
  OSAC -->|"(3) create network with this VNI"| NICo[NICo<br/>Edge Manager]
  Netris -->|every network| GW[Gateway<br/>Netris SoftGate]
  Netris -.->|only at installation or<br/>when hardware is added| SW[Switches]
  NICo -->|every network| DPU[DPU in each server]
  DPU <-->|VXLAN / EVPN, over the switches| GW
  GW --> NET[Internet]
```

| Job | Fabric Manager (Netris) | Edge Manager (NICo) |
|---|---|---|
| Switches, including the management cluster's | By the admin, at installation or when hardware is added | - |
| Gateway (SoftGate) | For every tenant network | - |
| VirtualNetwork | Creates the VPC, picks the VNI | Creates the same network on the DPUs |
| Subnet, SecurityGroup, server attachment, server address | - | Yes |
| ExternalIPPool, ExternalIP, NATGateway | Yes | - |

OSAC already works this way for VMs, with the Kubernetes Manager. Without an Edge Manager, the Fabric Manager connects the servers itself, as today.

### Creating a server

NICo installs the OS and connects the network in one call.

```mermaid
sequenceDiagram
  participant B as BMaaS operator
  participant N as NICo
  participant O as Networking controller
  B->>N: Install job: OS, network, Subnet, temporary group
  N->>N: Assign address, set up DPU, install OS
  N-->>B: Ready
  B->>O: Create NetworkAttachment
  O->>N: Attach task: switch to the tenant's security groups
  O->>N: Lease task: read address
  O-->>B: Address
  B->>B: Server is Ready (no power cycle)
```

The networking role names its NICo objects (VPC, temporary group, VPC prefixes) from OSAC's IDs. The install job finds them by name and picks a prefix with free space. On delete, the attachment task changes nothing in NICo, so the server keeps its groups until the deprovision job deletes the NICo Instance. That disconnects and wipes the server.

**When the install is done.** The job ends when the NICo Instance is `Ready`, as in OSAC-7195. On DPU servers, `Ready` alone comes before the image is written. So for cloud-config images the job turns on NICo's phone-home, and `Ready` then waits until cloud-init has started and called NICo. NICo has no timeout for this, so the job sets one. Ignition images cannot use phone-home, so a failed install is not detected. The image declares its type in `first_boot`, proposed in osac#3494; without it, phone-home stays off.

### Reaching NICo and the image server

A server installs on the tenant network, and contacts NICo again on every restart. NICo serves its own boot files, but not OS images. So the admin builds one **services network**, a Netris VPC with NICo's boot services and an HTTP image server. Every tenant network reaches it by routing, without NAT.

Two shared route targets do this. The services network puts `services` on its routes and accepts `tenants`. Every tenant network does the opposite, so it never learns another tenant's routes. The admin sets both once, in Netris and in a NICo routing profile. The NICo role creates every VPC with that profile, so new networks are connected automatically.

### The Edge Manager contract

An Edge Manager is an Ansible role with a registration, like a Fabric Manager. It follows the same rules for input, retries and repeated runs. The differences:

| Topic | Rule |
|---|---|
| Tasks | Both managers run the VirtualNetwork tasks. Only Edge runs the Subnet, SecurityGroup, attachment and lease tasks. Only Fabric runs the ExternalIP and NATGateway tasks. |
| VNI | Fabric returns `l3_vni`. OSAC stores it in `status.l3Vni` and adds it to every Edge task. Edge must use it or fail. |
| Attach | The server is already connected. The task switches its groups and succeeds only when NICo reports the switch as `Synchronized`. |
| Partial failure | If Fabric succeeded and Edge failed, OSAC retries only Edge. Delete always runs both. |
| Choice | `edgeManager` cannot change while a VirtualNetwork exists. With a name that has no registration, the operator starts no networking jobs. |

### The `l3` Subnet contract

The manager that connects the servers declares `subnet_types`: `l2` (the default) or `l3`. These `l3` rules join the Network Manager contract, each with a conformance test.

| # | Rule |
|---|---|
| | **The manager must** |
| 1 | Give each server its own link. The server's mask covers no other server's address. NICo uses a /31; other sizes are allowed. |
| 2 | Give the server its address, mask, gateway and MTU (1500 or more) by DHCP. It needs nothing else to reach its gateway. |
| 3 | Take addresses only from `physical_ipv4_cidrs`, and keep a server's address until it is deleted. |
| 4 | Route between all servers of a VirtualNetwork, as their security groups allow, and never between two VirtualNetworks. |
| 5 | Accept no routes from a server. |
| 6 | Fail with "Subnet is full" when no address is left. |
| | **OSAC must** |
| 7 | Send no `gateway_ipv4`, and show no Subnet gateway. |
| 8 | Accept any server address inside `physical_ipv4_cidrs`, including the first and last of the Subnet. Today it rejects those. |
| 9 | Promise that servers reach each other by IP, not by ARP or broadcast. |
| 10 | Not offer VMs or clusters. |

**What a tenant sees:** a normal Subnet, such as a /24, and never its links. On NICo each server uses two addresses, so a /24 holds 128 servers.

### Unique ranges

Today every tenant gets the same default range, but NICo does not allow overlapping ranges together with shared route targets, which the services network needs. A new setting, `uniqueVirtualNetworkCidrs`, fixes this. NICo requires it, and an admin can turn it on for any fabric. When it is on:

1. No two VirtualNetworks overlap, even in one tenant.
2. Each tenant's default network is the next free range of `defaultNetworkPool`. Tenants cannot create networks inside that pool.
3. A VirtualNetwork is a /16 or smaller, so one tenant cannot take everything.

### Security groups

- **Several groups on one server.** NICo allows one, so the role keeps one merged NICo group per combination. A rule change updates every combination that contains the group.
- **Replies.** NICo allows replies automatically only for connections the server opens. So for each incoming rule, the outgoing rules must allow the same protocol to the same addresses on all ports, as the default rules do.
- **Size.** A merged group has at most 200 rules.
- **Rule changes.** A change is done when NICo has stored it, so a server that is off does not block it. The admin sees which servers have not confirmed.

The API checks replies and size when a server is created and when a rule changes. The existing `security_group_*` capabilities now come from the manager that connects the servers.

### Definitions

- **DPU**: the network card that NICo controls in each server. It is the server's gateway.
- **VNI**: the number of a tenant network. **Route target**: the label that decides who learns a route.
- **Temporary group**: blocks incoming and allows outgoing traffic. Each VirtualNetwork has one.

### Guard Rails

1. Each device has one owner: NICo configures DPUs, Netris configures switches and the gateway.
2. Managers never call each other. OSAC passes the VNI from one to the other.
3. Create runs Fabric, then Edge. Delete runs Edge, then Fabric. A VNI is reused only after both deletes succeed.
4. A server never runs without a security group. Incoming traffic stays blocked until the tenant's groups are active.
5. Only the networking job sets a server's final groups. In one VirtualNetwork, a rule change never runs together with an attach. Attaches may run together.
6. The overlap check and the create are one database transaction. A network being deleted still counts.
7. A tenant network never accepts the `tenants` route target.
8. Sites without an Edge Manager behave exactly as today.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| Edge Manager registration | New ConfigMap label `osac.openshift.io/network-edge-manager` | Cloud Infrastructure Admin |
| Registration keys | `subnet_types`, `security_group_max_rules`; `addresses_per_server` (1 by default, NICo 2); capabilities `unique_virtual_network_cidrs`, `security_group_replies_need_egress` | Cloud Infrastructure Admin |
| Networking CRs | `status.networkManagers.edge` | OSAC operator |
| Capabilities API | Reports the Subnet type (`L2` or `L3`), addresses per server, and whether ranges must be unique | All users, read-only |
| Tenant create and update requests | New validation errors, no new fields | Unchanged |

## Observability

Edge jobs appear in `status.jobs` with `manager: edge`, next to Fabric jobs. No new metrics.

## Security

- NICo sees OSAC as one tenant. Isolation between OSAC tenants comes from one VPC per VirtualNetwork.
- Networking needs only NICo's tenant role. BMF already needs the provider role for power (OSAC-7195), so the two use separate credentials.
- The admin must set NICo's `anycast_site_prefixes = []`. Its Helm chart lets servers announce any address by default.
- During installation the server is on the tenant network, before the tenant's outgoing rules are active.
- Every tenant can reach the services network and download any image there. It must hold nothing else.

## Scale

Edge attach jobs move no switch port, so they skip the one-at-a-time lock of physical attachments. NICo reports status every 3 minutes by default, which can add about 6 minutes before a server is Ready. The admin can lower that.

## Upgrade and Compatibility

Existing sites do not change. `edgeManager` is chosen at installation. `uniqueVirtualNetworkCidrs` can be turned on later only if no networks overlap; otherwise the API service refuses to start.

Clusters cannot be added later without more work: today OSAC refuses to start when CaaS is enabled while a VirtualNetwork exists. This assumes the NetworkClass removal (OSAC-9190) is merged.

## Deployment

```yaml
global:
  networking:
    fabricManager: netris
    edgeManager: nico
    defaultNetworkPool: 10.64.0.0/10   # 1,024 tenants
    defaultNetworkPrefix: 20
    defaultSubnetPrefix: 22
    # uniqueVirtualNetworkCidrs: on automatically for nico
  services:
    caas: {enabled: false}             # on by default
    vmaas: {enabled: false}
```

The pool and prefixes replace the fixed default CIDRs. `excludedIpv4Cidrs` must hold the services network and every range that NICo has no block for. The installation fails when `nico` is used with CaaS, VMaaS, FabricDomains, or unique ranges turned off, or without NICo as the bare-metal backend. It also fails when the pool is missing or overlaps the default cluster pod and service networks, which keeps clusters possible later. One installation uses one NICo site. The operator also checks the unique-range setting against the registration, and starts no jobs until they match.

The admin first prepares:

| System | Must have |
|---|---|
| Servers | NICo manages only the servers that tenants get. The management cluster, NICo's own servers, the services network's servers and future VM nodes stay outside it. OSAC cannot check this. |
| Both | The same ASN in route targets: NICo `datacenter_asn` = Netris default route-target prefix (0 to 65535) |
| NICo | Version 2.4 or later, DPUs in DPU mode, FNN on, stateful ACLs on, overlap off, a VNI range for explicit requests that covers what Netris assigns, and IP blocks that cover the ranges tenants may use |
| NICo | The routing profile above, and site-wide rules that always allow traffic to the services network |
| Netris | Version 4.21 or later, a SoftGate, the services VPC, and each server added as an unmanaged VTEP |

## Implementation

- **New:** role `osac.templates.nico` with the Edge tasks; its registration; Edge Manager support in the operator.
- **Changed (networking):** API checks, default networks, server address check, Netris VPC result, Helm checks.
- **Changed (BMaaS WG):** the NICo install job (draft osac#3494) accepts a VirtualNetwork and Subnet, not only one shared Flat VPC, and turns phone-home on for cloud-config images. When the install also connects the network, BMF skips the power cycle and still reports the network handoff as complete. This work is tracked under OSAC-7351.

| Design | What changes |
|---|---|
| Network Manager contract | Edge Manager, `l3` rules, when rule changes are done, the physical attachment lock |
| Unified Networking | A Subnet is not always an L2 domain; VirtualNetworks may not overlap when unique ranges are on |
| Default Networking | Each tenant can get a different default range |
| BMaaS networking | With NICo, installation runs on the tenant network, with no power cycle after the attach |
| NICo BMaaS (OSAC-7195) | A second mode: DPUs, OSAC networking on, and phone-home for cloud-config images. The Flat mode does not change. |

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| The OS never boots, cloud-config image | The install job times out; the groups are not switched | The job is retried; if it keeps failing, delete the server | Server is not Ready |
| The OS never boots, other image | Not detected | Delete and create again | Server is Ready but does not answer |
| A rule change fails halfway | Some servers have the new rules; the job is retried | Automatic | Group stays Updating |

### Gotchas

- With phone-home, NICo accepts only cloud-config user data, not scripts.
- Without phone-home, the tenant's groups can apply while the image is still being written. The site-wide rules keep the image server reachable, but first-boot downloads follow the tenant's rules.
- Without the site-wide rules, a tenant who blocks outgoing traffic can make a server unable to restart.
- NICo removes the Instance before it wipes the disks. The server is free only when its Machine is `Ready`.

## Validation Strategy

- **Lab, before we build:** (1) Netris and NICo exchange routes with a VNI from Netris, and two tenants cannot reach each other; (2) NAT and external IPs work, also between tenants; (3) large packets pass the gateway (NICo uses MTU 9000, SoftGate allows 3498); (4) a server installs from the services network, and restarts while its tenant blocks all outgoing traffic; (5) phone-home works with the temporary group.
- **Unit and integration, with fakes:** manager order, failures between managers, parallel overlapping creates, group and Helm checks, Netris-only sites.
- **E2E on hardware:** the `l3` conformance tests and a full server lifecycle. NICo's simulator tests only the API flow.

## Alternatives

- **One combined NICo and Netris role.** Every pair of products would need its own.
- **NICo as the Fabric Manager, with a separate gateway.** It does not match what the Fabric Manager means today.
- **Tenants choose L2 or L3 per Subnet.** Each site supports only one type.
- **NICo's overlap mode.** It forbids shared route targets, which the services network needs, and is not qualified for production.
- **Install first, connect later.** NICo's REST API does not move an installed server to another VPC, and restarts would still need a path to NICo.
- **VPC peering to the services network.** It needs an extra step in both systems for every new network.
- **A NATGateway for every server.** It uses an external IP per network, also for private ones.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Clusters on NICo sites | None yet | Start small. Cluster ingress needs BGP from each worker to its DPU, and OSAC must allow CaaS to be enabled after networks exist. |
| VMs on NICo sites | None yet | VM nodes would stay outside NICo and use EVPN, as today, because a NICo DPU accepts no EVPN from its server. Routing between VMs and servers is not designed. DPF on OpenShift, which runs the network on the DPU, does not support User Defined Networks or BGP yet. |
| Sites without Netris | None yet | Needs another gateway with high availability |
| FabricDomains with an Edge Manager | None yet | Not designed: how Netris would connect these servers' GPU ports |
| Several NICo sites | None yet | A NICo VPC belongs to one site |

## Open questions

1. Does the BMaaS WG accept the install job and BMF changes above?
2. How do we know that the OS booted? Proposal: phone-home for cloud-config images. For Ignition images we have no good signal, so accept `Ready` and document the limit.
3. Do the target sites run Netris 4.21 or later on Cumulus? Netris documents shared route targets only there.
