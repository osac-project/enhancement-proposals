---
title: aviz-ones-fabric-manager
authors:
  - chid.perumal@aviznetworks.com
  - sutharsan@aviznetworks.com
creation-date: 2026-11-24
last-updated: 2026-12-14
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8117
prd:
  - "prd.md"
see-also:
  - "/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md"
  - "/enhancements/OSAC-1433-unified-networking/design.md"
  - "/enhancements/OSAC-1433-default-networking/design.md"
  - "/enhancements/OSAC-1437-bmaas-networking/design.md"
  - "/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md"
  - "/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md"
replaces:
  - N/A
superseded-by:
  - N/A
---

# Aviz ONES Fabric Manager

## Summary

The Aviz ONES Fabric Manager is a Fabric Manager for fabrics run by Aviz ONES,
the fabric manager for NVIDIA Spectrum-X Ethernet AI fabrics. It is the
Ansible role `aviz.ones.fabric_manager` in the `aviz.ones` collection, which
Aviz Networks maintains and OSAC vendors into its `osac-aap` image. The role
implements the Fabric tasks of the [network manager integration
contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md)
by calling the ONES API: a VirtualNetwork is an ONES tenant (one VRF), its
Subnet is the tenant's VLAN segment, a physical NetworkAttachment places a GPU
server in the tenant, and the external address tasks configure the Aviz
Gateway through the ONES Fabric Manager. This is the manager design the
contract asks for (§4.1): settings, network types, documented no-ops, limits,
prerequisites and hub permissions. See the [PRD](prd.md) for the
requirements.

