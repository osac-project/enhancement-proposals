# Pre-provisioned Fabric Manager Mode

| Field       | Value   |
|-------------|---------|
| Author(s)   | Guy Eizenberg |
| Jira        | OSAC-9193 |
| Date        | 2026-12-23 |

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
- NATGateway: outbound is always on via the VPC's pre-provisioned SNAT
  address (a documented limitation — see below)
- ExternalIPAttachment: VMs on externally accessible subnets are
  reachable from the moment they boot; attachment is a no-op that
  reflects the actual external address (see below)
- **Provider owns fabric correctness.** The manager returns results from
  a mapping document; it does not verify the fabric matches the mapping.
  The provider is responsible for ensuring the mapping matches the
  deployed fabric before tenants onboard.

### Tenant-visible limits

- **Tenant capacity is capped by the mapping.** Every tenant onboarding
  claims one pre-provisioned VPC entry. The number of pre-provisioned
  VPC entries is the maximum number of VirtualNetworks (including the
  default networking VPC claimed at onboarding). A tenant with three
  VirtualNetworks uses three entries.
- **Subnets are externally accessible or internal.** Subnets designated
  as externally accessible in the mapping are visible to tenants
  through the corresponding ExternalIPPool. VMs on externally
  accessible subnets are reachable from outside from the moment they
  boot — no ExternalIP attachment is required for the network path.
- **Tenant-created VirtualNetworks and Subnets work only when their CIDR
  matches a mapping entry.** A mismatch causes the resource to reach
  FAILED with a message stating the CIDR is not available in
  pre-provisioned mode.
- **The admin sees remaining capacity** by inspecting the mapping in the
  OSAC namespace, and can add capacity before tenants are blocked.
- **The mapping can be updated after install.** Adding entries extends
  capacity immediately. Removing an entry that a tenant currently claims
  is rejected with an error naming the claiming tenant.
- **Released VPCs with external subnets enter a hold period.** When a
  VirtualNetwork with externally accessible subnets is released, it
  enters a hold period (default 14 days, configurable). During the
  hold, the VPC cannot be claimed by new tenants. The admin removes
  DNAT rules from the fabric during this period and can manually
  release the hold early or extend it. After the hold expires, the VPC
  returns to the available pool as internal-only.
- **CIDR visibility is configurable.** The cloud provider admin can
  optionally configure whether tenant-facing error messages include the
  list of available CIDRs (a per-deployment setting in the mapping).

## Out of Scope

- BMaaS and CaaS
- Dynamic per-VM fabric provisioning (the full Fabric Manager handles this)
- Fabric automation of any kind — this mode never writes to the fabric
- Deployments with no external fabric (use standalone Kubernetes networking)
- Fabric-state validation — the provider owns correctness
- Per-VM ExternalIP attachment as a network-provisioning step — in this
  mode, attachment is for API visibility only; the network path is
  always active on externally accessible subnets
- Port-based ingress (sharing one ExternalIP across multiple services) —
  a potential future enhancement

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to pre-provision my fabric and
  declare the available VPCs, subnets, DNAT pairings, and ExternalIP
  pools in a mapping document, so that I can offer OSAC-managed VMs
  without developing a Fabric Manager.
- As a Cloud Provider Admin, I want to see how many pre-provisioned
  VPCs are free versus claimed by inspecting the mapping, so that I
  can add capacity before tenant onboarding is blocked.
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
- As a Cloud Infrastructure Admin, I want released VPCs with external
  subnets to enter a hold period, so that a new tenant cannot inherit
  the previous tenant's DNAT exposure.

### Tenant Admin

- As a Tenant Admin, I want to create and manage VMs on a
  pre-provisioned fabric, so that I can use OSAC's VM lifecycle even
  when the fabric is externally managed.
- As a Tenant Admin, I want a clear error when I select a
  VirtualNetwork or Subnet CIDR that the mapping does not cover, so
  that I know the CIDR is not available.

### Tenant User

- As a Tenant User, I want my VM on an externally accessible subnet to
  be reachable from outside without attaching an ExternalIP, so that
  inbound access just works.
