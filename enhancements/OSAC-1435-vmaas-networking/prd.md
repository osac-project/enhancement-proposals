---
title: vmaas-networking
authors:
  - dmanor@redhat.com
creation-date: 2026-07-08
last-updated: 2026-12-27
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-1435
  - https://redhat.atlassian.net/browse/OSAC-6121
see-also:
  - Unified Networking PRD: /enhancements/OSAC-1433-unified-networking/prd.md
  - VMaaS Networking Design: /enhancements/OSAC-1435-vmaas-networking/design.md
replaces:
  - N/A
superseded-by:
  - N/A
---

# VMaaS Networking — VM Network Interfaces and Automatic External Access

| Field       | Value   |
|-------------|---------|
| Author(s)   | Dan Manor (dmanor@redhat.com) |
| Jira        | https://redhat.atlassian.net/browse/OSAC-1435, https://redhat.atlassian.net/browse/OSAC-6121 (secondary interfaces) |
| Date        | 2026-12-02 |

This PRD extends the [Unified Networking PRD](/enhancements/OSAC-1433-unified-networking/prd.md) for VMs and inherits its [deployment](/enhancements/OSAC-1433-unified-networking/design.md#deployment-support-boundary) and [cluster placement](/enhancements/OSAC-1433-unified-networking/design.md#networking-hub-support-boundary) support boundaries and [create/read/delete contract, with its SecurityGroup rule update](/enhancements/OSAC-1433-unified-networking/prd.md#fr-8-createreaddelete-networking-contract-r8). A VM's network selection, including every interface it has, is fixed at creation; to change it, replace the VM. Connectivity, allocation, and cleanup described here apply with provider networking enabled; FR-7 covers provider networking disabled. Validation, default SecurityGroup selection, immutability, and dependency rules apply in both cases.

## Contents

- [1. Problem Statement](#1-problem-statement)
- [2. Goals and Non-Goals](#2-goals-and-non-goals)
  - [2.1 Goals](#21-goals)
  - [2.2 Non-Goals](#22-non-goals)
- [3. User Stories](#3-user-stories)
  - [Tenant User Stories](#tenant-user-stories)
  - [Tenant Admin Stories](#tenant-admin-stories)
  - [Cloud Infrastructure Admin Stories](#cloud-infrastructure-admin-stories)
  - [Cloud Provider Admin Stories](#cloud-provider-admin-stories)
- [4. Requirements](#4-requirements)
  - [4.1 Functional Requirements](#41-functional-requirements)
    - [Network Attachment](#network-attachment)
    - [Optional Network Attachment with Defaults](#optional-network-attachment-with-defaults)
    - [Automatic External Access](#automatic-external-access)
    - [IP Address Discovery](#ip-address-discovery)
    - [Deployment Validation](#deployment-validation)
    - [Compatibility](#compatibility)
    - [Provider Networking Disabled](#provider-networking-disabled)
    - [Stateful Attachment Policy](#stateful-attachment-policy)
    - [VM Network Preparation](#vm-network-preparation)
    - [Secondary Interfaces](#secondary-interfaces)
  - [4.2 Non-Functional Requirements](#42-non-functional-requirements)
- [5. Acceptance Criteria](#5-acceptance-criteria)
- [6. Assumptions](#6-assumptions)
- [7. Dependencies](#7-dependencies)
- [8. Risks](#8-risks)
  - [8.1 Virtualization platform integration blocked or delayed](#81-virtualization-platform-integration-blocked-or-delayed)
  - [8.2 Shared manager contract not implemented](#82-shared-manager-contract-not-implemented)
  - [8.3 ExternalIPPool exhaustion](#83-externalippool-exhaustion)
  - [8.4 VM does not use the address of a secondary interface](#84-vm-does-not-use-the-address-of-a-secondary-interface)
  - [8.5 Secondary interfaces not available in a deployment](#85-secondary-interfaces-not-available-in-a-deployment)

## 1. Problem Statement

Creating a VM with external access requires manual IP allocation and NAT configuration, so tenants must understand inbound and outbound routing before their first reachable VM. VMs also need explicit networking details on every create, while other resource types have simplified creation flows.

Some workloads also need more than one network. Besides the interface that carries their ordinary traffic, they need interfaces on separate networks, for example to keep management or storage traffic apart. A VM with a single network interface cannot run them.

## 2. Goals and Non-Goals

### 2.1 Goals

- A tenant can create a VM with a primary interface and up to seven secondary interfaces on separate networks, chosen at creation; the primary interface carries the default route
- A tenant sees the address of every interface to which OSAC assigns one, and the VM is ready only when each of those has its address
- A provider decides whether a deployment offers secondary interfaces
- A tenant can create a VM with `--external-ip-attachment` and get an ExternalIP allocated and attached automatically for inbound access
- A tenant can create a VM without networking details; the system uses the tenant's default Subnet and SecurityGroup
- The platform prevents VM creation in deployments that do not support virtualization

### 2.2 Non-Goals

- Cluster or bare-metal server networking (separate enhancements), including secondary interfaces for clusters and bare-metal servers
- Adding, removing, or changing a VM's interfaces after creation
- A default route, an external address, or outbound translation on a secondary interface
- Configuring the network inside the VM's operating system; the image or the tenant does that

## 3. User Stories

### Tenant User Stories

- As a Tenant User, I want to create a VM with a network attachment for its primary interface, so that it gets connectivity on the selected Subnet
- As a Tenant User, I want the VM's primary interface to provide its default gateway and DNS configuration without a separate primary-network choice on the VM
- As a Tenant User, I want to give a VM secondary interfaces on separate networks when I create it, so that my workload keeps its traffic types apart
- As a Tenant User, I want to see the address OSAC assigned to each interface of my VM, so that I can reach and configure each one
- As a Tenant User, I want my VM to be reported ready only when every interface that gets its address from OSAC has it, so that a ready VM has an address on each of those networks
- As a Tenant User, I want to set the address of a secondary interface myself, inside the VM, on a Subnet where OSAC assigns none, so that I can reach the VM at an address I planned, also where the network hands out no addresses
- As a Tenant User, I want to create a VM with `--external-ip-attachment`, so that it is externally reachable without manually allocating an IP
- As a Tenant User, I want to create a VM without network details, so that the system uses my default Subnet and SecurityGroup and I can start quickly
- As a Tenant User, I want a clear error when I create a VM in a deployment without a Kubernetes Manager, so that I understand the limitation and can choose a different deployment

### Tenant Admin Stories

- As a Tenant Admin, I want to inspect the default Subnet and SecurityGroup used for VMs created without network configuration, and create replacements when I need different settings
- As a Tenant Admin, I want to see each VM's interfaces with their Subnet, SecurityGroups, and IP address, so I can audit my organization's network topology
- As a Tenant Admin, I want to create networks meant for secondary interfaces, with their own Subnets and SecurityGroups, so that my users can attach VMs to them

### Cloud Infrastructure Admin Stories

- As a Cloud Infrastructure Admin, I want to configure which deployments support VMs, so that VM creation in deployments without a Kubernetes Manager is rejected with a clear error
- As a Cloud Infrastructure Admin, I want to see automatic ExternalIPs, so I can monitor capacity and troubleshoot connectivity
- As a Cloud Infrastructure Admin, I want to decide whether my deployment offers secondary interfaces, so that tenants can request them only where my infrastructure supports them

### Cloud Provider Admin Stories

- As a Cloud Provider Admin, I want to install with provider networking disabled while VMs keep platform connectivity, so that I can run VMaaS without provider network configuration

## 4. Requirements

### 4.1 Functional Requirements

#### Network Attachment

- **FR-1:** A VM has exactly one primary interface and, where the deployment offers them, up to seven secondary interfaces (FR-10), each a network attachment; OSAC rejects more than eight. This extends [Unified PRD FR-7](/enhancements/OSAC-1433-unified-networking/prd.md#fr-7-one-primary-network-attachment-per-workload-r7) and [FR-12](/enhancements/OSAC-1433-unified-networking/prd.md#fr-12-secondary-interfaces-for-virtual-machines) for VMs. The primary interface supplies the default route and the network context for inbound access. The tenant makes no primary choice on the VM: a network is created either for primary interfaces or for secondary interfaces, and the interface follows its network. Optional outbound translation comes from the primary interface's VirtualNetwork's NATGateway.

#### Optional Network Attachment with Defaults

- **FR-2:** Network configuration is optional when creating a VM. OSAC resolves an omitted or partial selection as [Default Networking PRD FR-6](/enhancements/OSAC-1433-default-networking/prd.md#optional-network-attachment-with-defaults) defines, and the VM's resolved network is visible after creation. A request that names only secondary interfaces still gets its primary interface from the tenant defaults.

#### Automatic External Access

- **FR-3:** A tenant can request `--external-ip-attachment` when creating a VM; the VM's primary interface is its only endpoint. Capacity check, readiness, visibility, and cleanup follow [Default Networking PRD FR-8 to FR-11](/enhancements/OSAC-1433-default-networking/prd.md#automatic-external-access): inbound access starts only after the provider assigns a real address and the VM endpoint is ready.

#### IP Address Discovery

- **FR-4:** After provisioning, the VM status shows the IP address of each interface to which OSAC assigns one (FR-12). Inbound traffic to an ExternalIP attached to the VM is routed to the primary interface's IP.

#### Deployment Validation

- **FR-5:** VM creation fails with a clear error that explains the target deployment does not support virtualization (a deployment without a Kubernetes Manager).

#### Compatibility

- **FR-6:** Upgrade follows [Unified — Upgrade and Downgrade Strategy](/enhancements/OSAC-1433-unified-networking/design.md#upgrade-and-downgrade-strategy).

#### Provider Networking Disabled

- **FR-7:** A Cloud Provider Admin can install a deployment with provider networking disabled ([Unified PRD FR-10](/enhancements/OSAC-1433-unified-networking/prd.md#fr-10-provider-networking-control-at-installation)); ordinary VM provisioning and the networking APIs stay available, and secondary interfaces are not available. With provider networking disabled, ordinary VMs can use the platform's default connectivity, and OSAC never claims that a tenant Subnet, ExternalIP, or provider route was configured. An `--external-ip-attachment` request accepted while provider networking is disabled does not block VM provisioning and never gives that VM external access. VM deletion stays available.

#### Stateful Attachment Policy

- **FR-8:** Each interface's selected SecurityGroups form that interface's policy ([Unified PRD FR-1](/enhancements/OSAC-1433-unified-networking/prd.md#fr-1-network-isolation-and-connectivity-r1)) and do not affect the VM's other interfaces. OSAC reports tenant connectivity only after every interface is ready on every enforcement point that applies to it and the primary interface's address is known; policy is active before traffic on every interface. A policy failure is visible and never reported as successful connectivity. Accepted limit: on a secondary interface on a Subnet without automatic addresses, a VM is not prevented from sending traffic from another address; that traffic can reach other Subnets of the same network, never another network, and SecurityGroup rules still apply to it. On automatically addressed Subnets the platform drops traffic from any address but the interface's own.

#### VM Network Preparation

- **FR-9:** OSAC prepares every network attachment of the VM before creating the VM, so its first boot uses the requested networks.

#### Secondary Interfaces

- **FR-10:** A Tenant User can give a VM up to seven secondary interfaces when creating it. Each one is on a Subnet of a network created for secondary interfaces, has its own SecurityGroups from that network, and is on a different network than the VM's other interfaces; the address ranges of a VM's interfaces do not overlap. A request that breaks one of these rules is rejected at creation with a clear error that names the rule, and nothing is created.
- **FR-11:** A secondary interface connects the VM to its Subnet's network. On a Subnet that hands out addresses automatically, OSAC assigns the interface's address. On a Subnet without automatic addresses, OSAC assigns none: the Tenant User sets the address, and any routes to other networks, inside the VM, for example through the VM console, and keeps the addresses valid and unique. A secondary interface carries no default route and gets no external address and no outbound translation; those belong to the primary interface only.
- **FR-12:** The VM is ready only when every interface to which OSAC assigns an address has it. Such an address appears in the VM status once OSAC has assigned it to the running VM; until then the VM is not ready and gets no automatic external access, and the status names the interfaces still waiting for an address. OSAC cannot confirm that the VM's operating system applied it. An interface on a Subnet without automatic addresses never makes the VM wait for an address, and the status shows no address for it.
- **FR-13:** OSAC does not configure the network inside the VM's operating system. The VM's image runs automatic addressing on the primary interface, as for a VM with one interface. On a secondary interface whose address OSAC assigns, the image or the tenant turns on automatic addressing; many Linux images do it only on the first interface, and Windows does it on every one. Until then the interface has no working address: the status may show the assigned one anyway, or the VM may stay not ready, naming the interface. The user documentation explains this.
- **FR-14:** A VM's interfaces are fixed at creation: none can be added, removed, or moved to another network afterwards. A network keeps the role it was created with, primary or secondary.
- **FR-15:** A Cloud Infrastructure Admin decides at installation whether a deployment offers secondary interfaces; OSAC then supplies their addresses on Subnets with automatic addresses, and the provider's network carries their traffic. Where they are not offered, creating a network for secondary interfaces is rejected with a clear error, tenants can discover that the capability is absent, and VMs keep their primary interface.

### 4.2 Non-Functional Requirements

None beyond the [Unified PRD](/enhancements/OSAC-1433-unified-networking/prd.md); FR-3 covers the capacity check and its clear error.

## 5. Acceptance Criteria

- [ ] A Tenant User can create a VM with zero to eight `--network-attachment` flags; a ninth is rejected with a clear error stating the maximum
- [ ] A VM with one attachment on a network for primary interfaces gets its default gateway from it
- [ ] A VM with a primary interface and a secondary one on a Subnet with automatic addresses is assigned an address on each; its default traffic leaves through the primary interface, and once the VM's operating system runs automatic addressing on the secondary interface, it reaches its own network
- [ ] A VM created with only a secondary interface in the request also has a primary interface on the tenant's default Subnet
- [ ] Requests with two primary interfaces, two interfaces on one network, overlapping address ranges, or a secondary interface without SecurityGroups are rejected at creation, naming the rule, and nothing is created
- [ ] SecurityGroups on one interface do not affect traffic on another, and each interface's policy is active before traffic
- [ ] A VM whose automatically addressed interface has no address yet is not reported ready and gets no automatic external access; the status names that interface as waiting for an address
- [ ] A VM with a secondary interface on a Subnet without automatic addresses becomes ready with no address shown for that interface; after the tenant sets an address and a route inside the VM through its console, the VM reaches the Subnet and the network behind the route through it
- [ ] A VM becomes ready, and gets its automatic external access, once every secondary interface to which OSAC assigns an address has it
- [ ] A VM keeps every address OSAC assigned after a restart and a live migration
- [ ] A secondary interface cannot be the target of an external address, and has no outbound translation
- [ ] In a deployment that does not offer secondary interfaces, creating a network for secondary interfaces fails with a clear error, and the capability is reported as absent
- [ ] A VM created with an omitted or empty attachment list gets the tenant defaults
- [ ] A VM created with a partial network selection gets defaults only for the missing choices
- [ ] A Tenant User can create a VM with `--external-ip-attachment` and no network configuration; the VM is on the default Subnet with an automatic ExternalIP for inbound access
- [ ] Automatic ExternalIPs and ExternalIPAttachments appear in list views with the label `osac.openshift.io/auto-created`
- [ ] Deleting a VM with an automatic ExternalIP removes the automatic ExternalIP and ExternalIPAttachment
- [ ] Persistent automatic external cleanup failure leaves VM deletion pending with a diagnostic until repair, then resumes without losing address ownership
- [ ] After provisioning, VM status shows the address of every interface to which OSAC assigned one
- [ ] Two VMs in one Subnet with different groups get their own stateful policies before traffic; a policy failure leaves the affected VM non-ready
- [ ] VMaaS creates a VM only after every one of its network attachments is prepared, and the VM's first boot uses those networks
- [ ] An ExternalIPAttachment targeting a VM routes inbound traffic to the VM's primary interface IP
- [ ] Creating a VM in a deployment without a Kubernetes Manager returns a clear error
- [ ] Default SecurityGroup resolution, invalid-reference/non-ready-dependency rejection, tenant boundaries, and the interface, cardinality, and immutability rules stay active
- [ ] With provider networking disabled, a VM request with a secondary interface is rejected with a clear error
- [ ] With provider networking disabled, ordinary VM provisioning works on platform connectivity, and API results do not imply tenant-network connectivity, inbound access, or provider-side cleanup
- [ ] With provider networking disabled, deletion keeps dependency and cascade order and runs no provider cleanup; ordinary workload deletion stays available
- [ ] With provider networking disabled, an automatic external-address request does not block VM provisioning; OSAC exposes no fabricated address or inbound attachment, and that VM never gets inbound access
- [ ] Update rules meet [Unified PRD FR-8](/enhancements/OSAC-1433-unified-networking/prd.md#fr-8-createreaddelete-networking-contract-r8) for VMs

## 6. Assumptions

- The platform pre-creates the tenant's default networking resources (VirtualNetwork, Subnet, SecurityGroup) (see Default Networking PRD). Without them, creating a VM without network configuration fails with a clear error.
- The target deployment supports virtualization; deployments without a Kubernetes Manager do not support VMs.
- VM images run automatic addressing on the VM's first interface, also when it has secondary ones (FR-13).
- In a deployment that offers secondary interfaces, the provider's network carries the networks created for them (FR-15).
- Every Subnet has the address range the service needs, because the provider's address plan covers every enabled service ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-plan)).

## 7. Dependencies

- **Unified Networking design** — the networking resource model ([Unified Networking design](/enhancements/OSAC-1433-unified-networking/design.md))
- **Default Networking PRD** — default Subnet and SecurityGroup selection ([Default Networking PRD](/enhancements/OSAC-1433-default-networking/prd.md))
- **Network Manager Integration Contract** — manager registration, task execution, and shared networking behavior that this PRD's VM behavior uses ([PRD](/enhancements/OSAC-1433-network-manager-integration-contract-networking/prd.md), [design](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md))
- **OSAC-1712 (automatic pool selection)** — the automatic ExternalIP pool choice ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access))
- **OSAC Kubernetes Manager** — see Risk 8.1.
- **Secondary-interface network implementation** — the OSAC network implementation that builds the networks for secondary interfaces ([PRD](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/prd.md)) — see Risk 8.5.

## 8. Risks

### 8.1 Virtualization platform integration blocked or delayed

- **Owner:** Engineering / Product
- **Mitigation:** Without an OSAC Kubernetes Manager, VM creation is rejected; with a Fabric Manager that lacks its network type, networking resources stay pending with the reason and nothing is provisioned.

### 8.2 Shared manager contract not implemented

- **Owner:** Platform team
- **Mitigation:** Deliver the shared manager registration, task execution, result validation, and recovery behavior before enabling provider-backed VM networking.

### 8.3 ExternalIPPool exhaustion

- **Owner:** Cloud Infrastructure Admin
- **Mitigation:** Pool capacity is visible in status; the error tells the tenant to contact the admin.

### 8.4 VM does not use the address of a secondary interface

- **Owner:** Tenant User / Cloud Infrastructure Admin
- **Mitigation:** The documentation tells tenants to turn on automatic addressing on secondary interfaces (FR-13). Until then the VM may show the assigned address without using it, or stay not ready (FR-13). On a Subnet without automatic addresses, OSAC cannot see a missing or duplicate address. Support procedures tell how to check each case.

### 8.5 Secondary interfaces not available in a deployment

- **Owner:** Cloud Infrastructure Admin
- **Mitigation:** Secondary interfaces are an installation choice that needs a provider network able to carry these networks (FR-15). Without it, the deployment keeps single-interface VMs, and tenants get a clear error and can discover the missing capability.

---

## Provenance

Authored: revise @ prd 0.11.3 - cc0daa6, workspace main @ 06d340f90 (43 behind origin/main)
Final: manual-edit [manual] @ prd 0.11.5 - 0c7ea35, workspace main @ 14c4d6f1c (17 behind origin/main)

> Context changed between revise and manual-edit.

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"0c7ea35","source_repo":"14c4d6f1c","source_repo_branch":"main","commits_behind_main":17,"commits_ahead_main":0,"main_ref":"main","phases":["revise","manual-edit","revise","manual-edit","revise","manual-edit","revise","respond","revise","manual-edit"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":true} -->
