# Additional VM Interfaces on the Provider's Routed Fabric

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

The [Unified Networking PRD](/enhancements/OSAC-1433-unified-networking/prd.md) and the [VMaaS Networking PRD](/enhancements/OSAC-1435-vmaas-networking/prd.md) define what a tenant can ask for: a VM with one primary interface and additional interfaces on separate networks. A deployment can only accept such a request when something builds those additional networks on the clusters where VMs run and connects them to the provider's fabric. This PRD covers that part for deployments on the provider's routed fabric: what the Cloud Infrastructure Admin prepares and can verify, what tenants get from an additional interface, and the limits users observe.

Without it, the tenant-facing capability has nothing to deliver it on deployments on the provider's routed fabric, and every such deployment stays limited to one interface per VM.

## In Scope

- Deployments with VMaaS enabled on the provider's routed fabric whose fabric provider serves addressing for VM interfaces. The capability is chosen per deployment at installation; a deployment that does not choose it behaves as today.
- Additional interfaces of VMs: up to seven per VM beside its primary interface, each on a network created for additional interfaces. IPv4 only.
- Every VM-hosting cluster of the deployment, each prepared once for the capability before tenants are placed on it.

## Out of Scope

- **A VM's primary interface** — provided by [the networking for VMs' primary interfaces](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/prd.md), unchanged.
- **Additional interfaces for bare-metal instances and Clusters** — they keep one interface.
- **External access through an additional interface** — no ExternalIP, no outbound address translation and no default route; these stay on the primary interface.
- **Adding or removing an interface on an existing VM** — a VM's interfaces are chosen when it is created.
- **Deployments without a provider fabric or with provider networking disabled** — they keep one interface per VM.
- **A fabric provider that does not serve addressing for VM interfaces** — the capability cannot be chosen with it.
- **Configuring the fabric provider's side** of the connection (its peering with the VM hosts and how it joins these networks to its own) — it stays the fabric provider's work, agreed with the Cloud Infrastructure Admin. The VM hosts' side is prepared as part of preparing each VM-hosting cluster.
- **IPv6 and dual-stack.**

## User Stories

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to choose at installation whether a deployment offers additional VM interfaces, so that only deployments whose fabric and clusters are prepared for them expose the capability to tenants.

- As a Cloud Infrastructure Admin, I want the deployment to report clearly, before any tenant uses it, that my choice cannot work (for example because the fabric provider does not serve addressing for VM interfaces, or because VM networking itself is not set up), so that I do not learn it from a tenant's failed VM.

- As a Cloud Infrastructure Admin, I want a documented list of what to prepare on each VM-hosting cluster and what to agree with the fabric provider (a second fabric connection per host, the connection details, and an address range for those connections that overlaps no other cluster's), so that I can prepare a cluster before it serves tenants.

- As a Cloud Infrastructure Admin, I want to see for each VM-hosting cluster whether it is ready for additional interfaces, with a reason that names the missing piece, so that I can fix a cluster before tenants are placed on it.

- As a Cloud Infrastructure Admin, I want documented diagnostics for an additional interface that has no address or no connectivity, so that I can tell a cluster problem from a fabric problem.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to see whether a deployment offers additional VM interfaces, so that I can tell tenants what they can order there.

### Tenant Admin

- As a Tenant Admin, I want to create a network for additional interfaces, with Subnets and SecurityGroups, the same way I create any other network, so that I can build a management or storage network without learning a second workflow.

### Tenant User

- As a Tenant User, I want each additional interface of my VM to get an address from its Subnet automatically and no default route, so that the VM's outbound traffic and external access stay on its primary interface.

- As a Tenant User, I want my VMs on the same Subnet of an additional network to reach each other whichever hosts they run on, and nothing outside that network to reach them through it, so that the network is as private as I designed it.

- As a Tenant User, I want the SecurityGroups I choose for an additional interface to apply to that interface from the moment the VM starts, with everything else blocked, so that an additional network is never an unfiltered side door into my VM.

- As a Tenant User, I want my VM's additional interfaces to keep their addresses and connectivity through a live migration, so that host maintenance does not interrupt my workload.

- As a Tenant Admin or Tenant User, I want deleting a VM or a network for additional interfaces to remove everything that was built for it, so that the capacity is free for my next network.

## Assumptions

- The fabric provider serves the gateway and automatic address assignment for VM interfaces on these networks, and keeps a VM's address stable while the VM exists.
- Every VM host has a network port toward the fabric, or a dedicated share of one, that can be dedicated to this capability.
- VM images used with additional interfaces request an address automatically on every interface. Windows images do by default; Linux images depend on their network configuration. An interface whose guest never asks has no address, and the VM is not reported ready.
- The Cloud Infrastructure Admin completes the documented preparation of a VM-hosting cluster before tenants are placed on it.

## Dependencies

- **Unified Networking (OSAC-1433) and VMaaS Networking (OSAC-1435):** define the tenant-facing behavior: the two interface roles of a network, a VM's primary and additional interfaces, and how each interface's address is shown.
- **Network Manager Integration Contract (OSAC-1433):** defines what the fabric provider must do for these networks (carry each Subnet, serve its gateway and addressing, report each interface's address) and how a provider declares that it can.
- **The networking for VMs' primary interfaces (OSAC-4291):** provides each VM's primary interface and the place on the VM-hosting cluster where the VM runs. This capability needs it selected.
- **Remote VM cluster networking (OSAC-7305):** reports per VM-hosting cluster whether tenant networking is ready; that readiness includes this capability's preparation when the deployment chose it.
- **An upstream networking release:** the capability needs an upstream networking release that can carry many of these networks over one connection per host. Availability of that release gates this capability's release.
- **The fabric provider's support for addressing VM interfaces:** the lab and this capability's release depend on the fabric provider OSAC's lab uses closing its open gaps in serving addresses to VM interfaces ([implementation status of the lab fabric's integration](/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md#implementation-status)). Until then, deployments on that fabric provider do not offer additional interfaces.
- **The VM-hosting clusters' networking and virtualization platform:** must support attaching VM interfaces to a host-level network and applying policy to them.
- **Lab validation:** the combination of the two projects above is not documented by either. The capability is released only after the lab checks named in the [design](design.md#provisional-until-lab-verified) pass.

## Known Limitations

- **Number of networks** — a VM-hosting cluster carries at most 4093 Subnets for additional interfaces across all tenants. A Subnet beyond that fails with a message that says so.
- **Address spoofing inside a Subnet** — on an additional interface the platform checks the sender's hardware address, not its IP address. A VM can therefore send from another address of its own Subnet. Traffic it sends from an address outside its Subnet does not leave the Subnet, and SecurityGroup rules still apply.
- **ICMP-only SecurityGroup rules** — not offered while this capability is selected, as with VM primary interfaces today. A rule for all protocols includes ICMP.
- **Routes beyond the Subnet** — an additional interface gets a route to its own Subnet only. To reach another Subnet of the same network through it, the guest needs a route, which the tenant configures in the guest or the provider's fabric offers with the address.
- **Name servers come from the primary interface** — a VM keeps the name servers of its primary interface; an additional interface is not expected to supply any.
- **Addresses appear after boot** — an additional interface's address is shown once the guest has obtained it; a VM is reported ready only when every interface has its address.
- **Another VM can answer address requests on a Subnet** — a VM whose SecurityGroups allow it to send address-assignment replies can answer the requests of other VMs on the same Subnet of an additional network. The platform cannot block it on the VM host; the fabric provider should filter such replies on its fabric.
- **Bare-metal servers do not share these networks** — only VM additional interfaces attach to a network created for additional interfaces.
