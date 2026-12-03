---
title: openperouter-evpn-k8s-manager-networking
authors:
  - dmanor@redhat.com
creation-date: 2026-12-02
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-6121
prd:
  - "prd.md"
see-also:
  - "/enhancements/OSAC-1433-network-manager-integration-contract-networking"
  - "/enhancements/OSAC-1433-unified-networking"
  - "/enhancements/OSAC-1435-vmaas-networking"
  - "/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking"
  - "/enhancements/OSAC-2434-netris-fabric-manager-networking"
  - "/enhancements/OSAC-7305-remote-vm-cluster-networking"
replaces:
  - "N/A"
superseded-by:
  - "N/A"
---

# OpenPERouter EVPN Kubernetes Manager: Additional VM Interfaces on the EVPN Fabric

## Summary

This design adds the Kubernetes Manager `openperouter_evpn`, which builds additional-role VirtualNetworks on a VM-hosting cluster: each Subnet becomes an OVN-Kubernetes Localnet ClusterUserDefinedNetwork (role Secondary) whose uplink is the Subnet's own OVS bridge on each node, which OpenPERouter creates and connects to the Subnet's EVPN L2 VNI. OVN-Kubernetes switches, checks the source MAC and enforces SecurityGroups with MultiNetworkPolicy; OpenPERouter carries the segment to the fabric; the fabric serves the gateway, and DHCP on Subnets that assign addresses by DHCP. On a static Subnet the tenant sets each interface's address and VMaaS writes it into the guest. See [PRD](prd.md) for detailed requirements.

