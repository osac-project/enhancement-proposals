---
title: Unified Networking Requirements
authors:
  - dmanor@redhat.com
creation-date: 2026-06-03
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-1433
  - https://redhat.atlassian.net/browse/OSAC-6121
see-also:
  - Unified Networking Design: /enhancements/OSAC-1433-unified-networking
  - Network Manager Integration Contract PRD: /enhancements/OSAC-1433-network-manager-integration-contract-networking/prd.md
  - Network Manager Integration Contract Design: /enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md
  - Three-Layer Networking Model: https://docs.google.com/document/d/1MwBjpmYoZoUN3PVjeIRZ2Y6mBuf0lu1uvTtN6XXPPTM
replaces:
  - N/A
superseded-by:
  - N/A
---

# Unified Networking Requirements

| Field       | Value   |
|-------------|---------|
| Author(s)   | Dan Manor (dmanor@redhat.com) |
| Jira        | https://redhat.atlassian.net/browse/OSAC-1433 |
| Target release | OSAC 0.2 |
| Date        | 2026-12-02 |

## Contents

- [1. Problem Statement](#1-problem-statement)
- [2. Goals and Non-Goals](#2-goals-and-non-goals)
  - [2.1 Goals](#21-goals)
  - [2.2 Success Metrics](#22-success-metrics)
  - [2.3 Non-Goals](#23-non-goals)
  - [2.4 User Stories](#24-user-stories)
    - [Tenant Admin](#tenant-admin)
    - [Tenant User](#tenant-user)
    - [Cloud Infrastructure Admin](#cloud-infrastructure-admin)
    - [Cloud Provider Admin](#cloud-provider-admin)
- [3. Requirements](#3-requirements)
  - [3.1 Functional Requirements](#31-functional-requirements)
    - [FR-1: Network isolation and connectivity (R1)](#fr-1-network-isolation-and-connectivity-r1)
    - [FR-2: Infrastructure-agnostic networking resources (R2)](#fr-2-infrastructure-agnostic-networking-resources-r2)
    - [FR-3: Uniform networking across all service types (R3)](#fr-3-uniform-networking-across-all-service-types-r3)
    - [FR-4: ExternalIP is external to the VirtualNetwork (R4)](#fr-4-externalip-is-external-to-the-virtualnetwork-r4)
    - [FR-5: Clear ingress/egress separation (R5)](#fr-5-clear-ingressegress-separation-r5)
    - [FR-6: Modular networking backends with transparent selection (R6)](#fr-6-modular-networking-backends-with-transparent-selection-r6)
    - [FR-7: One primary network attachment per workload (R7)](#fr-7-one-primary-network-attachment-per-workload-r7)
    - [FR-8: Create/read/delete networking contract (R8)](#fr-8-createreaddelete-networking-contract-r8)
    - [FR-9: Strict resource lifecycle enforcement (R9)](#fr-9-strict-resource-lifecycle-enforcement-r9)
    - [FR-10: Provider networking control at installation](#fr-10-provider-networking-control-at-installation)
    - [FR-11: Unified networking UI and documentation](#fr-11-unified-networking-ui-and-documentation)
    - [FR-12: Additional interfaces for virtual machines](#fr-12-additional-interfaces-for-virtual-machines)
    - [FR-13: Provider choice of additional interfaces](#fr-13-provider-choice-of-additional-interfaces)
  - [3.2 Non-Functional Requirements](#32-non-functional-requirements)
- [4. Dependencies](#4-dependencies)
- [5. Support Boundaries](#5-support-boundaries)
  - [Deployment support boundary](#deployment-support-boundary)
  - [Networking hub support boundary](#networking-hub-support-boundary)

## 1. Problem Statement

OSAC tenants use several workload services and infrastructures, but networking has no consistent tenant-facing model across them. Tenant Admins and Tenant Users cannot apply one network model to every workload, and Cloud Infrastructure Admins must support several provider networking paths. A shared model gives tenants consistent control and gives providers one configurable networking contract.

## 2. Goals and Non-Goals

### 2.1 Goals

- Tenant Admins and Tenant Users use the same networking resources and workflows with every workload service that integrates the shared model.
- Tenants can isolate workloads, connect workloads on their networks, and control inbound and outbound external access.
- Where the provider offers it, tenants can give a VM additional interfaces on separate networks, next to its primary interface ([FR-12](#fr-12-additional-interfaces-for-virtual-machines)).
- Cloud Infrastructure Admins choose the provider networking implementation; tenants need not understand or select it.
- Cloud Provider Admins choose at installation whether provider networking is enabled ([FR-10](#fr-10-provider-networking-control-at-installation)).
- Tenant Admins and Tenant Users manage the shared model through the unified UI and the supported API and CLI.

### 2.2 Success Metrics

| Metric | Target | Baseline |
|--------|--------|----------|
| Supported workload integrations using the shared networking model | 100% of services claiming unified networking support | Measured per deployment |
| Tenant-facing networking models required by those integrations | One shared model | Multiple service-specific models |

### 2.3 Non-Goals

- IPv6 or dual-stack networking.
- A network that serves both as VMs' primary network and as a network for additional interfaces, or changing which of the two a network serves.
- Tenant-set routes and tenant-set addresses on a network for primary interfaces, and external addresses or outbound access through an additional interface.
- Additional interfaces for bare-metal servers and Clusters, and adding or removing an interface on an existing VM.
- VirtualNetwork peering or other cross-VirtualNetwork connectivity.
- Tenant-managed DNS zones, load balancers, or Internet gateways.
- Advanced interface configuration such as NIC bonding or VLAN trunking.
- Quota enforcement for networking resources.
- Tenant-facing FabricDomain API behavior and lifecycle, owned by Multi-Fabric East-West Networking (OSAC-1382).
- Enabling BMaaS or CaaS on a deployment that already has networking resources.

### 2.4 User Stories

#### Tenant Admin

- As a Tenant Admin, I want to create isolated VirtualNetworks and Subnets for workloads of every supported service, so that the network layout is the same across workload types.
- As a Tenant Admin, I want to define SecurityGroups and manage networking resources in the unified UI, so that I can govern my tenant's traffic and resource lifecycle.
- As a Tenant Admin, I want clear errors when a resource is not ready or still has dependents, so that I can fix a request without leaving resources stuck or breaking a workload.
- As a Tenant Admin, I want to create a network for VMs' additional interfaces, with its own Subnets and SecurityGroups, so that my VMs can join a second network (for example a management network) without changing how they reach the outside.

#### Tenant User

- As a Tenant User, I want to attach a workload to a ready Subnet and SecurityGroups, so that I use the tenant's shared networking without choosing a provider implementation.
- As a Tenant User, I want an ExternalIP for inbound access or a NATGateway for outbound access, so that I get the access direction I need.
- As a Tenant User, I want to create a VM with additional interfaces and see each interface's address, so that the VM takes part in every network it needs from its first start.
- As a Tenant Admin or Tenant User, I want to choose the fixed address of a VM's additional interface on a Subnet I set up for that, together with the routes the VM needs through it, so that my tools reach each VM at an address I planned, also where the provider's fabric does not assign addresses.
- As a Tenant User, I want the unified UI to show resource relationships and whether external access is available, so that I manage networking for all supported workload services in one place.

#### Cloud Infrastructure Admin

- As a Cloud Infrastructure Admin, I want to choose a provider networking service that meets OSAC's requirements and manage shared external address capacity, so that the provider can change implementations without changing the tenant resource model.
- As a Cloud Infrastructure Admin, I want to view the NetworkClass and ExternalIPPools in the unified UI, so that I can inspect the configured managers, east-west support, and address capacity.
- As a Cloud Infrastructure Admin, I want to set how each Subnet's addresses are split among VMs, the provider fabric, and cluster ingress addresses, so that Subnets have room for the services I run.
- As a Cloud Infrastructure Admin, I want to decide whether my deployment offers additional interfaces, so that I offer them only where my fabric supports them.

#### Cloud Provider Admin

- As a Cloud Provider Admin, I want to install OSAC with provider networking disabled while workloads use their documented fallback, so that I can run OSAC without provider network configuration.

## 3. Requirements

### 3.1 Functional Requirements

#### FR-1: Network isolation and connectivity (R1)

Tenants can create isolated VirtualNetworks. Workloads on one Subnet share a local network segment and communicate directly; workloads on different Subnets of one VirtualNetwork communicate through routing (on a network for additional interfaces, only within a Subnet; [FR-12](#fr-12-additional-interfaces-for-virtual-machines)); both only when their SecurityGroups permit the traffic. A new connection between two workloads needs both the sender's egress rules and the receiver's ingress rules to permit it; established replies are allowed automatically. For traffic with only one OSAC workload endpoint, that workload's egress rules govern outbound and its ingress rules inbound. Workloads in separate VirtualNetworks stay isolated. This holds for every workload service that integrates the shared model.

Every workload interface on a Subnet gets its tenant IPv4 address by Dynamic Host Configuration Protocol (DHCP), and the workload service shows it in its normal status. The one exception is a Subnet of a network for additional interfaces that the tenant creates with fixed addresses ([FR-12](#fr-12-additional-interfaces-for-virtual-machines)); tenants never set the address of any other interface. OSAC rejects, with a clear error, a Subnet whose range is too small for the deployment's address layout.

The Cloud Infrastructure Admin can set, at installation (a Helm upgrade may change it only while no networks exist), how each Subnet's addresses are split among VMs, the provider fabric (bare-metal servers, cluster workers, and provider devices), and cluster ingress addresses. Without a setting, OSAC chooses a split that fits the enabled services. OSAC rejects an invalid split at installation.

Every enforcement point that tenant traffic crosses, such as a VM's network policy or a bare-metal server's physical switch port, applies the shared SecurityGroup rules before the workload is reported network-ready. The Fabric Manager may leave the binding of VM addresses as a documented no-op, because each VM's network policy sees all of its traffic.

Separate VirtualNetworks, also of different tenants, may use identical or overlapping private IPv4 ranges. Providers keep routing, policy, allocation, and cleanup isolated by the owning VirtualNetwork, without globally unique private CIDRs or addresses. Sibling Subnets of one VirtualNetwork do not overlap, and independently owned endpoints on one Subnet get distinct addresses. OSAC rejects a VirtualNetwork whose range overlaps a range the provider reserves for its infrastructure (installation setting `global.networking.excludedIpv4Cidrs`) or an ExternalIPPool.

#### FR-2: Infrastructure-agnostic networking resources (R2)

Every networking resource keeps the same meaning across supported workload services and infrastructure. Workload-specific connection details need no separate networking resource model.

#### FR-3: Uniform networking across all service types (R3)

Tenant Admins and Tenant Users can use the shared VirtualNetwork, Subnet, SecurityGroup, ExternalIP, ExternalIPAttachment, and NATGateway resources with each integrating workload service. Provider-managed address pools supply ExternalIPs to those workloads.

#### FR-4: ExternalIP is external to the VirtualNetwork (R4)

An ExternalIP is an address outside the tenant's VirtualNetwork. The provider decides where it is reachable; OSAC does not promise reachability from the public Internet.

#### FR-5: Clear ingress/egress separation (R5)

An ExternalIPAttachment gives a workload inbound access; an optional NATGateway gives outbound access. They serve different purposes, and basic connectivity needs no NATGateway unless the workload service design requires one (CaaS needs one to bootstrap a Cluster).

#### FR-6: Modular networking backends with transparent selection (R6)

Cloud Infrastructure Admins can use any provider Fabric Manager that fulfills the OSAC manager contract and, to run VMs, an OSAC Kubernetes Manager whose network type that Fabric Manager supports. Resources keep their meaning across conforming managers and backend technologies; tenants do not select or need to understand the provider choice. The published test suite, not registration alone, demonstrates conformance. A deployment has exactly one NetworkClass; every VirtualNetwork and ExternalIPPool uses its managers, recorded at creation.

#### FR-7: One primary network attachment per workload (R7)

Each workload has exactly one primary network attachment: the interface that carries its default route and its external access. A bare-metal server and a Cluster have only that one. A VM can have additional interfaces besides it ([FR-12](#fr-12-additional-interfaces-for-virtual-machines)). A workload service design defines any workload-specific interface selection.

#### FR-8: Create/read/delete networking contract (R8)

Tenant Admins and Tenant Users can create, list, view, and delete tenant networking resources within their tenant. Cloud Infrastructure Admins can create, list, view, and delete ExternalIPPools; they set the one NetworkClass through installation values, can view it, and delete it only to replace it. Access follows ownership and authorization.

No networking resource changes in place, with one exception: a tenant can replace a SecurityGroup's complete ingress and egress rules, and OSAC applies them to every workload that uses the group. When a rule update fails, each manager keeps the rules of its last successful run, and the SecurityGroup shows the failure ([design](design.md#api-operation-constraint)). Any other change means replacing the resource. A workload's network attachments, a VM's additional interfaces included, are fixed at workload creation and change only by replacing the workload.

#### FR-9: Strict resource lifecycle enforcement (R9)

OSAC rejects creating a networking resource or workload before its referenced resources complete their required lifecycle, and deleting a resource that active resources depend on, also when requests arrive at the same time. It explains the unmet prerequisite or blocking resource so users can correct the request. OSAC retries transient provider failures automatically. When provider work fails in a way retrying cannot fix, the resource stays not ready with a clear message, and the user deletes it.

#### FR-10: Provider networking control at installation

A Cloud Provider Admin chooses at installation, through Helm or the Enclave Wizard, whether OSAC provider networking is enabled. The setting defaults to enabled and cannot change after installation: a rollout that changes it fails, and changing it needs a reinstall. Networking APIs stay available through the supported API, CLI, and UI, with their normal authorization, validation, defaults, and dependency rules.

When provider networking is disabled, OSAC still manages networking objects but does not apply provider network configuration, allocate provider addresses, or clean up provider networking. Object status promises no network connectivity or provider-side change. Workload provisioning stays available when its other prerequisites are met, with the fallback each workload service design defines. OSAC provides no tenant network connectivity, ExternalIP allocation, or outbound NAT, and rejects ExternalIP creates with a clear error.

#### FR-11: Unified networking UI and documentation

Tenant Admins and Tenant Users can manage VirtualNetworks, Subnets, SecurityGroups, ExternalIPs, ExternalIPAttachments, and NATGateways in the unified UI, and use shared resource pickers in integrating workload services. Where the deployment offers additional interfaces ([FR-13](#fr-13-provider-choice-of-additional-interfaces)), the UI lets them choose what a new VirtualNetwork is for, shows it for every VirtualNetwork, lets them create Subnets with fixed addresses and routes in a network for additional interfaces, and lets them add additional interfaces, with their fixed addresses where the Subnet has them, when they create a VM. Cloud Infrastructure Admins can inspect the provider NetworkClass and ExternalIPPools. User documentation explains the resource workflows (creation, SecurityGroup rule update, and deletion), workload network attachments, additional interfaces and fixed addresses, ExternalIP reachability, and provider networking control.

#### FR-12: Additional interfaces for virtual machines

A Tenant Admin can create a VirtualNetwork for VMs' additional interfaces. The choice between a network for primary interfaces and one for additional interfaces is made when the VirtualNetwork is created and does not change; without a choice the VirtualNetwork is for primary interfaces, as before. The tenant's default network is always for primary interfaces. A network for additional interfaces has Subnets and SecurityGroups like any other VirtualNetwork, with the same creation, rule update, and deletion rules, and stays isolated from every other VirtualNetwork.

A Tenant User can create a VM with one primary interface and up to seven additional interfaces, each on a Subnet of a different network for additional interfaces. When the request names no network for the primary interface, the VM gets the tenant's default network for it. The VM's status shows the address of every interface.

- **What an additional interface gives.** An address on its Subnet, assigned automatically, and connectivity with the other VMs on its Subnet, as their SecurityGroups permit.
- **Fixed addresses.** A Subnet of a network for additional interfaces can instead be created with fixed addresses, and with routes to other networks that VMs reach through it. Each VM interface on such a Subnet then gets the address the user sets when creating the VM, and the VM gets the Subnet's routes. OSAC rejects, with a clear error, an address outside the Subnet, a reserved one, or one another VM on the Subnet already uses, and a route that would replace the VM's default route. Addresses that devices outside OSAC use are the tenant's to avoid. The choice is made when the Subnet is created and does not change; a network for primary interfaces has no such Subnets.
- **What it does not give.** A default route, an ExternalIP, or outbound access through a NATGateway: those stay on the primary interface, and a network for additional interfaces cannot have a NATGateway. Bare-metal servers and Clusters cannot use such a network.
- **SecurityGroups apply on every interface.** Each interface has its own SecurityGroups, from its own VirtualNetwork, and the rules of [FR-1](#fr-1-network-isolation-and-connectivity-r1) hold on each one. A rule update reaches every interface that uses the group.
- **OSAC sets up the VM's interfaces.** OSAC gives the VM's operating system the configuration of each interface when the VM first starts: an automatic address, or the fixed address and routes. An operating system that ignores it and never asks for an address shows no address for that interface, and the VM is not reported ready until every interface has one; on a Subnet with fixed addresses the VM shows the address it was given.

OSAC rejects, with a clear error, a VM request with more than one primary interface, with two interfaces on the same VirtualNetwork, with interfaces whose Subnet ranges overlap, with more than seven additional interfaces, or with an additional interface without security groups.

#### FR-13: Provider choice of additional interfaces

The Cloud Infrastructure Admin decides at installation whether the deployment offers networks for additional interfaces. It is part of the deployment's fixed networking choice ([FR-6](#fr-6-modular-networking-backends-with-transparent-selection-r6)): tenants do not select or need to understand how the provider builds these networks. Where the provider's fabric assigns addresses, Subnets of these networks may assign addresses automatically; otherwise every such Subnet has fixed addresses, and OSAC rejects, with a clear error, one that would assign them automatically.

Where the deployment does not offer them, also when provider networking is disabled ([FR-10](#fr-10-provider-networking-control-at-installation)), OSAC rejects creating a network for additional interfaces with a clear error, every VM has one interface, and everything else works as before. The API, CLI, and UI show whether the deployment offers additional interfaces, so users are not offered what would be rejected.

### 3.2 Non-Functional Requirements

None.

## 4. Dependencies

- **Unified Networking Design:** the [design](design.md) defines the technical approach.
- **Default Networking:** the [Default Networking Design](/enhancements/OSAC-1433-default-networking/design.md) defines tenant default resources.
- **Workload service designs:** each integrating service documents its workload API mapping, readiness gates, status flow, and cleanup on the shared model.
- **Network Manager Integration Contract:** its [PRD](/enhancements/OSAC-1433-network-manager-integration-contract-networking/prd.md) defines the contract and conformance. Providers write the Fabric Manager and OSAC writes the Kubernetes Managers; OSAC rejects a Kubernetes Manager whose network type the Fabric Manager does not support. Automatic addresses on additional interfaces need a provider fabric that assigns addresses to VM interfaces ([FR-13](#fr-13-provider-choice-of-additional-interfaces)).
- **Multi-Fabric East-West Networking (OSAC-1382):** its [design](/enhancements/OSAC-1382-multi-fabric-east-west-networking/design.md) defines tenant-facing FabricDomain behavior; this proposal defines how FabricDomain relates to VirtualNetworks and how the NetworkClass gates the optional capability.
- **Unified Networking UI (OSAC-2226):** tracks the standalone networking UI, its screen-level UX, and the shared resource pickers FR-11 requires.
- **User documentation:** API, CLI, and UI guidance reflects the shared resource lifecycle and this PRD's support limits.
- **Three-Layer Networking Model:** [architecture reference](https://docs.google.com/document/d/1MwBjpmYoZoUN3PVjeIRZ2Y6mBuf0lu1uvTtN6XXPPTM).

## 5. Support Boundaries

### Deployment support boundary

Networking supports connected deployments only: the provider-owned hub, the VM-hosting clusters, the selected networking services, and the provider's address infrastructure reach each other within the deployment. Every deployment uses a provider Fabric Manager; running VMs also needs an OSAC Kubernetes Manager. Details: [design](design.md#deployment-support-boundary).

### Networking hub support boundary

Networking supports one control-object hub: the management cluster where the OSAC operator, the OSAC resources, and AAP run. A deployment may register several VM-hosting clusters, including the management cluster, and the Cloud Provider Admin assigns one registered, prepared cluster to each tenant at creation. All of that tenant's VMs use that cluster, and a Subnet can also host bare-metal servers. One tenant's networking across clusters, moving a tenant between clusters, and a second control-object hub are not supported. Details: [design](design.md#networking-hub-support-boundary).

---

## Provenance

Authored: revise @ prd 0.11.5 - a58bdf7, workspace docs/unified-networking-docs-structure @ 64da781
Phases: manual-edit, revise

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"a58bdf7","source_repo":"64da781","source_repo_branch":"docs/unified-networking-docs-structure","commits_behind_main":0,"commits_ahead_main":60,"main_ref":"main","phases":["manual-edit","revise"],"authoring_modes":["manual","skill"],"context_changed":false,"origin_untracked":true} -->
