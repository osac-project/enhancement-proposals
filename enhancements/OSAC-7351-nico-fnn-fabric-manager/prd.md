# Tenant Networking on NICo Servers

| Field | Value |
|-------|-------|
| Author(s) | danmanor |
| Jira | [OSAC-7351](https://redhat.atlassian.net/browse/OSAC-7351) |
| Date | 2026-12-30 |
| Target milestone | To be agreed. 0.7 was proposed for a smaller scope. |

This PRD builds on the draft by vladikr in [#589](https://github.com/osac-project/enhancement-proposals/pull/589) and adds external IPs and outbound internet access, which default networks need.

## Problem Statement

A cloud provider can offer bare-metal servers managed by NVIDIA Infra Controller (NICo) through OSAC ([OSAC-7195](../OSAC-7195-nico-bmaas-integration/prd.md)), but only with OSAC networking turned off for the whole installation. All tenants' servers then share one provider network, and the provider must keep tenants apart in some other way. Tenants cannot choose a network for a server, see its address in OSAC, control who reaches it, or give it an external IP.

Providers buy these servers, often with expensive GPUs, to rent them to several customers. Without tenant networking they cannot offer them as an isolated, self-service product.

## In Scope

- Bare-metal servers that NICo manages, at a site where Netris runs the rest of the network.
- The networking that tenants already have on other sites: VirtualNetworks, Subnets, SecurityGroups, external IPs, outbound internet access, and a ready default network for each new tenant.
- Connected IPv4 sites, with one NICo site per OSAC installation.
- An option for the provider to give every tenant network a unique address range. NICo sites need it. Any other site can turn it on.

Tenants see these differences on NICo sites:

- Servers in one Subnet reach each other by IP address. Software that depends on network broadcast does not work.
- A Subnet holds about half as many servers as on other sites.
- Two networks cannot use overlapping address ranges, even when they belong to different tenants.
- A few SecurityGroup rule combinations are not supported, and OSAC rejects them with an explanation.

## Out of Scope

- Clusters on NICo sites. They are a later step, and adding them to a running installation needs more work.
- Virtual machines on NICo sites.
- Sites where something other than Netris runs the rest of the network.
- Dedicated GPU-to-GPU networks (FabricDomains).
- Several NICo sites in one installation, or NICo servers together with other kinds of bare-metal servers.
- IPv6 and disconnected sites.
- Private OS images. Every tenant can download the images that the provider offers for these servers.
- Turning on tenant networking in an installation that already runs NICo servers without it.

## User Stories

### Tenant User

- As a Tenant User, I want to order a NICo server on a Subnet I choose and see its address, so that I can use it without knowing which system manages it.
- As a Tenant User, I want to order a server without choosing a network and get my tenant's default network, so that I can start quickly.
- As a Tenant User, I want to give my server an external IP and let it reach the internet, so that my customers can use it and it can download software.
- As a Tenant User, I want OSAC to report a server as ready only when my SecurityGroups protect it and, for images that can report it, when its operating system is running, so that I never use an unprotected server and know when I can log in.
- As a Tenant User, I want a clear message when a Subnet has no room for another server, so that I know to choose or create another one.

### Tenant Admin

- As a Tenant Admin, I want to create VirtualNetworks, Subnets and SecurityGroups in the same way as on any OSAC site, so that my team does not need to learn a new process.
- As a Tenant Admin, I want other tenants to have no access to my private networks, so that I can run sensitive workloads on shared infrastructure.
- As a Tenant Admin, I want to change SecurityGroup rules and have them apply to running servers, so that I can react to a security problem without replacing servers.
- As a Tenant Admin, I want OSAC to reject an address range that is taken, or rules that the site cannot enforce, as soon as I ask, so that I can fix it before ordering servers.
- As a Tenant Admin, I want to see how Subnets behave on this site before I order, so that I can check that my software will work.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to choose Netris and NICo when I install OSAC and get a clear error if the settings do not fit together, so that I do not find the problem when a tenant orders a server.
- As a Cloud Infrastructure Admin, I want one list of what the site must have before the installation, so that I can prepare NICo, Netris and the operating system images.
- As a Cloud Infrastructure Admin, I want to require unique address ranges on any site, so that I can connect tenants to shared services or a company network without address conflicts.
- As a Cloud Infrastructure Admin, I want to see why a server's network is not ready and which system failed, so that I can fix it.

### Cloud Provider Admin

- As a Cloud Provider Admin, I want each new tenant to get a working default network automatically, so that onboarding needs no manual network setup.

## Assumptions

- Netris and NICo can share tenant networks with each other. Nobody has tested this yet, and it must be proven in a lab before the feature is built.
- The target sites have the Netris version and the switches that this needs.
- Servers that tenants get have NICo-managed network cards. The management cluster, NICo's own servers and shared services are not managed by NICo.

## Dependencies

- **NICo bare-metal servers ([OSAC-7195](../OSAC-7195-nico-bmaas-integration/prd.md)):** ordering, installing and releasing a NICo server. It must be extended to install a server on a tenant's network. That work is part of OSAC-7351, with the bare-metal team reviewing.
- **[Unified networking](../OSAC-1433-unified-networking/prd.md) and [bare-metal networking](../OSAC-1437-bmaas-networking/prd.md):** the tenant experience that this feature brings to NICo sites.
- **[Default networking](../OSAC-1433-default-networking/prd.md):** it says today that all tenants get the same default address range. On sites with unique ranges, each tenant gets a different one.