- As a Tenant User, I want to see which external address maps to my
  VM when I attach an ExternalIP, so that I know where to connect.
- As a Tenant User, I want a clear error when my VM's subnet is not
  externally accessible, so that I understand the constraint
  immediately.

## Assumptions

- The customer's fabric is pre-provisioned before OSAC onboarding:
  VRFs, VNIs, VLANs, transit links, route targets, SNAT rules, and
  DNAT pairings are configured, stable, and match the mapping document.
- The VM gateway is served by OVN-Kubernetes; the pre-provisioned
  fabric need not serve a gateway for VMs.
- The fabric underlay carries frames of at least 1550 bytes
  (MTU 1500 for workloads).
- The DNAT pairings for each externally accessible subnet cover every
  VM address that needs inbound access. Addresses without a declared
  pairing are not externally reachable.

## Documented Limitations

These are explicit limitations of the mode, not gaps to be fixed later:

### NATGateway

Outbound traffic is always on for VMs on a Subnet whose VPC has a
pre-provisioned SNAT binding — no NATGateway resource is required for
egress. Creating a NATGateway succeeds and records the pre-provisioned
SNAT address. Deleting a NATGateway has no effect on outbound traffic
(the fabric owns the SNAT rule).

The admin manages SNAT addresses in a separate pool from ExternalIP
addresses, so egress capacity does not consume inbound capacity. Default
networking allocates an ExternalIP from a small placeholder pool; the
actual egress address is the VPC's pre-provisioned SNAT address, which
the admin communicates to tenants. When a VPC is released, its SNAT
address moves to the next claiming tenant along with any external
allowlists that trusted it.

### ExternalIPAttachment

VMs on externally accessible subnets are reachable from outside from
the moment they boot — the fabric's pre-provisioned DNAT rules are
always active. No ExternalIP attachment is required for the network
path.

ExternalIP attachment is a no-op on the fabric: it creates an OSAC
association that reflects the VM's actual external address (from the
declared 1:1 pairing). Any ExternalIP from the pool can be attached;
the attachment result names the VM's actual external address. Detaching
removes the OSAC association but does not affect the network path —
the VM remains reachable.

When a VirtualNetwork with externally accessible subnets is released,
it enters a hold period (default 14 days, configurable). During the
hold, the VPC cannot be claimed by new tenants. The admin removes
DNAT rules from the fabric during this period and can manually release
the hold early or extend it. After the hold expires, the VPC returns
to the available pool as internal-only.

### Fabric-state correctness

The system does not verify that the fabric actually matches the mapping.
A typo in a VNI, a missing route-target export, or a VRF not extended
to a newly registered VM-hosting cluster all produce a READY resource
in OSAC that carries no traffic. The provider is responsible for
ensuring the mapping matches the deployed fabric before tenants onboard.

## Dependencies

- **OSAC-1433 (Network Manager Integration Contract):** this mode
  requires a contract amendment (a new section similar to §4.14 for
  the standalone Kubernetes manager) covering: unverified EVPN duties,
  SNAT not per-NATGateway, DNAT not removed on detach, and
  subnet-scoped external access. Without this amendment, the mode
  cannot pass the standard VMaaS conformance profile (TC-VM-01 requires
  per-VM ExternalIP attachment). A separate conformance profile must
  be defined for pre-provisioned mode.
- **OSAC-7068 (Conformance Suite):** a mapping-based manager passes
  conformance only if the mapping is pre-configured to match the
  suite's test CIDRs. The conformance profile for this mode would need
  its own mapping fixtures; the mock manager covers no-fabric testing.
- **OVN-Kubernetes Kubernetes Manager:** this mode runs with the
  standard OVN-Kubernetes manager for the `evpn` network type.
- **Post-install mapping updates:** the mapping is deployed as Helm
  values and extended via a ConfigMap in the OSAC namespace. The
  mapping-update guard (rejecting removal of claimed entries) is
  enforced by the Fabric Manager at task-execution time. The admin
  queries mapping state via kubectl.
