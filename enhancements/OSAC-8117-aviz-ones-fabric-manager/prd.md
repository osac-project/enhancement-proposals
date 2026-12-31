# Fabric Manager — Aviz ONES

| Field       | Value   |
|-------------|---------|
| Author(s)   | Sutharsan <sutharsan@aviznetworks.com> |
| Jira        | https://redhat.atlassian.net/browse/OSAC-8117 |
| Date        | 2026-11-24 |
| Updated     | 2026-12-08 |

This PRD inherits the [Unified Networking deployment support
boundary](/enhancements/OSAC-1433-unified-networking/prd.md#deployment-support-boundary)
(connected, IPv4 deployments) and the [networking hub support
boundary](/enhancements/OSAC-1433-unified-networking/prd.md#networking-hub-support-boundary)
(one provider-owned hub). The [Network Manager Integration
Contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/prd.md)
defines what every Fabric Manager provides; this PRD covers the Fabric Manager
for providers whose data-center fabric is managed by Aviz ONES. Aviz Networks
maintains the manager, and OSAC ships it in its own release.

This phase delivers bare-metal servers, with their external addresses and
outbound internet access. VMs follow in a later phase.

## Problem Statement

A cloud provider whose data-center fabric is managed by Aviz ONES needs that
fabric to carry its tenants' bare-metal servers: private networks, addresses,
external addresses, outbound internet access and isolation, all through the
OSAC networking API. OSAC ships Netris and agentless VLAN Fabric Managers, but
no published document says what a provider gets from an ONES manager, what the
provider prepares, and where it behaves differently from other OSAC
deployments. Without that, a Cloud Infrastructure Admin cannot judge whether
ONES fits a deployment, a tenant cannot tell which protections apply to bare
metal, and reviewers cannot check the manager against an agreed behavior.

## In Scope

- One Aviz ONES Fabric Manager serves bare-metal servers on an ONES-run
  fabric, through the existing OSAC networking API.
- Isolation, addressing, external addresses and outbound access for
  bare-metal servers ([Requirements](#requirements)).
- Default networking: a new tenant gets its default network, external address
  and outbound access on an ONES deployment like on any other.
- Installation from OSAC's own release: the provider selects ONES and supplies
  its ONES settings.
- A published list of the provider's installation prerequisites, the settings,
  and every place where ONES differs from other OSAC deployments
  ([Limits on ONES](#limits-on-ones)).

## Out of Scope

- VMs, and VMs sharing a network with bare-metal servers. VMs are the next
  phase.
- Clusters (CaaS).
- SecurityGroup filtering of bare-metal servers on the ONES fabric.
- Per-network DNS settings and IPv6.
- Building or upgrading ONES, the switches and the gateways; these stay
  provider work.

## Requirements

| ID | Requirement | Phase |
|---|---|---|
| R1 | A provider installs the ONES manager from OSAC's release by selecting ONES and supplying its ONES settings; a missing or wrong setting is reported by name. | 1 |
| R2 | Each VirtualNetwork is isolated on the fabric from every other VirtualNetwork, of the same tenant or another, even one with the same address range. | 1 |
| R3 | A Subnet's address range is the range its bare-metal servers get addresses from. | 1 |
| R4 | VMs and bare-metal servers share a Subnet and reach each other. | Next |
| R5 | A bare-metal server ordered on a Subnet gets an address from that Subnet automatically, shows it in the server's details, and returns to the provider's idle pool when released. | 1 |
| R6 | OSAC never changes or deletes a fabric object outside its own scope, even one with a matching name, and never blocks a tenant's delete because of such an object. | 1 |
| R7 | A failed operation shows in the resource's status with a plain message that says whether OSAC retries and what to fix, and an interrupted operation completes on its retry. | 1 |
| R8 | Every ONES difference a tenant or admin can observe is published before installation, and OSAC reports it where it applies (for example, that SecurityGroups do not filter bare-metal servers). | 1 |
| R9 | The manager passes OSAC's shared bare-metal networking checks and handles the provider's expected number of tenant networks and servers. | 1 |
| R10 | A provider's external address pools give tenants external addresses; a tenant can make a bare-metal server reachable from outside through one, and a network's outbound traffic leaves through one address the tenant knows. | 1 |

## Limits on ONES

What a tenant sees differently on an ONES deployment. The installation guide
repeats this list.

- **One Subnet per VirtualNetwork.** A second Subnet in the same
  VirtualNetwork is refused, so there is no routing between Subnets of one
  VirtualNetwork (a departure from Unified Networking FR-1). A tenant who
  needs two address ranges creates two VirtualNetworks.
- **Whole servers join a network.** Choosing a server's network port does not
  change which ports join: every tenant-facing port of the server joins the
  VirtualNetwork. The provider cables one tenant-facing port per server, or
  configures only one of them for automatic addressing.
- **Servers of one VirtualNetwork share a GPU network.** The servers of one
  VirtualNetwork also share their GPU (east-west) network, isolated from every
  other VirtualNetwork. Tenants cannot shape that network in this phase.
- **No SecurityGroup filtering of bare-metal servers.** SecurityGroups can be
  created and attached, but they do not filter bare-metal servers; the host
  itself is the only filter.
- **A server's address can show before the server uses it.** Until ONES
  reports active leases, the address in a server's details is the one ONES
  assigned, which may appear shortly before the server has taken it.
- **External addresses arrive with Tech Preview.** In Dev Preview, an external
  address, its attachment to a server, and outbound access for a network with
  no server yet stay pending and OSAC keeps retrying them; outbound access for
  a network with servers works.

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want ONES-backed fabrics offered as a supported
  networking option so that customers standardized on Aviz can adopt OSAC
  without replacing their fabric.
- As a Cloud Provider Admin, I want to know that this phase covers bare-metal
  servers, with external addresses and outbound access, and that VMs follow,
  so that I can set customer expectations before onboarding.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to select ONES as the Fabric Manager
  at installation and supply my ONES endpoint and credentials so that OSAC
  networking runs on the fabric I already run in ONES.
- As a Cloud Infrastructure Admin, I want a documented list of what I must
  prepare in ONES before installation so that the first tenant network works
  without trial and error.
- As a Cloud Infrastructure Admin, I want every OSAC object in ONES named
  after the OSAC resource it belongs to so that I can find the ONES objects of
  any OSAC resource from the ONES console.
- As a Cloud Infrastructure Admin, I want an external address pool I create in
  OSAC to become usable addresses on the ONES fabric so that tenants can get
  external addresses from it.
- As a Cloud Infrastructure Admin, I want a failed ONES operation to show in
  the resource's status with a plain message that says whether OSAC will retry
  and what to fix so that I can repair settings or fabric objects without
  reading job logs.
- As a Cloud Infrastructure Admin, I want OSAC to refuse to change an ONES
  tenant of another VirtualNetwork or of the provider, even one with a
  matching name, so that tenant networks never take over objects outside
  their own scope.

### Tenant Admin / Tenant User

- As a Tenant Admin, I want my tenant to get its default network, external
  address and outbound access when it is created so that my first bare-metal
  server is reachable without extra setup.
- As a Tenant Admin or Tenant User, I want each VirtualNetwork I create to be
  isolated on the fabric from every other VirtualNetwork, even one with the
  same address range, so that my traffic never reaches another network.
- As a Tenant Admin or Tenant User, I want a bare-metal server I order on a
  Subnet to get an address from that Subnet automatically and see it in the
  server's details so that I can connect to it without manual setup.
- As a Tenant Admin or Tenant User, I want to attach an external address to a
  bare-metal server so that clients outside my network can reach it.
- As a Tenant Admin or Tenant User, I want my VirtualNetwork's outbound traffic
  to leave through one external address so that my workloads can reach the
  internet and I know which address remote services see.
- As a Tenant Admin or Tenant User, I want to know before I create anything
  what an ONES deployment does differently, including that SecurityGroups do
  not filter my bare-metal servers, so that I plan my networks and protect my
  servers another way.

## Assumptions

- ONES keeps the network identifiers it assigns for the whole life of a
  network, so tenant networks keep working across ONES restarts and upgrades.
- The provider's upstream network accepts the external addresses the ONES
  gateway announces, so external addresses are reachable from the internet.
- For the VM phase: the ONES fabric can exchange routes with the hub nodes the
  way OSAC expects.

## Dependencies

- **Network Manager Integration Contract (OSAC-1433):** defines what this
  manager implements and the checks it passes.
- **BMaaS networking (OSAC-1437):** bare-metal servers on ONES depend on BMaaS
  moving servers between networks and reporting their addresses.
- **OSAC support for bare metal without SecurityGroup filtering:** OSAC must
  report on a network class that SecurityGroups do not filter its bare-metal
  servers; the contract accepts this but OSAC does not implement it yet.
- **A supported ONES release:** with the ONES capabilities the design lists,
  delivered by Aviz.
- **Provider fabric preparation:** an ONES fabric for OSAC, a provisioning
  network that holds idle servers and gives them internet access, and an
  internet uplink on the ONES gateway that the provider's upstream accepts.
