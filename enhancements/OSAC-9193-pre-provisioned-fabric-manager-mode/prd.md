# Pre-provisioned Fabric Manager Mode

| Field       | Value   |
|-------------|---------|
| Author(s)   | Guy Eizenberg |
| Jira        | OSAC-9193 |
| Date        | 2026-12-17 |

## Problem Statement

Customers who already operate a fabric (switches, routers, firewalls) and
want OSAC-managed VMs must choose between two inadequate options today:

- **Standalone Kubernetes networking (OSAC-7436):** works, but the
  external fabric is invisible to OSAC — no fabric-level VNI mapping,
  no pre-provisioned SNAT integration, no per-address DNAT.
- **Full Fabric Manager (OSAC-1433):** complete integration, but requires
  extensive provider-specific lifecycle automation, an Ansible
  collection, an execution environment image, and deep provider
  expertise — weeks of specialist work that most customers with static
  fabrics will never do.

The result: customers with pre-existing fabrics cannot adopt OSAC, or must
provision every tenant's networking manually outside OSAC with no tenant
lifecycle integration.

## In Scope

This mode is **VMaaS only**. The installation rejects BMaaS and CaaS
profiles when this manager is selected. The mode requires an `evpn`
network type and the standard OVN-Kubernetes Kubernetes manager.

- Tenant onboarding and default networking reaching READY, using
  pre-provisioned fabric resources
- VirtualNetwork, Subnet, and SecurityGroup lifecycle: create succeeds
  when the tenant's CIDR matches a pre-provisioned mapping entry
- ExternalIPPool and ExternalIP: the admin registers pre-provisioned
  pool CIDRs; OSAC allocates addresses from them
- NATGateway: outbound is always on via the pre-provisioned SNAT address
  (a documented limitation — see below)
- ExternalIPAttachment: supported through declared 1:1 per-address DNAT
  pairings; clear errors when no pairing matches
- **Provider owns fabric correctness.** The manager returns results from
  a mapping document; it does not verify the fabric matches the mapping.
  The provider is responsible for ensuring the mapping matches the
  deployed fabric before tenants onboard.

### Tenant-visible limits

- **Tenant capacity is capped by the mapping.** Every tenant onboarding
  claims one pre-provisioned VPC. The number of pre-provisioned VPC
  entries is the maximum number of tenants.
- **Tenant-created VirtualNetworks and Subnets work only when their CIDR
  matches a mapping entry.** A mismatch produces an error that names the
  resource, the requested CIDR, and the available CIDRs from the
  mapping — not a silent traffic failure.
- **The admin sees remaining capacity** — free versus claimed VPCs —
  in the OSAC CLI and UI, and can add capacity before tenants are
  blocked.
- **The mapping can be updated after install.** Adding entries extends
  capacity immediately. Removing an entry that a tenant currently claims
  is rejected with an error naming the claiming tenant.
- **Tenants with identical CIDRs are isolated.** Each pre-provisioned
  VPC is scoped to one tenant and carries its own VNI/VRF on the
  fabric. Two tenants who both use the default CIDR (for example,
  10.200.0.0/16) are isolated by the fabric's per-VPC VNI/VRF
  separation, not by unique CIDRs. The provider must configure this
  isolation when pre-provisioning the fabric.

## Out of Scope

- BMaaS and CaaS
- Dynamic per-VM fabric provisioning (the full Fabric Manager handles this)
- Fabric automation of any kind — this mode never writes to the fabric
- Deployments with no external fabric (use standalone Kubernetes networking)
- Fabric-state validation — the provider owns correctness
- Port-based ingress (sharing one ExternalIP across multiple services) —
  a potential future enhancement

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to pre-provision my fabric and
  declare the available VPCs, subnets, DNAT pairings, and ExternalIP
  pools in a mapping document, so that I can offer OSAC-managed VMs
  without developing a Fabric Manager.
- As a Cloud Provider Admin, I want to see how many pre-provisioned
  VPCs are free versus claimed in the OSAC CLI or UI, so that I can
  add capacity before tenant onboarding is blocked.
- As a Cloud Provider Admin, I want the installation to reject BMaaS
  and CaaS when this manager is selected, so that tenants are not
  promised bare-metal or cluster capabilities the mode cannot deliver.

### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to fill in a declarative
  mapping that declares which pre-provisioned VPCs, subnets, VNIs,
  ExternalIP pools, and DNAT pairings OSAC can use, so that tenants
  get working networking without per-tenant switch provisioning.
- As a Cloud Infrastructure Admin, I want to add new mapping entries
  after installation, so that capacity can grow without reinstalling.
- As a Cloud Infrastructure Admin, I want the system to reject removal
  of a mapping entry that a tenant currently claims with an error
  naming the tenant, so that live tenants are not silently broken.

### Tenant Admin

- As a Tenant Admin, I want to create and manage VMs on a
  pre-provisioned fabric, so that I can use OSAC's VM lifecycle even
  when the fabric is externally managed.
- As a Tenant Admin, I want an error that names my requested CIDR and
  the available CIDRs when I select a VirtualNetwork or Subnet CIDR
  that the mapping does not cover, so that I know immediately which
  CIDRs I can use.

### Tenant User

- As a Tenant User, I want my VM to have working same-subnet
  connectivity, so that I can communicate with other VMs on the same
  Subnet.
- As a Tenant User, I want to know which ExternalIP maps to my VM's
  address when inbound access is available, so that I can use it
  without guessing.
- As a Tenant User, I want an error that names the correct ExternalIP
  for my VM's address when I attach the wrong one, so that I can fix
  it immediately instead of experiencing a silent failure.

## Assumptions

- The customer's fabric is pre-provisioned before OSAC onboarding:
  VRFs, VNIs, VLANs, transit links, route targets, SNAT rules, and DNAT
  pairings are configured, stable, and match the mapping document.
- The VM gateway is served by OVN-Kubernetes; the pre-provisioned
  fabric need not serve a gateway for VMs.
- The fabric underlay carries frames of at least 1550 bytes
  (MTU 1500 for workloads).

## Documented Limitations

These are explicit limitations of the mode, not gaps to be fixed later:

### NATGateway

Outbound traffic is always on for VMs on a Subnet whose VPC has a
pre-provisioned SNAT binding — no NATGateway resource is required for
egress. Creating a NATGateway succeeds and records the pre-provisioned
SNAT address. Deleting a NATGateway has no effect on outbound traffic
(the fabric owns the SNAT rule).

The ExternalIP address shown in OSAC may differ from the actual egress
source address seen by external hosts. The admin must check the
fabric's actual egress address when configuring storage allowlists,
firewall rules, or any external system that filters by source IP.

### ExternalIPAttachment

Inbound access to a specific VM is supported only through declared
1:1 per-address DNAT pairings: the admin pre-provisions static DNAT
rules on the fabric and declares which internal address pairs with
which external address. Each pairing is 1:1 — all protocols, all
ports, bidirectional (traffic to the external address reaches the
internal address, and return traffic flows back). Pairings are
arbitrary; there is no ordering constraint.

When a tenant attaches an ExternalIP to a VM, the system validates
that the ExternalIP's address matches the declared pairing for the
VM's address:

- A match succeeds (the DNAT rule already exists on the fabric).
- A mismatch produces an error that names the requested ExternalIP,
  the VM's address, and the correct ExternalIP for that address.
- A VM whose address has no declared pairing has no inbound access;
  the tenant sees an error stating that no DNAT pairing exists for
  the VM's address.

Detaching an ExternalIP does not remove the DNAT rule (it persists
within the tenant's VPC until the VPC is released). Each external
address in a DNAT pairing is reserved exclusively for the VPC that
declares it; overlapping external addresses across VPCs are rejected
at mapping validation.

### Fabric-state correctness

The system does not verify that the fabric actually matches the mapping.
A typo in a VNI, a missing route-target export, or a VRF not extended
to a newly registered VM-hosting cluster all produce a READY resource
in OSAC that carries no traffic. The provider is responsible for
ensuring the mapping matches the deployed fabric before tenants onboard.

## Dependencies

- **OSAC-1433 (Network Manager Integration Contract):** this mode
  operates within the contract's framework, with the deviations
  documented above.
- **OSAC-7068 (Conformance Suite):** a mapping-based manager passes
  conformance only if the mapping is pre-configured to match the
  suite's test CIDRs. The conformance profile for this mode would need
  its own mapping fixtures; the mock manager covers no-fabric testing.
- **OVN-Kubernetes Kubernetes Manager:** this mode runs with the
  standard OVN-Kubernetes manager for the `evpn` network type.