This is the manager design that [contract §4.1](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#41-manager-types) requires for `openperouter_evpn`: its registration, network type, task behavior, documented no-ops, implementation limits, installation prerequisites, EVPN endpoint, and the permissions its jobs need. The tenant API for interface roles is [Unified Networking's](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork); how a VM gets its interfaces is [VMaaS Networking's](/enhancements/OSAC-1435-vmaas-networking/design.md#create); the task inputs, results and Fabric duties are the [contract's](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md). This design restates them only where it uses them.

The manager is provisional until the lab gates in [Provisional until lab-verified](#provisional-until-lab-verified) pass.

## Motivation

A VM pod has one primary network, and OVN-Kubernetes supports EVPN only on primary user-defined networks. [`cudn_evpn`](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md) therefore builds a VM's primary interface and cannot give the same VM a second interface on another EVPN segment. An additional interface needs a second path from the VM to the fabric that still ends in the contract's `evpn` segment, so that the Fabric Manager sees one more Subnet and nothing new.

OpenPERouter is that path. It is a provider-edge router in its own network namespace on each node, with its own FRR, BGP sessions and VTEP, and it exposes each L2 VNI to the host. OVN-Kubernetes can attach a further VM interface to a host bridge (a Localnet network, which has OVN-Kubernetes' Secondary role) and enforce policy on it. Pairing the two gives a VM interface on an EVPN segment with per-VM policy, without waiting for EVPN on OVN-Kubernetes secondary networks.

The cluster side of this path has no router and no DHCP server, so the fabric serves both. The contract states that as VM services, `{gateway: fabric, dhcp: fabric, default_route: false}` ([contract §4.5](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#45-task-input)); this manager's registration declares it. A static Subnet needs no DHCP at all: its VM services are `{gateway: fabric, dhcp: none, default_route: false}`, the tenant sets each interface's address, and VMaaS writes it into the guest ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)).

### Goals

- Implement the same eight Kubernetes Manager task files as every Kubernetes Manager, with network type `evpn`, so any Fabric Manager that declares `evpn` pairs with it unchanged: with the capability `vm_dhcp` for DHCP and static Subnets, without it for static Subnets only.
- Keep all manager state on the VM-hosting cluster. No task reads or writes the hub.
- One network per Subnet, created by the Subnet's own task: its `L2VNI` with its own OVS bridge, the bridge mapping of that bridge, and the network.
- SecurityGroup policy is in place on an interface before the interface can carry traffic.
- Share the VM's namespace with the primary-role manager without touching its objects: write only owner-labelled objects, remove them in this manager's delete tasks.
- Every task is idempotent by API ID and safe to stop at any point.
- Everything a task cannot create (OpenPERouter underlay, NMState, cluster network settings) is a per-cluster prerequisite, prepared once, and a missing one is a retryable failure that names it.

### Non-Goals

- Interface role `primary`. `cudn_evpn` serves it.
- A gateway, DHCP, NAT or ExternalIP on the cluster side.
- ICMP-only SecurityGroup rules. The manager does not declare `security_group_icmp`.
- Checking the source IP address of an additional interface on the cluster side.
- Additional interfaces for BareMetalInstances and Clusters, and adding or removing an interface on an existing VM.
- IPv6 and dual-stack.
- Installing OpenPERouter or the NMState operator, and automating the fabric side of the peering.

## Proposal

**Mechanism.** Each additional-role Subnet has its own OVS bridge on every VM-capable node. OpenPERouter creates the bridge for the Subnet's `L2VNI` and connects it to the L2 VNI; a bridge mapping, written through NMState, names the bridge as the uplink of the Subnet's Localnet network, and OVN-Kubernetes attaches VM interfaces through it. No VLAN tags are used.

```
VM additional interface
  │
OVN switch (br-int)          MAC check and SecurityGroup policy (MultiNetworkPolicy)
  │  localnet uplink, physical network osac-sn-<Subnet ID>
Subnet's OVS bridge          br-hs-<VNI>, created by OpenPERouter for the Subnet's L2VNI; bridge mapping by NMState
  │  veth
OpenPERouter namespace       bridge ⇄ L2 VNI, VXLAN, BGP EVPN, its own VTEP
  │  its own NIC or VF
leaf switch
```

**Resource mapping.**

| OSAC resource | Fabric Manager ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#49-network-types-and-the-network-segment)) | `openperouter_evpn` on the VM-hosting cluster |
|---|---|---|
| Additional-role VirtualNetwork | Routing domain with its IP-VRF | Nothing (documented no-op) |
| Subnet | Segment with its MAC-VRF (`l2_vni`), the gateway, DHCP for VM interfaces (not on a static Subnet) | OpenPERouter `L2VNI` with its OVS bridge, bridge mapping policy, Localnet ClusterUserDefinedNetwork |
| SecurityGroup | Policy object, or a documented no-op | Rules ConfigMap; one MultiNetworkPolicy copy per VM namespace, created at bind |
| NetworkAttachment of an additional interface | DHCP for the interface's MAC from the Subnet's range, as for a bare-metal port; the SecurityGroup bind (on a static Subnet only the bind, no DHCP) | Baseline deny, SecurityGroup binding, namespace label that exposes the network |

- **One network per Subnet.** Every additional-role Subnet has its own network and supports VMs; there is no owner-Subnet limit. Several Subnets of one VirtualNetwork are separate L2 segments that the fabric routes between.
- **No namespace of its own.** A VM lives in the namespace of its primary interface. The manager makes the Subnet's network attachable there by name and returns that name.
- **Nothing on the cluster knows the Subnet's addresses.** The network has no IPAM, the `L2VNI` has no gateway and no routing domain, so `ipam` and `virtual_network.status.l3Vni` are unused.

**Components changed.**

- **osac-aap:** new role `osac.templates.openperouter_evpn` ([role](#osac-aap-openperouter_evpn-role)).
- **osac-installer:** registration ConfigMap rendered by the hub chart when `global.networking.additionalK8sManager` is `openperouter_evpn` ([registration](#osac-installer-registration)); on the cluster where the installer runs (the hub, when it hosts VMs), the per-cluster prerequisites rendered by the chart `osac-infra` from `evpn.additionalInterfaces`, as it renders `evpn.*` ([prerequisites](#per-cluster-prerequisites)).
- **osac-operator:** the readiness probe of a VM-hosting cluster (`TenantNetworkingReady`) also checks this design's prerequisites when the deployment selects the manager ([OSAC-7305 — Readiness](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#416-readiness)).
- **fulfillment-service and the rest of osac-operator:** nothing specific to this manager. Choosing the Kubernetes Manager by interface role, `vm_services`, the folded address layout, the two NetworkAttachment flows and the `vm_attachment.network` check are defined by the contract, Unified and VMaaS for any additional-role manager.

### Workflow Description

**Actors:** Cloud Infrastructure Admin (prepares each VM-hosting cluster and selects the manager), Tenant Admin (creates the VirtualNetwork, Subnets and SecurityGroups), Tenant User (creates VMs).

**Starting state:**

- The deployment's NetworkClass has `fabric_manager`, `k8s_manager: cudn_evpn` and `additional_k8s_manager: openperouter_evpn`, and is READY. The Fabric Manager declares the network type `evpn`, and the capability `vm_dhcp` for DHCP Subnets; without it the tenant creates static Subnets only.
- Every VM-hosting cluster has the [per-cluster prerequisites](#per-cluster-prerequisites), and the provider's fabric peers with the manager's [EVPN endpoint](#evpn-endpoint) on each VM-capable node.

**Subnet create.** A Tenant Admin creates a Subnet in an additional-role VirtualNetwork through the fulfillment API.

```mermaid
sequenceDiagram
    participant TA as Tenant Admin
    participant API as fulfillment-service
    participant SC as Subnet controller
    participant FM as Fabric Manager job
    participant KM as openperouter_evpn job
    participant OPR as OpenPERouter
    participant NMS as NMState
    participant OVN as OVN-Kubernetes

    TA->>API: Create Subnet in an additional-role VirtualNetwork
    API-->>TA: Created, PENDING
    SC->>SC: Lay out the Subnet with the overlay and LB VIP shares folded into fabric
    SC->>FM: create_subnet with ipam and vm_services gateway fabric, dhcp fabric (static: none)
    FM->>FM: Segment, MAC-VRF, gateway, DHCP for VM interfaces (static: no DHCP)
    FM-->>SC: network_segment type evpn, l2_vni
    SC->>SC: Check VNI uniqueness, record status.networkSegment
    SC->>KM: create_subnet with network_segment, vm_services, cluster
    KM->>KM: Check the cluster prerequisites
    KM->>OPR: Create L2VNI osac-sn-ID with the VNI, route target 0:VNI, managed OVS bridge br-hs-VNI
    KM->>NMS: Create NodeNetworkConfigurationPolicy osac-sn-ID, bridge mapping osac-sn-ID to br-hs-VNI
    KM->>OVN: Create ClusterUserDefinedNetwork osac-sn-ID, Localnet, physical network osac-sn-ID
    OVN-->>KM: NetworkCreated is True
    NMS-->>KM: Policy Available on every VM-capable node
    OPR-->>KM: No node reports the L2VNI as failed
    KM-->>SC: compute_instance_supported true
    SC-->>TA: Subnet READY
```

The Fabric task runs first because the Kubernetes task needs the L2 VNI ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)). On a Subnet whose VM DHCP is the fabric's, OSAC lays the Subnet out with no overlay and no LB VIP range, so the Fabric DHCP scope is the whole Subnet and covers the VM interfaces; a static Subnet is laid out with the whole Subnet in the overlay range and an empty fabric range, so the fabric runs no DHCP there ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)). The Kubernetes task tells OpenPERouter to create an OVS bridge for the VNI on every VM-capable node, maps that bridge as the uplink of a physical network named after the Subnet, and creates the network that puts VM interfaces on it. At this point no namespace is selected, so the network exists and nothing is attached to it. The Subnet is Ready when both tasks succeeded.

**VM attachment.** A Tenant User creates a VM with one additional attachment (Subnet S, SecurityGroup G); fulfillment adds the tenant's default primary attachment ([VMaaS — Create](/enhancements/OSAC-1435-vmaas-networking/design.md#create)).

```mermaid
sequenceDiagram
    participant TU as Tenant User
    participant API as fulfillment-service
    participant CI as ComputeInstance controller
    participant NC as Networking controller
    participant CE as cudn_evpn job
    participant KM as openperouter_evpn job
    participant FM as Fabric Manager job
    participant OVN as OVN-Kubernetes
    participant VM as KubeVirt VM

    TU->>API: Create VM with an attachment on Subnet S, SecurityGroup G
    API->>API: Resolve, validate, add the default primary attachment
    CI->>NC: NetworkAttachments for the primary interface and for net1
    NC->>CE: apply_network_attachment for the primary interface
    CE-->>NC: vm_attachment namespace osac-vn-P
    NC->>KM: apply_network_attachment for net1 with vm_namespace osac-vn-P
    KM->>OVN: Ensure the baseline deny for S and list the VM in it
    KM->>OVN: Ensure the copy of G from its rules ConfigMap and add the VM
    KM->>OVN: Label the namespace for S
    OVN-->>KM: NetworkAttachmentDefinition osac-sn-S exists in osac-vn-P
    KM-->>NC: vm_attachment namespace osac-vn-P, network osac-sn-S
    NC->>FM: apply_network_attachment for net1 with its MAC address
    FM-->>NC: Range has room, DHCP serves the MAC
    NC-->>CI: Both attachments prepared
    CI->>VM: Create the VM, net1 on osac-sn-S with the MAC
    VM->>FM: Guest DHCP on net1, through OVN-Kubernetes and OpenPERouter
    NC->>FM: query_dhcp_lease by MAC once the VM runs
    FM-->>NC: dhcp_lease
    CI-->>TU: Address of net1 in the VM status
```

The primary interface's Kubernetes apply runs first, because its result names the namespace the VM will run in and the additional interface needs it as `vm_namespace`. `openperouter_evpn` then prepares that namespace for Subnet S in a fixed order: the baseline deny for S, the SecurityGroup copies with the VM as a member, and only then the namespace label that makes OVN-Kubernetes create the NetworkAttachmentDefinition. The network is therefore never attachable in a namespace that lacks its policy. The Fabric apply checks that the Subnet's range has room and makes its DHCP serve the interface's MAC before the VM exists, as for a bare-metal port, so the NetworkAttachment is Ready before the VM is created. The VM gets its address from Fabric DHCP after boot; OSAC learns it through `query_dhcp_lease`, and the VM becomes Ready only once that lease is recorded ([VMaaS — Network status](/enhancements/OSAC-1435-vmaas-networking/design.md#network-status-and-address-discovery)). On a static Subnet the Fabric apply gets the tenant's address with the MAC and runs no range check, VMaaS writes the address into the guest ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)), and no lease is queried; this manager's part is the same.

**Delete.** VMaaS deletes the VM, then each NetworkAttachment: Fabric delete, then Kubernetes delete. `delete_network_attachment` removes the VM from its SecurityGroup copies and, when it was the last VM of the namespace on the Subnet, removes the namespace label and then the baseline deny. A Subnet delete runs Kubernetes `delete_subnet` (network, bridge mapping policy, `L2VNI`, in that order) and then Fabric `delete_subnet`. [Deletion order](#deletion-order) has the details.

**Error paths.**

- **Missing prerequisite on the cluster:** the task fails `retryable: true` with a message naming it; the resource stays PENDING and recovers when the Cloud Infrastructure Admin adds it.
- **A name is taken by an object without this manager's owner labels:** final failure; nothing is adopted or overwritten.
- **An ICMP rule reaches the manager:** `create_security_group` fails `retryable: false`. The API rejects such rules while this manager is selected, so this is a safety net.
- [Failure Handling and Recovery](#failure-handling-and-recovery) lists every case.

### API Extensions

This design adds no gRPC service, CRD, webhook or finalizer. It adds one manager behind existing interfaces. The interface changes, referenced by the [test plan](testplan.md):

- **IC-1 Registration.** ConfigMap `osac-network-k8s-manager-openperouter-evpn` in the OSAC namespace of the hub, rendered by the installer when `global.networking.additionalK8sManager: openperouter_evpn`.
- **IC-2 Cluster preparation.** The per-cluster prerequisite objects on each VM-hosting cluster: rendered by the chart `osac-infra` from the values `evpn.additionalInterfaces.*` on the cluster where the installer runs, and applied from the same reference manifests, with the same values, on every other VM-hosting cluster.
- **IC-3 Subnet tasks.** `create_subnet` and `delete_subnet` of `osac.templates.openperouter_evpn`: the `L2VNI`, the bridge mapping policy and the ClusterUserDefinedNetwork.
- **IC-4 SecurityGroup tasks.** `create_security_group` and `delete_security_group`: the rules ConfigMap and the MultiNetworkPolicy copies.
- **IC-5 NetworkAttachment tasks.** `apply_network_attachment` and `delete_network_attachment`: the baseline deny, the binding, the namespace label, and the result `vm_attachment: {namespace, network}`.
- **IC-6 EVPN endpoint.** OpenPERouter on every VM-capable node as a second EVPN endpoint of the cluster that the provider's fabric peers with.

**External APIs used (not owned by OSAC):**

- `L2VNI`, `Underlay`, `RouterNodeConfigurationStatus` (`network.openperouter.io/v1alpha1`, OpenPERouter). The role creates and deletes only `L2VNI`.
- `ClusterUserDefinedNetwork` (`k8s.ovn.org/v1`, OVN-Kubernetes), created by the role; `NetworkAttachmentDefinition` (`k8s.cni.cncf.io/v1`), created by OVN-Kubernetes in each selected namespace.
- `MultiNetworkPolicy` (`k8s.cni.cncf.io/v1beta1`), created by the role.
- `NodeNetworkConfigurationPolicy` (`nmstate.io/v1`), created by the role, one per Subnet, holding only that Subnet's bridge mapping; `Network` (`operator.openshift.io/v1`), read by the role.

**Behavior of resources owned by others.** The role labels a namespace that `cudn_evpn` created and creates MultiNetworkPolicies in it ([Namespace sharing](#namespace-sharing-with-the-primary-role-manager)). It changes nothing else of that namespace.

## UX Alignment

N/A: this design changes no tenant-facing resource and no field of one. The interface-role control, the additional-interface rows and the per-interface addresses in the console belong to the Unified and VMaaS UI designs.

### Implementation Details/Notes/Constraints

#### osac-installer: registration

The hub chart renders the registration when `global.networking.additionalK8sManager` is `openperouter_evpn`. The value accepts only `openperouter_evpn` or empty in this release (an enum in `values.schema.json`). The installer rejects it unless `global.networking.k8sManager` is set and VMaaS is enabled; with `provisioningEnabled: false` a non-empty value fails the rollout with the message `additionalK8sManager needs provider networking enabled`; and when the hub hosts VMs and the value is set, `evpn.additionalInterfaces.enabled` must be true on the hub ([Unified — NetworkClass](/enhancements/OSAC-1433-unified-networking/design.md#networkclass)). The template is `osac-installer/charts/osac/templates/networking/openperouter-evpn-registration.yaml`.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: osac-network-k8s-manager-openperouter-evpn
  namespace: <OSAC namespace>   # the OSAC operator's namespace
  labels:
    osac.openshift.io/network-k8s-manager: "true"
immutable: true
data:
  name: openperouter_evpn
  ansible_role: osac.templates.openperouter_evpn
  network_type: evpn
  interface_roles: additional
  vm_gateway: fabric
  vm_dhcp: fabric
  # No `capabilities` key: the manager does not declare security_group_icmp
  # (a MultiNetworkPolicy cannot match ICMP).
```

- `interface_roles: additional`: the NetworkClass may select it only as `additional_k8s_manager`. Selecting it as `k8s_manager` fails the NetworkClass.
- `vm_gateway: fabric` and `vm_dhcp: fabric`: OSAC passes `vm_services: {gateway: fabric, dhcp: fabric, default_route: false}` to every Fabric and Kubernetes task of this manager's VirtualNetworks, Subnets and NetworkAttachments, except that a static Subnet and its NetworkAttachments get `dhcp: none`. A Fabric Manager that does not declare the capability `vm_dhcp` still pairs with this manager; fulfillment then accepts only static additional-role Subnets ([contract §4.2](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#42-registration-and-capabilities)).
- No capability: with this manager selected the NetworkClass has `status.security_group_icmp` false, as it already has with `cudn_evpn`, and the API rejects ICMP rules.
- The role is in OSAC's base execution environment image; no image change is needed to select it.

**Environment variables** ([contract §4.3](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#43-invocation-settings-and-secrets)). None: the manager reads no setting and no secret from `network-fulfillment-ig`. Everything that differs between clusters (the underlay and its nodes) is in the cluster's own prerequisite objects, which the role reads there.

#### Per-cluster prerequisites

Each VM-hosting cluster is prepared once, when it is prepared for tenant networking ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy), [OSAC-7305](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md)). Tasks create none of this. A **VM-capable node** is a node labelled `kubevirt.io/schedulable: "true"`.

The Cloud Infrastructure Admin installs OpenPERouter (namespace `openperouter-system`) and the NMState operator. The objects below are prepared the same way as [`cudn_evpn`'s prerequisites](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md): on the cluster where the OSAC installer runs (the hub, when it hosts VMs), the chart `osac-infra` renders them from `evpn.additionalInterfaces`, as it renders `evpn.*` today; on any other VM-hosting cluster they are part of preparing that cluster ([OSAC-7305 — Cluster preparation](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#415-cluster-preparation)), done the same way as that cluster's `cudn_evpn` prerequisites, and the manifests below are the reference set the admin applies with the same values. The values:

| Value | Default | Meaning |
|---|---|---|
| `enabled` | `false` | Render the objects below. |
| `vtepCIDR` | none, required | CIDR that OpenPERouter assigns one VTEP address per node from. |
| `bgp.asn` | none, required | The AS of OpenPERouter on this cluster's nodes. |
| `nodes[].name` | none, required | Node name. The list has every VM-capable node. |
| `nodes[].interface` | none, required | The node's network device given to OpenPERouter as its underlay interface. |
| `nodes[].neighbors[].address`, `.asn` | none, required | The leaf switches this node's OpenPERouter peers with. |

1. **OpenPERouter underlay**, one `Underlay` per `nodes[]` entry. OpenPERouter moves the device into its own network namespace, so it is a NIC or a virtual function dedicated to OpenPERouter: not the node's primary interface and not the interface `cudn_evpn`'s endpoint peers over. Its MTU is at least 1550, so 1500-byte VM frames fit with the VXLAN header.

   ```yaml
   apiVersion: network.openperouter.io/v1alpha1
   kind: Underlay
   metadata:
     name: osac-additional-<node name>
     namespace: openperouter-system
   spec:
     nodeSelector:
       matchLabels:
         kubernetes.io/hostname: <node name>
     asn: <bgp.asn>
     interfaces:
       - type: NetworkDevice
         networkDevice:
           interfaceName: <nodes[].interface>
     neighbors:
       - address: <neighbors[].address>
         asn: <neighbors[].asn>
     tunnelEndpoint:
       cidrs:
         - <vtepCIDR>
   ```

2. **MultiNetworkPolicy enabled** in the cluster network configuration: `spec.useMultiNetworkPolicy: true` on `network.operator.openshift.io/cluster`.

**Prerequisite checks.** `create_subnet` and `apply_network_attachment` check the rows below before they change anything, in this order, and fail `retryable: true` with the message of the first unmet row. `create_security_group` checks only the last row. Delete tasks run no prerequisite check: an API that is no longer served has no objects left, so that step needs no change. The readiness probe of a VM-hosting cluster uses the same predicates when the deployment selects this manager and reports the reason in the third column ([OSAC-7305 — Readiness](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#416-readiness) defines the reasons); the first row is the probe's shared row for ClusterUserDefinedNetwork support, the others are its rows for the additional manager.

OpenPERouter reports each node's state in a `RouterNodeConfigurationStatus` in `openperouter-system` whose `metadata.name` is the node name (the Node is its owner): the conditions `Ready` and `Degraded`, and `status.failedResources`, a list of `{kind, name, reason, message}`. The status has a node-wide `Ready` (reason `ConfigurationSuccessful` when everything applied) but no observed generation and nothing per object, and its conditions change `lastTransitionTime` only on a transition, so nothing in it proves that it is newer than a given `Underlay` or `L2VNI`. The checks below therefore read failures; a positive signal per `L2VNI` is part of [lab gate 2](#provisional-until-lab-verified).

| Prerequisite | Check | Readiness reason | Task message |
|---|---|---|---|
| ClusterUserDefinedNetwork support | The API group `k8s.ovn.org` serves `clusteruserdefinednetworks` | `CUDNNotAvailable` | `ClusterUserDefinedNetwork is not available on cluster <id>` |
| Additional EVPN endpoint | The API group `network.openperouter.io` serves `l2vnis`, `underlays` and `routernodeconfigurationstatuses` | `OpenPERouterNotInstalled` | `OpenPERouter is not installed on cluster <id>` |
| | Every VM-capable node is selected by an `Underlay` in `openperouter-system` and has a `RouterNodeConfigurationStatus` named after it that neither has `Ready=False` with reason `UnderlayFailed` nor lists an entry with `kind: Underlay` in `status.failedResources` | `UnderlayNotReady` | `OpenPERouter underlay is not ready on cluster <id>: node <node>` |
| Node network configuration | The API group `nmstate.io` serves `nodenetworkconfigurationpolicies` | `NMStateNotInstalled` | `NMState is not installed on cluster <id>` |
| Policy on additional interfaces | `multi-networkpolicies.k8s.cni.cncf.io` is served and `network.operator.openshift.io/cluster` has `spec.useMultiNetworkPolicy: true` | `MultiNetworkPolicyNotEnabled` | `MultiNetworkPolicy is not enabled on cluster <id>` |

The role selects the VM-capable nodes by their label in every `L2VNI` and bridge mapping policy it creates, so a node labelled later gets every Subnet's bridge and mapping without a task; the manager needs no setting per cluster.

#### EVPN endpoint

`openperouter_evpn`'s EVPN endpoint is OpenPERouter on every VM-capable node: its own FRR, its own BGP sessions to the leaves over its underlay interface, and one VTEP address per node from its own VTEP CIDR. It is separate from `cudn_evpn`'s endpoint (FRR-K8s on the host with OVN-Kubernetes' VTEP), so a node of a cluster that selects both managers has two endpoints and the provider's fabric peers with both ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)).

For each VM-hosting cluster the Cloud Infrastructure Admin and the provider agree, for this endpoint:

| Item | Value |
|---|---|
| AS | `evpn.additionalInterfaces.bgp.asn`, one per cluster |
| BGP sessions | From each node's underlay interface to the leaf addresses in `nodes[].neighbors`; address family L2VPN EVPN |
| VTEP CIDR | `evpn.additionalInterfaces.vtepCIDR`. It overlaps no other cluster's VTEP CIDR and not `cudn_evpn`'s VTEP CIDR on the same cluster; the fabric routes it in the underlay |
| Data plane | VXLAN, UDP port 4789, ingress replication |
| Route targets | The endpoint imports and exports `0:<l2_vni>` for each Subnet it holds, the same value the Fabric uses for the MAC-VRF |

The endpoint holds MAC-VRFs only. It imports no IP-VRF route target and has no L3 VNI: the fabric serves `gateway_ipv4` on the segment and routes the IP-VRF from there. The fabric extends each additional-role Subnet's MAC-VRF to this endpoint; tasks add only VNIs to an established peering. OSAC keeps no copy of the AS or the VTEP CIDR and cannot compare the two sides.

#### osac-aap: openperouter_evpn role

```
collections/ansible_collections/osac/templates/roles/openperouter_evpn/
├── README.md
├── meta/
│   ├── argument_specs.yaml
│   └── osac.yaml
├── vars/
│   └── main.yml                     # fixed names, wait and conflict retries
└── tasks/
    ├── create_virtual_network.yaml  # documented no-op
    ├── delete_virtual_network.yaml  # documented no-op
    ├── create_subnet.yaml           # L2VNI, bridge mapping policy, Localnet network
    ├── delete_subnet.yaml           # network, bridge mapping policy, then the L2VNI
    ├── create_security_group.yaml   # rules ConfigMap, then every copy
    ├── delete_security_group.yaml   # every copy, then the ConfigMap
    ├── apply_network_attachment.yaml   # baseline, binding, namespace label
    ├── delete_network_attachment.yaml  # unbind, then label and baseline when last
    ├── _prerequisites.yaml          # the prerequisite checks
    ├── _policy.yaml                 # guarded read-modify-write of one MultiNetworkPolicy
    └── _fail.yaml                   # rescue: publish osac_error and fail
```

The rule mapping, the bridge and physical network names and the `policy-for` list are pure functions in `plugins/filter/openperouter_evpn.py` of the collection, unit-tested without a cluster.

**meta/osac.yaml:**

```yaml
---
name: openperouter-evpn
title: OpenPERouter EVPN Kubernetes Manager
description: >
  OSAC's Kubernetes Manager for additional VM interfaces on network type evpn:
  one Localnet ClusterUserDefinedNetwork, one OpenPERouter L2VNI with its OVS
  bridge and one NMState bridge mapping per Subnet,
  and MultiNetworkPolicy per SecurityGroup, on the cluster where VMs run.
template_type: network
k8s_manager: openperouter_evpn
capabilities:
  supports_ipv4: true
  supports_ipv6: false
  supports_dual_stack: false
```

The role's `meta/osac.yaml` describes the role to the execution environment; it is not the manager registration.

**Rules for every task.**

- **Target.** The task acts on the cluster named by `osac_job_vars.cluster.id` with the kubeconfig mounted for it; no file for that ID fails `retryable: true`, naming the cluster ([contract §4.5](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#45-task-input)). No task uses the job pod's hub service account.
- **OSAC namespace on the cluster.** The ConfigMaps below live in the cluster's OSAC namespace, the namespace of the `osac-remote-access` service account. The role reads it from the identity its credential authenticates as (a `SelfSubjectReview` returns `system:serviceaccount:<namespace>:osac-remote-access`).
- **Ownership.** Every object the role creates carries these labels and annotations. Before the role changes or deletes an existing object it compares the labels; an object with the expected name and other owner labels is a final failure (`<kind> <name> exists and is not owned by <owner kind> <owner ID>`), never adopted or overwritten.

  ```yaml
  labels:
    osac.openshift.io/owner-kind: subnet            # or securitygroup
    osac.openshift.io/owner-id: <API ID of the owner>
    osac.openshift.io/tenant: <tenant>
    osac.openshift.io/virtualnetwork-id: <VirtualNetwork API ID>
    osac.openshift.io/k8s-manager: openperouter_evpn
  annotations:
    osac.openshift.io/tenant: <tenant>
    osac.openshift.io/owner-reference: Subnet/<Subnet CR name>   # or SecurityGroup/<CR name>
  ```

  `create_subnet` and `create_security_group` take `owner-reference` from `resource.metadata.name`. `apply_network_attachment`, whose input carries only API IDs, copies it from an object the owner's own task wrote: for a SecurityGroup copy from the rules ConfigMap `osac-sg-<SecurityGroup API ID>`, for a baseline deny from the Subnet's ClusterUserDefinedNetwork.

- **Errors.** Each task body is a `block` with a `rescue` that publishes `osac_error` and fails the play ([contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors)). A step that knows the cause sets the message and `retryable`; any other failure is a Kubernetes API failure and is `retryable: true`. The message has the step name and the API status, never module arguments.
- **Shared objects.** Tasks of different resources can change one object (a baseline deny or a SecurityGroup copy in a namespace shared by several VMs). Every read-modify-write of such an object sends the read `resourceVersion` as a precondition; on a conflict the role re-reads and repeats, five times, then fails `retryable: true`.
- **Waits.** A wait for readiness polls 30 times, 10 seconds apart; a wait for an object to be gone polls 60 times, 10 seconds apart. A timeout is `retryable: true`.
- **Inputs it requires.** In `create_subnet` and `apply_network_attachment`, `vm_services.gateway` must be `fabric` and `vm_services.dhcp` must be `fabric` or `none`; any other value fails `retryable: false` (`openperouter_evpn serves no gateway or DHCP`), because the manager has neither. Both DHCP values build the same objects: the baseline lets the DHCP exchange through, which on a static Subnet has no server to answer. `network_segment.type` must be `evpn`.

##### `create_virtual_network` / `delete_virtual_network`

Documented no-ops. The manager has no VirtualNetwork-level object: VMs live in the namespace of their primary interface, and SecurityGroup and Subnet objects are created by their own tasks. Both tasks succeed without contacting the cluster and publish no result.

##### `create_subnet`

Input used: `resource.id` and `resource.metadata.name` (the Subnet), `virtual_network.id`, `tenant`, `cluster.id`, `network_segment.l2_vni`, `vm_services`. `ipam` and `virtual_network.status.l3Vni` are ignored.

1. Run the prerequisite checks.
2. **Create the OpenPERouter `L2VNI`.** OpenPERouter creates and owns the OVS bridge `br-hs-<l2_vni>` on every selected node and connects it to the VNI (`lifecycle: Managed`). The name fits the 15-character limit of an interface name, because `l2_vni` has at most eight digits. The `L2VNI` has no `routingDomain` and no `gatewayIPs`.

   ```yaml
   apiVersion: network.openperouter.io/v1alpha1
   kind: L2VNI
   metadata:
     name: osac-sn-<Subnet API ID>
     namespace: openperouter-system
     # ownership labels and annotations, owner-kind: subnet
   spec:
     nodeSelector:
       matchLabels:
         kubevirt.io/schedulable: "true"
     vni: <network_segment.l2_vni>
     hostMaster:
       type: OVSBridge
       ovsBridge:
         lifecycle: Managed       # bridge br-hs-<l2_vni>
     exportRTs:
       - "0:<l2_vni>"
     importRTs:
       - "0:<l2_vni>"
   ```

3. **Create the bridge mapping policy.** One NMState policy per Subnet maps the physical network `osac-sn-<Subnet API ID>` to the Subnet's bridge on every VM-capable node. It has no `interfaces`: NMState does not manage the bridge, so applying the policy again leaves OpenPERouter's and OVN-Kubernetes' ports alone. NMState keeps the mappings of other policies.

   ```yaml
   apiVersion: nmstate.io/v1
   kind: NodeNetworkConfigurationPolicy
   metadata:
     name: osac-sn-<Subnet API ID>
     # ownership labels and annotations, owner-kind: subnet
   spec:
     nodeSelector:
       kubevirt.io/schedulable: "true"
     desiredState:
       ovn:
         bridge-mappings:
           - localnet: osac-sn-<Subnet API ID>
             bridge: br-hs-<l2_vni>
             state: present
   ```

4. **Create the ClusterUserDefinedNetwork.** IPAM is disabled, so OVN-Kubernetes assigns no address and checks only the source MAC of each interface (`macSecurity` keeps its default). The network has no VLAN: the bridge carries only this Subnet.

   ```yaml
   apiVersion: k8s.ovn.org/v1
   kind: ClusterUserDefinedNetwork
   metadata:
     name: osac-sn-<Subnet API ID>
     # ownership labels and annotations, owner-kind: subnet
   spec:
     namespaceSelector:
       matchLabels:
         subnet.osac.openshift.io/<Subnet API ID>: "true"
     network:
       topology: Localnet
       localnet:
         role: Secondary
         physicalNetworkName: osac-sn-<Subnet API ID>
         ipam:
           mode: Disabled
         mtu: 1500
   ```

5. **Wait until all three report ready.** The network: condition `NetworkCreated` is True and `NetworkAllocationSucceeded` is not False. The policy: condition `Available` is True; `Degraded` True fails the task `retryable: true` with the policy's name and the message of its failed enactment (NMState rolls a failed node back to its previous state and does not retry on its own; [Support Procedures](#support-procedures) has the recovery). The `L2VNI` has no status of its own: it is ready when every VM-capable node has its `RouterNodeConfigurationStatus` ([Prerequisite checks](#per-cluster-prerequisites)) and none lists an entry with `kind: L2VNI` and `name: osac-sn-<Subnet API ID>` in `status.failedResources`. An entry with reason `ValidationFailed` is final (the task message carries the entry's `message`, for example a VNI that another `L2VNI` on the node uses); any other reason (`DependencyFailed`, `OverlayAttachmentFailed`, `FrrConfigurationFailed`) is retried. The status gives no positive signal for one `L2VNI`, so this wait cannot tell a node that applied it from one that has not reconciled it yet; lab gate 2 settles the signal the wait uses. The three objects are created without waiting for each other: a mapping enacted before OpenPERouter has created the bridge takes effect when the bridge appears (lab gate 2).
6. Publish `osac_result: {compute_instance_supported: true}`.

**Idempotency.** A re-run finds its `L2VNI`, its policy and its network by name and owner labels and verifies them: the `L2VNI`'s `vni`, `hostMaster`, `exportRTs`, `importRTs` and `nodeSelector`, the policy's `nodeSelector` and one mapping, and the network's topology, `physicalNetworkName`, IPAM mode and `mtu`, must equal what the input gives. A difference is a final failure (drift); the role does not patch a network that VMs may use. It restores missing ownership labels, annotations and the namespace selector. A run stopped between steps leaves an `L2VNI` without a policy, or a policy without a network; the next run continues from what it finds, and `delete_subnet` removes whatever exists.

##### `delete_subnet`

Called after every NetworkAttachment on the Subnet is deleted and before Fabric `delete_subnet`.

1. Remove leftovers by owner: for every namespace labelled `subnet.osac.openshift.io/<Subnet API ID>`, remove that label, then delete the MultiNetworkPolicies whose owner labels name this Subnet. Normally there are none, because `delete_network_attachment` removed them.
2. Delete the ClusterUserDefinedNetwork `osac-sn-<Subnet API ID>` when its owner labels name this Subnet, with its UID as a precondition, and wait until it is gone.
3. Remove the bridge mapping: set the mapping's `state` to `absent` in the policy `osac-sn-<Subnet API ID>`, wait until the policy is `Available`, then delete the policy. Deleting a policy alone would leave the mapping on the nodes.
4. Delete the `L2VNI` `osac-sn-<Subnet API ID>` the same way as the network and wait until it is gone. The `L2VNI` has no finalizer, so this proves only that the object is gone; OpenPERouter removes the bridge and the VNI from each node afterwards (lab gate 2 checks that it does). A VNI the Fabric reuses soon after gets the same bridge name, so a late cleanup does not mix two Subnets.

An object that is absent needs no change; the task succeeds when nothing of the Subnet is left, also when the create never ran. An object with the Subnet's name and other owner labels is left alone and fails the task.

##### `create_security_group`

Input used: `resource.id`, `resource.spec.ingressRules`, `resource.spec.egressRules`, `virtual_network.id`, `tenant`, `cluster.id`.

A MultiNetworkPolicy is namespaced, and the namespace a SecurityGroup will be used in is known only when a VM binds it. The manager therefore keeps the group's rules on the cluster and makes a copy of the policy in each namespace at bind ([contract — Kubernetes `create_security_group`](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#osac-kubernetes-manager-tasks-osac-internal)).

1. Map the rules ([Rule mapping](#rule-mapping)). A rule with protocol `icmp` fails `retryable: false`.
2. Write the ConfigMap `osac-sg-<SecurityGroup API ID>` in the cluster's OSAC namespace with one update that replaces `data` whole, so the stored rules change atomically.

   ```yaml
   apiVersion: v1
   kind: ConfigMap
   metadata:
     name: osac-sg-<SecurityGroup API ID>
     namespace: <OSAC namespace on the cluster>
     # ownership labels and annotations, owner-kind: securitygroup
   data:
     rules: '{"ingress":[...],"egress":[...]}'   # the mapped spec.ingress and spec.egress, canonical JSON
     hash: <SHA-256 of rules>
   ```

3. List, in all namespaces, the MultiNetworkPolicies whose owner labels name this SecurityGroup, and in each replace `spec.ingress`, `spec.egress` and the annotation `osac.openshift.io/rules-hash` with one guarded update. Members and the `policy-for` annotation are kept.

Creating a group needs no Subnet, network or VM: with no copy, step 3 changes nothing. A rule update is the same task with new rules. Each copy changes atomically; when step 3 fails partway, the copies already written have the new rules and the rest keep the previous ones until the retry, which converges all of them.

##### `delete_security_group`

Called after no NetworkAttachment selects the group. Delete every MultiNetworkPolicy whose owner labels name this SecurityGroup, in all namespaces, then the ConfigMap. Absent objects need no change.

##### `apply_network_attachment`

Input used: `target.id` (the ComputeInstance), `network_attachment.subnet`, `network_attachment.security_group_ids`, `network_attachment.vm_namespace`, `virtual_network.id`, `tenant`, `cluster.id`, `vm_services`. `interface.name` and `interface.mac_address` are not used: VMaaS puts the MAC on the VM's interface, and OVN-Kubernetes learns it from the VM's pod.

```yaml
network_attachment:
  subnet: <Subnet API ID>
  interface: {type: overlay, name: net1, mac_address: 02:1a:2b:3c:4d:5e}
  security_group_ids: [<SecurityGroup API ID>]
  vm_namespace: osac-vn-<primary VirtualNetwork API ID>
vm_services: {gateway: fabric, dhcp: fabric, default_route: false}
```

1. Check the input: `interface.type` is `overlay` and `vm_namespace` is present; otherwise fail `retryable: false` (`openperouter_evpn attaches only additional VM interfaces`).
2. Run the prerequisite checks.
3. Read the namespace `vm_namespace`. Absent or terminating: `retryable: true`. Its label `osac.openshift.io/tenant` differs from `tenant`: `retryable: false`.
4. Read the Subnet's ClusterUserDefinedNetwork, bridge mapping policy and `L2VNI`. One absent, or not owned by this Subnet: `retryable: false` (`the network of Subnet <ID> is missing on cluster <id>`), because no later OSAC task recreates it.
5. **Baseline deny.** Ensure `osac-baseline-deny-<Subnet API ID>` in `vm_namespace` and add `target.id` to its annotation `osac.openshift.io/attached-compute-instances`.
6. **Binding.** For each ID in `security_group_ids`: read the ConfigMap `osac-sg-<ID>` (absent: `retryable: true`, a rule update restores it); ensure the copy `osac-sg-<ID>` in `vm_namespace` with the ConfigMap's rules, hash and `owner-reference` annotation; add `target.id` to its members; set its `policy-for` list ([Policy objects](#policy-objects)). Then read the ConfigMap again: if its hash differs from the copy's, replace the copy's rules. This closes the race with a rule update that ran between the read and the create.
7. **Expose the network.** Label the namespace `subnet.osac.openshift.io/<Subnet API ID>: "true"`. OVN-Kubernetes then creates the NetworkAttachmentDefinition `osac-sn-<Subnet API ID>` in it. Wait until it exists.
8. Publish:

   ```yaml
   osac_result:
     vm_attachment:
       namespace: <vm_namespace>
       network: osac-sn-<Subnet API ID>
   ```

Steps 5 and 6 complete before step 7, so no interface can attach to the network in a namespace that lacks its policy. A re-run repeats every step and changes nothing that is already in place; the result is the same for the same target and Subnet. The task never reads or changes the VM.

##### `delete_network_attachment`

Called after the VM is gone and after the Fabric delete.

1. Namespace `vm_namespace` absent: succeed, its objects went with it.
2. Remove `target.id` from the annotation of `osac-baseline-deny-<Subnet API ID>`.
3. For every MultiNetworkPolicy in the namespace that this manager owns for a SecurityGroup of the attachment's VirtualNetwork (`osac.openshift.io/owner-kind: securitygroup`, `osac.openshift.io/virtualnetwork-id: <VirtualNetwork API ID>`) and that has `target.id` as a member: remove the member. Delete a copy with no member left; otherwise recompute its `policy-for` list. Selecting by VirtualNetwork, not by the input list, also cleans up after a partly applied attachment and leaves the VM's bindings on other VirtualNetworks alone.
4. When the baseline's annotation is now empty, no attachment of the Subnet is left in the namespace: remove the namespace label `subnet.osac.openshift.io/<Subnet API ID>`, wait until the NetworkAttachmentDefinition is gone, then delete the baseline deny. The policy outlives the exposure.

The task succeeds when nothing of the attachment is left, also when the apply never ran. It never deletes the namespace.

#### Policy objects

All are `MultiNetworkPolicy` (`k8s.cni.cncf.io/v1beta1`) in the VM's namespace and carry the ownership labels. The annotation `k8s.v1.cni.cncf.io/policy-for` names the NetworkAttachmentDefinitions a policy applies to, so a policy acts only on the interfaces a pod has on those networks. The network has no IPAM, so rules select peers by `ipBlock` only; the subject is still selected by pod label.

**Baseline deny**, one per Subnet per namespace, owned by the Subnet. It selects every pod, for the Subnet's network only, and allows only the DHCP exchange in both directions; OVN-Kubernetes passes ARP itself.

```yaml
apiVersion: k8s.cni.cncf.io/v1beta1
kind: MultiNetworkPolicy
metadata:
  name: osac-baseline-deny-<Subnet API ID>
  namespace: <vm_namespace>
  # ownership labels and annotations, owner-kind: subnet
  annotations:
    k8s.v1.cni.cncf.io/policy-for: <vm_namespace>/osac-sn-<Subnet API ID>
    osac.openshift.io/attached-compute-instances: <ComputeInstance API ID>,<ComputeInstance API ID>
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress:
    - ports:
        - {protocol: UDP, port: 68}
  egress:
    - ports:
        - {protocol: UDP, port: 67}
```

`osac.openshift.io/attached-compute-instances` is the sorted, comma-separated list of the ComputeInstances of the namespace that are attached to the Subnet. It is the manager's record of whether the namespace still needs the network; the manager updates it with a `resourceVersion` precondition and retries on a conflict.

**Group policy**, one copy per SecurityGroup per namespace, owned by the SecurityGroup. It selects the bound VMs' pods by `osac.openshift.io/compute-instance-id` and carries the group's rules.

```yaml
apiVersion: k8s.cni.cncf.io/v1beta1
kind: MultiNetworkPolicy
metadata:
  name: osac-sg-<SecurityGroup API ID>
  namespace: <vm_namespace>
  # ownership labels and annotations, owner-kind: securitygroup
  annotations:
    k8s.v1.cni.cncf.io/policy-for: <vm_namespace>/osac-sn-<Subnet API ID>
    osac.openshift.io/rules-hash: <hash of the rules ConfigMap>
spec:
  podSelector:
    matchExpressions:
      - key: osac.openshift.io/compute-instance-id
        operator: In
        values: [<ComputeInstance API ID>]
  policyTypes: [Ingress, Egress]
  ingress:
    - from:
        - ipBlock: {cidr: 10.200.5.0/24}
      ports:
        - {protocol: TCP, port: 22, endPort: 22}
  egress:
    - to:
        - ipBlock: {cidr: 10.200.0.0/16}
```

- **Members.** A bind adds the ComputeInstance ID to `values`; an unbind removes it. `In` needs at least one value, so a copy exists only while it has a member: the first bind in a namespace creates it and the last unbind deletes it.
- **`policy-for`.** The copy applies to the group's VirtualNetwork's networks in that namespace: the NetworkAttachmentDefinition of every Subnet of the group's VirtualNetwork to which at least one member is attached. The role computes the list from the namespace's baseline denies (label `osac.openshift.io/virtualnetwork-id` and annotation `attached-compute-instances`) and the copy's members, on every bind and unbind. A VM bound to groups of two VirtualNetworks gets each group's rules only on its interface in that group's VirtualNetwork.
- **Union.** A VM's interface allows the union of the baseline and of every group bound to it. A VM bound to no group of a Subnet's VirtualNetwork cannot exist: the API requires SecurityGroups for an additional attachment.
- **Updates.** A rule update replaces `spec.ingress` and `spec.egress` and keeps the members; a bind or unbind changes the members and keeps the rules.

##### Rule mapping

From the [contract's SecurityGroup input](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-create_security_group--delete_security_group) to the policy, rule by rule and in input order:

| Input | MultiNetworkPolicy |
|---|---|
| An entry of `ingressRules` | One entry of `spec.ingress` |
| An entry of `egressRules` | One entry of `spec.egress` |
| `sourceCidr` | `from: [{ipBlock: {cidr: <sourceCidr>}}]` |
| `destinationCidr` | `to: [{ipBlock: {cidr: <destinationCidr>}}]` |
| `protocol: tcp` or `udp` with `portFrom`, `portTo` | `ports: [{protocol: TCP or UDP, port: <portFrom>, endPort: <portTo>}]` |
| `protocol: all` | No `ports`: every protocol and port, ICMP included |
| `protocol: icmp` | Never sent while this manager is selected; a received one fails `retryable: false` |
| A direction with `[]` | An empty list for that direction; `policyTypes` always has both `Ingress` and `Egress`, so an empty direction allows nothing |

#### Namespace sharing with the primary-role manager

A VM with additional interfaces runs in the namespace its primary interface's Kubernetes Manager returned, `osac-vn-<primary VirtualNetwork API ID>` for `cudn_evpn`. OSAC passes it as `vm_namespace`; the managers never call each other ([contract §4.1](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#41-manager-types)).

| In that namespace | Written by | Removed by |
|---|---|---|
| The namespace, its labels `osac.openshift.io/tenant` and `k8s.ovn.org/primary-user-defined-network`, the NetworkPolicies `osac-baseline-deny` and `osac-sg-<ID>` | `cudn_evpn` | `cudn_evpn` |
| The label `subnet.osac.openshift.io/<Subnet API ID>` | `openperouter_evpn` `apply_network_attachment` | `openperouter_evpn` `delete_network_attachment` (leftovers: `delete_subnet`) |
| The MultiNetworkPolicies `osac-baseline-deny-<Subnet API ID>` and `osac-sg-<SecurityGroup API ID>` | `openperouter_evpn` `apply_network_attachment` | `openperouter_evpn` `delete_network_attachment` (leftovers: `delete_subnet`, `delete_security_group`) |
| The NetworkAttachmentDefinition `osac-sn-<Subnet API ID>` | OVN-Kubernetes, from the label | OVN-Kubernetes, when the label is removed |

- `openperouter_evpn` reads the namespace and its tenant label, and writes only the label and the policies above. It never creates, relabels otherwise, or deletes the namespace.
- The two managers' policies do not interact: a NetworkPolicy acts on the pod's primary network, and a MultiNetworkPolicy only on the networks its `policy-for` names. The names cannot collide, because the kinds differ and a SecurityGroup belongs to one VirtualNetwork.
- The primary-role manager removes the namespace only in its `delete_virtual_network`, which runs after the primary VirtualNetwork has no Subnet, which requires that no VM references one. Every VM of the namespace is then gone, and with it every additional NetworkAttachment and its objects. If the namespace disappears while the manager's objects are still in it, they are deleted with it and the label is gone; the delete tasks then find nothing.

#### Deletion order

1. The fulfillment service rejects a Subnet or SecurityGroup delete while any workload's stored network attachment references it ([Unified — Deletion dependency guards](/enhancements/OSAC-1433-unified-networking/design.md#deletion-dependency-guards)).
2. **VM delete:** VMaaS removes the VM, then deletes each NetworkAttachment: Fabric `delete_network_attachment` (release the MAC's address), then Kubernetes `delete_network_attachment` (unbind; when last, remove the namespace label, then the baseline deny).
3. **SecurityGroup delete:** Kubernetes `delete_security_group` (copies, then the rules ConfigMap), then the Fabric delete.
4. **Subnet delete:** Kubernetes `delete_subnet` (leftover label and policies, the network, the bridge mapping, then the `L2VNI` with its bridge), then Fabric `delete_subnet` (segment, DHCP scope, `l2_vni`). The network and the `L2VNI` objects are gone before the Fabric frees the VNI.
5. **VirtualNetwork delete:** Kubernetes `delete_virtual_network` (no-op), then the Fabric delete.

Within each task the order is: stop exposing, then remove policy, then remove node configuration. Networking never deletes a VM.

#### Limits

- Every additional-role Subnet of a cluster, across all tenants, adds an OVS bridge, a veth pair to OpenPERouter and a bridge mapping on every VM-capable node, whether or not a VM there uses it. OSAC enforces no number; lab gate 8 measures how many Subnets a node carries, and the installation guide states the tested number per cluster.
- The cluster checks only the source MAC of an additional interface; a VM can use another address of its own Subnet. Egress rules still apply, and the fabric routes from the segment only packets whose source is inside the Subnet's CIDR ([contract §4.9](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#49-network-types-and-the-network-segment)).
- No ICMP-only SecurityGroup rules: the manager does not declare `security_group_icmp`.
- No gateway, DHCP, NAT or ExternalIP on the cluster side. The fabric serves the gateway, and DHCP on DHCP Subnets; a guest that ignores the network configuration VMaaS writes has no address there ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)).
- A VM on an additional-role Subnet can answer other VMs' DHCP requests when its SecurityGroups allow egress to UDP 68. The cluster cannot prevent it, because MultiNetworkPolicy is allow-only. The provider SHOULD enable DHCP snooping or trusted-DHCP-server filtering on the fabric for these segments ([contract §4.10](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#410-task-reference)).
- Every VM-capable node must have an underlay; a node without one has no working additional interfaces.

#### Provisional until lab-verified

The pairing of an OVN-Kubernetes Localnet network with an OpenPERouter-fed bridge is not documented by either project. This design, like the contract's `evpn` schema, is provisional until OSAC verifies it in a lab against a real EVPN fabric; a gate that fails changes this design, not the contract's concepts. The manager is not released before every gate passes:

1. A VM with an EVPN primary network (`cudn_evpn`) and this additional network: both interfaces work, and the additional one gets its address from Fabric DHCP with no default route.
2. The Localnet uplink on the OVS bridge that OpenPERouter manages for an `L2VNI`: OVN-Kubernetes attaches the network through the Subnet's bridge mapping, two Subnets on two bridges stay apart, 1500-byte frames pass, the bridge has STP off (live migration), a mapping enacted before the bridge exists takes effect when it appears, OpenPERouter keeps OVN-Kubernetes' port on the bridge it manages, removing one Subnet's mapping keeps the others, deleting an `L2VNI` removes its bridge from every node, a node whose `kubevirt.io/schedulable` label flaps or that is down is handled as the Risks state, and a positive signal that a node applied a given `L2VNI` is identified for the wait in `create_subnet` (`RouterNodeConfigurationStatus` has only a node-wide `Ready` and failures per object).
3. MultiNetworkPolicy allow and deny on a network without IPAM, selected by pod label with `ipBlock` peers, and DHCP through the baseline. A VM whose SecurityGroup allows egress to UDP 68 can answer DHCP on the Subnet, and fabric DHCP snooping, when configured, stops it.
4. Live migration, including MAC mobility through OpenPERouter: the fabric follows the VM's MAC to the destination node.
5. Route targets `0:<VNI>` against a real fabric, as export and import values of an `L2VNI`.
6. OpenPERouter and OVN-Kubernetes' EVPN on the same node: two FRR instances, two VTEPs, both on VXLAN port 4789 in different network namespaces.
7. A static Subnet: a VM whose additional interface has the address the tenant set, written by VMaaS, reaches another VM on the Subnet and a host behind one of the Subnet's host routes, with no DHCP on the segment and no default route through the interface.
8. Scale: the number of additional-role Subnets a VM-capable node carries (bridges, veth pairs, bridge mappings) with Subnet create and delete times and NMState enactment staying within the task waits. The installation guide states the tested number.

Also verified in the lab, because the upstream sources do not state them: which conditions a Localnet ClusterUserDefinedNetwork reports and when; that an `L2VNI` failure is visible in `RouterNodeConfigurationStatus` soon enough for the wait in `create_subnet`; and that per-node `Underlay` objects sharing one VTEP CIDR give each node a distinct VTEP address.

**Dependency.** An OpenPERouter release with an `L2VNI` OVS host bridge (`hostMaster.type: OVSBridge`, `lifecycle: Managed`) and per-`L2VNI` route targets (`exportRTs`, `importRTs`). Release v0.3.0 has the OVS host bridge; the route targets are on the upstream main branch and not yet in a release. The object shapes above follow the upstream API and are re-checked against the release.

**Fabric dependency.** The lab and the release also depend on the lab's Fabric Manager, Netris, declaring `vm_dhcp` and performing its duties: range DHCP for VM interfaces without a router option, lease queries by MAC, and routing only source addresses inside the Subnet. That is a follow-up change to the [Netris design](/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md) that adds the capability `vm_dhcp`; until it lands, additional interfaces are not supported on Netris deployments.

### Security Considerations

**Tenant isolation.**

- Each Subnet is its own L2 segment end to end: its own OVS bridge on each node, its own L2 VNI and route target on the wire. A VM interface is attached only to its Subnet's network and bridge; no VLAN tag separates Subnets, so no tag can be forged.
- A Subnet's network is attachable only in namespaces that carry the Subnet's label. Only this manager sets that label, and only after it checked that the namespace's `osac.openshift.io/tenant` label equals the attachment's tenant; OSAC checks the same before it accepts the result. A tenant has no access to the cluster.
- VirtualNetworks may have overlapping CIDRs. Nothing on the cluster keys on an address: objects are named and selected by API ID.

**Policy.**

- The baseline deny and the SecurityGroup copies exist in a namespace before the namespace label exposes the network, and are removed after it. A VM interface is never on the network without the baseline.
- Policy is allow-only and stateful; an interface allows the union of its groups. Rules never allow more than the group states; a rule the backend cannot express fails the task.
- The cluster checks the source MAC, not the source IP ([Limits](#limits)). A VM can therefore send from another address of its Subnet and may match an `ipBlock` rule written for that address. A tenant that needs address-level trust inside a Subnet puts the workloads on separate Subnets; the fabric drops routed packets whose source is outside the Subnet.
- The fabric may also enforce SecurityGroups on the interface, or do nothing as a documented no-op; this manager always enforces.
- The baseline lets DHCP through, so a VM whose SecurityGroups allow egress to UDP 68 can answer other VMs' DHCP requests on its Subnet; allow-only policy cannot stop it. The provider SHOULD filter DHCP server replies from VM interfaces on the fabric (DHCP snooping or trusted DHCP servers) for these segments ([Limits](#limits)).

**Node network configuration.** Creating a Subnet changes the network state of every VM-capable node: the role writes one NMState policy per Subnet. The policy holds only one OVN bridge mapping, and the role writes no other policy and no interface; the policy's name, mapping and bridge come from the Subnet's API ID and its validated `l2_vni`. NMState rolls a node back when an enactment fails. The credential `osac-remote-access` already holds `cluster-admin` on the cluster ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)); writing node network configuration adds no permission, and no tenant input reaches the policy except as validated IDs and numbers.

**Credentials and input.** The role uses the per-cluster kubeconfig that the contract mounts and no other secret. Values that reach object names and labels are API IDs (lowercase UUIDs) and integers that OSAC validated (`l2_vni` from 1 to 16777215); CIDRs and ports come from rules the fulfillment API validated. No input is evaluated as a template.

**BGP.** Session authentication between OpenPERouter and the leaves is an installation matter of the `Underlay` and the provider; OSAC stores no BGP secret.

### Failure Handling and Recovery

Status is the contract's: the `Ready` condition and `status.jobs` of the resource; retryable and final failures are distinct ([contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors), [§4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)). OSAC retries a retryable failure with backoff (two minutes, doubling to thirty) with no attempt limit, and retries every failed delete.

| Failure | Task | Result | Recovery and what the user sees |
|---|---|---|---|
| No kubeconfig for `cluster.id` | any | `retryable: true` | PENDING; recovers when the cluster's key is distributed |
| A prerequisite is missing or failed | `create_subnet`, `apply_network_attachment` | `retryable: true`, names it | PENDING; the admin adds it, the next retry succeeds |
| Kubernetes API error or timeout | any | `retryable: true` | PENDING; retried |
| `L2VNI`, network, NMState policy, ConfigMap or policy name held by a foreign object | create, apply | `retryable: false` | FAILED; an administrator investigates the foreign object |
| Drift in an owned `L2VNI`, NMState policy or network | `create_subnet` | `retryable: false` | FAILED; delete and recreate the Subnet |
| The bridge mapping policy is `Degraded` | `create_subnet` | `retryable: true`, names the policy | PENDING; the admin fixes the node and deletes the policy; the next retry recreates it and NMState enacts it again |
| OpenPERouter reports the `L2VNI` `ValidationFailed` | `create_subnet` | `retryable: false` | FAILED; the hub job entry has OpenPERouter's message |
| Network, policy or `L2VNI` not ready in time | `create_subnet` | `retryable: true` | PENDING; check OVN-Kubernetes, the policy's enactments and the node's `RouterNodeConfigurationStatus` |
| ICMP rule received | `create_security_group` | `retryable: false` | SecurityGroup FAILED; a rule update without it recovers the group |
| A copy update fails partway | `create_security_group` | `retryable: true` | Group stays `Updating`; the retry converges every copy |
| `vm_namespace` absent or terminating | `apply_network_attachment` | `retryable: true` | VM stays provisioning |
| `vm_namespace` belongs to another tenant; input without `vm_namespace` | `apply_network_attachment` | `retryable: false` | VM `Failed`, `NetworkAttachmentFailed` |
| The Subnet's network, bridge mapping policy or `L2VNI` is missing | `apply_network_attachment` | `retryable: false` | VM `Failed`; the hub job entry names the Subnet |
| Rules ConfigMap of a selected group is missing | `apply_network_attachment` | `retryable: true` | VM stays provisioning; a rule update of the group restores it |
| Conflict on a shared policy five times | apply, delete | `retryable: true` | Retried |
| NetworkAttachmentDefinition does not appear | `apply_network_attachment` | `retryable: true` | VM stays provisioning; check the network's conditions |
| Any delete step fails | delete tasks | retried whatever the error says | DELETING; the finalizer stays until the delete succeeds |

- **Task stopped midway** (cancel, pod eviction): every task continues from what it finds; a delete removes whatever exists. A stopped `create_subnet` can leave an `L2VNI` without a network; `delete_subnet` removes it.
- **Controller restart:** the operator resumes from `status.jobs`; the role holds no state outside the cluster objects.
- **Fabric DHCP gives no lease** (DHCP Subnets only): not a failure of this manager. The NetworkAttachment is Ready, the address in the VM status stays empty, the VM is not Ready (`WaitingForDHCPLease`), and VMaaS raises `IPAddressNotFound` after ten minutes ([VMaaS — Network status](/enhancements/OSAC-1435-vmaas-networking/design.md#network-status-and-address-discovery)).
- **A node loses its underlay, or a Subnet's bridge or mapping, after Subnets exist:** VMs on that node lose connectivity on additional interfaces; OSAC does not detect data-path failures. The cluster's readiness probe reports the prerequisite, and new tasks retry.

### RBAC / Tenancy

No tenant-facing RBAC changes: tenants use only the fulfillment API, which filters by `osac.openshift.io/tenant` through OPA, and have no access to the VM-hosting cluster.

The role's jobs run in the networking instance group and act only on the tenant's assigned VM-hosting cluster, with that cluster's `osac-remote-access` credential ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)). This design adds no service account or ClusterRole. The role needs:

**On the VM-hosting cluster:**

- ConfigMaps in the cluster's OSAC namespace: get, list, create, update, delete.
- `l2vnis` (`network.openperouter.io`) in `openperouter-system`: get, list, create, patch, delete.
- `underlays`, `routernodeconfigurationstatuses` (`network.openperouter.io`) in `openperouter-system`: get, list.
- `nodenetworkconfigurationpolicies` (`nmstate.io`): get, list, create, patch, delete. `nodenetworkconfigurationenactments` (`nmstate.io`): get, list, for the failure message.
- `clusteruserdefinednetworks` (`k8s.ovn.org`): get, list, create, patch, delete.
- `multi-networkpolicies` (`k8s.cni.cncf.io`), all namespaces: get, list, create, update, patch, delete.
- `network-attachment-definitions` (`k8s.cni.cncf.io`), all namespaces: get, list.
- Namespaces: get, list, patch. The role patches only its own label; it needs no create or delete.
- `selfsubjectreviews` (`authentication.k8s.io`): create, to find the cluster's OSAC namespace.
- Nodes: list. `networks` (`operator.openshift.io`): get.

**On the hub:** nothing. The manager reads no OSAC CR and writes no hub object; unlike `cudn_evpn` it needs no Subnet read, because every Subnet has its own network and no ownership is shared between Subnets.

**Tenant isolation metadata.** Every object carries the label and annotation `osac.openshift.io/tenant` and the annotation `osac.openshift.io/owner-reference` (`Subnet/<name>` or `SecurityGroup/<name>`), with the ownership labels of [Rules for every task](#osac-aap-openperouter_evpn-role). They are for traceability and cleanup; `tenant` never authorizes. Cleanup is by the owning task, not by Kubernetes owner references.

### Observability and Monitoring

No new observability changes. Existing monitoring mechanisms apply: the role adds no metric, alert or Kubernetes event. Progress and failures are observed through:

- `status.jobs` of the Subnet, SecurityGroup and NetworkAttachment: `task`, `manager: kubernetes`, `attempt`, `state`, `jobID`, `message`. For a resource under an additional-role VirtualNetwork, `status.networkManagers.kubernetes` names `openperouter_evpn`.
- The AAP job named by `jobID`. An additional interface's job label ends in `-<interface name>-<attempt>`.
- On the VM-hosting cluster: the network's conditions (`oc get clusteruserdefinednetwork osac-sn-<Subnet ID> -o yaml`); the per-node router status (`oc -n openperouter-system get routernodeconfigurationstatus`); the bridge mapping policies and their enactments (`oc get nncp -l osac.openshift.io/k8s-manager=openperouter_evpn`, `oc get nnce`), whose count is the number of Subnets on the cluster; the policies (`oc -n <namespace> get multi-networkpolicy`).
- The `TenantNetworkingReady` condition of the VM-hosting cluster, which includes this manager's prerequisites when the deployment selects it ([OSAC-7305](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md)).

### Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| The Localnet network and the OpenPERouter-managed bridge do not interoperate as designed (the mapping on a bridge NMState does not manage, policy on a network without IPAM, two EVPN stacks on a node). | The design is provisional; eight lab gates block the release ([Provisional until lab-verified](#provisional-until-lab-verified)). A failed gate changes this design only: the contract knows a Kubernetes Manager with `vm_services`, not this mechanism. |
| The OpenPERouter release with per-`L2VNI` route targets is not available in time, or its API differs from the upstream main branch. | The release is a stated dependency; object shapes are re-checked against it. `L2VNI` and `Underlay` are `v1alpha1`; the role is validated against one pinned release per OSAC release. |
| Many Subnets on a cluster load every node (bridges, mappings, NMState enactments) and slow Subnet creation. | Lab gate 8 measures it and the installation guide states the tested number. A failed enactment fails the task retryably and names the policy; NMState rolls the node back. |
| Leaked Subnet objects (a Subnet CR force-removed without its delete) keep a bridge and a mapping on every node. | Every object carries the Subnet's API ID; [Support Procedures](#support-procedures) describes the check and the removal. |
| A VM spoofs another address of its Subnet. | Documented limit. The source MAC is checked, egress rules apply, the fabric drops routed packets with a source outside the Subnet. |
| A VM answers other VMs' DHCP requests on its Subnet. | Documented limit; it needs SecurityGroups that allow egress to UDP 68. The provider SHOULD enable DHCP snooping on the fabric for these segments; lab gate 3 checks it. |
| A rule update races a bind and leaves a copy with old rules. | The copy records the hash of the rules it was made from; the bind re-reads the ConfigMap after creating the copy, and `create_security_group` lists the copies after writing the ConfigMap. |
| Two VMs of one namespace bind and unbind at once and lose an update. | Every shared-object update carries a `resourceVersion` precondition and is repeated on conflict. |
| A node lacks an underlay, or a Subnet's bridge or mapping, and a VM scheduled there has a dead additional interface. | `nodes[]` must list every VM-capable node; the prerequisite checks and the cluster's readiness probe report a failed node. The `L2VNI`s and the bridge mapping policies select VM-capable nodes by label, so a new node gets them, but its `Underlay` needs a `nodes[]` entry; until it has one, `UnderlayNotReady` blocks creates and applies on that cluster. [Support Procedures](#support-procedures) has the node-add step. |
| A node's `kubevirt.io/schedulable` label turns false (KubeVirt sets it when virt-handler stops reporting), so OpenPERouter removes the Subnet bridges under its running VMs, or a VM-capable node that is down keeps a bridge mapping policy from becoming `Available`. | Lab gate 2 checks both cases. A policy that never becomes `Available` makes `create_subnet` and `delete_subnet` retry, and the support procedure names the node. |
| The Fabric side peers with only one of the cluster's two EVPN endpoints. | The endpoint is part of the installation agreement per cluster; the conformance profile `vm_additional` exercises the path. |
| The guest image ignores the network configuration VMaaS writes for the additional interface. | Documented guest requirement ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)). On a DHCP Subnet the VM is not Ready (`WaitingForDHCPLease`) and the missing address is visible, with a Warning event after ten minutes; on a static Subnet the status shows the address the tenant set and the interface does not work. |

Security review: the networking working group reviews the isolation and policy model with the OVN-Kubernetes and OpenPERouter owners as part of the lab gates.

### Drawbacks

- **A second EVPN stack per node.** A cluster that offers additional interfaces runs FRR-K8s for `cudn_evpn` and OpenPERouter for this manager, with separate peering, VTEP CIDR and a dedicated NIC or virtual function per node. The provider configures and operates both. This is the cost of not waiting for EVPN on OVN-Kubernetes secondary networks; when that exists, `cudn_evpn` can declare the additional role and be selected for it ([Alternatives](#alternatives-not-implemented)).
- **Weaker anti-spoofing than the primary interface.** Without IPAM the cluster cannot bind an address to an interface. The fabric's source check bounds it to the Subnet.
- **DHCP Subnets need the fabric's VM DHCP.** A Fabric Manager without the capability `vm_dhcp` offers additional interfaces on static Subnets only, and on DHCP Subnets lease discovery adds a Fabric query per interface.
- **Node configuration per Subnet.** Each Subnet create changes the network state of every VM-capable node through NMState, from a tenant action, and waits for the slowest node. Every node carries every Subnet of the cluster, used there or not. This is the cost of using the OVS host bridge OpenPERouter supports; a shared trunk bridge would avoid it ([Alternatives](#alternatives-not-implemented)).
- **A dependency on an alpha API of a young project,** and on a combination neither upstream documents.
- **Policy copies.** A SecurityGroup's rules live in a ConfigMap and in one copy per namespace, so a rule update is not atomic across namespaces.

## Alternatives (Not Implemented)

### The plain OpenPERouter Linux bridge with the bridge CNI

Each `L2VNI` exposes its own host bridge, and VMs attach with a bridge NetworkAttachmentDefinition, as OpenPERouter's KubeVirt example does.

- **Pros:** documented by OpenPERouter; no OVN-Kubernetes involvement; no VLAN tags.
- **Cons:** no per-VM policy on a bridge CNI interface, so SecurityGroups could not be enforced on the cluster; no MAC check; nothing isolates VMs of one Subnet across nodes from a guest that changes its MAC.
- **Rejected:** a SecurityGroup that the Kubernetes Manager does not enforce breaks the contract's rule that the Kubernetes Manager always enforces VM policy.

### One shared bridge with a VLAN tag per Subnet

One OVS bridge per node, prepared once, with an OpenPERouter `L2Trunk` on it; each Subnet is a VLAN tag on the trunk, claimed per cluster, and its network is an access VLAN.

- **Pros:** creating a Subnet adds only API objects; no node configuration per Subnet.
- **Cons:** the upstream `L2Trunk` (main branch only, not in a release) carries a trunk only through an SR-IOV virtual function bound to OpenPERouter's userspace data path; a trunk on a host OVS bridge is an upstream proposal, not in the API. It would also add a VLAN tag allocator and a limit of 4093 Subnets per cluster.
- **Rejected for now:** OpenPERouter does not support VLANs on a host bridge.

### A VLAN handed to the physical fabric

Attach the Localnet network to a node NIC and let the fabric switch map the VLAN to the Subnet.

- **Pros:** no OpenPERouter; the simplest cluster side.
- **Cons:** a second network type (`vlan`) in the contract, with VLAN allocation and per-port trunk management in every Fabric Manager, for the same EVPN segment on the wire.
- **Rejected:** the handoff stays EVPN so Fabric Managers gain no new technology to manage.

### OVN-Kubernetes' own EVPN on secondary networks

Build additional interfaces as EVPN secondary networks in OVN-Kubernetes, with one EVPN stack per node.

- **Pros:** one endpoint, one peering, OVN-Kubernetes IPAM and IP source checks.
- **Cons:** not available: EVPN is supported on primary user-defined networks only.
- **Rejected for now.** When it is available, `cudn_evpn` can declare the additional role and be selected for it by replacing the NetworkClass.

### An OVN-Kubernetes secondary overlay network

Build each additional-role Subnet as an OVN-Kubernetes Layer2 ClusterUserDefinedNetwork with role Secondary: an overlay inside the cluster, with no fabric segment.

- **Pros:** no OpenPERouter, no node bridge, no second EVPN stack; OVN-Kubernetes IPAM and IP source checks; no Fabric DHCP.
- **Cons:** the network stays inside the cluster. OVN-Kubernetes has no EVPN on secondary networks, so the segment never reaches the fabric, and nothing outside the cluster (a provider's management server, bare-metal servers, the fabric gateway) can reach the VMs over it.
- **Rejected:** an additional-role Subnet is an `evpn` segment that the Fabric Manager carries, like every Subnet; a cluster-only overlay is a different kind of network.

### OVN-Kubernetes Localnet DHCP mode

Set the network's `ipam.mode` to `DHCP`, so OVN-Kubernetes learns each interface's address from the fabric's DHCP server and can check source addresses.

- **Pros:** address-aware policy and source checks.
- **Cons:** still needs the external DHCP server, so nothing is saved; upstream states it does not support KubeVirt live migration.
- **Rejected:** live migration is required.

### Building both roles inside `cudn_evpn`

One Kubernetes Manager that builds the primary network with OVN-Kubernetes EVPN and the additional ones with OpenPERouter.

- **Pros:** one registration, one role.
- **Cons:** the registration would hide which backend built a network; when the additional backend changes, existing networks would have no recorded builder to run their deletes.
- **Rejected:** one manager per backend keeps `status.networkManagers.kubernetes` truthful for every resource.

## Open Questions

None. What is not yet confirmed is a lab gate, not an open design choice: see [Provisional until lab-verified](#provisional-until-lab-verified).

## Test Plan

The [test plan](testplan.md) has every case with its tier, lane and coverage status. Summary:

### Unit Tests

- **osac-aap (pytest), `plugins/filter/openperouter_evpn.py`:** the rule mapping for `tcp`, `udp`, `all`, a port range, an empty direction, and the rejection of `icmp`; the bridge name `br-hs-<l2_vni>` within 15 characters for the largest VNI, and the physical network name; the `policy-for` list for one and several Subnets of a VirtualNetwork and for a VM bound in two VirtualNetworks; the member list with a first bind and a last unbind.
- **osac-installer (render checks):** the registration is rendered exactly when `global.networking.additionalK8sManager` is `openperouter_evpn`, with `interface_roles: additional`, `vm_gateway: fabric`, `vm_dhcp: fabric` and no `capabilities`; the installer rejects the value without `k8sManager` or without VMaaS; `evpn.additionalInterfaces` renders the `Underlay` objects, and nothing when disabled.
- **osac-operator (Go, Ginkgo):** a NetworkClass with this registration as `additional_k8s_manager` resolves and records `{name, ansibleRole, vmGateway: fabric, vmDhcp: fabric}`; it is READY, with `vm_dhcp` false in its status, when the Fabric Manager lacks `vm_dhcp`, and FAILED when the registration is selected as `k8s_manager`. These are the contract's resolution rules, exercised with this registration.

### Integration Tests

- **osac-aap component integration (disposable Kind, real Kubernetes API, the real role through the generic playbook):** each of the eight tasks against CRD fixtures for OpenPERouter, the ClusterUserDefinedNetwork, MultiNetworkPolicy, NetworkAttachmentDefinition, NMState and the cluster network configuration, with a fixture standing in for OVN-Kubernetes and OpenPERouter status: object shapes, ownership labels, re-runs, the bridge mapping policy and its removal, drift and foreign-object refusals, the policy-before-label order, concurrent binds in one namespace, the rule-update race, delete order and leftovers, every prerequisite's retryable failure, and that no `cudn_evpn` object in the shared namespace changes.
- **osac-operator (Envtest, fake AAP):** a Subnet of an additional-role VirtualNetwork launches the Kubernetes task of the additional manager with `network_segment` and `vm_services`; an additional NetworkAttachment's Kubernetes input has `vm_namespace` and its result must carry `network`.

### E2E Tests

- **Lab (real Netris fabric, OpenShift with OpenShift Virtualization, both Kubernetes Managers), pytest in `tests/e2e/networking/vmaas/`:** only what integration cannot show: the eight lab gates. A VM with a primary and an additional interface gets a Fabric DHCP address on the additional one with no default route; a VM on a static Subnet has the address the tenant set and reaches a host behind a host route; two VMs on different nodes reach each other on the additional Subnet only when their SecurityGroup allows it; a rule update takes effect; two Subnets stay apart; both interfaces survive a live migration; teardown leaves no `L2VNI`, bridge, bridge mapping, network or policy.
- **Tricky areas:** the bridge mapping on a bridge NMState does not manage; DHCP broadcast through the baseline; MAC mobility timing during migration; two EVPN endpoints on one node; route target `0:<VNI>` import on a fabric whose leaves use another format.

## Graduation Criteria

Release labels are not assigned by this design. The manager is released when the OpenPERouter dependency is available in a release, the Netris Fabric Manager declares `vm_dhcp` ([Fabric dependency](#provisional-until-lab-verified)), every lab gate in [Provisional until lab-verified](#provisional-until-lab-verified) has passed on the OSAC lab, the component and E2E cases of the [test plan](testplan.md) pass, and the limits above are in the installation guide. The contract's conformance profile `vm_additional` (selector `vmaas_additional`) is the provider-facing acceptance of the Fabric side.

## Upgrade / Downgrade Strategy

This design follows [contract §8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#8-impact-and-compatibility): upgrading an existing installation is unsupported; use a fresh, compatible installation with the registrations, execution environment, operator and fulfillment service of one tested release.

- **Adding, removing or changing the manager** changes `additional_k8s_manager`, and the NetworkClass is immutable: it means [Replacing the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass), which deletes every workload, networking resource and Tenant of the deployment. Prepare every VM-hosting cluster before the replacement that adds the manager. For the life of a resource its delete uses the manager it recorded at create, so it reaches this role as long as the role is in the image. After a removal the administrator removes the per-cluster prerequisites.
- **A deployment without `additional_k8s_manager`** is unaffected: nothing of this design is rendered or run.

## Version Skew Strategy

No cross-release skew is supported: the installer, execution environment, operator and fulfillment service are deployed as a tested set, and the task inputs (`vm_services`, `vm_namespace`) and the result (`vm_attachment.network`) must agree across them.

`L2VNI`, `Underlay`, NodeNetworkConfigurationPolicy, ClusterUserDefinedNetwork and MultiNetworkPolicy are external APIs. Their versions belong to OpenPERouter and OpenShift. The OpenPERouter API is `v1alpha1` and may change between releases; an OSAC release names the OpenPERouter and OpenShift versions it was validated with, and OSAC provides no migration between external API versions.

## Support Procedures

**Failure detection.**

| Symptom | Likely cause | Check |
|---------|-------------|-------|
| Subnet PENDING, job message names a prerequisite | Cluster not prepared, or a node's underlay failed | The named object; `oc -n openperouter-system get routernodeconfigurationstatus` |
| Subnet PENDING, job message names a bridge mapping policy | NMState could not enact the Subnet's mapping on a node | `oc get nncp osac-sn-<Subnet ID>`; `oc get nnce` for that policy on the failing node |
| Subnet FAILED, `… exists and is not owned by …` | A foreign object holds an `osac-sn-<ID>` name | Read the object's labels; do not relabel it to make the task pass |
| VM stays provisioning, apply waits for the NetworkAttachmentDefinition | The network is not ready, or the namespace label is missing | The network's conditions; the namespace labels |
| VM not Ready with `WaitingForDHCPLease`, additional interface has no address (DHCP Subnet) | Guest ignores the network configuration VMaaS wrote; Fabric DHCP or lease query fails; the segment does not reach the fabric | The NetworkAttachment's `query_dhcp_lease` entry; in the guest, the interface's DHCP log; on the node, `oc -n openperouter-system exec <router pod> -c frr -- vtysh -c "show evpn vni"` and `show bgp l2vpn evpn` |
| Address assigned, no connectivity between two VMs on one Subnet | SecurityGroup rules; the fabric does not import `0:<l2_vni>` from this endpoint | `oc -n <namespace> get multi-networkpolicy -o yaml`; the EVPN routes for the VNI on both nodes and on the leaf |
| Connectivity lost after live migration | MAC mobility not followed | The type-2 route for the VM's MAC on source and destination |
| Subnet stuck PENDING or DELETING, the bridge mapping policy not `Available` | A VM-capable node failed or did not run the enactment | `oc get nnce` for the policy; fix or drain the node; for a `Degraded` policy, delete it so the next retry recreates it |
| Works on some nodes only | A node without underlay, or without the Subnet's bridge or mapping | `RouterNodeConfigurationStatus`, `ovs-vsctl list-br` and the NMState enactment of that node |

**Leaked Subnet objects.** Objects whose Subnet no longer exists keep a bridge and a mapping on every node until removed. An administrator lists the bridge mapping policies with `osac.openshift.io/k8s-manager=openperouter_evpn`, reads each one's `osac.openshift.io/owner-id`, and confirms on the hub that no Subnet CR has that API ID (`osac.openshift.io/subnet-uuid=<ID>`). Only then remove them in the order of `delete_subnet`: the ClusterUserDefinedNetwork, the mapping (set `absent`, wait, delete the policy), then the `L2VNI`. An API error is not proof of absence.

**Disabling the feature.** Removing `additional_k8s_manager` replaces the NetworkClass, which deletes every workload, networking resource and Tenant of the deployment, not only those with additional interfaces.

1. Replace the NetworkClass without `additional_k8s_manager` ([Replacing the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass)), and remove the registration ConfigMap.
2. On each VM-hosting cluster, remove the per-cluster prerequisites (on the cluster where the installer runs, set `evpn.additionalInterfaces.enabled: false`) and the fabric peering with the endpoint.

- **Cluster health:** no impact; the objects are inert without Subnets.
- **Running workloads:** every workload is deleted by the NetworkClass replacement, with or without additional interfaces.
- **New workloads:** the API rejects additional-role VirtualNetworks once the NetworkClass has no additional manager.

**Re-enabling.** Prepare the clusters, replace the NetworkClass with the manager selected (which again deletes every workload, networking resource and Tenant), and recreate the networks. Nothing is adopted from before.

**Adding a VM-capable node.** Add the node's `nodes[]` entry (its underlay interface and leaf neighbors), so it gets its `Underlay`, and have the provider peer with its OpenPERouter, before or when the node is labelled `kubevirt.io/schedulable: "true"`. Every Subnet's `L2VNI` and bridge mapping policy reach it by label. Until its `Underlay` exists and is not failed, `UnderlayNotReady` makes `create_subnet` and `apply_network_attachment` on that cluster fail `retryable: true`.

## Infrastructure Needed

- In the OSAC lab, per VM-capable node, a NIC or virtual function toward the leaves dedicated to OpenPERouter, with the matching BGP EVPN peering and a VTEP CIDR on the fabric.
- A lab Fabric Manager that declares `vm_dhcp` and performs its duties: Netris, after a follow-up change to the [Netris design](/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md) that adds the capability `vm_dhcp`.
- An OpenPERouter build with per-`L2VNI` route targets, until a release contains them.
- An osac-aap component-integration target `tests/integration/targets/openperouter_evpn` with CRD fixtures for the external APIs.
