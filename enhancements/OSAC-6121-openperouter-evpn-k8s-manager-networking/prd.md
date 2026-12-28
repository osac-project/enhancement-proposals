# Secondary VM Interfaces on the Provider's Routed Fabric

| Field       | Value   |
|-------------|---------|
| Author(s)   | Dan Manor (dmanor@redhat.com) |
| Jira        | https://redhat.atlassian.net/browse/OSAC-6121 |
| Date        | 2026-12-02 |

This PRD inherits the [Unified Networking deployment support
boundary](/enhancements/OSAC-1433-unified-networking/prd.md#deployment-support-boundary)
and the [Unified Networking hub support
boundary](/enhancements/OSAC-1433-unified-networking/prd.md#networking-hub-support-boundary):
the deployment is connected, it has one control-object hub, and all of a
tenant's VMs and tenant networking run on the one VM-hosting cluster the Cloud
Provider Admin assigned to that tenant.

## Problem Statement

An OSAC VM has one network interface. Workloads that keep kinds of traffic apart need more: a management network beside the service network, a storage or backup network, a network shared with an appliance. Each of these is a separate, isolated network, and the VM needs an interface on each. Tenants cannot build such VMs today, so providers cannot offer OSAC VMs to customers whose workloads are designed that way.

The [Unified Networking PRD](/enhancements/OSAC-1433-unified-networking/prd.md) and the [VMaaS Networking PRD](/enhancements/OSAC-1435-vmaas-networking/prd.md) define what a tenant can ask for: a VM with one primary interface and secondary interfaces on separate networks. A deployment can only accept such a request when something builds those secondary networks on the clusters where VMs run and connects them to the provider's fabric. This PRD covers that part for deployments on the provider's routed fabric: what the Cloud Infrastructure Admin prepares and can verify, what tenants get from a secondary interface, and the limits users observe.

Without it, the tenant-facing capability has nothing to deliver it on deployments on the provider's routed fabric, and every such deployment stays limited to one interface per VM.

## In Scope

- Deployments with VMaaS enabled on the provider's routed fabric. The capability is chosen per deployment at installation; a deployment that does not choose it behaves as today.
- Two ways to address a secondary interface, chosen per Subnet: automatically, with an address the platform assigns, or by the tenant, who sets the address inside the VM, for example through its console. Neither needs the fabric provider to serve addresses to VMs.
- Secondary interfaces of VMs: up to seven per VM beside its primary interface, each on a network created for secondary interfaces. IPv4 only.
- Every VM-hosting cluster of the deployment, each prepared once for the capability before tenants are placed on it.

## Out of Scope

- **A VM's primary interface** — provided by [the networking for VMs' primary interfaces](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/prd.md), unchanged.
- **Secondary interfaces for bare-metal instances and Clusters** — they keep one interface.
- **External access through a secondary interface** — no ExternalIP, no outbound address translation and no default route; these stay on the primary interface.
- **Adding or removing an interface on an existing VM** — a VM's interfaces are chosen when it is created.
- **Deployments without a provider fabric or with provider networking disabled** — they keep one interface per VM.
- **Configuring the fabric provider's side** of the connection (its peering with the VM hosts and how it joins these networks to its own) — it stays the fabric provider's work, agreed with the Cloud Infrastructure Admin. The VM hosts' side is prepared as part of preparing each VM-hosting cluster.
- **IPv6 and dual-stack.**

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to choose at installation whether a deployment offers secondary VM interfaces, so that only deployments whose fabric and clusters are prepared for them expose the capability to tenants.

- As a Cloud Infrastructure Admin, I want the deployment to report clearly, before any tenant uses it, that my choice cannot work (for example because VM networking itself is not set up), so that I do not learn it from a tenant's failed VM.

- As a Cloud Infrastructure Admin, I want a documented list of what to prepare on each VM-hosting cluster and what to agree with the fabric provider (a second fabric connection per host with its address, the connection details, and an address range for those connections that overlaps no other cluster's), so that I can prepare a cluster before it serves tenants.

- As a Cloud Infrastructure Admin, I want to see for each VM-hosting cluster whether it is ready for secondary interfaces, with a reason that names the missing piece, so that I can fix a cluster before tenants are placed on it.

- As a Cloud Infrastructure Admin, I want documented diagnostics for a secondary interface that has no address or no connectivity, so that I can tell a VM host problem from a fabric problem.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to see whether a deployment offers secondary VM interfaces, so that I can tell tenants what they can order there.

### Tenant Admin

- As a Tenant Admin, I want to create a network for secondary interfaces, with Subnets and SecurityGroups, the same way I create any other network, so that I can build a management or storage network without learning a second workflow.

### Tenant User

- As a Tenant User, I want each secondary interface of my VM to get an address from its Subnet automatically and no default route, so that the VM's outbound traffic and external access stay on its primary interface.

- As a Tenant User, I want a Subnet on which the platform assigns no addresses, so that I can set each VM's address on it myself, inside the VM, and the systems I manage it from find it at the address I planned, without any address server on that network.

- As a Tenant User, I want my VMs on the same Subnet of a secondary network to reach each other whichever hosts they run on, VMs on other Subnets of the same network to reach them through the Subnet's gateway, and nothing outside that network to reach them through it, so that the network is as private as I designed it.

- As a Tenant User, I want the SecurityGroups I choose for a secondary interface to apply to that interface from the moment the VM starts, with everything else blocked, so that a secondary network is never an unfiltered side door into my VM.

- As a Tenant User, I want my VM's secondary interfaces to keep their addresses and connectivity through a live migration, so that host maintenance does not interrupt my workload.

- As a Tenant Admin or Tenant User, I want deleting a VM or a network for secondary interfaces to remove everything that was built for it, so that the capacity is free for my next network.

## Assumptions

- The platform serves the gateway of these networks on the VM hosts, and assigns automatic addresses itself, keeping a VM's address stable while the VM exists, also through restarts and live migration. The fabric provider carries the networks and routes them to its own systems; it serves no addresses and no gateway for VM interfaces.
- Every VM host has a network port toward the fabric, or a dedicated share of one, that can be dedicated to this capability, and an address on it agreed with the fabric provider.
- On a Subnet with automatic addresses, the VM's image or the tenant turns on automatic addressing on the secondary interface; the platform configures nothing inside the VM. Until then the interface does not work, and the VM may show its address anyway or stay not ready.
- On a Subnet without automatic addresses the tenant plans the addresses and can log in to each VM, through its console or its primary interface, to set them.
- The Cloud Infrastructure Admin completes the documented preparation of a VM-hosting cluster before tenants are placed on it.

## Dependencies

- **Unified Networking (OSAC-1433) and VMaaS Networking (OSAC-1435):** define the tenant-facing behavior: the two interface roles of a network, a VM's primary and secondary interfaces, and how each interface's address is shown.
- **Network Manager Integration Contract (OSAC-1433):** defines what the fabric provider must do for these networks: carry each Subnet and route each network to its own systems. It asks the fabric provider for no address or gateway service for VM interfaces, so any fabric provider that supports the routed fabric, including the one OSAC's lab uses, can offer secondary interfaces.
- **The networking for VMs' primary interfaces (OSAC-4291):** provides each VM's primary interface and the place on the VM-hosting cluster where the VM runs. This capability needs it selected.
- **Remote VM cluster networking (OSAC-7305):** reports per VM-hosting cluster whether tenant networking is ready; that readiness includes this capability's preparation when the deployment chose it.
- **The VM-hosting clusters' networking and virtualization platform:** must support attaching VM interfaces to a host-level network, assigning their addresses and keeping them through live migration, and applying policy to them.
- **Lab validation:** the combination of upstream networking components these networks use on the VM hosts is not documented by their projects. The capability is released only after the lab checks named in the [design](design.md#provisional-until-lab-verified) pass.

## Known Limitations

- **Number of networks** — every network and every Subnet for secondary interfaces adds network configuration to every VM host of its cluster, across all tenants. The release states the numbers of such networks and Subnets per cluster that were tested.
- **Address spoofing on Subnets without automatic addresses** — on such a Subnet the platform checks the sender's hardware address, not its IP address. A VM there can therefore send from another address, and that traffic can reach other Subnets of the same network, never another network. SecurityGroup rules still apply, but a rule that allows an address of the same network, on any of its Subnets, does not tell that address apart from a VM on such a Subnet that sends with it. On automatically addressed Subnets the platform drops traffic from any address but the VM's own.
- **One fabric connection per VM host** — secondary interfaces use one connection from each VM host to the provider's fabric. If it fails, the secondary interfaces of the VMs on that host lose connectivity until it is repaired; their primary interfaces are affected only when both use the same physical port.
- **ICMP-only SecurityGroup rules** — not offered while this capability is selected, as with VM primary interfaces today. A rule for all protocols includes ICMP.
- **Routes beyond the Subnet** — a secondary interface gets a route to its own Subnet only. To reach another Subnet or network through it, the guest needs a route, which the tenant configures in the guest.
- **Name servers come from the primary interface** — a VM gets its name servers from its primary interface; a secondary interface may offer the platform's name servers too, and the tenant ignores them there.
- **The platform cannot confirm the guest's address** — an automatically assigned address is known and shown once the VM is placed on a host, and a VM is reported ready only when every such interface has its address; the platform cannot confirm that the guest applied it.
- **Tenant-set addresses are the tenant's to manage** — where the tenant sets the address inside the VM, the platform does not show it, check it, or detect two VMs that use the same one, and it reports the VM ready without it. The tenant sets it on each VM, and again after recreating one.
- **Bare-metal servers do not share these networks** — only VM secondary interfaces attach to a network created for secondary interfaces.