Phase 1 delivers bare-metal servers on tenant networks, with ExternalIPPools,
ExternalIPs, ExternalIP attachments and NATGateways through the Aviz Gateway,
so default networking and the contract's `baremetal` conformance profile work
on ONES. VMs follow in phase 2, with OSAC's EVPN Kubernetes manager.
[Workload coverage](#workload-coverage) lists what each phase covers, and
[ONES capabilities](#ones-capabilities) lists what each phase needs from ONES.

### Terminology

- **Tenant** (capitalized, alone) is the OSAC Tenant.
- **ONES tenant** is the ONES object (a VRF with one VLAN segment) that holds
  one OSAC VirtualNetwork. One OSAC Tenant with three VirtualNetworks has three
  ONES tenants.
- **Aviz Gateway** is the Aviz Service Gateway that ONES manages: the
  internet edge of the fabric, which does an ONES tenant's source NAT (its
  internet access) and 1:1 NAT (its elastic IPs).
- **ONES FM** is the ONES Fabric Manager service, the API the role calls.

## Motivation

ONES runs the Ethernet fabric of GPU data centers built on NVIDIA Spectrum-X.
It already isolates GPU tenants on that fabric: each ONES tenant is a VRF
with its own VLAN segment, VNIs and subnet, and ONES moves a server's leaf
ports into the ONES tenant when the server is assigned. Its Aviz Gateway gives
each ONES tenant its own routing table, source NAT and elastic IPs. A
provider on ONES that adopts OSAC needs those objects to follow OSAC's
VirtualNetworks, bare-metal orders and external addresses.

The contract defines what a Fabric Manager does, and the [Netris
design](/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md)
shows how one fabric controller meets it. This design states how ONES meets
it: the mapping of OSAC resources to ONES objects, the results it returns,
where ONES differs from the contract, what the provider prepares, and how the
partner-maintained collection is contributed and supported.

## Goals

- Phase 1: implement the Fabric tasks of the contract for VirtualNetworks,
  Subnets, physical NetworkAttachments, DHCP leases, ExternalIPPools,
  ExternalIPs, ExternalIP attachments and NATGateways against the ONES API,
  with no ONES-specific code in the operator or fulfillment service.
- Let default networking complete on ONES: a new Tenant gets its default
  VirtualNetwork, Subnet, ExternalIP and NATGateway, and reaches
  `DefaultNetworkingReady=True`.
- Key every ONES object by an OSAC API ID, refuse to change an ONES tenant
  that does not prove it is OSAC's, and never let such a tenant block a
  delete.
- Let ONES allocate the identifiers it owns (VLAN, VNIs, VRF), so OSAC keeps
  no range of its own for them.
- Ship the role in a partner-maintained collection that OSAC vendors and
  installs, so a provider builds no image and sets only installer values and
  settings.
- Let OSAC build, test and triage the role without Aviz.

## Non-Goals

- In phase 1: VMs (phase 2).
- Cluster (CaaS) support and Ethernet east-west domains (FabricDomain).
- SecurityGroup enforcement on the fabric: the SecurityGroup tasks and the
  SecurityGroup bind of every attachment are documented no-ops.
- More than one Subnet per VirtualNetwork.
- Per-VirtualNetwork DNS (contract §4.8) and IPv6.
- Managing ONES itself, the switches, the Aviz Gateway's Day-0 setup, or the
  GPU servers.

## Proposal

The ONES manager is one Ansible role run by OSAC's generic network-task
playbook (contract §4.3). Each task reads `osac_job_vars`, talks to ONES with
the modules of the same `aviz.ones` collection, and publishes only
`osac_result` or `osac_error`. It creates no hub (Kubernetes) objects.

```mermaid
flowchart LR
  OP[OSAC operator] -->|osac-task job, osac_job_vars| AAP[AAP job pod<br/>osac-aap image with aviz.ones]
  AAP -->|include_role aviz.ones.fabric_manager| ROLE[ONES role]
  ROLE -->|REST, bearer token| ONES[ONES FM]
  ONES --> LF[Compute leaves]
  ONES --> GW[Aviz Gateway]
  LF --- GPU[GPU servers in the ONES tenant]
  GW --- UP[Provider upstream / internet]
  ROLE -->|osac_result / osac_error| OP
```

OSAC never talks to ONES outside a job. ONES configures the leaves and the
Aviz Gateway; OSAC never logs in to a switch or a gateway.

### Workflow Description

#### Installation

1. OSAC's `osac-aap` image carries the vendored `aviz.ones` collection, so the
   provider builds no image.
2. The Cloud Infrastructure Admin completes the [installation
   prerequisites](#installation-prerequisites).
3. The admin sets `global.networking.fabricManager: ones` and the other
   `global.networking` values, and puts the [settings](#settings) into
   `aap.instanceGroups.networkFulfillment.config` and `.secret`. ONES is a
   Fabric Manager OSAC ships, so the installer renders its immutable
   registration ConfigMap (contract §4.2), as for Netris:

   ```yaml
   apiVersion: v1
   kind: ConfigMap
   metadata:
     name: osac-network-fabric-manager-ones
     labels:
       osac.openshift.io/network-fabric-manager: "true"
   immutable: true
   data:
     name: ones
     ansible_role: aviz.ones.fabric_manager
     capabilities: security_group_icmp,security_group_physical_noop
   ```

   and creates the NetworkClass with ONES as its Fabric Manager and no
   Kubernetes Manager. In phase 1 the registration has no `network_types`, so
   no Kubernetes Manager pairs with ONES and the deployment runs no VMs
   (contract §4.2). Phase 2 adds `network_types: evpn` ([Upgrade / Downgrade
   Strategy](#upgrade--downgrade-strategy)).
4. The NetworkClass resolves and becomes READY. The admin creates the IPv4
   ExternalIPPool(s) from the provider's public block, and default networking
   starts for each Tenant.

The role stays in the partner collection `aviz.ones`: the contract's rule
that provider roles stay out of `osac.*` collections and the installer
rendering the registration are separate choices. OSAC listing ONES as a
second shipped Fabric Manager is a contract §4.1/§4.2 change, sent as its own
pull request.

#### Tenant network lifecycle

1. A VirtualNetwork create runs `create_virtual_network`: the role creates the
   ONES tenant `osac<8 base32 characters>` ([Object
   naming](#object-naming)) in `ONES_FABRIC`, with the owner marker
   `osac-vn:<id>` in its description, and waits until ONES
   reports the ONES tenant's configuration as applied (`config_status` PASS).
   ONES keeps the ONES tenant on the Aviz Gateway from creation to deletion
   (O7), with its own routing table there. The task returns `backend_id`, the
   ONES tenant ID.
2. A Subnet create runs `create_subnet`: the role finds the ONES tenant of the
   VirtualNetwork, proves it is OSAC's, and in one ONES tenant update sets the
   address plan from the Subnet (subnet `spec.ipv4Cidr`, gateway
   `gateway_ipv4`, DHCP pool over `physical_ipv4_cidrs`; [Gateway and
   DHCP](#gateway-and-dhcp)) and records the Subnet's API ID in the
   description, next to the owner marker (`osac-subnet:<id>`) (O3).
3. An ONES tenant has one VLAN segment, so a VirtualNetwork has one Subnet. A
   `create_subnet` for another Subnet ID while one is recorded fails as final
   ("ONES gives a VirtualNetwork one Subnet"), with no write. The same ID again
   is a rerun.
4. `delete_subnet` removes the Subnet record from the description and leaves
   the address plan, which no server uses once the attachments are gone. A
   replacement Subnet is then allowed and overwrites the plan.
   `delete_virtual_network` deletes the ONES tenant; ONES frees its VLAN, VNIs
   and VRF, and removes it from the Aviz Gateway. ONES refuses to delete an
   ONES tenant that still holds servers, which is retryable: OSAC deletes the
   attachments first.

#### Bare-metal servers (physical attachments)

1. BMaaS creates the NetworkAttachment after the host is provisioned on the
   provisioning network, the ONES tenant `ONES_BM_PROVISIONING_TENANT`
   (required). That ONES tenant has DHCP and a gateway, and its internet access
   on the Aviz Gateway, so a server between orders can download its image.
2. `apply_network_attachment` checks, before its first write:
   - the ONES tenant exists and is OSAC's;
   - `physical_ipv4_cidrs` is not empty;
   - the Subnet's DHCP pool has an address for this MAC, counting the servers
     already attached that have no confirmed lease. A full pool is final
     ("the Subnet's bare-metal address range is full"). A rerun for a server
     already attached reuses its address. The per-Fabric physical slot
     (contract §4.7) keeps two applies from overcommitting the range;
   - `target.host_name` is a server in the ONES fabric topology. A server in
     another ONES tenant (other than the provisioning tenant) is a final error
     with no write.
3. It removes the server from the provisioning tenant, adds it to the
   VirtualNetwork's ONES tenant, and waits until ONES reports the
   configuration as applied. ONES moves the server's ports as [Bare-metal
   server moves](#bare-metal-server-moves) describes.
4. `query_dhcp_lease` returns the address with the input MAC. With O10 it
   reads Kea's active lease for the MAC and stays retryable until the host has
   it. Until O10, it reads the address ONES IPAM assigned the server, which
   can exist before the host has asked for it: a documented deviation from
   the contract's `query_dhcp_lease` ("a reservation alone is not a lease").
   No address yet, or an address ONES reports for another MAC, is retryable.
5. `delete_network_attachment` removes the server from the ONES tenant and
   succeeds only once the server is back in the provisioning tenant (contract
   §4.10). A server or ONES tenant that is already gone, or an ONES tenant
   that is not OSAC's, is a success with no write.

#### External addresses and NAT

The Aviz Gateway is the internet edge of the ONES fabric: each ONES tenant
has its own routing table on it, its own source NAT pool, and its own 1:1
elastic IPs. The role drives it through the ONES FM, never directly.

1. `create_external_ip_pool` creates the ONES external IP pool
   `osac-<pool ID>` from the pool's one CIDR (`spec.cidrs`). The Aviz Gateway
   accepts address ranges of at most 256 addresses, so ONES expands a larger
   CIDR into ranges. The same pool again is a rerun; a pool of that name with
   other CIDRs is final. `delete_external_ip_pool` deletes it; a pool that
   still has reservations is retryable, and a missing pool is a success.
2. `create_external_ip` reserves one address in that pool, keyed by the
   ExternalIP's API ID, so ONES allocates atomically and a rerun gets the same
   address. It returns `external_ip.address`. A full pool is final ("the pool
   is full"); a pool not created yet is retryable. `delete_external_ip`
   releases the reservation; a missing one is a success.
3. `attach_external_ip` adds an elastic IP on the destination VirtualNetwork's
   ONES tenant: external address to the attachment's address, marked
   inbound-only. The internet reaches the host with the client's source kept;
   the host's own connections leave as the NATGateway's address, or not at all
   without a NATGateway, as the contract requires. Traffic from any
   VirtualNetwork to an ExternalIP, its own included, is delivered inside the
   Aviz Gateway (hairpin). An ONES tenant with no NATGateway gets internet
   access with an empty pool and only this elastic IP. The same mapping again
   is a rerun; the address already mapped to another host is final.
4. `detach_external_ip` removes the elastic IP. When it is the last way to the
   internet of an ONES tenant with no NATGateway, the role removes the ONES
   tenant's internet access instead. A missing mapping, one mapped to another
   host, or an ONES tenant that is not OSAC's is a success with no write.
5. `create_nat_gateway` sets the ONES tenant's internet access: enabled, its
   NATGateway address as the source NAT pool, the session limit
   (`ONES_NAT_SESSION_LIMIT`) and whether to announce the pool
   (`ONES_NAT_ANNOUNCE_POOL`). Existing elastic IPs are kept.
   `delete_nat_gateway` removes the pool and keeps the elastic IPs, or removes
   the internet access when there are none.
6. The Aviz Gateway announces every address in use as a /32 to its upstream
   BGP peers and withdraws it when the address is released.

Every write waits until ONES reports the Aviz Gateway converged; not
converged is retryable. A request ONES reports as in flight is retryable. An
address another ONES tenant holds is final.

Default networking then works unchanged ([Default
Networking](/enhancements/OSAC-1433-default-networking/design.md#default-resource-lifecycle)):
the Tenant's default VirtualNetwork and Subnet create its ONES tenant, which is
on the Aviz Gateway before any server joins (O7), and its default ExternalIP
and NATGateway get their address and source NAT.

#### Workload coverage

| Workload | Phase 1 | Later |
|---|---|---|
| Bare-metal servers on tenant networks | Supported | |
| External addresses, ExternalIP attachments to bare-metal servers, NATGateway | Supported, through the Aviz Gateway (O7, O8, O9 gate Tech Preview) | |
| Default networking | Supported | |
| VMs, and VMs sharing a Subnet with bare metal | Not supported: no Kubernetes Manager pairs | Phase 2, with `cudn_evpn` and ONES O1, O2, O4 |
| CaaS clusters | Not supported | After VMs |
| Ethernet east-west domains (FabricDomain) | Not supported: no `eastWestEthernet` | Later phase |

### API Extensions

No OSAC API, CRD or proto changes. The manager uses the contract's inputs and
typed results only. Its interfaces are:

- The installer value `global.networking.fabricManager: ones`, which renders
  the registration ConfigMap above (contract §4.2) and the NetworkClass.
- The [settings](#settings) in `network-fulfillment-ig` (contract §4.3).
- The ONES objects it creates, named by [object naming](#object-naming),
  which a Cloud Infrastructure Admin sees in the ONES console.

## UX Alignment

No UI change. Tenants use the shared networking pages and wizards. The
ONES-specific behaviors a tenant observes are the PRD's [Limits on
ONES](prd.md#limits-on-ones); the installation guide states them.

### Implementation Details/Notes/Constraints

#### Object naming

Every name is built in one place from API IDs, so a delete finds its object
by name with no lookup table [Codebase:
aviz/ones/plugins/filter/ones_contract.py].

| OSAC resource | ONES object | Name |
|---|---|---|
| VirtualNetwork | ONES tenant (VRF, VLAN segment, VNIs, routing table on the Aviz Gateway) | `osac` + 8 base32 characters of SHA-256 of the ID (the first free or owned of four candidates, below); description holds `osac-vn:<id>` and the OSAC Tenant |
| Subnet | The address plan of the VirtualNetwork's ONES tenant | `osac-subnet:<id>` in the ONES tenant's description |
| NetworkAttachment (physical) | Server membership in the ONES tenant | the ONES server name, `target.host_name` |
| ExternalIPPool | ONES external IP pool | `osac-<pool ID>` |
| ExternalIP | Reservation in that pool | the ExternalIP's API ID |
| ExternalIP attachment | Elastic IP of the ONES tenant | its external address |
| NATGateway | Internet access of the ONES tenant | the ONES tenant's name |

ONES names the switch VRF of an ONES tenant `VRF` followed by the tenant
name, on Cumulus and SONiC alike, and Linux device names stop at 15
characters, so an ONES tenant name has at most 12. The 32-hex-digit
VirtualNetwork ID cannot fit, and its leading digits cannot stand for it:
OSAC IDs are UUIDv7, whose first 48 bits are a millisecond timestamp, so IDs
created within about 65 seconds share their first 8 hex digits. The name is
therefore:

- `osac` followed by the first 8 characters, in lowercase, of the base32
  encoding of SHA-256 of the full VirtualNetwork ID: 40 bits of the whole ID,
  in one case and without symbols, so the name is valid as a VRF name even
  if ONES or the NOS changes its case.
- Four candidate names per VirtualNetwork: candidate 0 hashes the ID,
  candidate *k* (1–3) hashes `<id>/<k>`. A task reads the candidates and uses
  the first one whose description holds the VirtualNetwork's owner marker; a
  create with none takes the first candidate that does not exist. Reading
  every candidate means an earlier candidate freed later (its VirtualNetwork
  deleted) never hides the ONES tenant
  [Codebase: aviz/ones/plugins/modules/ones_tenant_name.py].
- The full ID stays in the owner marker, which decides ownership.

Two live VirtualNetworks share a candidate with probability about n²/2⁴¹
(about 1 in 2 million at 1,000 VirtualNetworks, 1 in 22,000 at 10,000), and
the next candidate absorbs it. All four taken by other owners is a final
error ([Ownership](#ownership)).

#### Ownership

All ONES tenants live in one ONES fabric (`ONES_FABRIC`). Before it writes, a
task proves that an ONES tenant with its name is OSAC's: the description holds
the owner marker `osac-vn:<id>` of the VirtualNetwork.

- A candidate name held without the marker (a provider ONES tenant, or
  another VirtualNetwork whose hash matched) is skipped and never changed.
  On a create or apply, all four candidates held without the marker is a
  final error.
- On a delete, such ONES tenants mean OSAC's state is absent (contract
  §4.7): the delete succeeds and never touches it. This applies to every
  delete of the manager: `delete_virtual_network`, `delete_subnet`,
  `delete_network_attachment`, `delete_nat_gateway` and `detach_external_ip`.
  A foreign ONES tenant therefore never blocks a VirtualNetwork, Tenant or
  NetworkClass deletion.
- A server already in an ONES tenant other than the target and the
  provisioning tenant is refused on apply the same way.

#### Network type and VNIs

- Phase 1 declares no network type. Fabric tasks get no `network_type`, and
  `create_virtual_network` and `create_subnet` return no VNIs.
- Phase 2 declares only `evpn`; any other `network_type` fails as final.
  ONES allocates the VNIs of an ONES tenant: its VRF VNI (`nsVniId`) is the
  `l3_vni`, and its VLAN VNI (`vlanVniId`) the `l2_vni`. There is no OSAC VNI
  range (contract §4.9). ONES allocates them from separate pools, so an
  `l2_vni` never equals an `l3_vni`, and keeps both for the ONES tenant's life
  (O6). The role already returns them when it gets `network_type: evpn`.
- An ONES tenant also has an east-west GPU network VNI (`vniId`). OSAC does
  not read or set it; [Bare-metal server moves](#bare-metal-server-moves)
  says what it means for a VirtualNetwork.

#### Gateway and DHCP

- `create_subnet` sets the ONES tenant's subnet to `spec.ipv4Cidr` and its
  gateway to `gateway_ipv4` (O3). A rerun restores a plan that drifted. An
  ONES tenant whose plan differs and that ONES cannot change (servers already
  attached) is a final error.
- The gateway is an ONES anycast gateway on the leaves, with the MAC ONES
  assigns. Phase 2 sets it to the MAC OVN-Kubernetes uses for the same
  address (O4).
- ONES DHCP (Kea) serves only `physical_ipv4_cidrs`: from the first physical
  address (or the address after the gateway, if the gateway is in the range)
  to the last physical address (or the address before broadcast, if the range
  ends the Subnet). It never reaches the overlay or LB VIP ranges. With empty
  `physical_ipv4_cidrs` the ONES tenant has no DHCP pool, and a physical
  attachment fails as final ("no fabric address range for bare-metal DHCP").
- The physical apply checks the pool has an address for the MAC before its
  first write ([Bare-metal servers](#bare-metal-servers-physical-attachments),
  step 2).
- ONES already receives Kea's leases (`ip_address`, `mac_address`,
  `start_time`), but its API has no read of the active lease for a MAC yet;
  O10 adds it, and `query_dhcp_lease` switches to it.
- ONES IPAM keeps one address per server. DHCP gives MTU 1500 or no MTU
  option (contract §4.9).
- DNS: ONES DHCP hands out the resolver the provider configures in ONES. OSAC
  passes no DNS setting.
- Two ONES tenants can use the same CIDR, including DHCP (O5). The Aviz
  Gateway half is done: each ONES tenant is its own routing table with its own
  NAT, verified on hardware with two ONES tenants on the same CIDR, both
  directions, no cross-talk.

#### Bare-metal server moves

This is a documented deviation from contract §4.10, with these consequences:

- ONES assigns whole servers: every tenant-facing port the ONES fabric
  topology gives the server joins the ONES tenant. `interface.name` does not
  pick the port.
- Several ports of one server on the tenant VLAN can each ask for DHCP, but
  ONES IPAM keeps one address per server. That does not meet the contract's
  per-MAC lease or BMaaS G1 (exactly one default route). Until ONES can
  assign a single port (O11), the installation guide tells the provider to
  cable one tenant-facing port per server, or to configure only one of them
  for DHCP.
- ONES also moves the server's GPU backend ports into the ONES tenant's
  east-west network (`vniId`). The servers of one VirtualNetwork therefore
  share an east-west network, isolated from every other VirtualNetwork,
  outside the FabricDomain model of
  [OSAC-1382](/enhancements/OSAC-1382-multi-fabric-east-west-networking/design.md).
  The full FabricDomain model stays a later phase.
- Adding a server makes ONES configure the leaves, which takes minutes on a
  real fabric. The task waits up to `ONES_WAIT_TIMEOUT` for the configuration
  to apply; a timeout is retryable, and the rerun continues the same
  operation.
- The operator runs at most one physical attachment task at a time per Fabric
  Manager (contract §4.7). ONES serializes changes of one ONES tenant itself.
- A server that ONES does not know is final (the provider fixes the topology
  and recreates the order); a server ONES knows but has not finished
  configuring is retryable.

#### Error classification

Every task runs in `block`/`rescue`.

- **Final** (`retryable: false`): invalid input; an ONES tenant or server
  that is not OSAC's on a create or apply; an unsupported network type or
  task; a second Subnet in one VirtualNetwork; a full Subnet range; an ONES
  validation error (HTTP 400 or 422); an unknown server; an invalid VNI; an
  ExternalIPPool whose CIDRs differ from the ONES pool of its name; a full
  pool; an external address another ONES tenant holds or already mapped to
  another host.
- **Retryable**: a missing or malformed setting; a missing parent (ONES
  tenant, pool); an ONES tenant that still holds servers on delete, or a pool
  that still has reservations; a configuration that has not applied yet; an
  Aviz Gateway that has not converged; a request ONES reports as in flight; no
  lease yet; an ONES FM build without a route the task needs; an expired token
  (the client logs in once more and retries); and every other failure
  (transport, HTTP 5xx, 409, 429).

Messages carry the step name and a sanitized ONES status and code, never the
response body, the token or the module arguments.

#### Settings

Read from the job pod environment (ConfigMap and Secret
`network-fulfillment-ig`, contract §4.3), prefixed with the registration name
in upper case. A missing or malformed required setting is retryable with a
message naming it.

| Setting | Where | Needed by |
|---|---|---|
| `ONES_URL` | config | Every task; an `https` URL of the ONES API gateway |
| `ONES_USERNAME` | config | Every task |
| `ONES_PASSWORD` | secret | Every task |
| `ONES_FABRIC` | config | Every task; the ONES fabric that holds the ONES tenants |
| `ONES_BM_PROVISIONING_TENANT` | config | Required; the ONES tenant that holds servers between orders ([Installation prerequisites](#installation-prerequisites)) |
| `ONES_FM_DIRECT_URL` | config | Optional; an `https` URL of the ONES FM for the routes the API gateway does not proxy (IPAM, internet access, pools). Default: the `ONES_URL` host on port 8443 |
| `ONES_NAT_SESSION_LIMIT` | config | Optional; NAT sessions per ONES tenant, default `4096` |
| `ONES_NAT_ANNOUNCE_POOL` | config | Optional; `"false"` stops the Aviz Gateway announcing source NAT addresses, default on |
| `ONES_GATEWAY` | config | The Aviz Gateway name, for an ONES FM build that has only the per-gateway internet access route. The NAT tasks require it until O7 is in the ONES build; optional after |
| `ONES_TENANT_MAX_GPUS` | config | Optional; GPU quota of a new ONES tenant, default `-1` (unlimited) |
| `ONES_WAIT_TIMEOUT` | config | Optional; seconds to wait for ONES to apply a change, default `1200` |
| `ONES_POLL_INTERVAL` | config | Optional; default `5` |
| `ONES_VALIDATE_CERTS` | config | Optional; `"true"` (default) or `"false"`; applies to both URLs |
| `ONES_CA_PATH` | config | Optional; CA bundle of the ONES certificates inside the job; applies to both URLs |
| `ONES_ALLOW_INSECURE_HTTP` | config | Optional, labs only; exactly `"true"` accepts `http` URLs. Otherwise an `http` URL is a malformed setting |

#### Documented no-ops

- `create_security_group` and `delete_security_group`, also on rule updates.
- The SecurityGroup bind and unbind of every attachment, physical included.
- The overlay `apply_network_attachment` and `delete_network_attachment`;
  phase 1 has no overlay attachments, since no Kubernetes Manager pairs.

The manager declares `security_group_icmp`, because every SecurityGroup rule
is a no-op for it, and `security_group_physical_noop`, because ONES has no
per-port enforcement and its physical SecurityGroup binds succeed without
applying policy. Bare-metal servers are therefore unfiltered, and NetworkClass
status reports it. OSAC's support for `security_group_physical_noop` and its
derived status is in the accepted contract but not implemented yet
([OSAC-8126](https://redhat.atlassian.net/browse/OSAC-8126)); this manager
needs it before its registration is accepted.

#### Unsupported tasks

The registration declares no `eastWestEthernet`, so OSAC runs no FabricDomain
task against ONES; a FabricDomain task fails as final with "The ONES fabric
manager does not support <task>".

#### ONES capabilities

This design needs the following from ONES. Aviz delivers them in ONES
releases and provides each first as a development build to the OSAC team.

| ID | Capability | Gates | Needed by |
|---|---|---|---|
| O3 | ONES tenant address plan from the caller: subnet CIDR, gateway and DHCP pool, set at create or update with the description, and returned by Get Tenant | Dev Preview | Subnet address plan and record, bare-metal addresses |
| O5 | The same subnet CIDR in two ONES tenants, including DHCP (Aviz Gateway half done) | Dev Preview | VirtualNetwork isolation; every Tenant's default network uses the same CIDRs |
| O7 | An ONES tenant on the Aviz Gateway from creation to deletion, with its internet access and elastic IPs kept across server changes. Today ONES adds it at the first server and removes it, with its NAT and elastic IPs, with the last | Tech Preview | NATGateway and ExternalIP on a VirtualNetwork with no server; default networking |
| O8 | External IP pools and per-ID reservations in the ONES FM | Tech Preview | ExternalIPPool, ExternalIP |
| O9 | Per-address elastic IP attach and detach in the ONES FM | Tech Preview | ExternalIP attachments |
| O10 | Read of Kea's active lease for a MAC | Tech Preview | `query_dhcp_lease` on the active lease |
| O11 | Single-port assignment of a server (optional; otherwise the documented deviation stays) | GA or later | `interface.name`, per-MAC lease |
| O6 | VNIs fixed for the life of an ONES tenant, from pools that do not overlap | Phase 2 | `l3_vni`, `l2_vni` |
| O1 | Every registered VM-hosting cluster's nodes as EVPN VTEPs: ONES peers the leaves those nodes connect to with them over BGP EVPN, and extends every ONES tenant's MAC-VRF and IP-VRF to them | Phase 2 | VMs |
| O2 | Route targets `0:<VNI>` imported and exported for every ONES tenant's MAC-VRF and IP-VRF on the leaves | Phase 2 | VMs and bare metal on one Subnet |
| O4 | ONES tenant anycast gateway MAC set by the caller | Phase 2 | One gateway MAC for VMs and bare metal |

The Aviz Gateway side of O7–O9 is done and tested with real traffic: Aviz's
gateway test report (2026-12-06) passes 22 of 22 gateway tests, including SSH
through an elastic IP, egress through source NAT, hairpin, and a tenant with
no server that gets both. Through ONES, NATGateway on and off already runs
through this role on the Aviz lab (2026-12-04, 2026-12-08), with the address
announced as a /32 on the border leaf and withdrawn on delete. The role
implements every external address task against the ONES FM routes Aviz
specified; until an ONES FM build has a route, the task that needs it is
retryable and names the capability.

#### Installation prerequisites

The provider prepares, before the first install:

- A fabric created in ONES for OSAC, and an ONES user for it. The provider
  creates no ONES tenant whose name starts with `osac` in that fabric.
- The ONES API and ONES FM reachable from the OSAC job pods over HTTPS.
- Every GPU server OSAC sells as bare metal in the ONES fabric topology, under
  the host name its BareMetalInstance uses, cabled with one tenant-facing port
  or configured for DHCP on only one ([Bare-metal server
  moves](#bare-metal-server-moves)).
- The provisioning tenant: an ONES tenant with every idle bare-metal server in
  it, with DHCP and a gateway, and internet access on the Aviz Gateway with a
  source NAT pool (as BMaaS requires of the provisioning network).
- The ONES internal pools (loopback and host links) in
  `global.networking.excludedIpv4Cidrs`, with Tenant defaults outside them.
- The DHCP resolver in ONES.
- The Aviz Gateway, with its management VRF, its internet uplink and NAT44
  set up at Day-0 in ONES.
- The provider's upstream BGP peers accept the /32s the Aviz Gateway
  announces for addresses in use, or route each ExternalIPPool's block to the
  Aviz Gateway statically.
- For phase 2: every node of every registered VM-hosting cluster cabled to
  compute leaves and registered in ONES with its VTEP address and AS (contract
  §4.12).

#### Hub permissions

None. The role creates no Kubernetes objects; it uses only the ONES API.

#### Contribution and ownership

- **Code location:** the role and modules live in the `aviz.ones` collection,
  Apache-2.0, with no dependency beyond Ansible and the Python standard
  library. Aviz Networks maintains it. OSAC vendors a pinned release into the
  `osac-aap` image; a new release enters OSAC only through a reviewed pull
  request that updates the vendored copy.
- **Registration:** `ansible_role: aviz.ones.fabric_manager`, capabilities
  `security_group_icmp,security_group_physical_noop`, rendered by the
  installer.
- **Review:** WG Connectivity & Fabric reviews and merges every change to the
  vendored collection, its tests, the registration and the installer wiring,
  with a CODEOWNERS entry that routes them to that group and an Aviz
  maintainer.
- **Workflow:** Aviz works from a fork with no upstream write access, with
  DCO sign-off on every commit. Licensing is Apache-2.0 inbound and outbound;
  any corporate CLA is handled by Red Hat Legal outside the repository. No
  secrets, partner-only tooling or unvetted vendored collections enter the
  repository.
- **Triage without Aviz:** the unit and playbook tests run in OSAC CI against
  a stateful fake ONES (`ones_fake.py`), with no ONES access or credentials.
  For live triage, Aviz provides the OSAC team an ONES development build with
  a fabric to run it on, or access to the Aviz lab ([Infrastructure
  Needed](#infrastructure-needed)). Error messages name the failed step and
  the ONES status and code, so a failure can be read from `status.jobs`
  without Aviz.

### Security Considerations

- Credentials come only from the Secret `network-fulfillment-ig`; they never
  appear in `osac_job_vars`, results, errors or logs. The `aviz.ones` modules
  mark the password `no_log` and never return the token.
- `ONES_URL` and `ONES_FM_DIRECT_URL` must be `https`, so the password and
  token never travel unencrypted. `http` is accepted only with
  `ONES_ALLOW_INSECURE_HTTP: "true"`, for labs.
- TLS verification is on for both URLs unless `ONES_VALIDATE_CERTS` is
  exactly `"false"`.
- The ownership proof keeps a create from adopting an ONES tenant of the
  provider or of another VirtualNetwork that happens to have the name, and a
  delete from touching one.
- One ONES user can change every ONES tenant in the fabric; the instance group
  is the trust boundary (contract §4.3). Aviz recommends an ONES user limited
  to tenant and gateway operations.
- Elastic IPs are inbound-only: an ExternalIP never becomes a server's source
  address, so a server reaches the internet only through its NATGateway.
- The vendored collection is reviewed like OSAC code and pinned by version;
  no partner-only tooling or secrets enter the repository.

### Failure Handling and Recovery

- Every task is idempotent by API ID: a rerun finds the ONES tenant, pool or
  reservation by name and marker and changes only what differs.
- A task stopped midway leaves a named ONES tenant, a server membership, a
  pool or a reservation that its rerun or delete finds; an ONES operation
  that was still running is continued by the rerun.
- Deletes treat a missing or foreign object as deleted, and the
  VirtualNetwork delete retries while ONES still lists servers in the ONES
  tenant.
- A delete starts only after AAP reports a cancelled create of the resource
  ended (contract §4.7), so no write of that create lands after the delete.
- An expired ONES token is renewed once inside the task.

### RBAC / Tenancy

- No OSAC RBAC change.
- Each VirtualNetwork is its own ONES tenant, VRF and Aviz Gateway routing
  table, so VirtualNetworks of one OSAC Tenant are isolated from each other as
  well as from other Tenants, and their CIDRs may overlap (O5).
- The ONES tenant description carries the OSAC Tenant name for the admin;
  `osac_job_vars.tenant` is not used for authorization.
- Bare-metal servers have no SecurityGroup filtering on ONES.

### Observability and Monitoring

- Task outcomes and messages appear in the resource's `status.jobs` and
  `Ready` condition, with the AAP job ID (contract §4.7).
- `backend_id` puts the ONES tenant ID in `status.backendNetworkId`.
- A task is Ready when ONES reports the configuration applied, or the Aviz
  Gateway converged, not when traffic flows; traffic is checked by the E2E
  suites.
- The ONES console shows each ONES tenant's servers, VLAN, VNIs,
  configuration status, internet access and elastic IPs.

### Risks and Mitigations

| Risk | Mitigation |
|---|---|
| ONES picks the subnet itself until O3 lands, so a server's address can lie outside the Subnet's range. | O3 gates Dev Preview; TC-R5-04. |
| Until O7–O9 land in a released ONES FM, ExternalIPs and a NATGateway on a VirtualNetwork with no server stay retrying, so default networking waits. | O7–O9 gate Tech Preview; the tasks are retryable and complete once the ONES FM has the routes. |
| Until O10, BMaaS can show an address the host has not taken yet. | Documented deviation; O10 gates Tech Preview; TC-R5-08. |
| Adding a server takes minutes, and physical attachment tasks run one at a time per Fabric Manager, so ordering many servers is slow. | Measured in the ONES lab; ONES work to shorten server configuration; `ONES_WAIT_TIMEOUT` sized for the fabric. |
| The 12-character ONES tenant name (`VRF` + name within Linux's 15-character device names) cannot hold the full VirtualNetwork ID, so two VirtualNetworks can hash to the same name. | The name uses 40 bits of SHA-256 of the full ID, not the UUIDv7 timestamp, so IDs created together do not collide; a collision (about 1 in 2 million at 1,000 VirtualNetworks) takes the next of four candidates; all four foreign is final and needs no new ID ([Support Procedures](#support-procedures)). TC-R6-03. |
| The provider's upstream drops /32 announcements. | Installation prerequisite; the provider can route each pool's block to the Aviz Gateway statically. |
| The vendored collection and the ONES release drift apart. | The collection pins the ONES API version it calls; a new ONES version is supported when the live suite and the conformance suite pass against it. |
| A provider changes an OSAC ONES tenant by hand in the ONES console. | The rerun restores the address plan and internet access; ownership refusals stop creates on a removed marker. |
| OSAC does not yet implement `security_group_physical_noop`. | OSAC-8126; Tech Preview requires it. |

### Drawbacks

- One VirtualNetwork holds one Subnet on ONES, so there is no routing between
  Subnets of one VirtualNetwork (a departure from Unified Networking FR-1).
- A server joins an ONES tenant with all its tenant-facing ports, not one
  interface, and its GPU backend ports join the ONES tenant's east-west
  network.
- Until O10, `query_dhcp_lease` reports the assigned address, not the active
  lease.
- Without fabric SecurityGroups, a bare-metal server's only filter is the
  host itself.
- Phase 2 needs a new registration with `network_types: evpn`, and the
  registration is immutable: moving to phase 2 means replacing the
  NetworkClass ([Upgrade / Downgrade Strategy](#upgrade--downgrade-strategy)).

## Alternatives (Not Implemented)

| Alternative | Why not |
|---|---|
| The provider applies the registration and builds an execution environment with the collection (the contract's provider path). | OSAC vendors the collection, so OSAC ships the manager and every provider gets the reviewed version; for a shipped manager the installer renders the registration (contract §4.2). |
| The role in an OSAC collection (`osac.templates.ones`), as for Netris. | Aviz maintains the role, and the contract keeps provider roles out of `osac.*` collections (§4.2). Installer rendering does not need the role in `osac.*`. |
| ExternalIP and NAT in phase 2. | Default networking would never complete, so no Tenant could order a server with its defaults, and moving to phase 2 would mean replacing the NetworkClass to get external addresses. |
| One ONES tenant per OSAC Tenant, with one VirtualNetwork per ONES VLAN. | An ONES tenant is one VRF with one VLAN segment; VirtualNetworks of one OSAC Tenant must be isolated from each other. |
| An OSAC VNI range with the VNIs passed to ONES. | ONES allocates VNIs itself; a second allocator would have to match it. |
| Look up ONES objects by stored ONES IDs instead of names. | Needs a store; the contract keys state by API ID, and the names and markers carry it. |

## Test Plan

[testplan.md](testplan.md) lists the cases. Summary:

### Unit Tests

`osac-aap/tests/unit/test_ones_contract.py` (pytest): settings and input
checks, names and owner marker, VNI checks, attachment plan, external address
plan, result shaping, failure classification, and the `aviz.ones` client
(login, token renewal, waits, sanitized errors, ONES FM error classifiers).

### Integration Tests

`osac-aap/tests/unit/test_ones_playbook.py` runs the role through the generic
playbook against a fake ONES (`ones_fake.py`) that models the ONES API, the
ONES FM and the Aviz Gateway: ONES tenant lifecycle, reruns, ownership
refusals and foreign ONES tenants on delete, server moves, leases, external
address pools, reservations, elastic IPs and NAT, an ONES FM without the new
routes, deletes with faults, no-ops and unsupported tasks. A check confirms
the documented registration and that the role has every Fabric task file.

### E2E Tests

On a fabric run by the ONES development build: the ONES live suite (ONES
tenant lifecycle, multi-tenancy, NAT and elastic IPs, resilience and scale
against a real ONES), tenant onboarding with default networking, the
bare-metal traffic and address cases, and the contract's conformance task
tests and `baremetal` profile (§4.11) with ONES as the Fabric Manager.

## Graduation Criteria

- Dev Preview: the vendored collection with the role is on `main`, unit and
  integration tests run in OSAC CI and pass, an ONES development build with
  O3 and O5 is in the ONES lab, and the ONES live suite passes against it.
- Tech Preview: O7–O10 in the ONES development build; OSAC supports
  `security_group_physical_noop` (OSAC-8126); a Tenant reaches
  `DefaultNetworkingReady=True` on the ONES lab; and the conformance suite
  reports the ONES manager `conformant` with the full `baremetal` profile,
  external address checks included.
- GA: an ONES release with O3, O5 and O7–O10 is generally available, and the
  conformance suite passes with ONES in OSAC's lab rotation.
- Phase 2 (VMs) graduates on its own, with the `vm` profile.

## Upgrade / Downgrade Strategy

Fresh installations only, as for all networking (Unified — Upgrade and
Downgrade Strategy). ONES objects are found by name and marker, so a newer
role manages objects an older one created.

The registration is immutable. Moving from phase 1 to phase 2 (VMs) means a
new registration with `network_types: evpn` and a new NetworkClass, following
the contract's NetworkClass replacement, and replacing the NetworkClass needs
every VirtualNetwork and ExternalIPPool deleted first ([Default Networking —
Replacing the
NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass)).
In practice, moving to phase 2 means removing every tenant network and
bare-metal server. External addresses are in phase 1 so that no provider has
to do this to get them.

## Version Skew Strategy

OSAC vendors one pinned `aviz.ones` release per OSAC release, so the role
always matches the operator's contract version. The collection calls the ONES
API of v4.5.0 and the ONES FM routes of O7–O10; an ONES version is supported
when the live suite and the conformance suite pass against it. On an ONES FM
build without a route, the task that needs it is retryable and names the
missing capability, and a delete of an object that cannot exist succeeds.

## Support Procedures

- Detect: a networking resource stays `Ready=False` with the task's message in
  `status.jobs`; the AAP job log has the failed step.
- A setting message ("Missing or malformed setting in network-fulfillment-ig")
  is fixed in the Helm values and a rollout; OSAC retries.
- A "role or task file not found" message means the image lacks the vendored
  collection or the registration names another role.
- An ownership refusal on a create means all four candidate names of the
  VirtualNetwork are held by ONES tenants outside it. Read their owner
  markers: one without an `osac-vn:` marker is the provider's, against the
  installation prerequisites; rename or remove it in ONES, then recreate
  the failed VirtualNetwork, which takes the freed name. Deleting the failed
  VirtualNetwork succeeds without touching the other ONES tenants.
- A server refusal is final: release the server from the other ONES tenant
  (in ONES, or by deleting its OSAC order), then recreate the failed
  BareMetalInstance order; OSAC does not retry it.
- A "range is full" or "pool is full" message is final: the admin grows the
  Subnet's physical range or adds an ExternalIPPool, and the owner recreates
  the resource.
- A message naming a missing ONES capability means the ONES FM build lacks a
  route; OSAC keeps retrying until Aviz's build is installed.
- A wait timeout means ONES has not applied the change; check the ONES
  tenant's configuration status, or the Aviz Gateway's convergence, in the
  ONES console.
- Defects in the role go to the WG Connectivity & Fabric owners and to Aviz
  through the CODEOWNERS entry.

## Infrastructure Needed

An ONES lab for the OSAC team: Aviz provides the ONES development build (the
ONES images and install guide) with a fabric it manages, either a virtual
Cumulus fabric that runs on one host or access to an Aviz lab fabric, with at
least two compute leaves, a border leaf, an Aviz Gateway with an upstream
peer, and GPU or stand-in servers. Aviz updates the build as each ONES
capability lands. For GA, the lab joins OSAC's lab rotation with an owner in
osac-test-infra. Phase 2 adds VM-hosting cluster nodes cabled to the leaves.
