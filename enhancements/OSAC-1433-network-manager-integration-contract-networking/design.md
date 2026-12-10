---
title: network-manager-integration-contract
authors:
  - dmanor@redhat.com
creation-date: 2026-10-04
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-1433
prd: prd.md
see-also:
  - Unified Networking PRD: /enhancements/OSAC-1433-unified-networking/prd.md
  - Unified Networking Design: /enhancements/OSAC-1433-unified-networking/design.md
  - Agentless VLAN Fabric Manager Design: /enhancements/OSAC-3664-agentless-vlan-fabric-manager/design.md
  - CUDN EVPN Kubernetes Manager: /enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md
  - OpenPERouter EVPN Kubernetes Manager: /enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md
  - Netris Fabric Manager: /enhancements/OSAC-2434-netris-fabric-manager-networking/design.md
replaces:
  - N/A
superseded-by:
  - N/A
---

# OSAC Network Manager Integration Contract

| Field | Value |
|-------|-------|
| Author(s) | Dan Manor (dmanor@redhat.com) |
| Jira | https://redhat.atlassian.net/browse/OSAC-1433 |
| PRD | [Network Manager Integration Contract PRD](prd.md) |
| Date | 2026-12-02 |

## Contents

- [1. Overview](#1-overview)
- [2. Goals and Non-Goals](#2-goals-and-non-goals)
  - [2.1 Goals](#21-goals)
  - [2.2 Non-Goals](#22-non-goals)
- [3. Motivation and Background](#3-motivation-and-background)
- [4. Design](#4-design)
  - [4.1 Manager types](#41-manager-types)
  - [4.2 Registration and capabilities](#42-registration-and-capabilities)
  - [4.3 Invocation, settings, and secrets](#43-invocation-settings-and-secrets)
  - [4.4 Data channels](#44-data-channels)
  - [4.5 Task input](#45-task-input)
  - [4.6 Task result and errors](#46-task-result-and-errors)
  - [4.7 Ordering, concurrency, retries, and ownership](#47-ordering-concurrency-retries-and-ownership)
  - [4.8 Addressing](#48-addressing)
  - [4.9 Network types and the network segment](#49-network-types-and-the-network-segment)
  - [4.10 Task reference](#410-task-reference)
    - [Fabric `create_virtual_network` / `delete_virtual_network`](#fabric-create_virtual_network--delete_virtual_network)
    - [Fabric `create_subnet` / `delete_subnet`](#fabric-create_subnet--delete_subnet)
    - [Fabric `create_security_group` / `delete_security_group`](#fabric-create_security_group--delete_security_group)
    - [Fabric `apply_network_attachment` / `delete_network_attachment`](#fabric-apply_network_attachment--delete_network_attachment)
    - [Fabric `query_dhcp_lease`](#fabric-query_dhcp_lease)
    - [Fabric `create_external_ip_pool` / `delete_external_ip_pool`](#fabric-create_external_ip_pool--delete_external_ip_pool)
    - [Fabric `create_external_ip` / `delete_external_ip`](#fabric-create_external_ip--delete_external_ip)
    - [Fabric `attach_external_ip` / `detach_external_ip`](#fabric-attach_external_ip--detach_external_ip)
    - [Fabric `create_nat_gateway` / `delete_nat_gateway`](#fabric-create_nat_gateway--delete_nat_gateway)
    - [Fabric `create_fabric_domain` / `delete_fabric_domain` (optional)](#fabric-create_fabric_domain--delete_fabric_domain-optional)
    - [OSAC Kubernetes Manager tasks (OSAC-internal)](#osac-kubernetes-manager-tasks-osac-internal)
  - [4.11 Conformance tests](#411-conformance-tests)
  - [4.12 Security, RBAC, and tenancy](#412-security-rbac-and-tenancy)
  - [4.13 Risks and drawbacks](#413-risks-and-drawbacks)
  - [4.14 Standalone Kubernetes Manager profile](#414-standalone-kubernetes-manager-profile)
  - [Edge cases that need handling](#edge-cases-that-need-handling)
    - [Restarts and job tracking](#restarts-and-job-tracking)
    - [Updates while a job runs](#updates-while-a-job-runs)
    - [Network segment acceptance](#network-segment-acceptance)
    - [Registration and image](#registration-and-image)
    - [Additional interfaces](#additional-interfaces)
    - [Kubernetes Manager hub network](#kubernetes-manager-hub-network)
- [5. Interface Changes](#5-interface-changes)
- [6. Alternatives Considered](#6-alternatives-considered)
- [7. Observability and Monitoring](#7-observability-and-monitoring)
- [8. Impact and Compatibility](#8-impact-and-compatibility)

## 1. Overview

OSAC networking has two manager types: the **Fabric Manager**, written by a provider (or OSAC), and the **Kubernetes Manager**, written by OSAC. A manager is an Ansible role with a fixed task set. OSAC picks each task, passes it a fixed input, checks its result, and orders the tasks of both managers, so a conforming Fabric Manager needs no OSAC code changes.

This is the complete contract for Fabric Manager authors; §4.10 also defines OSAC's internal Kubernetes Manager tasks. The [Unified Networking Design](/enhancements/OSAC-1433-unified-networking/design.md) defines what the resources mean to tenants; the VMaaS, BMaaS, and CaaS designs define when each workload attaches and detaches. §4.1 to §4.13 describe the normal flow; [Edge cases that need handling](#edge-cases-that-need-handling) lists restarts, races, and partial failures with their proposed handling.

> **AgentlessNet implementation note (OSAC-6752).**
> [osac#2170 at `54272aa80e6a56ff1d77b2ee8cf4749267f98cbe`](https://github.com/osac-project/osac/tree/54272aa80e6a56ff1d77b2ee8cf4749267f98cbe)
> adopts this task protocol for AgentlessNet; it is under review, not a released
> or conformant implementation claim. Its installer registers `name` and
> `ansible_role`, provider ownership uses API IDs, and allocation/lease results
> use the typed `external_ip` / `dhcp_lease` keys. AgentlessNet's physical
> apply/query path is BareMetalInstance-only; its ExternalIPAttachment path
> accepts a tenant-network destination snapshot and rejects hub-network
> destinations. SecurityGroup tasks are a documented physical-policy no-op,
> not evidence of FR-13 policy conformance. These provider-specific limits do
> not narrow this shared contract or alter the future policy proposals in
> [#324](https://github.com/osac-project/enhancement-proposals/pull/324) or
> [#428](https://github.com/osac-project/enhancement-proposals/pull/428).
> See the [AgentlessNet baseline mapping](/enhancements/OSAC-3664-agentless-vlan-fabric-manager/design.md#current-agentlessnet-behavior)
> and its testplan for source evidence and validation gaps. The task reference
> and conformance requirements below remain requirements, not pass results.

## 2. Goals and Non-Goals

### 2.1 Goals

- A Fabric Manager author can implement a manager from this document alone.
- A provider supplies the Fabric Manager with no provider-specific OSAC code.
- Any conforming Fabric Manager works with any OSAC Kubernetes Manager whose network type it declares (§4.9) and whose VM services it can serve (§4.2, §4.5).
- A conformance suite proves correct behavior; registration and successful results alone do not.

### 2.2 Non-Goals

- Provider-written Kubernetes Managers.
- Network types other than `evpn` in this release.
- Deployments outside Unified's [deployment](/enhancements/OSAC-1433-unified-networking/design.md#deployment-support-boundary) and [hub](/enhancements/OSAC-1433-unified-networking/design.md#networking-hub-support-boundary) support boundaries.
- A VirtualNetwork that serves both interface roles (§4.1), or whose interface role changes.
- ExternalIPs or NAT on a VM's additional interface, and additional interfaces for BareMetalInstances and Clusters: the API rejects them ([Unified — VirtualNetwork](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)), so no manager gets such a task.
- Tenant-set routes on a Subnet: OSAC passes no route to a manager. The routes of a static Subnet (§4.8) go into the guest, which VMaaS configures.
- Adding or removing an interface of an existing VM (hot-plug): a VM's attachments are fixed when it is created, so no apply runs for a VM that already exists.
- Network-behavior conformance tests; they are a [follow-up](testplan.md#follow-up-network-behavior-tests) to §4.11.

## 3. Motivation and Background

Providers run OSAC on networking they already own, and OSAC cannot implement every backend, so a fixed contract lets them plug in their fabric. OSAC writes every Kubernetes Manager, so it takes the Fabric's segment values as a typed task result that it validates, stores, and passes on.

## 4. Design

### 4.1 Manager types

| Manager type | Configures | Selected by |
|---|---|---|
| Fabric Manager (provider's) | The physical fabric: segments, routing, DHCP for physical interfaces and, where the VM services assign it (§4.5), for VM interfaces, NAT, external addresses, bare-metal port moves, SecurityGroup policy objects bound to bare-metal ports and VM addresses. | `NetworkClass.fabric_manager` (required except in §4.14) |
| Kubernetes Manager (OSAC's) | VM-hosting cluster networking, where the tenant's VMs run: the network of each VM interface, overlay addressing where the VM services assign it (§4.5), SecurityGroup policy objects bound to VM pods. | `NetworkClass.k8s_manager` for primary-role VirtualNetworks (optional; required for VMs) and `NetworkClass.additional_k8s_manager` for additional-role VirtualNetworks (optional; needs `k8s_manager`) |

- OSAC ships its Kubernetes Managers in its own `osac.*` collections in its base execution environment image (§4.3). This release has two, both of network type `evpn` (§4.9): `cudn_evpn` ([design](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md)) serves interface role `primary`, and `openperouter_evpn` ([design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)) serves interface role `additional`. OSAC also ships one Fabric Manager, Netris, in `osac.templates.netris`.
- An **interface role** is the immutable role of a VirtualNetwork, `primary` or `additional` ([Unified — VirtualNetwork](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)). A VM has exactly one primary interface, on a Subnet of a primary-role VirtualNetwork: it carries the default route and is the target of ExternalIPAttachments and automatic external access. Every other interface of the VM is additional, on a Subnet of an additional-role VirtualNetwork: it gets an address and the on-link route only, plus its Subnet's host routes on a static Subnet. A bare-metal server and a Cluster attach only to primary-role VirtualNetworks.
- A Kubernetes Manager is a **backend**; the network type (§4.9) is the technology. The two are independent: both shipped Kubernetes Managers have network type `evpn`. A deployment selects at most one Kubernetes Manager per interface role; one registration may be selected for both roles when it declares both (§4.2).
- A NetworkClass may omit `fabric_manager` only in the standalone profile in §4.14. The selected Kubernetes Manager registration must explicitly declare `fabric_manager_required: "false"`; every other Kubernetes Manager defaults to requiring a Fabric Manager. A paired NetworkClass retains the normal `network_type` matching rules.
- OSAC calls each manager separately. Managers never call each other and never write OSAC workload resources (ComputeInstances and their VMs, BareMetalInstances, ClusterOrders) or OSAC networking CRs. One interaction crosses managers: an additional-role Kubernetes Manager writes into the VM's namespace, which the primary-role Kubernetes Manager created. OSAC passes that namespace in the task input (§4.10). The additional-role manager writes there only objects that carry its own owner labels (§4.3), and namespace labels of its own, and removes them in its delete tasks.
- At create, OSAC records each selected manager in the CR's `status.networkManagers`: `fabric` as `{name, ansibleRole}`, and `kubernetes` as `{name, ansibleRole, vmGateway, vmDhcp}` (§4.2); a VirtualNetwork also records the selected network type (§4.2) in `status.networkType`. In standalone mode the Fabric entry is absent and `status.networkType` is empty. Every later task, including delete, uses the recorded manager references, so a delete reaches the backend that created the state even if a registration ConfigMap is later replaced. For every resource under a VirtualNetwork, `status.networkManagers.kubernetes` is simply its Kubernetes Manager, whichever backend that is, so replacing the backend of an interface role later, through NetworkClass replacement, never touches existing networks.
- A deployment has exactly one NetworkClass. Its spec (`fabric_manager`, `k8s_manager`, `additional_k8s_manager`, `spec.defaults`, `spec.east_west_capabilities`, `spec.address_plan`, and, for OSAC-7436, `spec.external_ip_protocol_ports`) is immutable after creation; only its status changes, written by OSAC. To change anything else, follow [Replacing the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass).
- The NetworkClass gates and guards networking resources: VirtualNetwork and ExternalIPPool creates are rejected with `FAILED_PRECONDITION` until the NetworkClass is READY, and its delete is rejected with `FAILED_PRECONDITION` while any VirtualNetwork or ExternalIPPool exists ([Unified — Creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates), [Deletion dependency guards](/enhancements/OSAC-1433-unified-networking/design.md#deletion-dependency-guards)); every other networking resource depends on one of these, so none can exist without a READY NetworkClass.
- A VirtualNetwork takes, at create, the Fabric Manager and the Kubernetes Manager of its interface role from the NetworkClass: `k8s_manager` for `primary`, `additional_k8s_manager` for `additional`. Either one is recorded as the VirtualNetwork's `status.networkManagers.kubernetes`, so no child and no task tells the two apart. An additional-role VirtualNetwork can be created only when the NetworkClass names an `additional_k8s_manager` ([Unified — VirtualNetwork](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)). In a paired profile an ExternalIPPool takes only the Fabric Manager, because only Fabric tasks run on pools and their children; in standalone mode it takes only the Kubernetes Manager (§4.14). Every other resource is a **child** of a parent: a Subnet, SecurityGroup, NATGateway, or FabricDomain of its VirtualNetwork; a NetworkAttachment of its Subnet; an ExternalIP of its ExternalIPPool; an ExternalIPAttachment of its ExternalIP. A child copies its parent's managers (under a VirtualNetwork, also the network type), except that a NATGateway records only the Fabric Manager in a paired profile and only the Kubernetes Manager in standalone mode.
- A **NetworkAttachment** is OSAC's internal hub CR for one workload interface's attachment to one Subnet and its SecurityGroups, made from one entry of the workload's network attachment field; its `id` is the target's API ID ([Unified — NetworkAttachment](/enhancements/OSAC-1433-unified-networking/design.md#networkattachment) defines it). A workload attaches at most once to a Subnet, so an attachment's identity is (`target.id`, `network_attachment.subnet`) (§4.7). A ComputeInstance has up to eight NetworkAttachments, one for its primary interface and up to seven for additional interfaces; a BareMetalInstance, also as a Cluster worker, has one. §4.10 states when each workload service creates and deletes it.
- An **overlay** interface is a VM interface on the Subnet's hub network: the Kubernetes Manager attaches it, and both managers bind it to its SecurityGroups. A VM's primary and additional interfaces are all overlay interfaces. A **physical** interface is a bare-metal host port, attached and bound by the Fabric Manager only. "Attachment" always means a NetworkAttachment; an ExternalIPAttachment is always named in full.
- **VM services** say, for the VM interfaces on a Subnet, which manager serves the gateway, which serves DHCP, and whether that DHCP offers a default route. OSAC passes them as `vm_services` (§4.5), so a Fabric Manager never sees an interface role or a backend name: it obeys `vm_services`.
- An **EVPN endpoint** is one BGP EVPN speaker with its VTEP addresses on a VM-hosting cluster's nodes. Each Kubernetes Manager's design names its endpoints; the provider's fabric peers with every endpoint of every selected Kubernetes Manager (§4.9, §4.12).
- A **workload service** is VMaaS (VMs), BMaaS (bare-metal servers), or CaaS (clusters).
- An **API ID** is the stable ID the fulfillment service (OSAC's API server) assigns to a resource, never the CR name or `metadata.uid`. API IDs are lowercase UUIDs (36 characters), and an API ID is never reused, so a manager can derive backend names from it.
- A **task** is one named operation from §4.10 (for example `create_subnet`): one task file in the manager's Ansible role, run as one AAP job (§4.3).
- A **manager design** is the document published with a manager's role for installers (OSAC never reads it). It lists the manager's environment variables (§4.3), network types (§4.9), documented no-ops, implementation limits (§4.7), installation prerequisites, a Kubernetes Manager's EVPN endpoints, and the permissions its jobs need on each cluster where they run (§4.12). OSAC publishes its own managers' designs as enhancements here (for example the [Agentless VLAN Fabric Manager](/enhancements/OSAC-3664-agentless-vlan-fabric-manager/design.md), the [CUDN EVPN Kubernetes Manager](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md), and the [OpenPERouter EVPN Kubernetes Manager](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)); other providers publish theirs where they choose.
- The **hub** is the one management cluster that runs the OSAC operator, the OSAC CRs, and AAP. A **VM-hosting cluster** is a registered cluster where a tenant's VMs and the tenant networking realized for them run; the hub is one when it is registered for VM hosting. The **hub networking namespace** is the OSAC release namespace where the operator runs; it holds the networking CRs and is not separately configurable. The namespace does not separate tenants. This definition applies to BMF and every networking controller.
- The **hub network** is the Kubernetes Manager's network object for a Subnet on the VM-hosting cluster (`cudn_evpn`: the Subnet's ClusterUserDefinedNetwork). The name is historical, from when every VM ran on the hub. A hub network is never a hub object: it always lives on the VM-hosting cluster.
- A **documented no-op** is a task, or part of a task, that changes nothing and that its manager design describes as a no-op. A no-op task still returns a valid result.

### 4.2 Registration and capabilities

A manager registers with one ConfigMap in the OSAC operator's namespace (the namespace of the OSAC Helm release):

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: network-manager-acme-fabric
  namespace: osac-operator
  labels:
    osac.openshift.io/network-fabric-manager: "true"   # Kubernetes Manager: osac.openshift.io/network-k8s-manager: "true"
immutable: true
data:
  name: acme_fabric            # the value NetworkClass selects
  ansible_role: acme.network.fabric
  network_types: evpn          # optional (§4.9); also optional: capabilities (table below)
  description: "optional free text"
```

- OSAC finds a manager by `data.name` and the manager-type label; `metadata.name` can be anything.
- `name` uses only lowercase letters, digits, and underscores, and starts with a letter.
- `ansible_role` is the role's fully qualified name (`<namespace>.<collection>.<role>`). A provider's role must not be in an `osac.*` collection: OSAC cannot check this, and OSAC's own `osac.*` collections shadow a provider collection of the same name (§4.3). Fabric Managers that OSAC ships (Netris) are in `osac.*`.
- `capabilities` and `network_types` are comma-separated, without spaces. A key with an empty value counts as absent. Without `network_types` (§4.9), no Kubernetes Manager can pair with the Fabric Manager, so the deployment runs no VMs.
- Kubernetes Manager registrations may set `fabric_manager_required` to the string `false`; it is optional and defaults to `true`. It permits a standalone NetworkClass only when `fabric_manager` and `network_type` are omitted (§4.14). When a Fabric Manager is selected, the Kubernetes Manager still needs one matching `network_type`.
- Kubernetes Manager registrations may set `egress_guard_required` to the string `true`; it is optional and defaults to `false`. It opts that standalone profile into its required no-NAT guard behavior; it is distinct from `fabric_manager_required`. The operator records the resolved choice in NetworkClass status. A profile that sets it documents its guard mechanism and permissions; this contract does not prescribe the implementation.
- Kubernetes Manager registrations may set `interface_roles`: the interface roles (§4.1) the manager can build, a comma-separated list, without spaces, of `primary` and `additional`. It is optional and defaults to `primary`. `NetworkClass.k8s_manager` must name a registration that lists `primary`, and `additional_k8s_manager` one that lists `additional`.
- Kubernetes Manager registrations may set `vm_gateway` and `vm_dhcp`, each to the string `kubernetes` or `fabric`; both are optional and default to `kubernetes`. `vm_gateway` says who serves `gateway_ipv4`, and `vm_dhcp` who serves DHCP, for VM interfaces on this manager's Subnets; OSAC passes both to every manager as `vm_services` (§4.5). `vm_dhcp: fabric` is the duty on the Subnets of that manager that assign addresses by DHCP; a static Subnet (§4.8) gets `dhcp: none` instead (§4.5). The duty needs a Fabric Manager that declares the capability `vm_dhcp` (table below). The Kubernetes registration key and the Fabric capability token share the name: the key assigns the duty, the capability accepts it. A Fabric Manager without the capability still pairs with such an additional-role Kubernetes Manager (`additional_k8s_manager`): its additional-role Subnets are then all static, and fulfillment rejects a DHCP one ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)).
- The OSAC installer creates each OSAC Kubernetes Manager's registration in this format, with an `osac.*` `ansible_role` and a required `network_type` (exactly one type; both shipped managers: `evpn`). `cudn_evpn`'s registration sets none of `interface_roles`, `vm_gateway`, and `vm_dhcp`, so it has the defaults `primary`, `kubernetes`, and `kubernetes`. With `global.networking.additionalK8sManager: openperouter_evpn`, the installer also renders the immutable ConfigMap `osac-network-k8s-manager-openperouter-evpn` (`name: openperouter_evpn`, `ansible_role: osac.templates.openperouter_evpn`, `network_type: evpn`, `interface_roles: additional`, `vm_gateway: fabric`, `vm_dhcp: fabric`) and sets `NetworkClass.additional_k8s_manager`. The value is `openperouter_evpn` or empty in this release (a schema enum); the installer rejects a non-empty one unless `global.networking.k8sManager` is set, VMaaS is enabled, and provider networking is enabled ([Unified — NetworkClass](/enhancements/OSAC-1433-unified-networking/design.md#networkclass)). Exception for a Fabric Manager that OSAC ships: the installer also creates its registration, so the provider applies none. With `global.networking.fabricManager: netris`, the installer renders the immutable ConfigMap `osac-network-fabric-manager-netris` (`name: netris`, `ansible_role: osac.templates.netris`, `network_types: evpn`, `capabilities: eastWestEthernet,security_group_icmp,security_group_physical_noop,vm_dhcp`). The registrations of `cudn_evpn` and `openperouter_evpn` have no `capabilities` key. A provider's Fabric Manager is still registered by the provider.
- `immutable: true` makes Kubernetes reject changes to `data`; to change it, delete the registration and create a new one. This does not permit changing the effective capabilities of a READY NetworkClass: first drain and [replace the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass), then install the changed registration before the new class resolves. Keep the recorded roles and enforcement behavior available until cleanup finishes. In particular, do not switch a live Fabric Manager to `security_group_physical_noop` while the class still reports physical enforcement.
- OSAC resolves a NetworkClass that is not READY when its CR is created and whenever a manager registration is added or removed. It does not re-resolve a READY NetworkClass or change its manager assignments.

The OSAC operator sets the NetworkClass to FAILED, with the reason in `status.message`, when:
- the selected name matches no ConfigMap with the manager type's label, or more than one;
- a matched ConfigMap carries both manager-type labels;
- `name` or `ansible_role` is missing or malformed;
- the registration does not set `immutable: true`;
- `capabilities`, `network_types`, or `network_type` contains an unknown value;
- `fabric_manager_required` or `egress_guard_required` is not the string `true` or `false`;
- a registration has a `data` key its manager type does not define (both types: `name`, `ansible_role`, `description`, `capabilities`; Fabric also `network_types`; Kubernetes also `network_type`, `fabric_manager_required`, `egress_guard_required`, `interface_roles`, `vm_gateway`, and `vm_dhcp`), so a typo such as `networkTypes` fails;
- a `capabilities` or `network_types` list has an empty or repeated value;
- `interface_roles` has an unknown, empty, or repeated value, or `vm_gateway` or `vm_dhcp` is not the string `kubernetes` or `fabric`;
- the Kubernetes Manager requires a Fabric Manager but has no `network_type`, has an `ansible_role` whose collection namespace is not `osac`, or has a `network_type` not in the selected Fabric Manager's `network_types` (the message names both); standalone mode requires `fabric_manager_required: "false"` and no `network_type`; `egress_guard_required: "true"` is valid only in standalone mode;
- `additional_k8s_manager` is set and `k8s_manager` is not, or `additional_k8s_manager` is set in a standalone NetworkClass (no `fabric_manager`);
- `k8s_manager` declares `vm_dhcp: fabric` and the Fabric Manager does not declare the capability `vm_dhcp` (the message names both), because a primary-role Subnet cannot be static;
- the registration of `k8s_manager` does not list `primary` in `interface_roles`, or the registration of `additional_k8s_manager` does not list `additional`;
- the additional Kubernetes Manager breaks a rule the primary one must meet: its `ansible_role` is outside `osac.*`, it has no `network_type` or one that is not in the selected Fabric Manager's `network_types` (the message names both), or it declares `fabric_manager_required: "false"`;
- NetworkClass sets `spec.east_west_capabilities.supports_east_west_ethernet` and the Fabric Manager does not declare `eastWestEthernet`;
- the NetworkClass `spec.defaults` have a rule with protocol `icmp` and not every manager declares `security_group_icmp` (message: "default SecurityGroup rules use protocol icmp but not every network manager declares security_group_icmp; use protocol all").

On success, the NetworkClass status records the selected `network_type` (empty when no network type is paired, including standalone mode), `security_group_icmp`, `security_group_physical_noop`, `status.vm_dhcp` (true when the Fabric Manager declares the capability), and the derived guard requirement. In standalone mode `status.networkManagers.kubernetes` is populated and `status.networkManagers.fabric` is absent. The typed network-type value is empty, and the serialized `status.networkType` field is omitted because the CRD uses `omitempty`. The hub CR's `status.egressGuardRequired` is true only when the selected registration declares `egress_guard_required: "true"`. For a resolved Fabric Manager, the no-op field is true when its registration declares the capability and false otherwise; it is unset before resolution, while FAILED, or when provider networking is disabled.

Resolution records each selected Kubernetes Manager in the NetworkClass `status.networkManagers` as `{name, ansibleRole, vmGateway, vmDhcp}`: `kubernetes` for `k8s_manager` and `additionalKubernetes` for `additional_k8s_manager`. A VirtualNetwork copies the entry of its interface role into its own `status.networkManagers.kubernetes` (§4.1), and its children copy it from there; the values are fixed for the resource's life. No status field reports additional-role support: additional-role VirtualNetworks are available exactly when the NetworkClass is READY and names an `additional_k8s_manager`. A selected additional Kubernetes Manager that cannot work makes the NetworkClass FAILED, never READY without it.

| Capability | Manager type | Meaning |
|---|---|---|
| `eastWestEthernet` | Fabric | The manager implements `create_fabric_domain` and `delete_fabric_domain` (§4.10). |
| `security_group_icmp` | Fabric, Kubernetes | The manager's `create_security_group` accepts rules with protocol `icmp`: it enforces them exactly, or it is a documented no-op for every rule. |
| `security_group_physical_noop` | Fabric | The manager documents a no-op for physical SecurityGroup creation or attachment binding; physical worker traffic is unfiltered. |
| `vm_dhcp` | Fabric | The manager serves DHCP, and answers `query_dhcp_lease`, for VM interfaces on Subnets whose VM services assign DHCP to the fabric (§4.5, §4.8). A Fabric Manager without it never gets such a Subnet; it can still get static Subnets (`vm_services.dhcp: none`), whose duties every Fabric Manager has. |

IPv4 is mandatory and is not a capability. The list is fixed because OSAC acts on each value; an unknown token fails the NetworkClass with `ConfigMap <namespace>/<name>: unknown capability "<token>"`, for example `eastWestEthernet`, or `vm_dhcp` as a capability, on a Kubernetes Manager.

**`security_group_icmp` and `security_group_physical_noop` are derived, not configured.** The OSAC operator records `status.security_group_icmp` true only if every selected manager, the additional Kubernetes Manager included, declares it, and records `status.security_group_physical_noop` true when the selected Fabric Manager declares that capability and false when it does not. These are registration facts: there is no Helm value or `spec` field. The status is set during initial NetworkClass resolution. Netris's target registration declares both capabilities; its physical SecurityGroup tasks and binds are documented no-ops, so CaaS can surface the unfiltered-worker limitation. The ICMP behavior remains as described above. The no-op is a supported provider limitation, not a temporary waiver or a requirement that the provider later implement enforcement.

**Implementation tracking:** [OSAC-1433](https://redhat.atlassian.net/browse/OSAC-1433) owns the operator's physical-task Lease and conformance work.

### 4.3 Invocation, settings, and secrets

OSAC runs every task as an Ansible Automation Platform (AAP) job, through one generic playbook:

```yaml
- name: Run the selected network manager task
  ansible.builtin.include_role:
    name: "{{ osac_job_vars.manager.ansible_role }}"
    tasks_from: "{{ osac_job_vars.task }}"
```

Before `include_role`, the playbook checks that the role and its task file exist in the image. If not, it publishes `osac_error: {message: "role <ansible_role> or task file <task> not found in the execution environment", retryable: true}` and fails, so fixing the image recovers the resource.

- Jobs run in an execution environment image built on OSAC's image (which already holds OSAC's Kubernetes Managers), with the provider's collection installed in `/usr/share/ansible/collections`:

  ```dockerfile
  FROM ghcr.io/osac-project/osac-aap:<base tag>   # the release's Helm value aap.bootstrap.image
  USER root
  COPY acme-network-1.0.0.tar.gz /tmp/
  RUN ansible-galaxy collection install --no-deps -p /usr/share/ansible/collections /tmp/acme-network-1.0.0.tar.gz
  # also install the collection's Python and system dependencies
  USER 1000
  ```

  - The installer Helm value `aap.configAsCode.eeImage` names the image. AAP uses it as the execution environment and job pod image of every OSAC instance group and runs the generic playbook from OSAC's project (the OSAC repository) in it. The image is rebuilt for each OSAC release, so running jobs need no Galaxy server or network access.
  - AAP's `ANSIBLE_COLLECTIONS_PATH` always includes `/usr/share/ansible/collections`, searched after the collections next to OSAC's playbooks, so `include_role` finds the provider's role by its fully qualified name with no OSAC configuration change, and OSAC's own collections always win.
  - Provider tasks call modules by fully qualified name (for example `kubernetes.core.k8s`). OSAC's base image has ansible-core 2.19 or later, OSAC's collections and their dependencies (including `ansible.utils`, `community.general`, and `kubernetes.core`), and the Python package `netaddr`; the provider adds only what its collection needs.
- The role has the task files that [§4.10 Enabled services](#410-task-reference) requires.
- OSAC runs only tasks in the manager type's fixed set; any other task fails before a job starts and is never sent to the other manager.
- Providers add no AAP job templates; OSAC adds one only when the fixed task set grows. Every OSAC job template sets `ask_labels_on_launch: true`, so each job gets its own label (§4.7).
- Networking jobs run in the AAP instance group `<prefix>-networking-operations-ig`. Its job pods load, as environment variables, settings from the ConfigMap `network-fulfillment-ig` (optional) and credentials from the Secret `network-fulfillment-ig` (required, may be empty), both in the OSAC namespace (the namespace of the OSAC Helm release, where AAP runs). The installer writes both on every install and rollout from the Helm values `aap.instanceGroups.networkFulfillment.config` and `aap.instanceGroups.networkFulfillment.secret` (maps of keys to values), with `aap.instanceGroups.networkFulfillment.enabled: true`; nobody edits them with `kubectl`. Each manager prefixes the variable names it reads with its registration `name` in upper case (for example `ACME_FABRIC_API_URL`). There is no per-manager API field and no AAP Credential ID.
- Every role in the instance group can read all these values; the instance group is the trust boundary.
- A CA bundle can come through the ConfigMap; a task that needs it as a file writes the file inside the job. Tasks write private keys with mode `0600` and delete them after use.
- Tasks that read or write OSAC control CRs reach the hub with the job pod's in-cluster service account. Kubernetes Manager tasks act on the tenant's assigned VM-hosting cluster (`cudn_evpn`: its namespace, CUDN, and NetworkPolicies) with the per-cluster credential the deployment mounts for it, and Fabric Manager tasks act on the provider fabric with their settings (§4.12 has the credential and RBAC of each target). Task input carries no cluster credential, token, server URL, or CA.
- Every Kubernetes object a manager creates, on the hub or on a VM-hosting cluster, carries, where Kubernetes allows labels, `osac.openshift.io/owner-kind: <kind>` (lowercase kind, for example `subnet`) and `osac.openshift.io/owner-id: <api-id>` of its OSAC resource, so cleanup finds objects by owner, not by name. The resource's delete task removes them. A Fabric Manager creates hub objects only in the hub networking namespace, none cluster-scoped.
- Secrets never appear in `osac_job_vars`, `osac_result`, or task logs.

### 4.4 Data channels

Managers exchange no data directly. There are two channels:

| Channel | From → to | Carries |
|---|---|---|
| `osac_job_vars` (task input) | OSAC → manager | Everything OSAC owns, computes, or stores (§4.5): snapshots, target, SecurityGroup rules, VM services (§4.5), address layout (§4.8), network type and segment (§4.9), task-specific inputs (§4.10). |
| `osac_result` and `osac_error` (task result) | Manager → OSAC | Only the typed outputs OSAC acts on (§4.10), or the error (§4.6). |

### 4.5 Task input

Each task receives one variable, `osac_job_vars`:

```yaml
osac_job_vars:
  manager: {name: acme_fabric, type: fabric, ansible_role: acme.network.fabric}   # type: fabric | kubernetes
  task: create_subnet
  tenant: <tenant API ID>               # from the CR's osac.openshift.io/tenant annotation; absent for ExternalIPPool tasks
  cluster: {id: <VM-hosting cluster name>} # Kubernetes Manager tasks only: the tenant's assigned VM-hosting cluster
  resource: <snapshot of the resource the task acts on>
  # plus the keys listed in the task's section of §4.10, for example
  # virtual_network, subnet, ipam, vm_services, network_type, network_segment, target, network_attachment
```

A **snapshot** has this shape for every kind:

```yaml
apiVersion: osac.openshift.io/v1alpha1
kind: Subnet
id: <stable fulfillment API ID>
metadata: {name: <CR name>, namespace: <hub namespace>, uid: <CR UID>, generation: 3}
spec: {...}
```

- `id` is the ownership key (a NetworkAttachment's together with `network_attachment.subnet`, §4.7 Ownership); `metadata.uid` and `metadata.generation` identify the CR version the input came from.
- `cluster` is present exactly for Kubernetes Manager tasks and absent for Fabric Manager tasks. Its `id` is the tenant's assigned VM-hosting cluster: the `Hub` name OSAC copied from the CR's immutable `osac.openshift.io/vm-cluster` annotation when it created the CR, so every retry and the delete target the same cluster. Like `tenant` it is informational: a manager uses it to select the credential the deployment mounted for that cluster, never to authorize. It carries no credential, token, server URL, or CA; §4.12 states the credential and its mount. A Kubernetes Manager task that finds no kubeconfig for `cluster.id` fails with `retryable: true` and a message naming the cluster, because the operator distributes keys as clusters register and an administrator can fix a missing one.
- OSAC captures the whole input once, when it starts the first job of a create, apply, or attach, and stores it in the CR's `status.taskInput`, one stored input per CR for all its managers. Every retry and the matching delete or detach get that stored input, plus `manager`, `task`, and the keys OSAC adds at launch from recorded status (`vm_services`, below; `network_type` and `network_segment`, §4.9). Only one update stores a new input: a SecurityGroup rule update ([SecurityGroup](#fabric-create_security_group--delete_security_group)). One key is added to a stored input later, and only when the Kubernetes Manager serves the interface's DHCP (`vm_services.dhcp: kubernetes`): a VM's address, `network_attachment.interface.ipv4_address`, before the first [Fabric overlay apply](#fabric-apply_network_attachment--delete_network_attachment); the Kubernetes Manager ignores it. On a static Subnet (`vm_services.dhcp: none`) the tenant set the address, so `interface.ipv4_address` is in the stored input from the first job. The input of an additional interface's attachment is captured after the primary interface's Kubernetes apply succeeded (§4.7 Order), so it holds `network_attachment.vm_namespace` from its first job on.
- A snapshot's `spec` has only the fields its §4.10 section lists, in CRD camelCase (`spec: {}` when none are listed), so no CR secret (for example a pull secret or user data) reaches a manager. A key that §4.10 does not list for a task is absent from its input.
- `osac_job_vars` keys and typed outputs use snake_case.
- Canonical values: an IPv4 address is dotted decimal without leading zeros or a prefix length (for example `10.0.1.17`); a CIDR has zero host bits; a MAC address is lowercase and colon-separated.

**VM services.** OSAC adds `vm_services` at launch to every Fabric and Kubernetes task of a VirtualNetwork, a Subnet, and a NetworkAttachment whose VirtualNetwork has a Kubernetes Manager. It is absent when there is no Kubernetes Manager; the Fabric Manager then serves everything.

```yaml
vm_services:
  gateway: kubernetes | fabric   # who serves gateway_ipv4 for VM interfaces on the Subnet
  dhcp: kubernetes | fabric | none   # who serves DHCP for VM interfaces on the Subnet; none: static Subnet (§4.8)
  default_route: true | false    # whether that DHCP offers gateway_ipv4 as the router (option 3)
```

- `gateway` and `dhcp` are the `vmGateway` and `vmDhcp` of the resource's recorded Kubernetes Manager (§4.2), except that `dhcp` is `none` on a static Subnet and its NetworkAttachments (§4.8). `default_route` is `true` on a primary-role VirtualNetwork and `false` on an additional-role one. OSAC computes the values when it creates the Subnet and records them in the Subnet's `status.vmServices`; a NetworkAttachment copies them. None of the three ever changes for a resource, so every retry and the delete get the same values. A VirtualNetwork's tasks get the manager's values.
- `{gateway: kubernetes, dhcp: kubernetes, default_route: true}` is what every Subnet of `cudn_evpn` gets: OVN-Kubernetes serves the VMs' gateway and DHCP. Subnets of `openperouter_evpn` get `{gateway: fabric, dhcp: fabric, default_route: false}`, and its static Subnets `{gateway: fabric, dhcp: none, default_route: false}`.
- The Fabric Manager obeys `vm_services` and nothing else: its input never names an interface role or a backend (§4.1).
- `vm_services` covers VM interfaces only. Physical interfaces are unaffected: the Fabric Manager always serves their gateway and their DHCP, with the router option.
- Another combination, for example `{gateway: kubernetes, dhcp: fabric, default_route: true}` (a primary interface with Fabric DHCP), needs no new contract concept, only a Kubernetes Manager that declares it (§4.2).

### 4.6 Task result and errors

A task with a typed output (§4.10) publishes it with `set_stats` before it ends. A task without one publishes nothing; a successful play is its result.

```yaml
- name: Return manager result to OSAC
  ansible.builtin.set_stats:
    aggregate: false
    per_host: false
    data:
      osac_result:          # only the typed outputs defined for the task in §4.10
        dhcp_lease: {ip_address: 10.0.1.130, mac_address: aa:bb:cc:dd:ee:ff}
```

A task fails by failing the play (for example with `ansible.builtin.fail`), and may first publish `osac_error` the same way:

```yaml
osac_error: {message: "no free VLAN left in pool tenant-vlans", retryable: false}
```

- OSAC reads only the `osac_result` and `osac_error` keys from the job's `set_stats` artifacts, and only from the AAP job it launched for that task and input, so a result needs no identity fields.
- A task may leave out an optional output. When the play fails, OSAC ignores any `osac_result`.
- OSAC rejects a result with a missing required output, a key not defined for the task, or a malformed typed output. A rejected result fails the task, and OSAC changes nothing on its side (provider state stays until the delete task). OSAC also rejects the result of a `create_nat_gateway` whose NATGateway, VirtualNetwork, or ExternalIP changed during the job, or is no longer Ready and allocated (§4.10).
- An `osac_error` that is not exactly `{message, retryable}`, with a non-empty string and a boolean, counts as no `osac_error`, so the failure is final; OSAC adds "malformed osac_error" to the entry's message.
- `retryable` is the only field OSAC acts on. OSAC reruns a failed create, apply, attach, or `query_dhcp_lease` job when the job published `osac_error.retryable: true`, or when AAP ended the job before the play could report: AAP status `error` (for example the pod was evicted) or the AAP job timeout (§4.7). [Edge cases](#restarts-and-job-tracking) covers lost, unstarted, and hand-cancelled jobs.

  Every other failure is **final** (`retryable: false`, no `osac_error`, or a rejected result): OSAC stops and keeps the resource not Ready. The hub stores the actionable diagnostic; the public API shows the fixed message for the stable reason. The owner deletes the resource. OSAC never retries it, also not after a backend repair; only a new input starts a new attempt (a SecurityGroup rule update, §4.5). `query_dhcp_lease` never changes `Ready` ([`query_dhcp_lease`](#fabric-query_dhcp_lease)).
- A manager therefore wraps the task in `block`/`rescue`; `rescue` publishes `osac_error` with `retryable: true` for a transient failure (for example a backend API timeout), else `retryable: false`, then fails the play.
- A missing or malformed setting (§4.3) is `retryable: true`, with a message naming the setting, because an administrator can fix it and job pods read settings at start.
- On ansible-core, `no_log` does not hide `ansible_failed_result`, which holds module arguments (for example an Authorization header). A task must not put module arguments, `invocation`, or secret-bearing responses in `osac_error`, logs, or failure messages. Tasks that handle secrets use Ansible `no_log`.
- `message` says in plain words what failed and what to fix. OSAC keeps the raw diagnostic in administrator-visible hub CR `status.jobs`, conditions where useful, events, and operator logs. Tenant-facing API status uses a fixed message selected by stable reason, as defined in [Unified status](/enhancements/OSAC-1433-unified-networking/design.md#status).
- Delete and detach tasks are the exception: OSAC retries them with backoff after every failure, whatever `osac_error` says, and the finalizer stays until one succeeds.

### 4.7 Ordering, concurrency, retries, and ownership

- **Order.** For a VirtualNetwork, Subnet, or SecurityGroup, create (and a SecurityGroup rule update) runs the Fabric task, then the Kubernetes task; delete runs in reverse. For a VirtualNetwork or Subnet this is required, because the Kubernetes Manager uses the Fabric's segment (§4.9). A VM's NetworkAttachment applies on the Kubernetes Manager first, then on the Fabric Manager; `vm_services.dhcp` says when the Fabric apply runs ([the two flows](#fabric-apply_network_attachment--delete_network_attachment)). With `kubernetes`, it runs after the VM runs, because the Fabric binds the VM's address, which exists only then. With `fabric`, it runs before the VM is created, because the Fabric's DHCP must know the interface's MAC before the guest asks. Its delete runs Fabric, then Kubernetes, after the VM is gone. Between the attachments of one VM, the primary interface's Kubernetes apply runs first; then, for each additional interface, its Kubernetes apply, which needs the VM's namespace from the primary interface's result, and then its Fabric apply. Additional interfaces may run in parallel with each other. The VM is created only when every attachment has its Kubernetes result and every attachment whose `vm_services.dhcp` is `fabric` or `none` is Ready (this release: every additional attachment). A VM's attachments are deleted in any order. A child (§4.1) is created after its parent and deleted before it.
- **Readiness.** A VirtualNetwork, Subnet, or SecurityGroup is Ready once the create task of every manager in its `status.networkManagers` succeeds. A NetworkAttachment is Ready once the apply of every manager that handles its interface succeeds: overlay, the Kubernetes and then the Fabric apply; physical, the Fabric apply. So with `vm_services.dhcp: fabric` or `none` an overlay attachment is Ready before its VM exists, and with `kubernetes` only once the VM runs and has its address. Any other resource is Ready once its Fabric task (§4.10) succeeds.
- **Concurrency.** OSAC runs at most one job at a time per resource, task, and manager (a NetworkAttachment is one workload interface), and at most one Subnet task at a time per VirtualNetwork, because sibling Subnets can share backend objects. The attachments of one VM are separate resources: their jobs run in parallel wherever Order allows. It also holds one durable physical-attachment slot per Fabric Manager: at most one physical `apply_network_attachment` or `delete_network_attachment` AAP job for that manager runs at a time across BMaaS and CaaS resources. Netris shares its provisioning V-Net across hosts, so its slot is manager-wide. The OSAC networking controller acquires a Kubernetes `Lease` (`coordination.k8s.io/v1`) in the OSAC release namespace with a `resourceVersion` compare-and-swap before launching a physical task. The Lease records the resource API ID, task, AAP job ID when available, and attempt; those values are also recorded in the job entry. The controller releases the Lease after AAP reports the job terminal and the terminal state is persisted. On restart or leader change, the elected controller resumes tracking the recorded AAP job before it launches another physical task. Deployments with multiple controller replicas must enable leader election; the Lease remains the cross-resource lock. This ordering prevents two active physical jobs from interleaving; it does not fence a provider request that may complete after AAP cancellation. Other jobs follow the parallelism rules above. When two tasks of distinct resources can change one backend object (for example two `create_external_ip` in one pool, the NAT rules of one VirtualNetwork, or one VNI range), the manager allocates atomically in its backend, or fails with `retryable: true` on a conflict so OSAC retries with backoff. A backend that can neither allocate atomically nor detect the conflict is not supported in this release; TC-CONCURRENCY-01 fails it.
- **Job tracking.** OSAC tracks each job in the CR's `status.jobs`, a list of entries `{task, manager, attempt, state, jobID, message}`, for example `{task: apply_network_attachment, manager: kubernetes, attempt: 1, state: Succeeded, jobID: "1234", message: ""}`:
  - `manager` is the manager type, or `none` for a job that is not a manager task; `attempt` counts the task's launches. Only the latest entry per task and manager is kept.
  - `state` is `Running`, `Retrying` (failed, retry scheduled), `Succeeded`, `Failed` (final), or `Cancelled` (OSAC cancelled the job for a delete, or a retry never launched; never a failure reason).
  - `message` is the job's `osac_error` message, or the AAP failure text if it published none.

  Every networking hub CR, the ClusterOrder for its networking jobs, and the ComputeInstance for its provision and deprovision jobs use this shape (Go type `NetworkJobStatus`). OSAC never removes an entry. For each launch OSAC:
  1. increments the `attempt` of the task's entry and writes `state: Running` with an empty `jobID`;
  2. launches the job with the AAP label `osac-<task>-<manager>-<API ID>-<attempt>` (`<manager>`: `fabric`, `kubernetes`, or `none` for a job that is not a manager task), creating the label in OSAC's AAP organization if missing. A NetworkAttachment task uses the target's API ID, followed by `-<interface name>` for an additional interface (for example `osac-apply_network_attachment-kubernetes-<API ID>-net1-<attempt>`), so the attachments of one VM never share a label;
  3. writes `jobID` when AAP returns it.

  OSAC starts no create, apply, attach, or `query_dhcp_lease` job while the resource, NetworkAttachment, or target workload has a deletionTimestamp. [Edge cases](#restarts-and-job-tracking) covers restarts and failed launch calls.
- **Cancel on delete.** A delete cancels in AAP every running job of the resource that is not part of the delete (create, apply, attach, or `query_dhcp_lease`), and a pending retry. Once AAP reports the job ended, OSAC sets its entry to `Cancelled`, releases the per-manager Lease after persisting that terminal state, and never uses the job result. A delete also cancels a running workload provision or install job (VMaaS `provision`, a `manager: none` entry in `status.jobs`; CaaS core install, in the ClusterOrder `status.provisioningJobs`), also with provider networking disabled. Other `manager: none` jobs (the CaaS guest endpoint jobs) follow their service design.
- **Timeout.** Every OSAC networking job template sets an AAP job timeout of 60 minutes. A job that AAP ends at the timeout (OSAC reads this from the AAP job record: status `failed` with AAP's timeout job explanation) fails with the entry message 'job timed out after 60 minutes' and is retried (§4.6); a delete or detach is retried like every failed delete.
- **Retries.** OSAC retries only as §4.6 allows, and only after the previous job has ended. The wait starts at two minutes and doubles after each failure, up to thirty minutes. There is no attempt limit: a resource whose create, apply, or attach keeps failing retryably stays `Ready=False`, reason `Progressing` (API state PENDING with its fixed tenant message; the hub job entry retains the diagnostic and next retry time, [Unified — Status](/enhancements/OSAC-1433-unified-networking/design.md#status)), until a job succeeds or the resource is deleted. Exceptions: during a SecurityGroup rule update, a READY group stays `Ready=True`, reason `Updating` ([Unified — SecurityGroup](/enhancements/OSAC-1433-unified-networking/design.md#securitygroup)); a retryable `query_dhcp_lease` failure is retried after 30 seconds, and from the 20th attempt (about 10 minutes) after 5 minutes.
- **Idempotency.** Every task is idempotent by `resource.id` and its input (an attachment task by the attachment's identity, `resource.id` with `network_attachment.subnet`): repeating a create or apply leaves the same backend state, with no duplicate objects, addresses, or policy. OSAC updates a resource by running its create or apply again with the same `resource.id` and a new input (such as a SecurityGroup rule update); the task makes the backend state match the new input, creating what is missing and changing what differs, and keeps what it allocated for the ID, so allocated typed outputs stay the same. Informational Kubernetes compute eligibility can change if a later create claims a new hub network after the previous owner is deleted (§4.10); this never changes the recorded address layout or allocated segment. A task can be stopped at any point (for example by a cancel), so its next run, or the delete, handles partial state. A delete finds its state by API ID, removes what it finds, and reports success only when cleanup is complete. It succeeds when the state is already absent, including when the create never ran, never succeeded, or was cancelled.
- **Finalizers and readiness.** A failed create or apply keeps the resource or NetworkAttachment not Ready, and the workload does not proceed. OSAC keeps the finalizer on a resource or NetworkAttachment until the delete task of every manager whose create started has succeeded. A manager whose create, apply, or attach never started (it has no `status.jobs` entry) gets no delete or detach; with none started, OSAC removes the finalizer without a task. So after OSAC rejects a Subnet's segment (§4.9), the Subnet delete runs only the Fabric `delete_subnet`, and the segment rule never blocks a delete. A failed NetworkAttachment delete blocks ComputeInstance deletion and bare-metal deprovisioning.
- **Provider networking disabled.** OSAC runs no networking task, and a delete removes the finalizer without a task ([Unified — Provider networking control](/enhancements/OSAC-1433-unified-networking/design.md#provider-networking-control)).
- **Ownership.** Managers key backend objects by stable API IDs, never by a display name, CIDR, IP, MAC, AAP job ID, or Kubernetes UID. A workload attaches at most once to a Subnet, so a NetworkAttachment's identity is (`target.id`, `network_attachment.subnet`), and managers key an attachment's backend objects by both; `resource.id` stays `target.id`. A delete of one attachment therefore never removes the state of the same workload's other attachments. A missing hub CR is no reason to delete or reallocate backend state. OSAC waits for a running AAP job to report terminal before starting the delete task for that API ID. A provider request accepted before cancellation may still complete after AAP reports terminal; see [Edge cases](#restarts-and-job-tracking). That late write is not covered by the physical-job Lease or by a conformance guarantee.
- **Isolation.** Separate VirtualNetworks may have identical or overlapping CIDRs, even within one tenant ([Unified — VirtualNetwork](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork) and [Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet) define the CIDR rules, routing between sibling Subnets, and each Subnet's L2 domain). Managers key routing, policy, NAT, address lookup, and cleanup by VirtualNetwork and Subnet API ID, so deleting one resource's backend state never removes another's, even with equal addresses. A manager never relies on a workload service boundary, a namespace, or a separate backend API instance for isolation.
- **Implementation limits.** A Fabric Manager that cannot build a Subnet fails `create_subnet` with `retryable: false`. An OSAC Kubernetes Manager that cannot build a Subnet because of an implementation limit (for example [`cudn_evpn`'s](#osac-kubernetes-manager-tasks-osac-internal)) lets its Subnet tasks succeed without changes. Exception: a limit `cudn_evpn` checks from the Subnet's own input, at most 25 `reservedSubnets` entries (§4.8), fails Kubernetes `create_subnet` with `retryable: false` and a message naming the limit. Otherwise the Kubernetes Manager fails each attachment apply on that Subnet with `retryable: false` and a message naming the limit. The attachment delete succeeds, because nothing was created. OSAC does not reject such a Subnet, or a VM on it, at create: only the Kubernetes Manager knows which Subnets it can serve (for `cudn_evpn`, which Subnet owns the hub network), so no fulfillment check is possible; the attachment's final failure explains the limit in workload terms. For a VM-ineligible Subnet, the diagnostic names the selected Subnet, says `VM supported: false`, uses the same tenant-readable explanation as `compute_instance_unsupported_reason`, and recommends creating the VM on a supported Subnet. It may name the current supported Subnet only within the same tenant and VirtualNetwork; it must not assume this is the first Subnet ever created. For example: `Subnet <X> does not support VMs (VM supported: false): Only one Subnet in this VirtualNetwork supports VMs at a time. Create the VM on a Subnet that supports VMs, such as Subnet <Y>.` This is the administrator-visible hub diagnostic (§4.6). The tenant-facing outcome is the [VMaaS `SubnetDoesNotSupportVMs` reason](/enhancements/OSAC-1435-vmaas-networking/design.md#network-status-and-address-discovery): after a final Kubernetes apply failure and explicitly false recorded Subnet eligibility, ComputeInstance `NetworkReady=False` carries the fixed public message `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` VMaaS derives the reason from the terminal task and recorded eligibility, without a new manager output or diagnostic parsing. Eligibility remains informational and never becomes an admission gate.

### 4.8 Addressing

OSAC computes each Subnet's address layout from the deployment's address plan and passes it to both managers as `osac_job_vars.ipam`. The plan gives the shares `overlay`, `fabric`, and `lbVip` of the Subnet's addresses; [Unified — Subnet address layout](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-layout) defines the setting, its validation, and its defaults. Fabric DHCP allocates from `physical_ipv4_cidrs`, the Kubernetes Manager allocates VM addresses from `overlay_ipv4_cidrs`, and fulfillment allocates CaaS guest ingress from `lb_vip_ipv4_cidrs`. The Fabric Manager carries the announced guest address at L2 but does not allocate it.

**Layout.** From the Subnet's network address, OSAC places the ranges in the fixed order overlay, fabric, lbVip; each range has its share of the addresses. Each list is the fewest aligned CIDRs that cover its range exactly, in ascending order; a share of 0 gives `[]`.

```yaml
ipam:                                    # Subnet 10.0.1.0/24, plan overlay 0.5, fabric 0.25, lbVip 0.25
  gateway_ipv4: 10.0.1.1
  overlay_ipv4_cidrs: [10.0.1.0/25]
  physical_ipv4_cidrs: [10.0.1.128/26]
  lb_vip_ipv4_cidrs: [10.0.1.192/26]
```

```yaml
ipam:                                    # Subnet 10.0.1.0/24, plan overlay 0.75, fabric 0.25, lbVip 0 (VMaaS only)
  gateway_ipv4: 10.0.1.1
  overlay_ipv4_cidrs: [10.0.1.0/25, 10.0.1.128/26]
  physical_ipv4_cidrs: [10.0.1.192/26]
  lb_vip_ipv4_cidrs: []
```

**Fabric DHCP for VMs.** On a Subnet whose `vm_services.dhcp` is `fabric` (§4.5), the VM interfaces get their addresses from the Fabric's range, so OSAC adds the plan's `overlay` and `lbVip` shares to `fabric` before it lays the Subnet out: `overlay` 0, `fabric` the plan's overlay plus fabric plus lbVip (the whole Subnet), `lbVip` 0. The LB VIP share is folded too because only Clusters use it, and a Cluster cannot use such a Subnet. The address plan itself is unchanged, and its prefix limit still holds, because each folded share is a sum of the plan's shares.

```yaml
ipam:                                    # Subnet 10.200.5.0/24, same VMaaS-only plan, vm_services.dhcp: fabric
  gateway_ipv4: 10.200.5.1
  overlay_ipv4_cidrs: []
  physical_ipv4_cidrs: [10.200.5.0/24]
  lb_vip_ipv4_cidrs: []
```

**Static Subnets.** A Subnet of an additional-role VirtualNetwork may assign addresses statically ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)): the tenant sets each VM interface's address, OSAC checks it is free on the Subnet, and VMaaS writes it into the guest ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)). Its VM services have `dhcp: none` (§4.5). OSAC lays it out with every share in `overlay`: `overlay` the whole Subnet, `fabric` 0, `lbVip` 0. With an empty `physical_ipv4_cidrs` the Fabric Manager runs no DHCP on the segment and uses no address of the Subnet besides `gateway_ipv4` (below), so every other host address is the tenant's to set.

```yaml
ipam:                                    # Subnet 10.200.5.0/24, any plan, vm_services.dhcp: none
  gateway_ipv4: 10.200.5.1
  overlay_ipv4_cidrs: [10.200.5.0/24]
  physical_ipv4_cidrs: []
  lb_vip_ipv4_cidrs: []
```

| Key | Rule | Used by |
|---|---|---|
| `gateway_ipv4` | The Subnet's network address plus one, in every plan. | The Subnet's router address. With `vm_services.gateway: kubernetes`, the Kubernetes Manager serves it for VMs (`cudn_evpn`: OVN-Kubernetes), and the Fabric Manager may serve it too (§4.9); with `fabric`, or without `vm_services`, the Fabric Manager serves it. |
| `overlay_ipv4_cidrs` | The `overlay` share. Not empty exactly when no Fabric DHCP serves the Subnet's VM interfaces: `vm_services.dhcp` is `kubernetes` or `none` (§4.5). In a paired profile, the Fabric input also has `network_type`; standalone mode has no Fabric input or `network_type` (§4.14). | VM addresses that no Fabric DHCP serves: from the Kubernetes Manager's DHCP, or, on a static Subnet, set by the tenant. |
| `physical_ipv4_cidrs` | The `fabric` share. | The Fabric Manager's range: Fabric DHCP for physical interfaces (bare-metal servers, CaaS workers) and, with `vm_services.dhcp: fabric`, for VM interfaces, and the provider's own devices on the Subnet (router ports beyond the gateway, appliances, its DHCP server). With `[]`, the Subnet has no Fabric DHCP and no provider device besides the gateway. |
| `lb_vip_ipv4_cidrs` | The `lbVip` share. | CaaS guest ingress addresses allocated durably by fulfillment. Fabric and Kubernetes Managers do not allocate from it; Fabric carries the guest MetalLB L2 announcement (§4.9). |

- OSAC computes the layout once, at Subnet create, and records it in `Subnet.status.ipam`. Every later task, including delete, gets the recorded layout, because addresses in use cannot move under running workloads.
- Any list may be `[]`; Fabric tasks accept `[]` for `physical_ipv4_cidrs` and `lb_vip_ipv4_cidrs`. No manager task allocates from the LB VIP range. CaaS fulfillment requires a non-empty range and rejects Cluster creation when no address is available; the address plan provides that range whenever CaaS is enabled ([Unified — Subnet address plan](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-plan)).
- The ranges are allocation pools on one L2 segment, not separate networks: for example, Fabric DHCP gives a bare-metal server an address from `physical_ipv4_cidrs` with the Subnet's mask and router `gateway_ipv4`.
- No allocator hands out the network address, the broadcast address, or `gateway_ipv4`, whatever range they fall in (the network address and the gateway fall in the first non-empty range, the broadcast address in the last).
- Every address a manager uses itself on the Subnet (router ports, node or management addresses, its DHCP server) is `gateway_ipv4` or comes from its own range. For `cudn_evpn`, the network's `infrastructureSubnets` is `[<gateway_ipv4>/32, <network address + 2>/32]`: the gateway OVN-Kubernetes serves and its management-port address. Both lie in the overlay range, because the layout puts the overlay range first and every CIDR has at least 16 addresses. Its `reservedSubnets` is the fewest CIDRs that cover the Subnet minus `overlay_ipv4_cidrs` (the two infrastructure addresses lie in the overlay range, so they are not reserved), so VMs get addresses only from the overlay range. OVN-Kubernetes allows at most 25 `reservedSubnets` entries; a layout that needs more fails Kubernetes `create_subnet` with `retryable: false` and a message naming the limit.
- Each DHCP server answers only its own manager's interfaces (Fabric DHCP only the MACs of physical attachments, §4.10; the Kubernetes Manager's DHCP only the VM interfaces it attached), because VMs and hosts share one L2 segment. On a Subnet whose `vm_services.dhcp` is `fabric`, every interface is the Fabric's to serve: its DHCP answers the MACs of the Subnet's attachments, overlay as well as physical, and the Kubernetes Manager runs no DHCP there.
- Every CIDR of a layout has at least 16 addresses, because the fulfillment service rejects a Subnet whose prefix length is too long for the plan ([Unified — Subnet address layout](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-layout)).
- Workloads get their address and the Subnet's prefix through DHCP from the manager that serves their interface, with `gateway_ipv4` as router unless `vm_services.default_route` is false for a VM interface. The exception is a VM interface on a static Subnet: VMaaS writes the tenant's address, the prefix, and the Subnet's host routes (through `gateway_ipv4`) into the guest, and no DHCP runs. Managers never write addresses into guests or hosts. DNS is not a per-VirtualNetwork duty: the contract does not require a Fabric Manager to provide DNS for a VirtualNetwork. The DNS servers a DHCP server hands out are an installation matter of its owner. VMs get the cluster DNS from the DHCP of OVN-Kubernetes on their primary interface. Physical interfaces get the DNS servers the provider configured in the Fabric's DHCP; a provider whose bare-metal hosts need name resolution configures them there, and on a Subnet with CaaS workers they resolve the provider's management host names and the public zone `DNS_ZONE` ([CaaS — Infrastructure Needed](/enhancements/OSAC-1436-caas-networking/design.md#infrastructure-needed)). A host without such a DNS server, for example one without internet access, has no name resolution, and that is expected. OSAC reads an address that the Kubernetes Manager's DHCP served from the VirtualMachineInstance status, and one that Fabric DHCP served, to a host or to a VM interface, with `query_dhcp_lease`.
- Fabric DHCP for a VM interface (`vm_services.dhcp: fabric`) offers the interface's address from `physical_ipv4_cidrs` and the Subnet's prefix, and the router option only when `vm_services.default_route` is true. It MAY also offer classless static routes (option 121) and other options from the Fabric Manager's own settings; OSAC passes none, an installation matter like DNS. Tenant routes exist only on static Subnets, and the guest gets them from VMaaS, not from a manager; a destination outside the VirtualNetwork is reachable only where the provider connects the routing domain to it outside OSAC. It SHOULD NOT offer DNS servers when `default_route` is false, so the guest keeps the resolver of its primary interface.

### 4.9 Network types and the network segment

A **network type** names the multi-tenancy technology that isolates each Subnet as its own segment (and each VirtualNetwork as its own routing domain). It must run on both sides, the provider fabric and the VM-hosting cluster (OpenShift), so a Subnet stays one isolated segment end to end. The list is fixed per OSAC release; a new type (for example `vlan`) comes with the OSAC release that defines its schema and its OSAC Kubernetes Manager. This release has one: `evpn`, an EVPN control plane with a VXLAN data plane, served by both shipped Kubernetes Managers (§4.1), each through its own EVPN endpoints (`cudn_evpn`: OVN-Kubernetes `transport: EVPN`).

Besides `vm_services` (§4.5), OSAC adds two keys at launch from recorded status, never stored in `status.taskInput` (§4.5); both never change once recorded, so every retry and delete gets the same input:
- `network_type`, from the resource's `status.networkType`, to Fabric VirtualNetwork and Subnet tasks when a network type is paired (§4.1); otherwise absent. Standalone mode has no Fabric task and no `network_type` launch key.
- `network_segment`, from the Subnet's `status.networkSegment`, to Kubernetes tasks of the Subnet and its NetworkAttachments when the paired Fabric task returned a segment. Standalone mode has no segment or `network_segment` launch key.

The VirtualNetwork's L3 VNI is not a launch key: it is part of the stored input (VirtualNetwork result, below).

**CaaS guest ingress.** Fulfillment allocates each Cluster's guest ingress address from `lb_vip_ipv4_cidrs` as specified by the CaaS design. Guest MetalLB announces the address in L2 from a worker. The Fabric Manager carries the announced MAC/IP to whichever attached worker port answers ARP and does not drop it as spoofed traffic. This duty applies with or without `network_type`; Fabric creates no ingress object and performs no ingress allocation.

**VirtualNetwork result.** Exactly when its input has `network_type`, Fabric `create_virtual_network` returns the VirtualNetwork's L3 VNI, and may also return the optional `backend_id` (§4.10):

```yaml
l3_vni: 20001   # a YAML/JSON integer; Ansible renders "{{ l3_vni | int }}" as one
```

- OSAC accepts it only when `l3_vni` is present and is a YAML/JSON integer from 1 to 16777215 (a string is rejected). Without `network_type`, `l3_vni` is an undefined key.
- OSAC accepts an L3 VNI once per VirtualNetwork; a later result that differs is rejected and the stored value stays. It writes the accepted value to the VirtualNetwork's `status.l3Vni` in the same status update that sets the Fabric `create_virtual_network` entry to `Succeeded`, and keeps it only there, never in the fulfillment database or the API.
- OSAC stores no Subnet input, and starts no Subnet task, until the Subnet's VirtualNetwork records `status.l3Vni` (with a network type). The stored `virtual_network` snapshot of every Subnet and NetworkAttachment input then carries it as `status: {l3Vni: <integer>}` (§4.10), so every Subnet of one VirtualNetwork, and every retry and delete, gets the same L3 VNI.

**Network segment.** Exactly when its input has `network_type`, Fabric `create_subnet` returns:

```yaml
network_segment: {type: evpn, l2_vni: 10100}   # l2_vni a YAML/JSON integer; Ansible renders "{{ l2_vni | int }}" as one
```

- OSAC accepts it only when it has exactly the keys `type` and `l2_vni`; `type` equals `network_type`; and `l2_vni` is a YAML/JSON integer from 1 to 16777215 (a string is rejected). A returned `l3_vni`, in the segment or beside it, is rejected: the L3 VNI belongs to the VirtualNetwork. Without `network_type`, `network_segment` is an undefined key.
- OSAC accepts a segment once per Subnet; a later result that differs is rejected and the stored value stays. It writes the accepted value to the Subnet's `status.networkSegment` (`{type, l2Vni}`) in the same status update that sets the Fabric `create_subnet` entry to `Succeeded`, and keeps it only there, never in the fulfillment database or the API. While it is absent, OSAC starts no Kubernetes create or apply of the Subnet or its NetworkAttachments.

**VNI uniqueness.** OSAC accepts L3 and L2 VNIs one at a time, under one operator-wide lock, and checks each new VNI against the `status.l3Vni` of every other VirtualNetwork CR and the `status.networkSegment.l2Vni` of every other Subnet CR, read from the API server. A CR exists until its Fabric delete has succeeded and OSAC has removed its finalizer.
- When a CR without a deletionTimestamp holds the VNI, OSAC rejects the result (§4.6): the create fails as final. So no two VirtualNetworks share an L3 VNI, and no L2 VNI equals another L2 VNI or any L3 VNI.
- When every CR that holds the VNI has a deletionTimestamp, OSAC rejects nothing yet: the Fabric create entry goes to `Retrying` with the normal backoff (§4.7 Retries). The rerun is idempotent and returns the same VNI (Fabric duties, below), and OSAC checks it again; it is accepted on the first rerun after those CRs are gone. A `Retrying` entry holds no Subnet-task slot of its VirtualNetwork (§4.7 Concurrency), so a sibling's delete can still run.
- The tenant sees only the broken rule ("VNI already in use"), never VNIs or other resources' IDs; the details go to the operator log. [Edge cases](#network-segment-acceptance) covers parallel results.

**Fabric duties for `evpn`.** The duties are the same in kind for every VirtualNetwork and Subnet: VNI allocation, VNI uniqueness, and the results `l3_vni` and `network_segment` do not depend on `vm_services` (§4.5). `vm_services.gateway` says who serves `gateway_ipv4` for the VMs on the Subnet:
- **`gateway: kubernetes`.** OVN-Kubernetes serves it: `cudn_evpn` sets its network's `defaultGatewayIPs` to `[gateway_ipv4]`, and OVN-Kubernetes routes the VMs' traffic into the IP-VRF (symmetric integrated routing and bridging). The Fabric Manager carries the MAC-VRF and the IP-VRF and routes the IP-VRF; it need not serve a gateway for VMs. A Fabric Manager MAY also serve `gateway_ipv4` on its devices, for example for physical hosts. If it does, it must not conflict with the Kubernetes Manager's gateway on the same segment: either use the same MAC address (recommended, so the gateway is one anycast gateway), or accept that routed traffic can see two gateway MAC addresses. Its manager design states which. `cudn_evpn`'s gateway MAC cannot be configured; OVN-Kubernetes derives it from the gateway address, `0a:58` followed by the four bytes of `gateway_ipv4` (research evidence; verify it in the lab). Same-Subnet traffic does not depend on the choice.
- **`gateway: fabric`.** The Fabric Manager MUST serve `gateway_ipv4` on the segment and route the IP-VRF from there; the cluster side has no gateway for the Subnet. It MUST route from the segment only packets whose source address is inside the Subnet's CIDR, because the cluster side checks only the source MAC of an interface on such a Subnet.

With `evpn`, the Fabric Manager:
- in `create_virtual_network`, gives the routing domain an IP-VRF, allocates its VNI, extends it to every EVPN endpoint (§4.1) of every registered VM-hosting cluster, and returns it as `l3_vni`;
- in `create_subnet`, uses the VirtualNetwork's IP-VRF (its VNI is `virtual_network.status.l3Vni`), gives the segment a MAC-VRF, allocates its VNI, extends it to every EVPN endpoint of every registered VM-hosting cluster, and returns it as `network_segment.l2_vni`;
- extends a VRF to an EVPN endpoint by importing and exporting the route target `0:<VNI>` (the MAC-VRF `0:<l2_vni>`, the IP-VRF `0:<l3_vni>`) over the EVPN peering with that endpoint (§4.12). OSAC's Kubernetes Managers set the same route targets on their networks, so they do not depend on the cluster AS, and every VNI from 1 to 16777215 is usable; OSAC passes no route target. Each endpoint imports only the route targets of the networks it holds, so a cluster registered later needs no task re-run: once the provider peers its endpoints, they reach every existing VRF (§4.12);
- while a physical port is on the Subnet, advertises the MAC/IP of what is behind it, including a Cluster guest ingress address as defined above, like any EVPN host; physical delete withdraws the announcement;
- when `vm_services.dhcp` is `fabric`, serves DHCP on the segment for the Subnet's VM interfaces (§4.8, [Fabric `create_subnet`](#fabric-create_subnet--delete_subnet));
- keeps VNIs unique: no two Subnets share an `l2_vni`, no two VirtualNetworks share an `l3_vni`, and no `l2_vni` equals an `l3_vni` (OVN-Kubernetes requires every VNI on a cluster to be unique). It allocates only from a VNI range kept for OSAC in its settings (§4.3), unless the fabric allocates VNIs itself, as Netris does (its VPC VNI is the `l3_vni` and its V-Net VXLAN ID the `l2_vni`, with no OSAC range); it returns what the fabric allocated. With an OSAC range, it fails the create with `retryable: false` and a message naming the range when the range has no free VNI, also while a delete is about to free one (an accepted limit, so the range is sized with headroom), reuses a VNI only after the Fabric delete of the Subnet or VirtualNetwork that held it succeeded, and frees it as the last step of that delete, so a delete that fails before that step never frees it;
- keeps VNIs fixed: a Subnet's `l2_vni` and its VirtualNetwork's `l3_vni` stay the same for the resource's whole life. Every re-run of `create_virtual_network` or `create_subnet` keeps them and returns the same value, and the Fabric never changes them, also across controller restarts and backend upgrades, until the Fabric delete succeeds;
- uses VXLAN UDP port 4789, and floods broadcast, unknown-unicast, and multicast traffic by ingress replication (type-3 routes), with no multicast underlay;
- keeps every workload on the Subnet at MTU 1500: Fabric DHCP gives hosts and VM interfaces 1500 (or no MTU option), OSAC's Kubernetes Managers set their networks' MTU to 1500, and the fabric underlay and the VM-hosting cluster node NICs carry frames of at least 1550 bytes (jumbo frames recommended).

The `evpn` schema and these duties are provisional until OSAC tests `cudn_evpn` in a lab against a real EVPN fabric (Netris); §4.13 has the risk. Open until that test: the route types the Fabric advertises toward the VM-hosting cluster nodes (type-2 with the L3 VNI or type-5); the conformance `vm` profile decides. Also open: how a physical host on a Subnet with a network type reaches `gateway_ipv4` without a second gateway on the segment; the BMaaS design settles it. The duties under `vm_services.gateway: fabric` and `vm_services.dhcp: fabric` are provisional in the same way until `openperouter_evpn` passes its lab gates against a real EVPN fabric ([OpenPERouter design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)).

Lab results so far (Netris, 2026-10-29): the Fabric Manager returns the VNIs that Netris allocated, which are present in the read right after the create. Same-Subnet L2 traffic works, VM to VM and VM to bare metal on one V-Net, with the Netris V-Net serving `gateway_ipv4` as well as OVN-Kubernetes. NAT egress and ExternalIP ingress through the gateway pass in the lab (2026-11-01). Inter-Subnet routed traffic is not yet verified. The route targets stay `0:<VNI>`: the Netris leaves use `<ASN>:<VNI>` and have no route-target setting, so routed traffic that depends on the leaves importing `0:<VNI>` is not yet verified. A probe V-Net without a member port appeared on no leaf or SoftGate. If the lab needs a contract change (for example an optional route-target field in the Fabric result, or a shared gateway MAC), it is a new section here. The Netris manager supports physical attachments on a Subnet with a network type: the port moves as for BMaaS, Netris DHCP runs over `physical_ipv4_cidrs` only (enabled before the port move when a physical attachment is applied, and it stays on after removal), and the V-Net keeps the gateway on `gateway_ipv4`, so bare metal has a local gateway. The apply takes every fabric port of the host off the provisioning V-Net and puts `interface.name` on the Subnet's V-Net; an empty `physical_ipv4_cidrs` is a final error ("no fabric address range for bare-metal DHCP"); a delete moves back only that attachment's port (deviation from §4.10: the other fabric ports stay off the provisioning V-Net). L2 VM to bare-metal traffic on one V-Net is verified on the lab spike. Deviation from §4.8: the vendored Netris collection has no DHCP host reservation, so Netris range DHCP answers any MAC in `physical_ipv4_cidrs`, not only the MACs of physical attachments. On a Subnet whose VM DHCP is the Kubernetes Manager's (`vm_services.dhcp: kubernetes`), VM requests do not reach Netris DHCP: OVN-Kubernetes answers them inside the logical switch before they leave the node ([Netris — Gateway and DHCP](/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md#gateway-and-dhcp)). NAT egress and ExternalIP ingress over Netris pass in the lab (2026-11-01), with the IPAM objects outside the VPC and the rules inside it. They need a common subnet around the NAT /32 addresses, because Netris blackholes their return traffic without it; the manager creates it with the ExternalIPPool. A NAT task is READY when Netris accepted the configuration, not when traffic flows.

### 4.10 Task reference

"Snapshot" means the §4.5 shape; the parentheses list the spec fields the task may use. Both tasks of a pair get the same stored input (§4.5); only `task` differs. The "Delete" row is the pair's second task (delete or detach). Unless a section says otherwise, the result has no typed output.

**Task files.** Each task is the file `tasks/<task>.yaml` (or `.yml`) in the manager's Ansible role. The Fabric task set is the 19 tasks named in the Fabric headings below; the paired Kubernetes task set is the eight tasks of [OSAC Kubernetes Manager tasks](#osac-kubernetes-manager-tasks-osac-internal). Standalone mode adds eight Kubernetes tasks in §4.14. One task file serves both interface types of `apply_network_attachment` and `delete_network_attachment`.

- The role has the task file of every task OSAC calls, also of a no-op. What OSAC never calls with the enabled services needs no implementation, and a task OSAC never calls needs no task file: without BMaaS and CaaS, the physical part of the attachment tasks (only for BareMetalInstances, also as CaaS workers) and, unless the registration declares `vm_dhcp` (§4.2), `query_dhcp_lease`; without VMaaS, the overlay part of the attachment tasks (only for ComputeInstances); without the capability `vm_dhcp`, everything that only a Subnet with `vm_services.dhcp: fabric` needs, because the manager never gets one (DHCP for VM interfaces in `create_subnet`, the `mac_address` form of the overlay apply, and `query_dhcp_lease` for a ComputeInstance target); a manager that offers additional interfaces still implements the `dhcp: none` form of the overlay apply (§4.10); without `eastWestEthernet` or without BMaaS, the FabricDomain pair. While BMaaS and CaaS are disabled, the API rejects every BareMetalInstance and Cluster create with `UNAVAILABLE` (OSAC-3046).
- A manager may implement a task, or part of one, as a documented no-op when it has nothing to do in its deployment. Examples with only VMaaS enabled: the Fabric DHCP scope of `create_subnet` on a Subnet whose VM DHCP is the Kubernetes Manager's, which has no client; the Fabric SecurityGroup tasks and the overlay attachment bind of a fabric that does not enforce SecurityGroups. The gateway and network-type duties (§4.9) are never a no-op, and neither is DHCP for VM interfaces where `vm_services.dhcp` is `fabric`: the DHCP part of `create_subnet` and the address reservation of the overlay apply. With BMaaS or CaaS enabled, the Fabric SecurityGroup task or the physical attachment bind may individually be documented no-ops. If either physical enforcement step is a no-op, the task succeeds with its valid result but worker traffic is unfiltered; the manager design must state this limitation, and OSAC does not claim that policy was applied. The Kubernetes Manager still enforces VM pod policy when present. A no-op is a manager behavior, not a failed task or failed workload operation.
- Enabling BMaaS or CaaS after networking resources exist is not supported ([Unified — Subnet address plan](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-plan)).

**Attachment inputs.** `apply_network_attachment`, `delete_network_attachment`, and `query_dhcp_lease` share these inputs:

```yaml
resource:              # NetworkAttachment snapshot; id = target.id; the attachment's identity is (target.id, network_attachment.subnet)
  apiVersion: osac.openshift.io/v1alpha1
  kind: NetworkAttachment
  id: <target API ID>
  metadata: {name: <CR name>, namespace: <hub namespace>, uid: <CR UID>, generation: 1}
  spec: {target: {kind: ComputeInstance|BareMetalInstance, id: <API ID>}, subnet: <Subnet API ID>}
target: {kind: ComputeInstance, id: <API ID>}   # overlay
# physical: target: {kind: BareMetalInstance, id: <API ID>, host_name: <bare-metal inventory host name>}
network_attachment:
  subnet: <Subnet API ID>
  interface: {type: overlay}                    # Fabric overlay apply and later tasks: {type: overlay, ipv4_address: <VM address>}
                                                # physical: {type: physical, name: <host interface>, mac_address: <aa:bb:cc:dd:ee:ff>}
  security_group_ids: [<SecurityGroup API ID>, ...]   # the selected groups' API IDs: at least one, each once (Binding, below)
virtual_network: <snapshot>
subnet: <snapshot>
ipam: {...}
vm_services: {gateway: kubernetes, dhcp: kubernetes, default_route: true}   # added at launch (§4.5); absent without a Kubernetes Manager
```

The attachment of a VM's additional interface adds the interface's name and MAC, and the VM's namespace:

```yaml
network_attachment:
  subnet: <Subnet API ID>
  interface: {type: overlay, name: net1, mac_address: 02:1a:2b:3c:4d:5e}
  security_group_ids: [<SecurityGroup API ID>, ...]
  vm_namespace: <namespace from the primary interface's vm_attachment>
vm_services: {gateway: fabric, dhcp: fabric, default_route: false}
```

On a static Subnet the interface also carries the address the tenant set, from the first job on:

```yaml
network_attachment:
  interface: {type: overlay, name: net1, mac_address: 02:1a:2b:3c:4d:5e, ipv4_address: 10.200.5.20}
vm_services: {gateway: fabric, dhcp: none, default_route: false}
```

- `interface.name` and `interface.mac_address` are present on an overlay interface exactly when OSAC assigns its MAC: on every additional interface, and on the primary interface (named `tenant`) of a VM that has an additional interface. The primary interface of a VM without one has neither key. `interface.ipv4_address` of an additional interface is present exactly on a static Subnet. The additional interface at index i of the VM's stored attachments is `net<i>` (`net1` to `net7`); the primary attachment is index 0.
- Name and MAC never change: a VM's attachments are fixed when it is created, and OSAC derives the MAC, a locally administered unicast address, from the ComputeInstance and Subnet API IDs, so it is the same across retries, operator restarts, VM restarts, and live migration.
- `vm_namespace` is present exactly for an additional interface: the namespace where the VM runs, taken from the primary interface's accepted Kubernetes result. The Fabric Manager ignores it.

Parent snapshots (`virtual_network`, `subnet`, `external_ip_pool`) carry `spec.ipv4Cidr` (a pool: `spec.cidrs`) and no other spec field. A `virtual_network` snapshot in a Subnet or NetworkAttachment input also carries `status: {l3Vni: <integer>}` when the VirtualNetwork has an accepted L3 VNI (§4.9).

**Binding.** An apply binds the interface, at its manager's enforcement point, to the policy objects of `security_group_ids`; the interface then allows the union of their rules and follows each object's current rules. The delete unbinds. Every selected SecurityGroup was READY when the workload was created ([Unified — Creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates)), so its policy objects exist before any apply; a later rule update, or its failure, changes only the objects' rules, and the apply still binds.
- A VM attachment runs on both managers: the Kubernetes apply binds the VM pod before the VM exists; the Fabric apply binds the VM's address once it is known, or, where the Fabric serves the interface's DHCP, the address it keeps for the interface's MAC, before the VM exists.
- A bare-metal (physical) attachment runs on the Fabric Manager only, because the Kubernetes Manager has no enforcement point on a physical port. The Fabric apply binds the port before it moves the port to the Subnet segment.

#### Fabric `create_virtual_network` / `delete_virtual_network`

| | |
|---|---|
| Called | When a VirtualNetwork is created. Delete: after all its children are gone. |
| Input | `resource`: VirtualNetwork snapshot (`spec.ipv4Cidr`); `network_type` (§4.9); `vm_services` (§4.5). |
| Must do | Create a routing domain for the VirtualNetwork (for example a virtual routing and forwarding (VRF) instance or a VPC), keyed by its API ID, that keeps its traffic apart from other VirtualNetworks, even when their CIDRs overlap. It creates no DNS path: DNS is an installation matter (§4.8). With `network_type`, also do that type's duties (§4.9). |
| Result | With `network_type`: `l3_vni` (§4.9), and optional `backend_id`. Without it: optional `backend_id` only. `backend_id` (string) is the provider's network ID, shown in `status.backendNetworkId` (the VirtualNetwork's field name; a FabricDomain uses `status.backendId`). |
| Delete | Remove the routing domain (with `network_type`, also its IP-VRF, its hub extension, and its `l3_vni`). |

#### Fabric `create_subnet` / `delete_subnet`

| | |
|---|---|
| Called | When a Subnet is created; its VirtualNetwork is already Ready and, with a network type, records `status.l3Vni` (§4.9). Delete: after every attachment on the Subnet is deleted and after the Kubernetes `delete_subnet`. |
| Input | `resource`: Subnet snapshot (`spec.ipv4Cidr`); `virtual_network` (with `network_type`, its `status.l3Vni`); `ipam`; `network_type` (§4.9); `vm_services` (§4.5). |
| Must do | Create the Subnet's L2 segment in the VirtualNetwork's routing domain, with routes to the VirtualNetwork's other Subnets. Without `vm_services`, or with `vm_services.gateway: fabric`, `gateway_ipv4` is the segment's router address, served by the Fabric Manager; with `gateway: fabric` it also routes from the segment only packets whose source address is inside the Subnet's CIDR (§4.9). With `gateway: kubernetes`, the Kubernetes Manager serves `gateway_ipv4` for VMs, and the Fabric Manager may serve it too (§4.9). When `physical_ipv4_cidrs` is not empty, run DHCP for physical interfaces that hands out addresses only from those ranges, with `gateway_ipv4` as router, and answers only MACs of physical attachments (§4.8); without BMaaS and CaaS, this DHCP part may be a documented no-op (Enabled services, §4.10). With `vm_services.dhcp: none` (a static Subnet), `physical_ipv4_cidrs` is `[]`, so the segment runs no DHCP and the Fabric Manager serves only `gateway_ipv4` (§4.8); the segment passes traffic from every address of the Subnet, so it enforces no DHCP-based address check such as dynamic ARP inspection or IP source guard. With `vm_services.dhcp: fabric`, the segment's DHCP also serves the Subnet's VM interfaces: it answers the MACs of the Subnet's overlay attachments too, each with one address from `physical_ipv4_cidrs`, and offers them the router option only when `vm_services.default_route` is true (§4.8). That part is never a no-op, also with only VMaaS enabled. The Fabric Manager SHOULD drop DHCP server replies from VM interfaces on such a segment (for example with DHCP snooping), because the Kubernetes Manager may not be able to. Accept `[]` for `physical_ipv4_cidrs` and `lb_vip_ipv4_cidrs`: with an empty `physical_ipv4_cidrs`, run no DHCP and use no Subnet address besides `gateway_ipv4`. With `network_type`, also do that type's duties (§4.9). |
| Result | With `network_type`: `network_segment: {type, l2_vni}` (§4.9). Without it: none. |
| Delete | Remove the segment, its extension to the VM-hosting cluster, and the DHCP scope, and free its `l2_vni`. |

#### Fabric `create_security_group` / `delete_security_group`

**SecurityGroup rules.** [Unified — SecurityGroup](/enhancements/OSAC-1433-unified-networking/design.md#securitygroup) defines what the rules mean and how the API replaces them. Like a Subnet, every SecurityGroup records the Fabric Manager and, when its VirtualNetwork has one, the Kubernetes Manager (§4.1). An enforcing manager applies the group at its own enforcement point: the Kubernetes Manager with policy on the VM pod's interfaces, the Fabric Manager with switch ACLs on bare-metal ports and on VM addresses, because some VM-to-VM traffic crosses the physical switches. A manager may instead use a documented no-op where §4.10 Enabled services allows it; the task then succeeds but provides no filtering at that enforcement point.
- Traffic must pass every enforcement point it crosses, so an enforcing manager applies exactly the rules and never allows more. When the backend cannot enforce a rule exactly, or cannot hold the group's rule set (capacity), `create_security_group` fails with `retryable: false`. A documented no-op is not reported as enforcement and does not make the task fail.
- OSAC maps each API rule ([Unified — SecurityGroup](/enhancements/OSAC-1433-unified-networking/design.md#securitygroup)) to the task input:
  - `protocol` `PROTOCOL_TCP`, `PROTOCOL_UDP`, `PROTOCOL_ICMP`, `PROTOCOL_ALL` → `tcp`, `udp`, `icmp`, `all`; `icmp` means every ICMP type, and is sent only when every manager declares `security_group_icmp` (§4.2);
  - `ipv4_cidr` → `sourceCidr` in `ingressRules`, `destinationCidr` in `egressRules`: the remote addresses;
  - `port_from`, `port_to` → `portFrom`, `portTo`: the destination port range, present exactly for `tcp` and `udp`, both set, from 1 to 65535, with `portFrom` ≤ `portTo`;
  - a direction with no rules → `[]`.

  The API rejects every other rule, so a manager never gets one.
- Policy is stateful and allow-only and filters IPv4 only. ARP for any endpoint of the Subnet and for `gateway_ipv4` always passes. DHCP from the manager that serves the interface (§4.8) always passes, and a manager blocks DHCP replies from tenant workloads when its backend can.
- Policy acts only on interfaces bound to the group ([Binding](#410-task-reference)); on the overlay, [the Kubernetes Manager's baseline deny (§4.10)](#osac-kubernetes-manager-tasks-osac-internal) covers pods that no binding selects. OSAC does not check enforcement at run time.

| | |
|---|---|
| Called | When a SecurityGroup is created, also an automatic one (CaaS), after its VirtualNetwork is Ready; again on each rule update (below). Delete: after no NetworkAttachment selects the group, and after the Kubernetes `delete_security_group`. |
| Input | `resource`: SecurityGroup snapshot (`spec.ingressRules`, `spec.egressRules`); `virtual_network`. |
| Must do | When enforcing this manager's SecurityGroup policy, create the policy object for the group, keyed by its API ID, that enforces exactly its rules on every bare-metal port and VM address later bound to it. Creating it changes no traffic, because nothing is bound yet, and needs no Subnet or attachment. A re-run with other rules replaces the object's rules atomically: all or nothing, and on failure the object keeps its previous rules. A manager whose design documents an allowed no-op returns success without creating a policy object or claiming that its rules filter traffic. |
| Rule update | A [rule update](/enhancements/OSAC-1433-unified-networking/design.md#securitygroup), which the API accepts only for a READY group with no update in progress or a FAILED group, stores a new input (§4.5). OSAC runs `create_security_group` with it as the next attempt on each manager recorded on the group, in manager order (Fabric, then Kubernetes; §4.7), also after a final failure. When the Fabric run fails finally, the Kubernetes run does not start; the group is FAILED and the Kubernetes Manager keeps the rules of its last successful run. Later retries and the delete get the newest input. No attachment task runs: every bound interface follows the object. [Unified — SecurityGroup](/enhancements/OSAC-1433-unified-networking/design.md#securitygroup) defines the status. [Edge cases](#updates-while-a-job-runs) covers a bind during an update. |
| Delete | Remove the policy object. |

```yaml
resource:
  apiVersion: osac.openshift.io/v1alpha1
  kind: SecurityGroup
  id: <SecurityGroup API ID>
  metadata: {name: <CR name>, namespace: <hub namespace>, uid: <CR UID>, generation: 2}
  spec:
    ingressRules:
      - {protocol: tcp, portFrom: 22, portTo: 22, sourceCidr: 0.0.0.0/0}
      - {protocol: all, sourceCidr: 10.0.1.0/24}
    egressRules:
      - {protocol: all, destinationCidr: 0.0.0.0/0}
virtual_network: <snapshot>
```

#### Fabric `apply_network_attachment` / `delete_network_attachment`

One task for both interface types; `network_attachment.interface.type` says which.

**Physical interface** (bare metal):

| | |
|---|---|
| Called | After BMaaS provisions the host on the provisioning network and creates the NetworkAttachment, only on a Subnet whose `physical_ipv4_cidrs` is not empty (§4.8). Delete: after BMaaS powers off the host. |
| Input | Attachment inputs, with `interface.type: physical`, `target` = `{kind: BareMetalInstance, id, host_name}`, `interface.name` = the port name from the host's BareMetalInstanceType, and `interface.mac_address` = that port's MAC. `host_name` is the BareMetalInstance `spec.externalHostName`, the host's inventory name (Metal3: BareMetalHost name; Ironic: node name; BCM and NetBox: device name), and is never empty, because BMaaS assigns only hosts that have an inventory name ([BMaaS — BareMetalInstanceType and interface selection](/enhancements/OSAC-1437-bmaas-networking/design.md#baremetalinstancetype-and-interface-selection)). |
| Must do | First check that the segment's DHCP has an address from `physical_ipv4_cidrs` for `interface.mac_address` (already assigned or free); if not, fail with `retryable: false` and change nothing. Count every existing physical attachment on this Subnet that has no confirmed DHCP lease as consuming one address, including a host whose port has moved but which is still waiting for DHCP. A retry for an already attached MAC reuses its existing allocation. This capacity check runs before any port change or policy bind; the durable per-Fabric physical-attachment slot (§4.7) prevents concurrent active apply/delete jobs from overcommitting the same range. Bind the interface to the policy objects of `security_group_ids` (Binding, §4.10), or use the documented no-op allowed by Enabled services (§4.10); a no-op leaves the port unfiltered. Then move the switch port of host interface `interface.name` from the provisioning network to the Subnet segment, and take every other fabric port of the host off the provisioning network. Fabric ports are the host ports on the provisioning network while the host is idle; ports in a FabricDomain are never fabric ports, and FabricDomain tasks never move fabric ports. Make sure the segment's DHCP gives `interface.mac_address` one address from `physical_ipv4_cidrs`, the same one while the attachment exists. On a Subnet created with `network_type: evpn` (known from the manager's own state for the Subnet API ID), also advertise the MAC/IP behind the port (§4.9). The manager maps `host_name` and `interface.name` to a switch port, and finds the provisioning network, from its own inventory and settings (§4.3); that map is a Fabric Manager prerequisite. |
| Delete | Return every fabric port of the host to the provisioning network, unbind the interface from its SecurityGroups, release the MAC's DHCP address, and withdraw the port's EVPN advertisements (§4.9). Success means the host is back on the provisioning network. |

**Overlay interface** (VM). `vm_services.dhcp` (§4.5) selects one of three flows; the [Kubernetes apply](#kubernetes-apply_network_attachment--delete_network_attachment) comes first in each:

| | `dhcp: kubernetes` | `dhcp: fabric` | `dhcp: none` (static Subnet) |
|---|---|---|---|
| 1 | Kubernetes `apply_network_attachment` | Kubernetes `apply_network_attachment` | Kubernetes `apply_network_attachment` |
| 2 | VMaaS creates the VM | Fabric `apply_network_attachment`; the input has `interface.mac_address` | Fabric `apply_network_attachment`; the input has `interface.mac_address` and `interface.ipv4_address` |
| 3 | OSAC reads the VM's address from KubeVirt | VMaaS creates the VM | VMaaS creates the VM, with the address in its guest configuration |
| 4 | Fabric `apply_network_attachment`; the input has `interface.ipv4_address` | Fabric [`query_dhcp_lease`](#fabric-query_dhcp_lease) by MAC, once the VM runs | None: OSAC already knows the address |
| NetworkAttachment Ready | After step 4 | After step 2 | After step 2 |

| | |
|---|---|
| Called | For a VM's NetworkAttachment, after the Kubernetes apply succeeded. With `dhcp: kubernetes`: once VMaaS reported the VM's address ([VMaaS — Network status](/enhancements/OSAC-1435-vmaas-networking/design.md#network-status-and-address-discovery)); VMaaS creates the VM between the two applies. With `dhcp: fabric` or `none`: at once, before the VM is created (§4.7 Order). Delete: after the VM is gone, before the Kubernetes delete. |
| Input | Attachment inputs, with `interface.type: overlay` and `target` = `{kind: ComputeInstance, id}`. With `dhcp: kubernetes`: `interface.ipv4_address` = the VM's IPv4 address. OSAC adds `ipv4_address`, the address VMaaS reported, to the stored input (§4.5) before the first Fabric apply; the VM keeps its address across restarts and live migration, so the key never changes. Every later task of the attachment gets it too, also the Kubernetes delete (§4.5). With `dhcp: fabric`: `interface.name` and `interface.mac_address`, in the stored input from the first job on, and never an `ipv4_address`. With `dhcp: none`: `interface.name`, `interface.mac_address`, and `interface.ipv4_address`, the address the tenant set, in the stored input from the first job on. |
| Must do, `dhcp: kubernetes` | Bind `interface.ipv4_address` on the Subnet, in the fabric, to the policy objects of `security_group_ids` (Binding, §4.10), keyed by the attachment's identity (§4.7; for example as ACL membership), or do nothing as a documented no-op. The no-op is allowed in every deployment, because the Kubernetes Manager always enforces the VM's SecurityGroups. Change nothing else: the Kubernetes Manager attached the VM. |
| Must do, `dhcp: fabric` | As for a physical interface. First check that the segment's DHCP has an address from `physical_ipv4_cidrs` for `interface.mac_address` (already assigned or free); if not, fail with `retryable: false` and change nothing. Count every attachment on this Subnet, physical or overlay, that has no confirmed DHCP lease as consuming one address. A retry for an already attached MAC reuses its existing allocation. Make sure the segment's DHCP serves `interface.mac_address` an address from `physical_ipv4_cidrs`, the same one while the attachment exists, as for a physical interface. One DHCP server serves the Subnet's range, so every interface on it, VM or bare metal, gets a distinct address; no per-MAC reservation is needed. OSAC never chooses or passes the address and learns it through `query_dhcp_lease`. Bind the interface to the policy objects of `security_group_ids` (Binding, §4.10), keyed by the attachment's identity (§4.7), or do nothing for the bind as a documented no-op; that no-op is always allowed, because the Kubernetes Manager enforces the VM's SecurityGroups. The DHCP part is never a no-op. Change nothing else: the Kubernetes Manager attached the interface. |
| Must do, `dhcp: none` | Run no capacity check and no DHCP: the guest has the address from VMaaS. Bind the interface to the policy objects of `security_group_ids` (Binding, §4.10), keyed by the attachment's identity (§4.7), or do nothing for the bind as a documented no-op. Change nothing else. |
| Delete | Unbind the interface from its SecurityGroups. With `dhcp: fabric`, also release the MAC's address. |

#### Fabric `query_dhcp_lease`

| | |
|---|---|
| Called | For two target kinds. A BareMetalInstance (physical interface): after the physical apply succeeds and BMaaS confirms the handoff power cycle (`NetworkHandoffComplete=True`). A ComputeInstance (overlay interface on a Subnet whose `vm_services.dhcp` is `fabric`): after the attachment is Ready and its VM runs. Never for an interface on a static Subnet (`dhcp: none`). Both are retried as §4.6 and §4.7 state, and neither ever changes the NetworkAttachment's Ready. A final failure or a rejected result stops the queries: the NetworkAttachment stays Ready, its `query_dhcp_lease` job entry has state `Failed`, and BMaaS reports it on the BareMetalInstance; a ComputeInstance shows no address for that interface and fails. A ComputeInstance is not Ready until every such query has an accepted lease ([VMaaS — Network status](/enhancements/OSAC-1435-vmaas-networking/design.md#network-status-and-address-discovery)). |
| Input | Attachment inputs of the same NetworkAttachment. |
| Must do | Find the active DHCP lease that the host or the VM interface obtained for `interface.mac_address` on the Subnet (a host: after its port moved); a reservation alone is not a lease. Change nothing. When there is no lease yet, or more than one active lease matches, fail with `retryable: true` and a message that says which; OSAC keeps querying (§4.7 Retries). A VM interface has no lease until its guest runs a DHCP client on it; VMaaS writes a guest network configuration that turns DHCP on for it, and an image that ignores it never asks. |
| Result | `dhcp_lease: {ip_address: 10.0.1.130, mac_address: aa:bb:cc:dd:ee:ff}`. For both target kinds, OSAC accepts it only when `mac_address` equals the input MAC and `ip_address` is a canonical IPv4 address in `physical_ipv4_cidrs` other than the network, broadcast, or gateway address, and records it in the NetworkAttachment's `status.dhcpLease`. |

#### Fabric `create_external_ip_pool` / `delete_external_ip_pool`

| | |
|---|---|
| Called | When a Cloud Infrastructure Admin creates the ExternalIPPool. Delete: after no ExternalIP uses the pool. |
| Input | `resource`: ExternalIPPool snapshot (`spec.cidrs`, exactly one IPv4 CIDR). |
| Must do | Make every eligible address of the CIDR available for allocation, and route it to the fabric from wherever the provider exposes external addresses. Eligible addresses are all but the network and broadcast addresses; in a /31 or /32, every address. Fail when the backend cannot serve every eligible address. |
| Delete | Remove the pool from the backend. |

#### Fabric `create_external_ip` / `delete_external_ip`

| | |
|---|---|
| Called | When an ExternalIP is created. Delete: after no ExternalIPAttachment or NATGateway uses it. |
| Input | `resource`: ExternalIP snapshot (`spec.pool`: the pool's API ID); `external_ip_pool`: the pool's snapshot (`spec.cidrs`). |
| Must do | Reserve one free address of the pool under the ExternalIP's API ID. A retry returns the same address. When the pool has no free address, fail with `retryable: false` and a message that says the pool is full. |
| Result | `external_ip: {address: 198.51.100.19}`. OSAC accepts it only when the address is canonical and an eligible address of the pool CIDR, then writes it to `ExternalIP.status.address`. |
| Delete | Release the reservation. Success means the address is free. |

#### Fabric `attach_external_ip` / `detach_external_ip`

| | |
|---|---|
| Called | When an ExternalIPAttachment is created, after the ExternalIP is ALLOCATED and the target endpoint (a workload or cluster endpoint) is ready, as the workload service design defines. Delete: before the ExternalIP or the target is deleted. |
| Input | `resource`: ExternalIPAttachment snapshot; `external_ip: {id, address}`; `destination` (below). |
| Must do | Create one-to-one inbound destination NAT (DNAT) from `external_ip.address` to `destination.address` in `destination.routing_domain`, for all protocols and ports. The DNAT also applies to traffic that reaches `external_ip.address` from any VirtualNetwork through its NATGateway, including from the same VirtualNetwork (hairpin), with replies on the same path. The DNAT is inbound only: replies to its connections return through the translation, also when the VirtualNetwork has no NATGateway, and new outbound connections from `destination.address` use the NATGateway's address, never `external_ip.address`. Keep the client's source address on inbound traffic (destination NAT only); for hairpin traffic the destination sees the client VirtualNetwork's NATGateway address. |
| Delete | Remove the translation. |

```yaml
destination:
  address: 10.0.1.17                       # resolved by OSAC from the target (the workload service designs define how); a VM: its primary interface
  routing_domain:
    type: tenant_virtual_network           # or provider_management: the provider's management network, found in the manager's settings
    virtual_network_id: <API ID>           # tenant_virtual_network only
    subnet_id: <API ID>                    # tenant_virtual_network only
```

#### Fabric `create_nat_gateway` / `delete_nat_gateway`

| | |
|---|---|
| Called | When a NATGateway is created (one per VirtualNetwork), after its ExternalIP is ALLOCATED. Delete: before its ExternalIP is deleted. |
| Input | `resource`: NATGateway snapshot; `virtual_network`; `external_ip: {id, address}`; `nat_gateway_context`. |
| Must do | Translate the source address of outbound traffic from the VirtualNetwork's CIDR to `external_ip.address` (source NAT, SNAT). Allow no new inbound connections. |
| Result | None. OSAC accepts a successful `create_nat_gateway` only while the NATGateway, its VirtualNetwork, and its ExternalIP still match the stored input and the dependencies are Ready and allocated, read from the API server, not a cache. |
| Delete | Remove the translation. |

`nat_gateway_context` is supplied by OSAC; a manager may ignore it. It is stored with the rest of the input (§4.5), so the delete gets the same values:

```yaml
nat_gateway_context:
  external_ip:     {name, namespace, fulfillment_id, kubernetes_uid, tenant_id, address, state: Allocated, phase: Ready}
  virtual_network: {name, namespace, fulfillment_id, kubernetes_uid, tenant_id, ipv4_cidr, phase: Ready}
```

Before it starts the job, OSAC checks that the ExternalIP and VirtualNetwork belong to the NATGateway's tenant and namespace, that their identities match the NATGateway's references, and that the address and CIDR are canonical IPv4. A mismatch fails the NATGateway as final with no job; the NATGateway waits while a dependency is not yet Ready and allocated. A dependency that changes while `create_nat_gateway` runs is a rejected result (§4.6). The provider state of a rejected create stays until the delete task removes it.

#### Fabric `create_fabric_domain` / `delete_fabric_domain` (optional)

| | |
|---|---|
| Called | Only when the Fabric Manager declares `eastWestEthernet`, NetworkClass enables Ethernet east-west, and BMaaS is enabled, because the domain's servers are bare-metal hosts ([Unified — Creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates) reject a FabricDomain create otherwise). The [Multi-Fabric East-West Networking Design](/enhancements/OSAC-1382-multi-fabric-east-west-networking/design.md) defines the behavior. |
| Input | `resource`: FabricDomain snapshot (`spec.type`, `spec.servers`); `virtual_network`. `spec.type` is `ethernet_ew` (the only value this release); `spec.servers` lists inventory host names, the same names as `host_name` ([physical attachment](#fabric-apply_network_attachment--delete_network_attachment)), and never changes ([Unified — API operation constraint](/enhancements/OSAC-1433-unified-networking/design.md#api-operation-constraint)). Anything else the domain needs (for example a backend template) comes from the manager's settings (§4.3). |
| Must do | Create the Ethernet east-west domain bound to the VirtualNetwork, containing exactly the listed servers. |
| Result | Optional `backend_id` (string), shown in `status.backendId`. |
| Delete | Remove the domain. |

#### OSAC Kubernetes Manager tasks (OSAC-internal)

OSAC's internal interface to its own Kubernetes Managers, not a provider obligation; Fabric authors read it only to know what runs on the VM-hosting cluster.

**Interface roles.** Both shipped managers implement the same eight tasks; what a task builds follows the manager's interface role (§4.1). A primary-role manager makes the Subnet's network the own network of the namespace where the VM runs, so the VM's primary interface is on it. An additional-role manager makes the Subnet's network attachable by name in that namespace, which the primary-role manager created, and creates no namespace for VMs.

**`openperouter_evpn`.** The [OpenPERouter design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md) owns the mechanism. What a Fabric author needs to know:
- Its EVPN endpoint is OpenPERouter on every VM-capable node: its own BGP sessions to the leaves, and a VTEP address per node from its own VTEP CIDR. It is separate from `cudn_evpn`'s endpoint (FRR-K8s on the host, with the VTEP of OVN-Kubernetes), so a cluster that runs both managers has two endpoints on each node (§4.12).
- Each additional-role Subnet is an OVN-Kubernetes Localnet network (a ClusterUserDefinedNetwork of role Secondary) on its own OVS bridge on each node, which OpenPERouter carries to the Subnet's L2 VNI, importing and exporting the route target `0:<l2_vni>`. The cluster side has no IP-VRF, gateway, DHCP, NAT, or ExternalIP for it: the fabric serves the gateway and DHCP, as `vm_services` says (§4.5).
- OVN-Kubernetes switches the interface's traffic, checks its source MAC, and enforces its SecurityGroups with MultiNetworkPolicy, on top of a baseline deny that passes only DHCP; the policy is in place before the interface can carry traffic. The cluster does not check the source IP address, so a VM can use another address of its own Subnet. Egress rules still apply, and the fabric drops routed packets whose source is outside the Subnet (§4.9).
- Limits: every additional-role Subnet adds a bridge and a bridge mapping on every VM-capable node of its cluster; the manager design states how the tested number per cluster is set. The manager does not declare `security_group_icmp` (§4.2). While a cluster prerequisite (§4.12) is missing, its tasks fail with `retryable: true` and name it.

**`cudn_evpn` limit.** OVN-Kubernetes needs a distinct IP-VRF VNI per network, and the fabric has one per VirtualNetwork (§4.9), so `cudn_evpn` builds one hub network per VirtualNetwork, owned by one Subnet.
- Kubernetes `create_subnet` claims the network when none exists, and the network records the owner Subnet's API ID. In a tenant's default VirtualNetwork the default Subnet is the owner, because no other Subnet can be created there before it is READY ([Unified — Creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates)); in any other VirtualNetwork the owner is the first Subnet whose Kubernetes `create_subnet` successfully claims the network. The owner's `delete_subnet` removes it. Once it is gone, the next successful `create_subnet` claim owns a new network, whether the task belongs to a new Subnet or is a rerun for an existing sibling.
- No takeover of a live owner and no automatic promotion: while another live Subnet owns the network, a sibling follows the implementation-limit rule (§4.7): its VM attachment applies fail, bare-metal attachments work, and its overlay range stays unused. Deleting the owner does not rerun a sibling's already successful create or retry a finally failed VM attachment. If a subsequent create run claims a new network for that sibling, it can then support VMs and reports updated eligibility. Every Subnet keeps its original §4.8 address layout for life, including across such a claim.
- When the CUDN belongs to another Subnet, `cudn_evpn` reads that owner Subnet directly from the hub API server, selecting `osac.openshift.io/subnet-uuid=<owner API ID>` in the OSAC namespace and checking the same tenant and VirtualNetwork. An owner with a deletion timestamp makes `create_subnet` fail `retryable: true`, even before the CUDN starts terminating. An owner that is absent while the CUDN still exists is an orphaned hub network: fail `retryable: false`, leave the CUDN unchanged, and adopt nothing. An API read error is retryable, never evidence of absence. An ambiguous or mismatched owner is a final ownership conflict. Only an existing, non-deleting owner permits the sibling no-op. A terminating CUDN whose owner still exists also retries; a new claim waits for CUDN removal ([edge-case reference](#kubernetes-manager-hub-network)).
- When OVN-Kubernetes allows several networks per IP-VRF, only `cudn_evpn` changes (one hub network per Subnet); the contract, OSAC, and Fabric Managers stay the same.

**Implementation status (reference only).** At companion PR osac-project/osac#2294 commit [`6c6cb1e`](https://github.com/osac-project/osac/blob/6c6cb1ecb93a80c57fd1f1a2c0c5888c63929ee4/osac-aap/collections/ansible_collections/osac/templates/roles/cudn_evpn/tasks/create_subnet.yaml), the role checks CUDN termination but does not read the owner Subnet CR. The direct owner lookup, including retry before CUDN termination and orphan detection, is an implementation gap at that revision. A sibling create can therefore finish as unsupported while the owner CR is deleting; without automatic promotion it can remain unsupported after deletion. The requirements above remain normative. The owner-CR cases in [TC-R5-01](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/testplan.md#tc-r5-01-second-subnet-is-accepted-a-vm-on-it-fails-with-the-limit-error) must be implemented and executed to demonstrate compliance.

##### Kubernetes `create_virtual_network` / `delete_virtual_network`

| | |
|---|---|
| Called | When the VirtualNetwork has a Kubernetes Manager (§4.1): after the Fabric create in a paired profile; in standalone mode, on the assigned VM-hosting cluster without a Fabric task. Delete: before the Fabric delete in a paired profile; standalone mode has no Fabric task. |
| Input | `resource`: VirtualNetwork snapshot (`spec.ipv4Cidr`); `cluster` and `vm_services` (§4.5). |
| Must do | Create any VirtualNetwork-level construct the assigned VM-hosting cluster needs. `cudn_evpn`: the VirtualNetwork's namespace `osac-vn-<VirtualNetwork API ID>` (labels `osac.openshift.io/tenant`, `osac.openshift.io/virtualnetwork-id`, the owner labels, and `k8s.ovn.org/primary-user-defined-network`), where every VM of the VirtualNetwork runs and its SecurityGroup policies live, and in it the baseline deny: block tenant traffic both ways, except DHCP and ARP, for every pod that no SecurityGroup binding selects. `openperouter_evpn`: a documented no-op, because a VM runs in the namespace of its primary interface. |
| Delete | Remove it (`cudn_evpn`: the namespace, once every child is gone; `openperouter_evpn`: a documented no-op). |

##### Kubernetes `create_subnet` / `delete_subnet`

| | |
|---|---|
| Called | For every Subnet that has a Kubernetes Manager (§4.1), after the Fabric `create_subnet` in a paired profile; standalone mode has no Fabric task. Delete: after every overlay attachment on the Subnet is deleted, and before the Fabric `delete_subnet` in a paired profile; standalone mode has no Fabric task. |
| Input | `resource`: Subnet snapshot (`spec.ipv4Cidr`); `virtual_network` (with `status.l3Vni` when present); `ipam`; `network_segment` when present (§4.9); `cluster` and `vm_services` (§4.5). |
| Must do | Create the Subnet's network on the assigned VM-hosting cluster, connected to the Fabric segment in a paired profile so that VMs and physical hosts on the Subnet share one L2 domain. What it creates follows the manager's interface role. A primary-role manager (`cudn_evpn`), for paired `evpn`: a ClusterUserDefinedNetwork (Layer2, primary, `transport: EVPN`, label `evpn: "true"`, `evpn.vtep` = the VTEP CR created when that cluster was prepared, `evpn.macVRF` = `{vni: <network_segment.l2_vni>, routeTarget: "0:<l2_vni>"}`, `evpn.ipVRF` = `{vni: <virtual_network.status.l3Vni>, routeTarget: "0:<l3_vni>"}`, MTU 1500, persistent IPAM). Serve `gateway_ipv4` as the VMs' gateway (`defaultGatewayIPs: [gateway_ipv4]`) and hand out VM addresses only from `overlay_ipv4_cidrs` (`infrastructureSubnets` and `reservedSubnets`, §4.8). The network selects the VirtualNetwork's namespace by `osac.openshift.io/virtualnetwork-id` and tenant; the baseline deny of Kubernetes `create_virtual_network` covers every pod on it. The network's DHCP is the DHCP of OVN-Kubernetes, which gives VMs the cluster DNS; the manager has no DNS setting. An additional-role manager (`openperouter_evpn`): a network that a VM interface attaches to by name, carried through the manager's EVPN endpoint to the segment's L2 VNI (`network_segment.l2_vni`, route target `0:<l2_vni>`), MTU 1500. It has no address management, gateway, or DHCP of its own, because `vm_services` assigns them to the fabric, and it uses no IP-VRF, so it ignores `virtual_network.status.l3Vni`. The [OpenPERouter design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md) defines its objects. While a VM-hosting cluster prerequisite (§4.12) is missing, fail with `retryable: true`, so an administrator can add it. The standalone profile's network implementation is specified in OSAC-7436 §4.1. |
| Result | Optional `compute_instance_supported` (boolean, default `true` when absent) and `compute_instance_unsupported_reason` (tenant-readable string, empty unless `compute_instance_supported` is false; names no manager, CUDN, or other hub object). A manager that returns no result is treated as supporting VMs, for compatibility. `openperouter_evpn` returns `compute_instance_supported: true` for every Subnet it builds. OSAC records the values in `Subnet.status.computeInstanceSupported` and `computeInstanceUnsupportedReason`; they are informational, no fulfillment or VMaaS gate reads them, and the attachment task remains authoritative. |
| Delete | Remove the network and anything the manager created for the Subnet (`cudn_evpn`: only the owner Subnet removes the hub network; the namespace and baseline stay until Kubernetes `delete_virtual_network`; `openperouter_evpn`: the Subnet's network, its bridge mapping, and its link to the L2 VNI with the bridge). |

##### Kubernetes `create_security_group` / `delete_security_group`

| | |
|---|---|
| Called | When the SecurityGroup's VirtualNetwork has a Kubernetes Manager (§4.1): at create and on each [rule update](#fabric-create_security_group--delete_security_group), after the Fabric run in a paired profile; standalone mode has no Fabric task. Delete: after no NetworkAttachment selects the group, before the Fabric delete in a paired profile. |
| Input | As the [Fabric task](#fabric-create_security_group--delete_security_group), with `cluster` (§4.5). |
| Must do | As the Fabric task, for VM pods ([SecurityGroup rules](#fabric-create_security_group--delete_security_group)). `cudn_evpn` creates the group's policy objects for the VirtualNetwork's hub network, selecting no VM until an attachment binds one; creating them needs no Subnet, hub network, or attachment ([CUDN EVPN design](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md) defines the objects). NetworkPolicy is namespaced: a manager that keeps a copy per attachment namespace creates the copy at bind, from the group's current rules, and every `create_security_group` run, also a re-run, updates all copies. `openperouter_evpn` works this way: it keeps the group's rules on the cluster and a MultiNetworkPolicy copy in every namespace where a VM interface is bound to the group. NetworkPolicy and MultiNetworkPolicy cannot match ICMP, so a manager that enforces ICMP another way (for example OVN ACLs) declares `security_group_icmp` (§4.2); one that does not, like `cudn_evpn` and `openperouter_evpn`, does not declare it, so when it is in the NetworkClass OSAC rejects ICMP rules at the API (protocol `all` includes ICMP) and never sends it one. A rule it still receives fails with `retryable: false` as a safety net, not as the expected path; a NetworkPolicy sets both `Ingress` and `Egress` in `policyTypes`, even when a direction has no rules. |
| Delete | Remove the policy objects. |

##### Kubernetes `apply_network_attachment` / `delete_network_attachment`

| | |
|---|---|
| Called | After VMaaS creates the NetworkAttachment, before the VM exists. An additional interface's apply also waits for the primary interface's Kubernetes apply, whose accepted result gives `vm_namespace` (§4.7 Order). Delete: after the VM is gone and, in a paired profile, after the [Fabric delete](#fabric-apply_network_attachment--delete_network_attachment); standalone mode has no Fabric task. |
| Input | Attachment inputs, with `interface.type: overlay` and `target` = `{kind: ComputeInstance, id}`; `cluster` and `vm_services` (§4.5). An additional interface also has `interface.name`, `interface.mac_address`, and `network_attachment.vm_namespace`. In a paired profile, the `virtual_network` snapshot carries `status.l3Vni` and the input carries `network_segment` (§4.9); standalone mode has neither field (§4.14). |
| Must do | What it prepares follows the manager's interface role. A primary-role manager: make sure a namespace exists with the label `osac.openshift.io/tenant: <tenant>` whose own network is the Subnet's network (for example an OVN-Kubernetes primary user-defined network whose namespace selector matches it), so the VM's primary interface is on it. A VM on this attachment keeps the same address across restarts and live migration. An additional-role manager: make the Subnet's network attachable by name in `vm_namespace`, as a NetworkAttachmentDefinition there, and create no namespace; it writes there only its own objects and labels (§4.1). The interface keeps `interface.mac_address`, and with it its address from Fabric DHCP, across restarts and live migration. Both: bind the VM's pod, selected by the label `osac.openshift.io/compute-instance-id: <target.id>`, to the policy objects of `security_group_ids` for this interface (Binding, §4.10), with the policy in place before the interface can carry traffic. Never read or modify the VM. |
| Result | `vm_attachment: {namespace: <namespace>, network: <name>}`. `namespace` is the namespace where VMaaS creates the VM, always the same for the same target and Subnet, including on retry; for an additional interface it must equal the input `vm_namespace`. `network` (optional string) is the name of a NetworkAttachmentDefinition in that namespace that the interface plugs into; when it is absent, the interface uses the namespace's own network. OSAC rejects any other key. It accepts `namespace` only when the namespace exists on that cluster with the label `osac.openshift.io/tenant` equal to `osac_job_vars.tenant`. In this release it requires `network` for an interface on an additional-role VirtualNetwork and rejects it for one on a primary-role VirtualNetwork, and it accepts `network` only when that NetworkAttachmentDefinition exists in the namespace on that cluster. |
| Delete | Unbind the VM from its SecurityGroups, remove its per-VM backend objects, and any namespace the manager created only for this attachment. A primary-role Kubernetes Manager removes a VM's namespace only after every NetworkAttachment of that VM is deleted (`cudn_evpn` removes its namespace only in `delete_virtual_network`). An additional-role manager removes only its own objects and labels from `vm_namespace`, stops exposing the Subnet's network there once no attachment of the Subnet is left in the namespace, and succeeds when the namespace is already gone. |

### 4.11 Conformance tests

Networking is a domain of the [OSAC conformance suite](/enhancements/OSAC-7068-conformance-suite/design.md), the image `ghcr.io/osac-project/osac-conformance:<OSAC release>`. The suite defines how it runs, its two layers (component tests and profiles), the test Tenant and cleanup, the common configuration, the report, and the support policy. Providers test only their Fabric Manager, the networking component. This section defines what networking adds; the [test plan](testplan.md#conformance-suite) lists every test with its pass condition. The standalone profile in §4.14 has no Fabric Manager and is not a provider run of the existing `vm` profile, which requires the `evpn` manager pair. OSAC's profile-specific tests and target-cluster spike in the OSAC-7436 design provide its evidence; the Fabric Manager conformance report does not claim coverage of that profile.

**Scope of the core image.** The image OSAC ships first is the suite core: it validates the configuration, expands the selected profiles, collects and plans tests, runs them in pytest, applies the three checks, and writes the report, the JUnit XML, the log, evidence, and diagnostics. It ships no networking task test and no profile test, creates no test Tenant, and creates no provider resources, so it has nothing to clean up. The two layers, the test Tenant and its Default Networking, the ExternalIPPool, the layer scope, and the cleanup described below are follow-up work that the OSAC-7068 stories add. A provider cannot run them with the core image; this section defines the contract those tests will implement.

| Layer | Runs against | Checks |
|---|---|---|
| Task tests (the component tests) | The Fabric Manager's role in its EE image and the provider backend. No OSAC installation and no fabric peering; a scratch cluster stands in for the VM-hosting cluster. | The Fabric task tests (§4.10) named in the plan, with generated inputs: results, re-runs, deletes, rejections, the network segment, parallel jobs on distinct resources, empty ranges and two address plans, SecurityGroup re-runs and binding, and, with the capability `vm_dhcp`, DHCP for VM interfaces. No traffic. |
| Profiles | A lab with this OSAC release and the Fabric Manager selected, through OSAC's normal APIs. | Exactly the profile-layer tests named in the plan (below), not one scenario automatically added for each enabled service. |

**Task tests:**
- **How a test runs.** The suite runs the role exactly as the generic playbook does (§4.3): `include_role` with `tasks_from: <task>`, one `osac_job_vars`, inside the manager's EE image, with the settings and secrets of the lab's ConfigMap and Secret `network-fulfillment-ig` (§4.3) as environment variables, and `K8S_AUTH_KUBECONFIG` set to `taskTests.kubeconfig`, whose namespace holds the objects the tasks create. It generates the inputs, with fresh API IDs on every run, including `nat_gateway_context` for `create_nat_gateway`, because the suite runs one `osac_job_vars` per task. When the task's resource has parents (§4.1), the test first runs the parents' create tasks with the same role, in §4.7 order, and deletes them after the test, children first; a parent task that does not succeed fails the test with `setup: <task> failed: <message>`. Task tests use the lab's backend and its VNI and source-NAT ranges, so keep headroom in them.
- **Address plans.** It lays out each Subnet as §4.8 does, with at least two plans (overlay/fabric/lbVip), so the manager must accept `[]` lists: with a network type 0.75/0.25/0 and 1/0/0; without one 0/0.75/0.25 and 0/1/0, only when the lab NetworkClass has no Kubernetes Manager (with one, every Subnet has a network type). The VM DHCP runs (below) use the folded layout of §4.8, with `vm_services: {gateway: fabric, dhcp: fabric, default_route: false}`: the 0.75/0.25/0 plan becomes 0/1/0 with a network type. The static VM runs use the static layout of §4.8, with `vm_services: {gateway: fabric, dhcp: none, default_route: false}`: every plan becomes 1/0/0.
- **Which runs are selected.** It selects the runs from the registration and the lab's selectors (the suite's plan). Networking's selectors are `generic` for the task tests every installation runs, `vmaas`, `bmaas` and `caas` for the runs and profiles each workload service needs, `vmaas_additional` for the runs and the scenario of VMs' additional interfaces (profile `vm_additional`), and `netris` for the implementation-specific tests; every networking test carries the labels of the selectors that cover it. It runs every Fabric task, except:
  - the **host runs** (physical attachment and `query_dhcp_lease`), covered by `bmaas` or `caas`;
  - the **overlay attachment runs** (overlay `apply_network_attachment` and its delete), covered by `vmaas`;
  - the **static VM runs**, covered by `vmaas_additional`, which only the profile `vm_additional` contains: `create_subnet` with `vm_services: {gateway: fabric, dhcp: none, default_route: false}` and the static layout of §4.8 (no DHCP on the segment); the overlay `apply_network_attachment` with `interface.mac_address` and `interface.ipv4_address` (no capacity check, a re-run changes nothing);
  - the **VM DHCP runs**, also covered by `vmaas_additional`, only when the registration declares `vm_dhcp` (§4.2): `create_subnet` with `vm_services: {gateway: fabric, dhcp: fabric, default_route: false}` and the folded layout; the overlay `apply_network_attachment` with `interface.mac_address` (the address is reserved, a re-run keeps it, a MAC another attachment holds and a full range fail as final, the delete releases it); and `query_dhcp_lease` for a ComputeInstance target;
  - the **FabricDomain runs**, also host runs, covered by `bmaas` when the registration declares `eastWestEthernet`;
  - the **ICMP rule** of the SecurityGroup rejection test, only when the registration declares `security_group_icmp` (§4.2).

  A run that no selector of the lab covers is not in the plan and does not affect conformance. The host runs need `taskTests.hosts`; without it they report `skip`. The lease run needs the host powered on and still requesting DHCP on that interface after its port moves (for example a ramdisk that retries DHCP); the suite never powers hosts and polls `query_dhcp_lease` every 30 seconds for up to `timeouts.bareMetalReady`. The ComputeInstance lease run has no guest behind its MAC: it checks that the task changes nothing and fails with `retryable: true` while no lease exists; the `vm_additional` profile's scenario checks the lease itself.

**Profiles.** Creating the suite's test Tenant creates its [Default Networking](/enhancements/OSAC-1433-default-networking/design.md), including the default NAT ExternalIP from a READY pool that the [Default Networking rule](/enhancements/OSAC-1433-default-networking/design.md#server-validation-fulfillment-service) chooses (a lab pool or the suite's pool); deleting the Tenant releases it. Each workload gets an explicit ExternalIP from the suite's own ExternalIPPool, created from `externalIPPoolCIDR` and deleted after the Tenant, never automatic external access; only a Cluster, whose external access CaaS makes automatic, takes its ExternalIPs from any READY pool ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)). So other Tenants and pools may exist in the lab. The runner must reach ExternalIPs from outside the tenant networks. The test plan's [Profile setup](testplan.md#profile-setup) gives the steps.

| Profile | Selectors | Networking checks |
|---|---|---|
| `baremetal` | A profile-layer test with profile `baremetal`, normally selected by `bmaas`. | One bare-metal instance: address in the fabric range, SSH through its ExternalIP, egress through a NATGateway, clean delete, and the blocked-port check unless `NetworkClass.status.security_group_physical_noop` is true. |
| `vm` | A profile-layer test with profile `vm`, normally selected by `vmaas`. VMaaS needs a Kubernetes Manager, so the registration lists `evpn`. | Two VMs on one Subnet: address in the overlay range, SSH through an ExternalIP, egress, one SecurityGroup allow/deny check and one rule update. It runs both managers and proves the OVN-Kubernetes VM gateway and the Fabric's IP-VRF path. |
| `vm_additional` | A profile-layer test with profile `vm_additional`, selected by `vmaas_additional`; the static VM runs and, with `vm_dhcp`, the VM DHCP runs of the task tests count toward it. The operator selects it only when the provider offers VM additional interfaces, which needs an `additional_k8s_manager` in the lab NetworkClass. | A VM with an additional interface on a static Subnet has the address the test set, with a host route through it to a second static Subnet's VM; with `vm_dhcp`, a VM with an additional interface on a DHCP Subnet gets an address in the Subnet's fabric range through the lease. Each such VM has no default route through its additional interface, reaches a second VM's additional interface only when their SecurityGroup allows it, a packet it sends from its additional interface with a spoofed source address outside the Subnet is not routed beyond the Subnet, and both of its interfaces survive a live migration. |
| `cluster` | A profile-layer test with profile `cluster`, normally selected by `caas`. Cluster workers are bare metal, so this profile also needs BMaaS enabled. | The smallest Cluster is Ready; worker addresses are in the fabric range; `api` and `*.apps` answer; pod egress uses the NATGateway; an outside probe on Subnet B reaches the worker's allowed TCP 8080 listener. The suite derives physical SecurityGroup behavior from `NetworkClass.status.security_group_physical_noop`: when true, it reports only the blocked TCP 8081 subcheck as skipped; otherwise that check must pass. The allowed probe and every other required check always run. |

The suite's profile catalog maps `vm` to `vmaas`, `vm_additional` to `vmaas_additional`, `baremetal` to `bmaas`, and `cluster` to `caas`; the operator selects the profiles a run executes, and selects `vm_additional` only when the provider offers VM additional interfaces. A profile is required only when the plan names at least one networking profile-layer test with that profile; retained selector provenance does not select it. The provider enables in the lab exactly the services it supports, but enabled services are reported, not used to select tests or profiles. A component-only focused plan retaining `vmaas` selects no VM profile; component tests that count toward a profile do not select it. The suite executes exactly the named tests, never automatically expanding a narrowed plan. A profile the run does not select is in neither the plan nor the report and makes no claim about that service ([OSAC-7068](/enhancements/OSAC-7068-conformance-suite/design.md)); a service enabled without its profile selected is the provider's choice, not a configuration error. East-west has no profile for now.

**Configuration.** The `networking` section of `conformance.yaml` has these keys; nothing the suite reads from the lab hub is restated. The suite reads the manager name, role, network types, and capabilities from the Fabric registration ConfigMap (§4.2), the Fabric Manager's settings and secrets from the ConfigMap and Secret `network-fulfillment-ig` (§4.3), the address plan from the NetworkClass, and the free hosts from the bare-metal inventory. It resolves the lab's EE image (the Helm value `aap.configAsCode.eeImage`, §4.3) to its digest (`eeImageDigest`); the task tests run in that image, and `collectionVersion` is the version of the collection of `ansible_role` installed in it.

| Key | Meaning |
|---|---|
| `externalIPPoolCIDR` | An IPv4 CIDR of at least a /28, or a /27 when more than one profile is selected, that the backend can serve and that overlaps nothing the lab's [ExternalIPPool overlap rule](/enhancements/OSAC-1433-unified-networking/design.md#externalippool) forbids, including any VirtualNetwork CIDR and the default `virtual_network_ipv4_cidr`. The suite carves every pool it creates from it, never two that overlap at once: first the task tests' pools (including their /31 and /32 pools), then a /29 per selected profile, which holds its ExternalIPs, its NATGateway's ExternalIP, and the test Tenant's default NAT address if it comes from the suite's pool. It deletes each pool at the end. |
| `egressURL` | A public HTTPS URL a workload fetches to check egress. |
| `taskTests.kubeconfig`, `taskTests.namespace` | A scratch cluster and a writable namespace in it, used for the objects the tasks create. |
| `taskTests.hosts` | Used by selected host task runs (normally selected by `bmaas` or `caas`); without it those runs report `skip`: two bare-metal hosts, each `hostName`, `interface`, `macAddress`. Withhold both from the lab's BMaaS inventory for the run (for example not available for assignment, or under maintenance): the task tests move their ports directly, so BMaaS must not assign them. |
| `baremetal.catalogItem`, `cluster.template`, `vm.image` | Needed only for a selected profile that uses it, because OSAC has no default: the bare-metal catalog item (`baremetal`), the Cluster template (`cluster`), and the VM disk image with `nc` and `curl` (`vm` and `vm_additional`); for `vm_additional` the image runs cloud-init with network configuration enabled, so it applies what VMaaS writes (VMaaS [Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)). The `vm` profile uses OSAC's VM template. |
| `timeouts` (top level) | Networking's keys and defaults: `networkReady` 15m (the test Tenant's Default Networking and each profile's networking resources), `vmReady` 15m, `bareMetalReady` 60m, `clusterReady` 90m, and `delete` 30m. A task test's job times out after 60 minutes. |

The suite stops with a configuration error only when a selected profile cannot run: `vm` without `evpn` in the registration, `vm_additional` while the lab's NetworkClass names no `additional_k8s_manager`, `cluster` without BMaaS enabled, provider networking disabled ([Unified — Provider networking control](/enhancements/OSAC-1433-unified-networking/design.md#provider-networking-control)), an address plan that leaves a selected profile a range it uses empty (`vm`: overlay; `baremetal`: fabric; `cluster`: fabric and lbVip), an `externalIPPoolCIDR` that overlaps (its pool create fails), or too few free hosts for the selected profiles together. Free hosts are the hosts available for BMaaS assignment, counted from the lab inventory; `baremetal` needs one, and `cluster` needs the Cluster template's worker count plus one outside probe host; `vm` and `vm_additional` need none. The probe is present whether or not the NetworkClass declares `security_group_physical_noop`, because the allowed cross-Subnet check always runs.

**Report.** Networking reports its component in `components[]` with the area `networking` and the Fabric Manager as the lab registers it: `name`, `ansibleRole`, `collectionVersion`, `eeImageDigest`, `networkTypes`, `capabilities`. A test's `id` is its case ID, with the task for a per-task run (for example `TC-CONTRACT-01/query_dhcp_lease`) and, where a case runs one task several ways, the part: `overlay` or `physical`, the kill point (`25`, `50`, `75`), the network type or `none`, or the plan `<overlay>-<fabric>-<lbVip>` (for example `TC-PLAN-01/create_subnet/evpn/0.75-0.25-0`). The title in its name is the case's Title in the test plan. `networkTypes` and `capabilities` are lists. Every networking task test and profile test is `blocking`; the contract defines no informing tests, so this rule counts every test and every selected profile that contains a networking selector has blocking tests. A profile passes only when every test that counts toward it passes: its scenario, for `vm_additional` the static VM runs and, with `vm_dhcp`, the VM DHCP runs, and for `baremetal` the host runs, so it does not pass without `taskTests.hosts`. The suite reads `NetworkClass.status.security_group_physical_noop`; when true, only the physical blocked-port subchecks are reported `skip`, not `pass`, while every other check remains required. The Fabric Manager is `conformant` for a release when every task test that applies passes and every selected profile that contains a networking selector passes; a run the suite does not select does not apply. Support condition: a workload service's networking is supported only with a `conformant` report whose profile containing that service's selector passed (`bmaas`, `vmaas`, or `caas`), and a deployment's VM additional interfaces only with a `conformant` report whose `vm_additional` profile passed; the report is self-reported, and OSAC does not enforce this.

**Evidence.** On a profile failure, the suite also saves the NetworkClass status, the test Tenant's `DefaultNetworkingReady` condition, and the area's objects: for `vm` and `vm_additional`, the VirtualMachine, the VirtualMachineInstance, the launcher pod's events and log, the guest serial console, the Subnet's ClusterUserDefinedNetwork, and, for `vm_additional`, the VM's NetworkAttachments with their `status.dhcpLease`; for `baremetal`, the BareMetalInstance and its NetworkAttachments; for `cluster`, the Cluster and its worker NetworkAttachments. Together with the suite's allowlisted profile API exchanges and failure resource snapshots, these are mandatory declared evidence, supplied by the test tree's shared client and fixtures without per-test evidence calls or an SDK. The collector records each absent or unreadable object's identity and collection error; it never silently omits declared evidence. Missing required content is a reported test failure. Only artifacts beyond this declaration are optional adapter extras; file names and layout remain examples.

**Ownership.** OSAC runs the task tests in its own CI for each release with the reference no-op and mock managers ([test fixtures](testplan.md#test-fixtures)); the no-op manager passes every task test it supports. OSAC runs the task tests and profiles in its E2E lab with a real EVPN Fabric Manager and both Kubernetes Managers, `cudn_evpn` and `openperouter_evpn`; the Netris Fabric Manager (`osac.templates.netris`) is the Fabric Manager used in the lab.

**Follow-up.** Network-behavior tests stay a [follow-up](testplan.md#follow-up-network-behavior-tests): the isolation matrix, DHCP ranges, stateful Fabric SecurityGroup enforcement for managers that declare enforcement, the NAT and hairpin matrix, a cleanup audit, and that Fabric DHCP offers no DNS servers to a VM interface whose `vm_services.default_route` is false (§4.8). A declared physical no-op is a supported provider limitation; follow-up enforcement testing is not a universal requirement for that manager to later add enforcement.

### 4.12 Security, RBAC, and tenancy

- No tenant-facing RBAC changes. Cloud Infrastructure Admins manage a provider's Fabric Manager registration ConfigMap; the installer creates the Netris one.
- Each manager design lists the permissions its jobs need on each cluster where they run (a Kubernetes Manager: the cluster and policy objects its manager design lists on the VM-hosting cluster, for example `cudn_evpn`: namespaces, ClusterUserDefinedNetworks, NetworkPolicies; and Subnet CR reads on the hub). Networking jobs run in the AAP instance group `<prefix>-networking-operations-ig` ([§4.3](#43-invocation-settings-and-secrets)) and use two separate identities, one per kind of target:
  - **The hub** — the control-object hub where OSAC's CRs and AAP run: the job pod's in-cluster service account, which the OSAC installation binds to `cluster-admin` in the OSAC namespace. Every OSAC control object a manager creates or reads on the hub uses it.
  - **The tenant's assigned VM-hosting cluster:** a per-cluster kubeconfig, never the job pod's service account, which holds no credential for that cluster. The credential is the cluster's registration: the kubeconfig of the `Hub` record that registered it, or the kubeconfig Secret that record names. The operator maintains one key per registered cluster, named after the cluster and mounted at `/var/run/secrets/osac/clusters/<id>`, in a Secret that the networking instance group mounts for the Kubernetes Manager tasks; the installer Helm value `aap.instanceGroups.networkFulfillment.secret` holds no kubeconfig. A Kubernetes Manager task reads the file named by `osac_job_vars.cluster.id` ([§4.5](#45-task-input)), never a deployment-wide setting, and that identity is all the input carries: no credential, token, server URL, or CA. No file for that `id` fails the task `retryable: true`, with a message naming the cluster, because the operator distributes keys as clusters register and an administrator can add a missing one.
  - On each VM-hosting cluster the credential is the `osac-remote-access` service account in the OSAC namespace, which the installer's cluster preparation step binds to `cluster-admin`, so a Kubernetes Manager can manage the cluster and policy objects its manager design lists (for example `cudn_evpn`: namespaces, ClusterUserDefinedNetworks, NetworkPolicies). The readiness probe on the `Hub` reports an unusable or expired credential as `KubeconfigRejected` or `ClusterUnreachable` before a tenant operation fails on it.
- A Fabric Manager acts on the provider fabric with the settings and secrets of `network-fulfillment-ig` ([§4.3](#43-invocation-settings-and-secrets)) and needs no cluster credential of its own. Both manager types share the instance group, which is the trust boundary §4.3 declares, so every role in it can read the per-cluster kubeconfigs mounted for the Kubernetes Manager tasks. A provider-written Fabric Manager role can therefore act as `cluster-admin` on each registered VM-hosting cluster even though its own tasks never need it. OSAC accepts that boundary for this release, as it already accepts that a role can read the credentials of every other selected manager; a deployment that will not extend it to a provider does not select that provider's Fabric Manager. An instance group that mounts the per-cluster kubeconfigs only for Kubernetes Manager tasks is possible later and is not part of this contract.
- An additional-role Kubernetes Manager writes into a namespace that the primary-role manager created (§4.1). It uses the same per-cluster credential, writes only objects and labels of its own, and never changes or removes another manager's objects, so each manager's delete tasks clean up exactly their own state.
- On a Subnet whose `vm_services.gateway` is `fabric`, the cluster checks only the source MAC of a VM interface, so a VM can send from another address of its own Subnet. Isolation between VirtualNetworks and between Subnets is unaffected: SecurityGroup egress rules still apply, and the Fabric Manager routes from the segment only packets whose source is inside the Subnet (§4.9).
- `tenant` is informational: managers use it to label backend objects, never to authorize. Isolation comes from VirtualNetwork and Subnet identity (§4.7). A CaaS worker's BMI and NetworkAttachment carry the owning Cluster's tenant, and attachment task input copies the NetworkAttachment annotation (see the CaaS design).
- Each VM-hosting cluster that hosts tenants is prepared and registered before anyone can assign a tenant to it, and that step provisions the access above: the OSAC namespace, the `osac-remote-access` service account and its `cluster-admin` binding, and the cluster's networking prerequisites on that cluster, and the `Hub` record whose credential the operator distributes to the networking instance group. It is installation work, not task work, and re-running it converges. The remote-cluster contract owns the mechanism, including the installer target and the `Hub` readiness probe ([OSAC-7305 design](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md)).
- Each manager design lists its installation prerequisites, per VM-hosting cluster, configured when that cluster is prepared, not by tasks. For `evpn`, the Cloud Infrastructure Admin configures on the cluster the prerequisites of every selected Kubernetes Manager ([CUDN EVPN design](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md), [OpenPERouter design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)), and agrees with the provider, per cluster and per selected Kubernetes Manager, on that manager's EVPN endpoints (§4.1): their AS, their BGP addresses, and their VTEP CIDR (`cudn_evpn`: the VTEP CIDR of its VTEP CR). They also agree on the fabric's BGP peers and AS, and the VNI range for OSAC (none for Netris, which allocates VNIs). Each cluster has its own AS and its own VTEP CIDR for each selected Kubernetes Manager; VTEP CIDRs must not overlap across clusters or across managers, because the fabric routes each one in the underlay. A cluster's AS and VTEP CIDRs are fixed when that cluster is prepared, not at OSAC installation; changing them means removing and re-preparing that cluster. The VNI range is deployment-wide and fixed at installation. A cluster's AS and VTEP CIDRs live only in its prerequisites (`cudn_evpn`: the FRRConfiguration and the VTEP CR; the additional-role Kubernetes Manager's EVPN endpoint configuration ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md))) and in the Fabric Manager's settings, which hold every registered cluster's values. OSAC keeps no copy, so it cannot detect a change or compare the two sides; the Cloud Infrastructure Admin and the provider compare them before that cluster serves tenants. The Fabric peers over EVPN with every EVPN endpoint of every selected Kubernetes Manager on every VM-hosting cluster, and routes each endpoint's VTEP CIDR in the underlay; this peering is installation work that the provider maintains per cluster and as nodes are added or removed, and tasks only add VRFs to it (§4.9). Registering a cluster later is the same provider work for that cluster: peering and settings for its nodes, done before that cluster can be ready. The Fabric Manager reads its side from its settings (§4.3).

### 4.13 Risks and drawbacks

| Risk or cost | Mitigation |
|---|---|
| A manager returns success without the behavior. | Result validation is separate from conformance; the Fabric Manager must pass the conformance tests (§4.11). |
| The Fabric's EVPN setup does not interoperate with OSAC's Kubernetes Manager. | The `evpn` schema stays provisional until lab-tested against a real EVPN fabric (§4.9); until then a later OSAC release may change the schema and duties in its contract and suite. The `vm` conformance profile runs both managers. Lab so far (Netris): same-Subnet L2 traffic, NAT egress and ExternalIP ingress work; inter-Subnet routed traffic is not yet verified, because of the route targets (§4.9). |
| Netris range DHCP cannot filter by MAC or reserve one address per MAC. | A documented §4.8 deviation, for bare-metal servers and VM interfaces alike: Netris serves the range to any client on the segment, the capacity check counts attachments, and on Subnets with Kubernetes VM DHCP the IPAM split keeps VM and bare-metal addresses apart. Netris does not declare `vm_dhcp`; additional interfaces are not supported on Netris deployments until a follow-up change to the [Netris design](/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md) that adds the capability `vm_dhcp`. |
| A Fabric Manager serves `gateway_ipv4` with another MAC than OVN-Kubernetes, so routed traffic can see two gateway MAC addresses. | The Fabric Manager uses OVN-Kubernetes' gateway MAC (recommended), or its design states the risk (§4.9). |
| The cluster-side pairing behind `openperouter_evpn` is not verified in a lab. | The duties under `vm_services: {gateway: fabric, dhcp: fabric}` stay provisional until the manager passes its lab gates ([OpenPERouter design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)); the contract keys state duties, not the mechanism, so another backend can serve the additional role without a contract change. |
| On a Subnet with `vm_services.gateway: fabric`, the cluster checks only the source MAC, so a VM can use another address of its own Subnet. | A documented limit: egress rules still apply, and the Fabric Manager routes only packets whose source is inside the Subnet (§4.9, §4.12). |
| A Fabric Manager whose DHCP cannot serve VM interfaces. | A Fabric Manager declares `vm_dhcp` only for behavior it provides (§4.10). Without it, its deployment still offers additional interfaces, on static Subnets only: fulfillment rejects a DHCP additional-role Subnet (§4.2). |
| A segment drops a static VM's traffic because it accepts only addresses its DHCP handed out (dynamic ARP inspection, IP source guard). | A static Subnet's segment enforces no such check (§4.10 `create_subnet`); the conformance static scenario fails when traffic does not pass. |
| A VM answers DHCP requests of other VMs on a Subnet with `vm_services.dhcp: fabric`. | The Kubernetes Manager may not be able to stop it, so the Fabric Manager SHOULD drop DHCP server replies from VM interfaces on the segment, for example with DHCP snooping (§4.10); the manager design states whether it does. |
| A guest without a DHCP client on an additional interface never gets an address. | VMaaS writes the guest's network configuration, which turns DHCP on for such an interface; a guest that ignores it shows no address for that interface and is not Ready until it has one (§4.10 `query_dhcp_lease`). On a static Subnet the status shows the address the tenant set, whether or not the guest applied it ([VMaaS](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)). |
| A cluster that runs both Kubernetes Managers has two EVPN endpoints per node for the provider to peer with. | Accepted: the endpoints and their VTEP CIDRs are agreed when the cluster is prepared (§4.12). |
| A task fails midway and leaves partial state. | Idempotent stable-ID tasks; readiness and finalizer gates hold until cleanup succeeds. |
| Every Fabric Manager must implement every task of the services the deployment enables, and SecurityGroup semantics. | Accepted: it keeps the tenant API identical across providers. |
| Workload create and delete depend on manager availability. | Accepted: the attachment gates keep traffic safe. |
| Restarts, races, and partial failures are not yet fully specified. | [Edge cases that need handling](#edge-cases-that-need-handling) lists each known case with its proposed handling; each becomes a rule when implemented. |

### 4.14 Standalone Kubernetes Manager profile

This section defines the manager-contract exception for the initial OSAC-7436 VMaaS profile. The management hub is the VM-hosting cluster; the profile does not add a remote-cluster target. Paired Fabric/Kubernetes deployments retain their current ownership and behavior. The profile has no additional-role VirtualNetworks, so every VM has one interface: a standalone NetworkClass that sets `additional_k8s_manager` is FAILED (§4.2).

**Registration and resolution.** A Kubernetes Manager registration may set `fabric_manager_required` to the ConfigMap string `"false"`; it defaults to `"true"`. A standalone NetworkClass omits `fabric_manager` and `network_type` and selects that registration. When a Fabric Manager is selected, normal `network_type` pairing remains required. Fulfillment validates the structural selection; the operator alone reads the registration and rejects a standalone NetworkClass unless its Kubernetes Manager declares `fabric_manager_required: "false"`. A registration may also set `egress_guard_required: "true"`, default `"false"`. This explicitly opts the profile into no-NAT guard behavior and is independent of standalone operation. The resolved value is stored in private `NetworkClass.status.egressGuardRequired`; the profile design defines the guard and its permissions. A standalone profile that does not require this guard leaves the property false.

In standalone mode, `status.networkManagers.kubernetes` is present and `status.networkManagers.fabric` is absent. The typed `network_type` value is empty and the serialized `status.networkType` field is omitted because the CRD uses `omitempty`; this means no Fabric/Kubernetes type is paired. OSAC adds no `network_type`, `network_segment`, or VNI launch key or result.

**Resource ownership.** VirtualNetwork, Subnet, SecurityGroup, NetworkAttachment, ExternalIPPool, ExternalIP, ExternalIPAttachment, and NATGateway carry only the selected Kubernetes Manager reference. The Kubernetes Manager runs their tasks through the generic `osac_job_vars` / `osac_result` / `osac_error` envelope and receives the common `cluster: {id: <VM-hosting cluster name>}` input from §4.5. For this profile, that cluster is the registered and prepared management hub; no remote-cluster target is added. The manager design documents the concrete network implementation, installation prerequisites, implementation limits, and permissions.

**Standalone ExternalIPPool tasks.** Kubernetes `create_external_ip_pool` / `delete_external_ip_pool` receive the same typed input as the Fabric pair: `resource`, an ExternalIPPool snapshot containing its single IPv4 CIDR. Create makes every eligible address available for allocation; delete releases the pool after no ExternalIP uses it. There is no typed result. The manager design identifies how addresses are exposed and returned on the provider network.

**Standalone ExternalIP tasks.** Kubernetes `create_external_ip` / `delete_external_ip` receive `resource` (ExternalIP snapshot) and `external_ip_pool` (pool snapshot), matching the Fabric task input. Create reserves one eligible address; a retry for the same ExternalIP API ID returns the same address through the existing `external_ip: {address: <canonical IPv4>}` typed result. OSAC validates and records it in `ExternalIP.status.address`. Delete releases it after dependency guards pass. Fulfillment enforces the existing single-consumer rule before either an ExternalIPAttachment or NATGateway task starts; the manager does not add a second consumer slot.

**Standalone ExternalIPAttachment tasks.** Kubernetes `attach_external_ip` / `detach_external_ip` receive `resource` (ExternalIPAttachment snapshot), `external_ip: {id, address}`, and `destination` as defined by the existing task contract. The standalone profile additionally supplies immutable `external_ip_protocol_ports` from NetworkClass: a non-empty list of TCP/UDP protocol-port pairs, defaulting to TCP/22 and not tenant or per-ExternalIP input. The manager exposes only those configured pairs; its design describes how it does so. This limitation applies only to standalone mode; paired Fabric task semantics remain all-protocol/all-port. The standalone hairpin path and source address are profile-specific and remain provisional pending OSAC-7436 qualification; do not infer the Fabric hairpin source rule. There is no typed attach result; detach removes all state owned by the attachment's stored input.

**Standalone NATGateway tasks.** Kubernetes `create_nat_gateway` / `delete_nat_gateway` receive the same typed input as the Fabric pair: `resource` (NATGateway), `virtual_network`, `external_ip: {id, address}`, and `nat_gateway_context`. Create provides outbound source NAT through the associated ExternalIP and allows no new inbound connections; it returns no typed result. It reports success only when the manager design's readiness criteria are met. Delete removes the translation before the ExternalIP is released. The manager design identifies the implementation and provider prerequisites.

**No-NAT behavior and status.** When `egress_guard_required` is true, OSAC must block all new VM-initiated flows outside the VirtualNetwork while no usable NATGateway egress path is assigned, including destinations otherwise allowed by SecurityGroups. Replies to permitted inbound ExternalIP connections remain governed by the existing inbound contract. If the NATGateway loses or changes its assigned egress node, its existing state becomes `PENDING` with an explanatory message while outbound connectivity is unavailable, and returns to `READY` after the safe path is restored. The OSAC-7436 profile design documents the guard mechanism and permissions; this contract does not prescribe a Kubernetes policy object or controller implementation. Its ability to prevent node-IP fallback during both empty-assignment and direct node-to-node transitions is a pre-merge spike gate.

**Conformance scope.** The provider conformance suite in §4.11 evaluates Fabric Managers and its current `vm` profile requires a paired `evpn` manager. It does not cover this standalone profile. OSAC-7436 owns the profile's implementation and target-cluster evidence; a Fabric Manager conformance report makes no claim about standalone support.

### Edge cases that need handling

Cases whose handling is already specified in the body, including the `cudn_evpn` owner lookup in §4.10, are normative and repeated here for reference. The remaining entries propose handling that is not normative yet. Each entry gives the case, why it matters, and the handling. Edge cases of the fulfillment service and status are in [Unified — Edge cases](/enhancements/OSAC-1433-unified-networking/design.md#edge-cases-that-need-handling); service-specific ones are in the [VMaaS](/enhancements/OSAC-1435-vmaas-networking/design.md#edge-cases-that-need-handling), [BMaaS](/enhancements/OSAC-1437-bmaas-networking/design.md#edge-cases-that-need-handling), and [CaaS](/enhancements/OSAC-1436-caas-networking/design.md#edge-cases-that-need-handling) designs.

#### Restarts and job tracking

| Case | Why it matters | Proposed handling |
|---|---|---|
| Two operator instances, or a reconcile from a stale cached CR, launch the same job. | Two jobs of one task would run. | Leader election: one operator instance acts at a time. OSAC writes the `Running` entry as a status update conditional on the CR's `resourceVersion` and launches only after it succeeds; on a conflict, or with a cached CR older than the entry or the deletionTimestamp, it rereads and launches nothing in that pass. |
| An entry is `Running` with an empty `jobID` (the launch call failed, or the operator restarted before writing `jobID`). | The job may or may not exist in AAP. | Resolve it by its AAP label: running → track it; ended → process its result; absent → look again 2 minutes after the failed call, or after this instance became leader (a launch call times out after 60 seconds). Still absent: launch it if launch is still allowed, else set it `Cancelled`; a delete also cancels, by that label, a job AAP creates later. |
| Several AAP jobs carry one label (AAP created a job more than 2 minutes after a failed launch call). | Two jobs could change the backend. | Track the lowest job ID, cancel the others in AAP, and ignore their results; idempotent tasks make a late or orphaned run harmless. OSAC never compares AAP times with hub times. |
| A cancelled physical AAP job ends while its provider request is still being processed. | The request may complete after a later serialized job and overwrite a shared object such as the Netris V-Net port list. | AAP-terminal serialization does not fence remote requests. Record this as a known provider limitation; revision/ETag fencing is possible later hardening, not a current requirement or conformance test. |
| AAP purges old job records. | The empty-`jobID` lookup above finds nothing for a purged job. | Accepted limit: the entry is resolved as absent. The installer documentation recommends keeping AAP job records at least as long as networking resources live. |
| AAP lost the job record (not found for the job ID). | OSAC cannot read the result. | Treat it as a retryable failure; with a delete pending, start the delete once it is marked failed. Any other AAP error is a failed read, retried with no state change. |
| AAP never starts a job (`new`, `pending`, or `waiting`). | The 60-minute timeout covers only running time, so the resource would wait forever. | 30 minutes after launch, counted on the hub from the launch call or from when this instance became leader, cancel it in AAP. Once it ended, treat it like `error` (backoff, not `Cancelled`), with the entry message 'AAP did not start the job within 30 minutes'. |
| An administrator cancels a job in AAP, with no delete pending. | The create would stop with no owner action. | AAP `canceled` is retryable unless the resource or its target has a deletionTimestamp. A create, apply, attach, or `query_dhcp_lease` whose latest entry is `Cancelled` and that nothing deletes is launched again at once as the next attempt. |
| A job ended, but a delete arrives before OSAC processed its result. | OSAC could act on a result for a resource being deleted. | When OSAC first sees the deletionTimestamp, it treats every unprocessed job like a running one: `Cancelled` once AAP reports it ended, whatever its AAP status, and its result ignored. |
| The operator restarts during a retry wait. | The next retry time in the message is stale. | The wait restarts, and OSAC rewrites the next retry time in the message. |
| The operator restarts while a Subnet task holds the VirtualNetwork's slot. | A second Subnet task of the VirtualNetwork could start. | A `Running` entry for a Subnet task, even with an empty `jobID`, holds the slot; a `Retrying` entry, also one whose VNI waits for a delete (§4.9), does not. OSAC applies the per-VirtualNetwork rule under one operator lock per VirtualNetwork, reads Subnet CRs from the API server, and holds the lock until its status write succeeds. |
| A check reads a stale informer cache. | It could accept a conflict or a missing object. | Read from the API server: Subnet CRs under the locks above, VirtualNetwork and Subnet CRs in VNI acceptance, `cudn_evpn`'s owner Subnet, and the namespace and the network named in `vm_attachment.network` in the `vm_attachment` acceptance check. |

#### Updates while a job runs

| Case | Why it matters | Proposed handling |
|---|---|---|
| `apply_network_attachment` binds while `create_security_group` updates the group's rules. | The interface could keep the old rules. | The manager makes both converge to the newest rules without a lock, for example by binding the interface to the group's one policy object, which every `create_security_group` run replaces atomically, or by failing with `retryable: true` on a conflict. |
| The NATGateway, its VirtualNetwork, or its ExternalIP changes, or stops being Ready and allocated, while `create_nat_gateway` runs. | The translation could belong to an address or CIDR the resources no longer have. | OSAC rejects the result as final (§4.6), re-reading the three resources from the API server. The owner deletes the NATGateway, and `delete_nat_gateway` removes what the job created. |

#### Network segment acceptance

| Case | Why it matters | Proposed handling |
|---|---|---|
| Two Fabric create results (`create_virtual_network` or `create_subnet`) with one VNI are processed at once. | Both could pass the uniqueness check. | Accept L3 and L2 VNIs one at a time under one operator-wide lock, reading VirtualNetwork and Subnet CRs from the API server. |

#### Registration and image

| Case | Why it matters | Proposed handling |
|---|---|---|
| A wrong but well-formed `ansible_role`. | It passes resolution (§4.2) and then fails every task, deletes included. | Roll out an image that has a role at the recorded name (it may wrap the right role), so retries succeed, then [replace the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass) if wanted. |
| Registrations change while the operator is down. | A FAILED NetworkClass would never resolve. | At operator start, resolve every NetworkClass that is not READY, never a READY one. A ConfigMap that gains or loses a manager-type label counts as a registration added or removed; any other ConfigMap update triggers nothing. |
| A selected registration is deleted and recreated with different capabilities while its NetworkClass is READY. | Recorded capability status can disagree with the manager, including falsely reporting physical SecurityGroup enforcement. | The supported procedure is dependency-ordered NetworkClass replacement (§4.2), not live capability replacement. ConfigMap immutability alone does not prevent a delete/recreate bypass. Admission that rejects such a replacement while a READY class selects the registration is an implementation gap; the current no-re-resolution rule is not that guard and must not be described as one. |
| A deployment wants additional interfaces after its NetworkClass is READY. | `additional_k8s_manager` is immutable (§4.1), and DHCP additional-role Subnets need the capability `vm_dhcp` in the Fabric registration. | [Replace the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass), with the changed registration installed before the new class resolves. Adding, removing, or changing `additional_k8s_manager` this way deletes every workload, networking resource, and Tenant first; a resource keeps its recorded managers and VM services for its life. |

#### Additional interfaces

| Case | Why it matters | Proposed handling |
|---|---|---|
| The primary interface's Kubernetes apply fails as final while the VM's additional attachments wait for `vm_namespace`. | Their applies could wait forever. | No job of an additional attachment starts and no VM is created; the workload reports the failed attachment. On delete, an attachment with no started job gets no delete task (§4.7 Finalizers). |
| A VM is deleted after an additional interface's Fabric apply and before the VM was created. | The fabric keeps an address for a MAC that never asked. | The normal delete order: the Fabric delete releases the MAC's address, then the Kubernetes delete runs. No `query_dhcp_lease` starts for a workload with a deletionTimestamp (§4.7). |
| Two attachment tasks of an additional-role manager change one object of a namespace at once (interfaces of two VMs on one Subnet). | One write could undo the other. | The manager writes with a precondition on the object's version and retries on a conflict, or fails with `retryable: true` (§4.7 Concurrency). |
| A Kubernetes result names a `network` that the VM-hosting cluster does not have. | VMaaS would create a VM that cannot start. | The manager returns only after the network named in `vm_attachment.network` exists; OSAC checks it against the API server, not a cache, and rejects the result when it is absent (§4.10). |

#### Kubernetes Manager hub network

| Case | Why it matters | Proposed handling |
|---|---|---|
| A Subnet's `create_subnet` runs while the owner Subnet is being deleted. | It could finish as unsupported instead of waiting to claim a new network. | Fail `retryable: true` while the owner is being deleted, including while its CUDN is terminating. Once deletion finishes, the next successful create claim owns a new network; another create may win first. The owner exists while its Subnet CR exists, also while being deleted. This rule does not automatically rerun an already successful sibling. The direct owner-Subnet read and orphan refusal are required by §4.10 and the [CUDN design](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md#osac-aap-cudn_evpn-k8s-manager-role); an absent owner with a surviving CUDN is final and never adopted. The versioned implementation note in §4.10 records the missing owner-CR check, including retry before CUDN termination; that gap does not relax this requirement. |

## 5. Interface Changes

| ID | Change | Requirements |
|---|---|---|
| IC-1 | Registration ConfigMaps, network types, capabilities (including the Fabric capability `vm_dhcp`), Kubernetes `fabric_manager_required`, `egress_guard_required`, `interface_roles`, `vm_gateway`, and `vm_dhcp` properties, the selection of a Kubernetes Manager per interface role (`additional_k8s_manager`), derived guard status, the omitted standalone network-type field, and their validation (§4.1, §4.2, §4.9, §4.14). | FR-4, FR-7, FR-15 |
| IC-2 | One generic playbook includes the registered `ansible_role` with `tasks_from: <task>`; settings and credentials come from the networking instance group's ConfigMap and Secret (§4.3). | FR-2, FR-8 |
| IC-3 | Fixed task set per manager type; standalone mode adds Kubernetes ExternalIPPool, ExternalIP, ExternalIPAttachment, and NATGateway tasks without routing them through a Fabric Manager (§4.10, §4.14). | FR-1, FR-2, FR-4 |
| IC-4 | `osac_job_vars` input with snapshots, `ipam`, `vm_services`, and standalone `external_ip_protocol_ports`; `osac_result` and `osac_error`; ordering and retries; the attachment identity (`target.id`, `network_attachment.subnet`) and the job label of an additional interface (§4.5–§4.8, §4.14). | FR-6, FR-10, FR-12, FR-15 |
| IC-5 | Fabric `network_type` input, `l3_vni` VirtualNetwork result (in the stored `virtual_network` snapshot as `status.l3Vni`), and `network_segment` Subnet result; standalone mode has no paired type, VNI, or segment (§4.9, §4.14). | FR-5 |
| IC-6 | `vm_attachment` result, with the optional `network`; the additional-interface attachment input (`interface.name`, `interface.mac_address`, `vm_namespace`); SecurityGroup tasks, binding by `security_group_ids`, policy before traffic (§4.10). | FR-12, FR-13, FR-14, FR-15 |
| IC-7 | Versioned conformance suite, with the selector `vmaas_additional` and the profile `vm_additional` (§4.11). | FR-9, FR-11, FR-15 |
| IC-8 | Fabric DHCP for VM interfaces: the folded address layout, the DHCP and gateway duties under `vm_services`, the overlay `apply_network_attachment` with `interface.mac_address`, and `query_dhcp_lease` for a ComputeInstance target; static Subnets: `vm_services.dhcp: none`, the static layout, and the overlay apply with `interface.ipv4_address` (§4.8–§4.10). | FR-12, FR-15 |

## 6. Alternatives Considered

| Alternative | Why rejected |
|---|---|
| Managers call each other directly. | Couples implementations and credentials; bypasses OSAC ordering, retries, and result checks. |
| Fabric and Kubernetes jobs run independently. | No guarantee that the consumer runs after the producer or that delete runs in reverse. |
| Managers exchange provider values through a ConfigMap OSAC never reads. | OSAC writes every consumer, so typed values it validates and shows in status are simpler. |
| Provider-written Kubernetes Managers. | Providers differ in their fabric, not in the cluster's Kubernetes networking; OSAC owns that networking. |
| A `network_type` field on the NetworkClass. | The type follows from the registrations; deployments without VMs need no type. |
| The Fabric Manager chooses and publishes its own address range. | The bare-metal/VM split is deployment policy; a Fabric choice depends on the Kubernetes Manager and can starve VMs. |
| Return raw KubeVirt `networks` and `interfaces`. | OSAC would validate arbitrary VM spec, and managers would need KubeVirt knowledge. |
| Create the VM and let the Kubernetes Manager patch it. | The manager would edit a resource it does not own, and the VM would need a separate gate before use. |
| One attachment template per Subnet instead of per attachment. | Cannot carry per-VM needs (SDN ports, address reservations, per-VM policy). |
| A `primary` flag on the attachment, with VirtualNetworks that have no interface role. | A network built for a VM's primary interface cannot also be attached as an additional one on the cluster side, so the choice must be made when the network is created, not when a VM attaches. |
| Admin-defined network profiles on the NetworkClass, each with its own manager (like a StorageClass). | More machinery than one backend per interface role needs; the role field can gain a profile next to it later. |
| A new network type (for example `vlan`) for additional interfaces. | The wire handoff is still EVPN; a second type would make every Fabric Manager manage VLANs. |
| An OSAC-managed management network attached to every VM automatically. | A management network is a purpose, not a platform concept; a provider builds it from an additional-role VirtualNetwork. |
| Tell the Fabric Manager the interface role. | It would tie provider code to OSAC's roles; `vm_services` states the duties instead. |
| Send each group's complete rules with every attachment, with no SecurityGroup task. | A rule update would rerun every attachment that selects the group; with one policy object per group it reruns one task per manager, and bound interfaces follow. |
| Workload tests that need a dedicated lab (no other Tenants or pools) and restate the registration in their config. | Providers rarely have a spare lab, and restated fields drift. Profiles with explicit ExternalIPs from the suite's own pool run in a shared lab and read the hub, as Gateway API conformance profiles and `csi-sanity` do. |

## 7. Observability and Monitoring

- NetworkClass `status.state` and `status.message` report resolution failures (§4.2).
- Hub resource and NetworkAttachment conditions and status report task failures, rejected results, the `osac_error` diagnostic, and retry state; the tenant API carries only the fixed message selected by reason ([Unified status](/enhancements/OSAC-1433-unified-networking/design.md#status)).
- Diagnostics include manager name and type, task, owner API ID, and AAP job ID, never credentials.
- The conformance report keeps pass, fail, or skip per test and per profile.

## 8. Impact and Compatibility

The VNI handoff adds no tenant-facing fields: `VirtualNetwork.status.l3Vni` and `Subnet.status.networkSegment` are hub CR status only. The optional Kubernetes `create_subnet` eligibility results populate the existing output-only private/public Subnet API fields, with presence, compatibility defaults, and CLI rendering defined in [Unified — Compute eligibility](/enhancements/OSAC-1433-unified-networking/design.md#compute-eligibility). They do not add an admission gate or expose raw job diagnostics in public status messages. A ComputeInstance has up to eight NetworkAttachments, one for its primary interface and up to seven for additional interfaces; a BareMetalInstance, also as a Cluster worker, keeps one. A workload attaches at most once to a Subnet, so (`target.id`, `network_attachment.subnet`) is the stable per-attachment identity across create, lookup, status, retry, and delete (§4.7); `resource.id` stays `target.id`, so a manager that keyed an attachment's backend objects by `target.id` alone now keys them by both. `vm_services` is a new input key on every VirtualNetwork, Subnet, and NetworkAttachment task with a Kubernetes Manager; its value on every primary-role VirtualNetwork, `{gateway: kubernetes, dhcp: kubernetes, default_route: true}`, is the behavior this contract had before the key, so a Fabric Manager in a deployment without an `additional_k8s_manager` has nothing else to change and never gets another value. Unified lists the fields removed in this release ([Upgrade and Downgrade Strategy](/enhancements/OSAC-1433-unified-networking/design.md#upgrade-and-downgrade-strategy)).

**Installation order:**
1. Install the generic AAP job templates and an execution environment built on OSAC's image with the provider's Fabric collection.
2. Configure the ConfigMap and Secret `network-fulfillment-ig` with the settings of the selected managers.
3. Prepare and register each VM-hosting cluster that hosts tenants, which creates the `osac-remote-access` binding and the `Hub` record the per-cluster credential comes from, and configure on it the prerequisites of every Kubernetes Manager the deployment selects, `cudn_evpn` and, for additional interfaces, `openperouter_evpn` (§4.12).
4. Create the Fabric Manager's registration ConfigMap, unless the Fabric Manager is one OSAC ships (Netris): the installer then creates its registration. A deployment that selects `openperouter_evpn` and wants DHCP additional-role Subnets needs the capability `vm_dhcp` in that registration; without it, its additional-role Subnets are static (§4.2). The installer creates the NetworkClass from Helm values and the registrations of OSAC's Kubernetes Managers and shipped Fabric Managers; these may exist in any order (§4.2).
5. Networking creates are admitted once the NetworkClass is READY ([Unified — Creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates)).

Upgrading an existing installation is not supported ([Unified — Upgrade and Downgrade Strategy](/enhancements/OSAC-1433-unified-networking/design.md#upgrade-and-downgrade-strategy)). The §4.9 handoff applies only to fresh installations: a VirtualNetwork created before it has no `status.l3Vni`, so its new Subnets stay `Progressing` with the message "waiting for the VirtualNetwork's l3_vni". Recreate such a VirtualNetwork.

---

## Provenance

Authored: draft @ design 0.15.0 - cd88680, workspace main @ 74219998b
Final: revise @ design 0.15.0 - 922de34, workspace main @ 032e75ead

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"922de34","source_repo":"032e75ead","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","respond","respond","respond","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
