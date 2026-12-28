---
title: openperouter-evpn-k8s-manager-networking
authors:
  - dmanor@redhat.com
creation-date: 2026-12-02
last-updated: 2026-12-28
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

# OpenPERouter EVPN Kubernetes Manager: Secondary VM Interfaces on the EVPN Fabric

## Summary

This design adds the Kubernetes Manager `openperouter_evpn`, which builds secondary-role VirtualNetworks on a VM-hosting cluster with the same model `cudn_evpn` uses for the primary interface: symmetric IRB on the node and cluster IPAM, except that a secondary interface gets no default route. Each VirtualNetwork becomes an OpenPERouter L3 VNI, a VRF on every VM-capable node joined to the VirtualNetwork's IP-VRF. Each Subnet becomes an OpenPERouter L2 VNI in that VRF, with the Subnet's gateway as a distributed anycast gateway on every node, and an OVN-Kubernetes Localnet ClusterUserDefinedNetwork (role Secondary) whose uplink is the Subnet's own OVS bridge, which OpenPERouter creates and connects to the L2 VNI. On a Subnet that assigns addresses by DHCP, OVN-Kubernetes assigns each interface an address from the Subnet's overlay range, keeps it through restarts and live migration, and checks the source MAC and address; KubeVirt hands the address to the guest by DHCP. On a static Subnet the tenant sets each interface's address inside the guest, and OVN-Kubernetes checks only the source MAC. OVN-Kubernetes enforces SecurityGroups with MultiNetworkPolicy; OpenPERouter routes between the VirtualNetwork's Subnets and carries both VNIs to the fabric. See [PRD](prd.md) for detailed requirements.

This is the manager design that [contract §4.1](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#41-manager-types) requires for `openperouter_evpn`: its registration, network type, task behavior, documented no-ops (it has none), implementation limits, installation prerequisites, EVPN endpoint, and the permissions its jobs need. The tenant API for interface roles is [Unified Networking's](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork); how a VM gets its interfaces is [VMaaS Networking's](/enhancements/OSAC-1435-vmaas-networking/design.md#create); the task inputs, results and Fabric duties are the [contract's](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md). This design restates them only where it uses them.

The manager is provisional until the lab gates in [Provisional until lab-verified](#provisional-until-lab-verified) pass.

## Motivation

A VM pod has one primary network, and OVN-Kubernetes supports EVPN only on primary user-defined networks. [`cudn_evpn`](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md) therefore builds a VM's primary interface and cannot give the same VM a second interface on another EVPN segment. A secondary interface needs a second path from the VM to the fabric that still ends in the contract's `evpn` segment, so that the Fabric Manager sees one more Subnet and nothing new.

OpenPERouter is that path. It is a provider-edge router in its own network namespace on each node, with its own FRR, BGP sessions and VTEP. It exposes each L2 VNI to the host and can route between L2 VNIs inside an L3 VNI, serving a distributed anycast gateway on each. OVN-Kubernetes can attach a further VM interface to a host bridge (a Localnet network, which has OVN-Kubernetes' Secondary role), assign and enforce its address, and enforce policy on it. Pairing the two gives a VM interface on an EVPN segment with per-VM policy, without waiting for OVN-Kubernetes' own EVPN on networks of its Secondary role.

The cluster side serves the gateway and the VM addresses, as `cudn_evpn` does for the primary interface, so the fabric only carries the segments and the IP-VRF and gains no duty for VM interfaces. The contract states that as VM services ([contract §4.5](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#45-task-input)): `{dhcp: kubernetes, default_route: false}` on a DHCP Subnet, and `{dhcp: none, default_route: false}` on a static Subnet, where the tenant sets each interface's address inside the guest ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)).

### Goals

- Implement the same eight Kubernetes Manager task files as every Kubernetes Manager, with network type `evpn`, so any Fabric Manager that declares `evpn` pairs with it unchanged and gains no duty for VM interfaces.
- Keep all manager state on the VM-hosting cluster. No task reads or writes the hub.
- One routing domain per VirtualNetwork, created by the VirtualNetwork's own task: its `L3VNI`.
- One network per Subnet, created by the Subnet's own task: its `L2VNI` with its own OVS bridge and anycast gateway, the bridge mapping of that bridge, and the network.
- On a DHCP Subnet, every interface has an address from the Subnet's overlay range that stays the same through restarts and live migration, and traffic from any other source address is dropped.
- SecurityGroup policy is in place on an interface before the interface can carry traffic.
- Share the VM's namespace with the primary-role manager without touching its objects: write only owner-labelled objects, remove them in this manager's delete tasks.
- Every task is idempotent by API ID and safe to stop at any point.
- Everything a task cannot create (OpenPERouter underlay, NMState, cluster network settings) is a per-cluster prerequisite, prepared once, and a missing one is a retryable failure that names it.

### Non-Goals

- Interface role `primary`. `cudn_evpn` serves it.
- A default route, NAT or ExternalIP through a secondary interface.
- ICMP-only SecurityGroup rules. The manager does not declare `security_group_icmp`.
- Checking the source IP address of an interface on a static Subnet ([Limits](#limits)).
- Secondary interfaces for BareMetalInstances and Clusters, and adding or removing an interface on an existing VM. Bare metal on secondary-role networks later is not designed here; the deployment's address plan and the contract's router-option rule keep it possible.
- IPv6 and dual-stack.
- Installing OpenPERouter, the NMState operator, the KubeVirt IPAM extensions or KubeMacPool, and automating the fabric side of the peering.

## Proposal

**Mechanism.** Each secondary-role VirtualNetwork has its own VRF in OpenPERouter's namespace on every VM-capable node, created for its `L3VNI` and joined to the VirtualNetwork's IP-VRF. Each secondary-role Subnet has its own OVS bridge on every VM-capable node. OpenPERouter creates the bridge for the Subnet's `L2VNI`, connects it to the L2 VNI, and serves the Subnet's gateway in the VirtualNetwork's VRF with the same address and MAC on every node (symmetric IRB with a distributed anycast gateway); a bridge mapping, written through NMState, names the bridge as the uplink of the Subnet's Localnet network, and OVN-Kubernetes attaches VM interfaces through it. No VLAN tags are used.

```
VM secondary interface       address by DHCP from KubeVirt (DHCP Subnet) or set inside the guest (static Subnet)
  │
OVN switch (br-int)          MAC check, IP check on DHCP Subnets, SecurityGroup policy (MultiNetworkPolicy)
  │  localnet uplink, physical network osac-sn-<Subnet ID>
Subnet's OVS bridge          br-hs-<l2_vni>, created by OpenPERouter for the Subnet's L2VNI; bridge mapping by NMState
  │  veth
OpenPERouter namespace       bridge ⇄ L2 VNI; anycast gateway in VRF osac-<l3_vni> ⇄ L3 VNI; VXLAN, BGP EVPN, its own VTEP
  │  macvlan on its own NIC or VF
leaf switch
```

**Resource mapping.**

| OSAC resource | Fabric Manager ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#49-network-types-and-the-network-segment)) | `openperouter_evpn` on the VM-hosting cluster |
|---|---|---|
| Secondary-role VirtualNetwork | Routing domain with its IP-VRF (`l3_vni`) | OpenPERouter `L3VNI` with route targets `0:<l3_vni>` |
| Subnet | Segment with its VNI (`l2_vni`), whose type-2 and type-3 routes it passes between the nodes; no DHCP and no gateway duty for VM interfaces | OpenPERouter `L2VNI` with its OVS bridge and anycast gateway in the `L3VNI`, bridge mapping policy, Localnet ClusterUserDefinedNetwork (IPAM on DHCP Subnets) |
| SecurityGroup | Policy object, or a documented no-op | Rules ConfigMap; one MultiNetworkPolicy copy per VM namespace, created at bind |
| NetworkAttachment of a secondary interface | The SecurityGroup bind, as for any overlay attachment | Baseline deny, SecurityGroup binding, namespace label that exposes the network |

- **One network per Subnet.** Every secondary-role Subnet has its own network and supports VMs; there is no owner-Subnet limit. Several Subnets of one VirtualNetwork are separate L2 segments that OpenPERouter routes between in the VirtualNetwork's VRF on each node, and that the fabric routes to in the IP-VRF.
- **No namespace of its own.** A VM lives in the namespace of its primary interface. The manager makes the Subnet's network attachable there by name and returns that name.
- **The cluster manages the addresses of DHCP Subnets.** The network of a DHCP Subnet assigns addresses only from `ipam.overlay_ipv4_cidrs`, and the `L2VNI` serves `ipam.gateway_ipv4`; the `L3VNI` uses the VirtualNetwork's `status.l3Vni`. The network of a static Subnet has no IPAM.

**Components changed.**

- **osac-aap:** new role `osac.templates.openperouter_evpn` ([role](#osac-aap-openperouter_evpn-role)).
- **osac-installer:** registration ConfigMap rendered by the hub chart when `global.networking.secondaryK8sManager` is `openperouter_evpn` ([registration](#osac-installer-registration)); on the cluster where the installer runs (the hub, when it hosts VMs), the per-cluster prerequisites rendered by the chart `osac-infra` from the `evpn` values that also prepare the nodes for `cudn_evpn` ([prerequisites](#per-cluster-prerequisites)).
- **osac-operator:** the readiness probe of a VM-hosting cluster (`TenantNetworkingReady`) also checks this design's prerequisites when the deployment selects the manager ([OSAC-7305 — Readiness](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#416-readiness)).
- **fulfillment-service and the rest of osac-operator:** nothing specific to this manager. Choosing the Kubernetes Manager by interface role, `vm_services`, the address layout, the two NetworkAttachment flows, reading a secondary interface's address from the VMI and the `vm_attachment.network` check are defined by the contract, Unified and VMaaS for any secondary-role manager.

### Workflow Description

**Actors:** Cloud Infrastructure Admin (prepares each VM-hosting cluster and selects the manager), Tenant Admin (creates the VirtualNetwork, Subnets and SecurityGroups), Tenant User (creates VMs).

**Starting state:**

- The deployment's NetworkClass has `fabric_manager`, `k8s_manager: cudn_evpn` and `secondary_k8s_manager: openperouter_evpn`, and is READY. The Fabric Manager declares the network type `evpn`.
- Every VM-hosting cluster has the [per-cluster prerequisites](#per-cluster-prerequisites), and the provider's fabric peers with the manager's [EVPN endpoint](#evpn-endpoint) on each VM-capable node.

**VirtualNetwork create.** A Tenant Admin creates a secondary-role VirtualNetwork. The Fabric `create_virtual_network` creates its routing domain and returns its `l3_vni`, which OSAC records in `status.l3Vni`. The Kubernetes `create_virtual_network` then creates the `L3VNI` `osac-vn-<VirtualNetwork API ID>` with that VNI and route targets `0:<l3_vni>`, and waits until no VM-capable node reports it as failed. The VirtualNetwork is Ready when both tasks succeeded.

**Subnet create.** A Tenant Admin creates a Subnet in a secondary-role VirtualNetwork through the fulfillment API.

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

    TA->>API: Create Subnet in a secondary-role VirtualNetwork
    API-->>TA: Created, PENDING
    SC->>SC: Lay out the Subnet with the deployment's address plan (static: whole Subnet in overlay)
    SC->>FM: create_subnet with ipam and vm_services dhcp kubernetes (static: none), default_route false
    FM->>FM: Segment and MAC-VRF in the VirtualNetwork's IP-VRF
    FM-->>SC: network_segment type evpn, l2_vni
    SC->>SC: Check VNI uniqueness, record status.networkSegment
    SC->>KM: create_subnet with ipam, virtual_network, network_segment, vm_services, cluster
    KM->>KM: Check the cluster prerequisites and the VirtualNetwork's L3VNI
    KM->>OPR: Create L2VNI osac-sn-ID with the VNI, routing domain L3VNI osac-vn-VN, gateway, managed OVS bridge br-hs-VNI
    OPR->>OPR: Create the bridge on every VM-capable node
    NMS-->>KM: NodeNetworkState of every VM-capable node has br-hs-VNI
    KM->>NMS: Create NodeNetworkConfigurationPolicy osac-sn-ID, bridge mapping osac-sn-ID to br-hs-VNI
    KM->>OVN: Create ClusterUserDefinedNetwork osac-sn-ID, Localnet, physical network osac-sn-ID, IPAM on the overlay range (static: IPAM disabled)
    OVN-->>KM: NetworkCreated is True
    NMS-->>KM: Policy Available on every VM-capable node
    OPR-->>KM: No node reports the L2VNI as failed
    KM-->>SC: compute_instance_supported true
    SC-->>TA: Subnet READY
```

The Fabric task runs first because the Kubernetes task needs the L2 VNI ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)). A DHCP Subnet is laid out with the deployment's address plan like any primary-role Subnet, so VM addresses come from the overlay range; a static Subnet is laid out with the whole Subnet in the overlay range and an empty fabric range, so every host address is the tenant's to set ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)). The Kubernetes task tells OpenPERouter to create an OVS bridge for the VNI on every VM-capable node and to serve the Subnet's gateway on it in the VirtualNetwork's VRF, waits until every one of those nodes has the bridge, maps it as the uplink of a physical network named after the Subnet, and creates the network that puts VM interfaces on it. At this point no namespace is selected, so the network exists and nothing is attached to it. The Subnet is Ready when both tasks succeeded.

**VM attachment.** A Tenant User creates a VM with one secondary attachment (Subnet S, SecurityGroup G); fulfillment adds the tenant's default primary attachment ([VMaaS — Create](/enhancements/OSAC-1435-vmaas-networking/design.md#create)).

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
    CI->>VM: Create the VM, net1 on osac-sn-S
    OVN->>OVN: Assign net1 an address from S's overlay range, kept in an IPAMClaim
    VM->>VM: Guest DHCP on net1, answered by KubeVirt with that address, no router option
    CI->>CI: Read net1's address from the VMI status.interfaces
    NC->>FM: apply_network_attachment for net1 with its address (SecurityGroup bind)
    CI-->>TU: Address of net1 in the VM status
```

The primary interface's Kubernetes apply runs first, because its result names the namespace the VM will run in and the secondary interface needs it as `vm_namespace`. `openperouter_evpn` then prepares that namespace for Subnet S in a fixed order: the baseline deny for S, the SecurityGroup copies with the VM as a member, and only then the namespace label that makes OVN-Kubernetes create the NetworkAttachmentDefinition. No VM interface is therefore attached in a namespace that lacks its policy. When the VM's pod starts, OVN-Kubernetes assigns the interface an address from the Subnet's overlay range and records it in an `IPAMClaim`, so the interface keeps it through restarts and live migration, and it drops traffic from the interface whose source is another address. KubeVirt's bridge binding hands the pod interface's address to the guest by DHCP; the pod interface has no default route, so that DHCP offers no router option. OSAC reads the address from the VMI status, as for the primary interface, and the VM becomes Ready only once every interface on a DHCP Subnet has its address ([VMaaS — Network status](/enhancements/OSAC-1435-vmaas-networking/design.md#network-status-and-address-discovery)). The Fabric apply gets the address, as for any VM interface whose DHCP is the Kubernetes Manager's ([contract §4.5](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#45-task-input)). On a static Subnet the network has no IPAM, no Fabric apply runs, the tenant sets the address inside the guest ([VMaaS — Static Subnets](/enhancements/OSAC-1435-vmaas-networking/design.md#static-subnets)), and OVN-Kubernetes checks only the source MAC; this manager's part is the same.

**Delete.** VMaaS deletes the VM, then each NetworkAttachment: Fabric delete, then Kubernetes delete. `delete_network_attachment` removes the VM from its SecurityGroup copies and, when it was the last VM of the namespace on the Subnet, removes the namespace label and then the baseline deny. A Subnet delete runs Kubernetes `delete_subnet` (network, bridge mapping policy, `L2VNI`, in that order) and then Fabric `delete_subnet`. A VirtualNetwork delete, which runs only after all its Subnets and SecurityGroups are gone, runs Kubernetes `delete_virtual_network` (the `L3VNI`) and then the Fabric delete. [Deletion order](#deletion-order) has the details.

**Error paths.**

- **Missing prerequisite on the cluster:** the task fails `retryable: true` with a message naming it; the resource stays PENDING and recovers when the Cloud Infrastructure Admin adds it.
- **A name is taken by an object without this manager's owner labels:** final failure; nothing is adopted or overwritten.
- **An ICMP rule reaches the manager:** `create_security_group` fails `retryable: false`. The API rejects such rules while this manager is selected, so this is a safety net.
- [Failure Handling and Recovery](#failure-handling-and-recovery) lists every case.

### API Extensions

This design adds no gRPC service, CRD, webhook or finalizer. It adds one manager behind existing interfaces. The interface changes, referenced by the [test plan](testplan.md):

- **IC-1 Registration.** ConfigMap `osac-network-k8s-manager-openperouter-evpn` in the OSAC namespace of the hub, rendered by the installer when `global.networking.secondaryK8sManager: openperouter_evpn`.
- **IC-2 Cluster preparation.** The per-cluster prerequisite objects on each VM-hosting cluster: rendered by the chart `osac-infra` from the values `evpn.secondaryVtepCIDR`, `evpn.bgp.asn` and `evpn.nodes[].secondaryUplinks` on the cluster where the installer runs, and applied with that cluster's own values on every other VM-hosting cluster, by `setup-remote-cluster.sh` or from the reference manifests.
- **IC-3 VirtualNetwork and Subnet tasks.** `create_virtual_network` and `delete_virtual_network` of `osac.templates.openperouter_evpn`: the `L3VNI`; `create_subnet` and `delete_subnet`: the `L2VNI`, the bridge mapping policy and the ClusterUserDefinedNetwork.
- **IC-4 SecurityGroup tasks.** `create_security_group` and `delete_security_group`: the rules ConfigMap and the MultiNetworkPolicy copies.
- **IC-5 NetworkAttachment tasks.** `apply_network_attachment` and `delete_network_attachment`: the baseline deny, the binding, the namespace label, and the result `vm_attachment: {namespace, network}`.
- **IC-6 EVPN endpoint.** OpenPERouter on every VM-capable node as a second EVPN endpoint of the cluster that the provider's fabric peers with.

**External APIs used (not owned by OSAC):**

- `L3VNI`, `L2VNI`, `Underlay`, `RouterNodeConfigurationStatus` (`network.openperouter.io/v1alpha1`, OpenPERouter). The role creates and deletes only `L3VNI` and `L2VNI`.
- `ClusterUserDefinedNetwork` (`k8s.ovn.org/v1`, OVN-Kubernetes), created by the role; `NetworkAttachmentDefinition` (`k8s.cni.cncf.io/v1`), created by OVN-Kubernetes in each selected namespace; `IPAMClaim` (`k8s.cni.cncf.io/v1alpha1`, KubeVirt IPAM extensions), created by the KubeVirt IPAM extensions for each interface on a DHCP Subnet and never written by the role.
- `MultiNetworkPolicy` (`k8s.cni.cncf.io/v1beta1`), created by the role.
- `NodeNetworkConfigurationPolicy` (`nmstate.io/v1`), created by the role, one per Subnet, holding only that Subnet's bridge mapping; `NodeNetworkState` and `NodeNetworkConfigurationEnactment` (`nmstate.io/v1beta1`), read by the role; `Network` (`operator.openshift.io/v1`), read by the role.

**Behavior of resources owned by others.** The role labels a namespace that `cudn_evpn` created and creates MultiNetworkPolicies in it ([Namespace sharing](#namespace-sharing-with-the-primary-role-manager)). It changes nothing else of that namespace.

## UX Alignment

N/A: this design changes no tenant-facing resource and no field of one. The interface-role control, the secondary-interface rows and the per-interface addresses in the console belong to the Unified and VMaaS UI designs.

### Implementation Details/Notes/Constraints

#### osac-installer: registration

The hub chart renders the registration when `global.networking.secondaryK8sManager` is `openperouter_evpn`. The value accepts only `openperouter_evpn` or empty in this release (an enum in `values.schema.json`). The installer rejects it unless `global.networking.k8sManager` is set and VMaaS is enabled; with `provisioningEnabled: false` a non-empty value fails the rollout with the message `secondaryK8sManager needs provider networking enabled` ([Unified — NetworkClass](/enhancements/OSAC-1433-unified-networking/design.md#networkclass)). The clusters are prepared separately: this chart does not see the `evpn` values, which belong to the chart `osac-infra`, so a VM-hosting cluster without this manager's prerequisites, the hub included, is reported by its readiness probe and not at installation. The template is `osac-installer/charts/osac/templates/networking/openperouter-evpn-registration.yaml`.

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
  interface_roles: secondary
  # No `capabilities` key: the manager does not declare security_group_icmp
  # (a MultiNetworkPolicy cannot match ICMP).
```

- `interface_roles: secondary`: the NetworkClass may select it only as `secondary_k8s_manager`. Selecting it as `k8s_manager` fails the NetworkClass.
- VM services follow from the interface role ([contract §4.5](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#45-task-input)): OSAC passes `vm_services: {dhcp: kubernetes, default_route: false}` to every Fabric and Kubernetes task of this manager's VirtualNetworks, Subnets and NetworkAttachments, except that a static Subnet and its NetworkAttachments get `{dhcp: none, default_route: false}`. The manager serves `gateway_ipv4` for VM interfaces on every Subnet.
- No capability: with this manager selected the NetworkClass has `status.security_group_icmp` false, as it already has with `cudn_evpn`, and the API rejects ICMP rules.
- The role is in OSAC's base execution environment image; no image change is needed to select it.

**Environment variables** ([contract §4.3](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#43-invocation-settings-and-secrets)). None: the manager reads no setting and no secret from `network-fulfillment-ig`. Everything that differs between clusters (the underlay and its nodes) is in the cluster's own prerequisite objects, which the role reads there.

#### Per-cluster prerequisites

Each VM-hosting cluster is prepared once, when it is prepared for tenant networking ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy), [OSAC-7305](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md)). Tasks create none of this. A **VM-capable node** is a node labelled `kubevirt.io/schedulable: "true"`.

The Cloud Infrastructure Admin installs OpenPERouter (namespace `openperouter-system`), the NMState operator, KubeMacPool (part of OpenShift Virtualization and on by default; it gives each secondary interface a MAC address that stays the same through restarts and live migration, and must not be opted out in OSAC's VM namespaces) and the KubeVirt IPAM extensions (which serve `ipamclaims.k8s.cni.cncf.io` and keep each interface's address on a DHCP Subnet in an `IPAMClaim`). On OpenShift, OpenPERouter's pods run privileged, so the admin grants the SCC `privileged` to its service accounts `controller` and `perouter` when installing it:

```bash
oc adm policy add-scc-to-user privileged -n openperouter-system -z controller
oc adm policy add-scc-to-user privileged -n openperouter-system -z perouter
```

The admin also sets the `cri` value of OpenPERouter's chart to `crio`; its default is `containerd`.

Without the grant OpenPERouter's pods do not start, no node gets a `RouterNodeConfigurationStatus`, and the check `UnderlayNotReady` below reports it. The objects below are prepared the same way as [`cudn_evpn`'s prerequisites](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md): on the cluster where the OSAC installer runs (the hub, when it hosts VMs), the chart `osac-infra` renders them from the `evpn` values, next to `cudn_evpn`'s; a remote VM-hosting cluster can be prepared from its own `evpn` values with `osac-installer/scripts/setup-remote-cluster.sh prepare`, which runs the same chart templates and job script there (the script's list of rendered files gets the `Underlay` file); without the installer they are part of preparing that cluster ([OSAC-7305 — Cluster preparation](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#415-cluster-preparation)), done the same way as that cluster's `cudn_evpn` prerequisites, and the manifests below are the reference set the admin fills with that cluster's values. The admin then also makes the checks that the chart makes below.

The values extend the `evpn` values that already prepare the nodes for `cudn_evpn`, so each node has one entry for both endpoints. `evpn.enabled`, `evpn.bgp.asn` and `evpn.nodes[].name` are shared; the other existing `evpn` values apply only to `cudn_evpn`'s endpoint and do not change. `evpn.nodes` has every VM-capable node. New values:

| Value | Default | Meaning |
|---|---|---|
| `evpn.secondaryVtepCIDR` | empty | CIDR that OpenPERouter assigns one VTEP address per node from. Setting it turns on the `Underlay` objects below; empty renders none of them. OpenPERouter numbers every node of the cluster, control plane included, and starts at the CIDR's first address, so the CIDR has at least as many addresses as the cluster has nodes, with room for later ones. A node keeps its address when others are added or removed. |
| `evpn.nodes[].secondaryUplinks[]` | none; required when `evpn.secondaryVtepCIDR` is set | The node's link to a leaf for OpenPERouter, with the field names of `uplinks[]`. Exactly one entry in this release ([Limits](#limits)). |
| `secondaryUplinks[].interface` | none, required | The node's network device that OpenPERouter's underlay interface is a macvlan of. |
| `secondaryUplinks[].address` | none, required | The node's underlay address with its prefix length (for example `192.168.30.11/24`), on the link to its leaf. |
| `secondaryUplinks[].peerAddress`, `.peerASN` | none, required | The leaf switch this node's OpenPERouter peers with. |

For example, for one node:

```yaml
evpn:
  enabled: true
  vtepCIDR: 10.200.255.0/24
  secondaryVtepCIDR: 10.200.254.0/24
  bgp:
    asn: 4209999999
    acceptPrefixes: [10.200.0.0/16]
  nodes:
    - name: worker-0
      vtepIP: 10.200.255.1
      uplinks:                        # cudn_evpn
        - interface: ens6
          address: 169.254.133.1/31
          peerAddress: 169.254.133.0
          peerASN: 4200300001
      secondaryUplinks:               # openperouter_evpn
        - interface: ens8
          address: 169.254.134.1/31
          peerAddress: 169.254.134.0
          peerASN: 4200300001
```

The chart fails the render when one of the following holds. As in its other `evpn` checks, the message names the setting and the node's index in `evpn.nodes`, never a configured value, and the installer's error filter (`osac-installer/scripts/lib.sh`) passes it through:

- `evpn.secondaryVtepCIDR` is set and `evpn.enabled` is false, a node has no `secondaryUplinks` entry or more than one, or an entry lacks a field;
- a node has `secondaryUplinks` and `evpn.secondaryVtepCIDR` is empty;
- a node's `secondaryUplinks` interface is also in its `uplinks`;
- `evpn.secondaryVtepCIDR` equals `evpn.vtepCIDR`;
- `evpn.secondaryVtepCIDR` is set and a node's `asn` differs from `evpn.bgp.asn`. OpenPERouter's endpoint uses one AS on every node of the cluster ([EVPN endpoint](#evpn-endpoint)).

**Applying the values.** The chart applies the `Underlay` objects in the job that already configures `cudn_evpn`'s endpoint (`configure-evpn`), which runs on every install and upgrade of `osac-infra`. OpenPERouter must be installed before; the job waits for its API, repeats an apply while its admission webhook does not answer, and fails with a message that names OpenPERouter when either does not come up. The node's NMState policy, which already configures `uplinks`, also brings the `secondaryUplinks` device up without an IP address, before the `Underlay` is applied. The objects carry the label `osac.openshift.io/evpn: "true"`, and the job manages only objects with that label:

| Change to the values | What the job does |
|---|---|
| None | Applies the same objects; nothing changes on the nodes. |
| A node is added | Creates that node's `Underlay`; the other nodes' objects are not touched. The node must already be in the cluster. |
| A node's `interface` or `address` changes | Updates that node's `Underlay` in place, with a new name for its underlay interface: OpenPERouter rejects a changed CNI configuration under the same name, and replaces the interface under a new one. It rebuilds the node's VRFs and Subnet bridges, so the secondary interfaces of the VMs on that node have no connectivity until that is done. |
| A node's `peerAddress` or `peerASN` changes | Updates that node's `Underlay` in place; its BGP session restarts. |
| A node is removed, or `evpn.secondaryVtepCIDR` is cleared | Deletes the `Underlay` objects that are no longer in the values. When the cluster does not serve OpenPERouter's API there are none, and the step succeeds. The job does not run with `evpn.enabled: false`, so `evpn.secondaryVtepCIDR` is cleared in an upgrade before that one. |

The job fails before it changes anything when `evpn.secondaryVtepCIDR` and `evpn.vtepCIDR` overlap; the chart can only reject equal ones. After applying, and only when `evpn.secondaryVtepCIDR` is set, the job waits until no VM-capable node has a missing or failed underlay (the `UnderlayNotReady` check below). `evpn.bgp.waitForEstablished` covers only `cudn_evpn`'s sessions; the admin checks OpenPERouter's sessions with the commands in the installation guide. A failure names the node by its index in `evpn.nodes`; for a VM-capable node that is not in `evpn.nodes`, the message says that one is missing and gives the command that lists the VM-capable nodes. The job's existing ClusterRole gets `get`, `list`, `create`, `patch` and `delete` on `underlays` and `get` and `list` on `routernodeconfigurationstatuses`, and `list` on nodes. It is not a Role in `openperouter-system`, because Helm would fail on every cluster without that namespace. `evpn.secondaryVtepCIDR` and `evpn.bgp.asn` do not change on a prepared cluster ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)).

The admin adds every VM-hosting cluster's `evpn.secondaryVtepCIDR` and the subnets of the `secondaryUplinks` to `global.networking.excludedIpv4Cidrs`, as for `cudn_evpn`'s ranges, so that no tenant network overlaps them.

The prerequisites:

1. **OpenPERouter underlay**, one `Underlay` per `evpn.nodes[]` entry. OpenPERouter's underlay interface is a macvlan (mode `bridge`) of the device, with the node's static underlay address, inside OpenPERouter's network namespace. The device is a NIC or a virtual function dedicated to OpenPERouter: not the node's primary interface and not the interface `cudn_evpn`'s endpoint peers over. OpenPERouter runs in its own network namespace and cannot use the host's links, and a device of its own keeps the two endpoints' addressing, bandwidth and failures apart. A virtual function may be on the same physical port as `cudn_evpn`'s uplink; the two then share that port's bandwidth and failures. The node's primary interface cannot be used at all: it is a port of the OVS bridge `br-ex`, and Linux allows no macvlan on such a port. The device's MTU is at least 1550, so 1500-byte VM frames fit with the VXLAN header. The admin sets it before the `Underlay` is applied, because the macvlan takes its MTU when it is created. To correct it later, the admin sets the device's MTU, deletes that node's `Underlay`, waits until its interface `ul-<hash>` is gone from OpenPERouter's namespace, and runs the job again. An admin who applies the manifests by hand first brings the device up without an IP address, with an NMState policy, as the job does. The macvlan has its own MAC address, so a virtual function, a hypervisor's virtual NIC or a leaf port with port security must accept a second one (for a virtual function, its trust and spoof-check settings). The interface's name is `ul-` and the first 8 hexadecimal digits of the SHA-256 of `<interface>/<address>`, so it changes exactly when they do. `routerIDCIDR` is the VTEP CIDR, which makes each node's router ID its VTEP address: the default range is the same on every cluster, and equal router IDs on two clusters can give their routes the same route distinguisher. Both address families are listed because the VTEP addresses are advertised in IPv4 unicast, and because OpenPERouter otherwise adds EVPN only with the first VNI, which changes a running session.

   ```yaml
   apiVersion: network.openperouter.io/v1alpha1
   kind: Underlay
   metadata:
     name: osac-secondary-<node name>
     namespace: openperouter-system
     labels:
       osac.openshift.io/evpn: "true"
   spec:
     nodeSelector:
       matchLabels:
         kubernetes.io/hostname: <node name>
     asn: <evpn.bgp.asn>
     routerIDCIDR: <evpn.secondaryVtepCIDR>
     interfaces:
       - type: CNIDevice
         cniDevice:
           type: RawConfig
           interfaceName: ul-<hash>
           rawConfig:
             cniVersion: "1.0.0"
             name: openpe-underlay
             plugins:
               - type: macvlan
                 master: <secondaryUplinks[].interface>
                 mode: bridge
                 ipam:
                   type: static
                   addresses:
                     - address: <secondaryUplinks[].address>
     neighbors:
       - address: <secondaryUplinks[].peerAddress>
         asn: <secondaryUplinks[].peerASN>
         addressFamilies:
           - type: ipv4unicast
           - type: evpn
     tunnelEndpoint:
       cidrs:
         - <evpn.secondaryVtepCIDR>
   ```

2. **MultiNetworkPolicy enabled** in the cluster network configuration: `spec.useMultiNetworkPolicy: true` on `network.operator.openshift.io/cluster`. The admin sets it; the chart does not. On the lab, `ovnkube-node` enforced MultiNetworkPolicy only after a rollout restart once the setting was enabled; the admin restarts it after enabling ([Support Procedures](#support-procedures)), and lab gate 3 checks whether that is still needed.

**Prerequisite checks.** `create_virtual_network`, `create_subnet` and `apply_network_attachment` check the rows below before they change anything, in this order, and fail `retryable: true` with the message of the first unmet row. `create_security_group` checks only the last row. Delete tasks run no prerequisite check: a step whose API is no longer served has no objects left and succeeds. The node state those objects made (a bridge mapping, a bridge, a VRF) is then not removed by the task, so removing OpenPERouter or NMState from a cluster that still holds secondary-role Subnets is unsupported; [Disabling the feature](#support-procedures) removes the prerequisites only after the NetworkClass replacement deleted every such Subnet. The readiness probe of a VM-hosting cluster uses the same predicates when the deployment selects this manager and reports the reason in the third column ([OSAC-7305 — Readiness](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#416-readiness) defines the reasons); the first row is the probe's shared row for ClusterUserDefinedNetwork support, the others are its rows for the secondary manager.

OpenPERouter reports each node's state in a `RouterNodeConfigurationStatus` in `openperouter-system` whose `metadata.name` is the node name (the Node is its owner): the conditions `Ready` and `Degraded`, and `status.failedResources`, a list of `{kind, name, reason, message}`. The status has a node-wide `Ready` (reason `ConfigurationSuccessful` when everything applied) but no observed generation and nothing per object, and its conditions change `lastTransitionTime` only on a transition, so nothing in it proves that it is newer than a given `Underlay` or `L2VNI`. A node-wide failure, for example a missing underlay device, gives `Ready=False` with reason `ConfigurationFailed`, the error in the condition's message and an empty `failedResources`; nothing newer is then applied on that node. The checks below therefore read failures; a positive signal per `Underlay`, `L3VNI` and `L2VNI` is part of [lab gate 2](#provisional-until-lab-verified). A status left from an earlier configuration has no failure and would pass, so once gate 2 identifies the signal the `UnderlayNotReady` row also requires evidence that the node applied its selected `Underlay`, not only the absence of failures; the manager is not released before that.

| Prerequisite | Check | Readiness reason | Task message |
|---|---|---|---|
| ClusterUserDefinedNetwork support | The API group `k8s.ovn.org` serves `clusteruserdefinednetworks` | `CUDNNotAvailable` | `ClusterUserDefinedNetwork is not available on cluster <id>` |
| Persistent VM addresses | The API group `k8s.cni.cncf.io` serves `ipamclaims`, and the controller of the KubeVirt IPAM extensions is installed (the served API alone does not prove it, because the cluster network operator can install the `IPAMClaim` API without it) | `IPAMClaimsNotAvailable` | `KubeVirt IPAM extensions are not installed on cluster <id>` |
| Stable MAC addresses | A `MutatingWebhookConfiguration` has the webhook `mutatevirtualmachines.kubemacpool.io`, and its namespace selector does not require the value `allocate` (KubeMacPool's default opt-out mode) | `KubeMacPoolNotAvailable` | `KubeMacPool does not assign VM MAC addresses on cluster <id>` |
| EVPN endpoint for secondary interfaces | The API group `network.openperouter.io` serves `l3vnis`, `l2vnis`, `underlays` and `routernodeconfigurationstatuses` | `OpenPERouterNotInstalled` | `OpenPERouter is not installed on cluster <id>` |
| | Every VM-capable node is selected by an `Underlay` in `openperouter-system` and has a `RouterNodeConfigurationStatus` named after it that has none of these: `Ready=False` with reason `UnderlayFailed`; `Ready=False` with an empty `status.failedResources` (a node-wide failure); an entry with `kind: Underlay` in `status.failedResources` | `UnderlayNotReady` | `OpenPERouter underlay is not ready on cluster <id>: node <node>` |
| Node network configuration | The API group `nmstate.io` serves `nodenetworkconfigurationpolicies` | `NMStateNotInstalled` | `NMState is not installed on cluster <id>` |
| Policy on secondary interfaces | `multi-networkpolicies.k8s.cni.cncf.io` is served and `network.operator.openshift.io/cluster` has `spec.useMultiNetworkPolicy: true` | `MultiNetworkPolicyNotEnabled` | `MultiNetworkPolicy is not enabled on cluster <id>` |

The role selects the VM-capable nodes by their label in every `L3VNI`, `L2VNI` and bridge mapping policy it creates, so a node labelled later gets every VirtualNetwork's VRF and every Subnet's bridge and gateway without a task; the manager needs no setting per cluster. Its bridge mappings can need an administrator: the policies already exist, so NMState can try them on the node before OpenPERouter has created the bridges, and gives up ([Adding a VM-capable node](#support-procedures)).

#### EVPN endpoint

`openperouter_evpn`'s EVPN endpoint is OpenPERouter on every VM-capable node: its own FRR, its own BGP sessions to the leaves over its underlay interface, and one VTEP address per node from its own VTEP CIDR. It is separate from `cudn_evpn`'s endpoint (FRR-K8s on the host with OVN-Kubernetes' VTEP), so a node of a cluster that selects both managers has two endpoints and the provider's fabric peers with both ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)).

For each VM-hosting cluster the Cloud Infrastructure Admin and the provider agree, for this endpoint:

| Item | Value |
|---|---|
| AS | `evpn.bgp.asn`, one per cluster and the same as `cudn_evpn`'s endpoint. Every node uses it, because the MAC-VRF route targets below are derived from it |
| BGP sessions | From each node's underlay interface to the leaf address in its `secondaryUplinks[].peerAddress`; address families IPv4 unicast and L2VPN EVPN, both active on the leaf from the start. The leaf accepts each node's VTEP address in IPv4 unicast and passes it to the other nodes. Every node of the cluster has the same AS, so in both families the leaves pass one node's routes to another with that AS in the path (for example by replacing it), as for `cudn_evpn`'s endpoint; OpenPERouter accepts routes with its own AS in the path |
| VTEP CIDR | `evpn.secondaryVtepCIDR`. It overlaps no other cluster's VTEP CIDR and not `cudn_evpn`'s VTEP CIDR on the same cluster; the fabric routes it in the underlay |
| Data plane | VXLAN, UDP port 4789, ingress replication |
| IP-VRF route targets | Each `L3VNI` imports and exports `0:<l3_vni>` for its secondary-role VirtualNetwork, the same value the Fabric and `cudn_evpn` use for the IP-VRF |
| MAC-VRF route targets | OpenPERouter's default route targets for each Subnet's L2 VNI, which FRR derives from the AS and the VNI. They are the same on every node of the cluster, because the nodes share one AS. The fabric need not import them, because no physical port is on a secondary-role Subnet, and passes them between the nodes unchanged ([contract §4.9](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#49-network-types-and-the-network-segment)) |

The endpoint holds an IP-VRF for every secondary-role VirtualNetwork on the cluster and a MAC-VRF for every Subnet. It serves `gateway_ipv4` of each Subnet on every VM-capable node and routes between the VirtualNetwork's Subnets there (symmetric IRB). The fabric extends each secondary-role VirtualNetwork's IP-VRF to this endpoint, as it extends it to `cudn_evpn`'s endpoint, and passes each Subnet's MAC-VRF routes between the nodes of the cluster; tasks add only VNIs to an established peering. The fabric has no gateway, DHCP or source-filtering duty for the VM interfaces. OSAC keeps no copy of the AS or the VTEP CIDR and cannot compare the two sides.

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
    ├── create_virtual_network.yaml  # L3VNI
    ├── delete_virtual_network.yaml  # L3VNI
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

The rule mapping, the VRF, bridge and physical network names, the network's `excludeSubnets` and the `policy-for` list are pure functions in `plugins/filter/openperouter_evpn.py` of the collection, unit-tested without a cluster.

**meta/osac.yaml:**

```yaml
---
name: openperouter-evpn
title: OpenPERouter EVPN Kubernetes Manager
description: >
  OSAC's Kubernetes Manager for secondary VM interfaces on network type evpn:
  one OpenPERouter L3VNI per VirtualNetwork; one Localnet
  ClusterUserDefinedNetwork, one OpenPERouter L2VNI with its OVS bridge and
  anycast gateway and one NMState bridge mapping per Subnet,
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
    osac.openshift.io/owner-kind: subnet            # or virtualnetwork, securitygroup
    osac.openshift.io/owner-id: <API ID of the owner>
    osac.openshift.io/tenant: <tenant>
    osac.openshift.io/virtualnetwork-id: <VirtualNetwork API ID>
    osac.openshift.io/k8s-manager: openperouter_evpn
  annotations:
    osac.openshift.io/tenant: <tenant>
    osac.openshift.io/owner-reference: Subnet/<Subnet CR name>   # or VirtualNetwork/<CR name>, SecurityGroup/<CR name>
  ```

  `create_virtual_network`, `create_subnet` and `create_security_group` take `owner-reference` from `resource.metadata.name`. `apply_network_attachment`, whose input carries only API IDs, copies it from an object the owner's own task wrote: for a SecurityGroup copy from the rules ConfigMap `osac-sg-<SecurityGroup API ID>`, for a baseline deny from the Subnet's ClusterUserDefinedNetwork.

- **Errors.** Each task body is a `block` with a `rescue` that publishes `osac_error` and fails the play ([contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors)). A step that knows the cause sets the message and `retryable`; any other failure is a Kubernetes API failure and is `retryable: true`. The message has the step name and the API status, never module arguments.
- **Shared objects.** Tasks of different resources can change one object (a baseline deny or a SecurityGroup copy in a namespace shared by several VMs). Every read-modify-write of such an object sends the read `resourceVersion` as a precondition; on a conflict the role re-reads and repeats, five times, then fails `retryable: true`.
- **Waits.** A wait for readiness polls 30 times, 10 seconds apart; a wait for an object to be gone polls 60 times, 10 seconds apart. A timeout is `retryable: true`.
- **Inputs it requires.** In `create_subnet` and `apply_network_attachment`, `vm_services.dhcp` must be `kubernetes` or `none` and `vm_services.default_route` must be `false`; any other value fails `retryable: false` (`openperouter_evpn serves secondary interfaces without a default route`). `vm_services.dhcp` selects the network's IPAM: `kubernetes` (a DHCP Subnet) enables it, `none` (a static Subnet) disables it. `network_segment.type` must be `evpn`, and `create_virtual_network` and `create_subnet` require the VirtualNetwork's `status.l3Vni`; a missing one fails `retryable: false`.

##### `create_virtual_network`

Input used: `resource.id`, `resource.metadata.name` and `resource.status.l3Vni` (the VirtualNetwork, after the Fabric create), `tenant`, `cluster.id`. `vm_services` is in the input but not used: a VirtualNetwork's routing domain is the same for DHCP and static Subnets.

1. Run the prerequisite checks.
2. **Create the OpenPERouter `L3VNI`.** OpenPERouter creates the Linux VRF `osac-<l3_vni>` in its namespace on every selected node and joins it to the VirtualNetwork's IP-VRF. The VRF is named after the VNI, not the VirtualNetwork's API ID, because a Linux interface name has at most 15 characters; `l3_vni` has at most eight digits. The `L3VNI` has no `hostSession`: VMs reach the VRF only through the Subnets' gateways.

   ```yaml
   apiVersion: network.openperouter.io/v1alpha1
   kind: L3VNI
   metadata:
     name: osac-vn-<VirtualNetwork API ID>
     namespace: openperouter-system
     # ownership labels and annotations, owner-kind: virtualnetwork
   spec:
     nodeSelector:
       matchLabels:
         kubevirt.io/schedulable: "true"
     vrf: osac-<l3_vni>
     vni: <resource.status.l3Vni>
     exportRTs:
       - "0:<l3_vni>"
     importRTs:
       - "0:<l3_vni>"
   ```

3. **Wait until no node reports it failed.** Every VM-capable node has its `RouterNodeConfigurationStatus`, none has a node-wide failure ([Prerequisite checks](#per-cluster-prerequisites); retried), and none lists an entry with `kind: L3VNI` and `name: osac-vn-<VirtualNetwork API ID>` in `status.failedResources`, with the same reasons and the same limit as the wait in `create_subnet` step 6.
4. Publish no result.

**Idempotency.** A re-run finds its `L3VNI` by name and owner labels and verifies `vrf`, `vni`, `exportRTs`, `importRTs` and `nodeSelector`. A difference is a final failure (drift); an object with the name and other owner labels is a final failure. It restores missing ownership labels and annotations.

##### `delete_virtual_network`

Called after every Subnet and SecurityGroup of the VirtualNetwork is deleted and before the Fabric delete. Delete the `L3VNI` `osac-vn-<VirtualNetwork API ID>` when its owner labels name this VirtualNetwork, with its UID as a precondition, and wait until it is gone; OpenPERouter removes the VRF from each node afterwards. An absent `L3VNI` needs no change; one with other owner labels is left alone and fails the task.

##### `create_subnet`

Input used: `resource.id`, `resource.metadata.name` and `resource.spec.ipv4Cidr` (the Subnet), `virtual_network.id`, `virtual_network.status.l3Vni`, `tenant`, `cluster.id`, `ipam.gateway_ipv4`, `ipam.overlay_ipv4_cidrs`, `network_segment.l2_vni`, `vm_services`.

1. Run the prerequisite checks. Read the `L3VNI` `osac-vn-<VirtualNetwork API ID>`; absent, or not owned by this VirtualNetwork: `retryable: false` (`the routing domain of VirtualNetwork <ID> is missing or not owned by it on cluster <id>`), because no later OSAC task recreates it.
2. **Create the OpenPERouter `L2VNI`.** OpenPERouter creates and owns the OVS bridge `br-hs-<l2_vni>` on every selected node and connects it to the VNI (`lifecycle: Managed`). The name fits the 15-character limit of an interface name, because `l2_vni` has at most eight digits. `routingDomain` puts the segment into the VirtualNetwork's VRF, and `gatewayIPs` makes OpenPERouter serve `gateway_ipv4` with the Subnet's prefix length on every node with the same address and MAC (a distributed anycast gateway). OpenPERouter chooses that MAC and the role does not set it; lab gate 10 records it and whether it can be configured, and the installation guide states it, so that a Fabric Manager that also serves `gateway_ipv4` on the Subnet can use it ([contract §4.9](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#49-network-types-and-the-network-segment)). The `L2VNI` sets no route targets: OpenPERouter has none on an `L2VNI`, and its MAC-VRF uses the default ones ([EVPN endpoint](#evpn-endpoint)).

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
     routingDomain:
       type: L3VNI
       l3vni:
         name: osac-vn-<VirtualNetwork API ID>
     gatewayIPs:
       - "<ipam.gateway_ipv4>/<prefix length of the Subnet>"
     hostMaster:
       type: OVSBridge
       ovsBridge:
         lifecycle: Managed       # bridge br-hs-<l2_vni>
   ```

3. **Wait for the bridge.** The `NodeNetworkState` of every VM-capable node lists an interface `br-hs-<l2_vni>` of type `ovs-bridge`. NMState rejects a mapping to a bridge that does not exist (nmstate 2.2.50 has this check, 2.2.45 does not), and the NMState operator of OpenShift 4.22 stops after five attempts per node and policy generation; the policy is then `Degraded` until an administrator acts. NMState refreshes a `NodeNetworkState` about once a minute, so this step can add about a minute to a Subnet create. A bridge that is missing at the limit, which is the one of step 6, fails the task `retryable: true` with the bridge and the nodes that lack it, unless OpenPERouter reports the `L2VNI` as `ValidationFailed`, which is final as in step 6. A re-run checks it too, because an existing policy can stay `Available` after a node lost the bridge.
4. **Create the bridge mapping policy.** One NMState policy per Subnet maps the physical network `osac-sn-<Subnet API ID>` to the Subnet's bridge on every VM-capable node. It has no `interfaces`: NMState does not manage the bridge, so applying the policy again leaves OpenPERouter's and OVN-Kubernetes' ports alone. NMState keeps the mappings of other policies.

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

5. **Create the ClusterUserDefinedNetwork.** The network has no VLAN: the bridge carries only this Subnet. Its IPAM follows `vm_services.dhcp`:

   - `kubernetes` (a DHCP Subnet): `ipam: {mode: Enabled, lifecycle: Persistent}`, `subnets: [<Subnet CIDR>]`, and `excludeSubnets` = `<gateway_ipv4>/32` plus the fewest CIDRs that cover the Subnet outside `ipam.overlay_ipv4_cidrs`. OVN-Kubernetes assigns each interface an address from the overlay range, keeps it in an `IPAMClaim` through restarts and live migration, and enforces it with IP port security, besides the source MAC. OVN-Kubernetes allows at most 25 `excludeSubnets` entries; a layout that needs more fails `retryable: false` with a message naming the limit.
   - `none` (a static Subnet): `ipam: {mode: Disabled}`, no `subnets`. OVN-Kubernetes assigns no address and checks only the source MAC of each interface (`macSecurity` keeps its default); OVN-Kubernetes disables IP port security only when IPAM is disabled.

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
         subnets: [<Subnet CIDR>]          # DHCP Subnet only
         excludeSubnets:                   # DHCP Subnet only
           - <gateway_ipv4>/32
           - <each CIDR of the Subnet outside overlay_ipv4_cidrs>
         ipam:
           mode: Enabled                   # static Subnet: Disabled
           lifecycle: Persistent           # DHCP Subnet only
         mtu: 1500
   ```

   For the VMaaS-only plan of the contract (overlay 0.75, fabric 0.25, LB VIP 0) and the Subnet `10.0.1.0/24`, `excludeSubnets` is `[10.0.1.1/32, 10.0.1.192/26]`.

6. **Wait until all three report ready.** The network: condition `NetworkCreated` is True and `NetworkAllocationSucceeded` is not False. The policy: condition `Available` is True, and every VM-capable node's enactment reports the policy's current generation (`status.policyGeneration` equals the policy's `metadata.generation`) with its condition `Available` True, as in `delete_subnet`, because the policy's `Available` alone can describe an earlier generation, or miss a node that was just added; `Degraded` True fails the task `retryable: true` with the policy's name and the message of its failed enactment (NMState rolls a failed node back to its previous state and, after its attempts, does not retry on its own; [Support Procedures](#support-procedures) has the recovery). The `L2VNI`, like the `L3VNI`, has no status of its own: it is ready when every VM-capable node has its `RouterNodeConfigurationStatus` without a node-wide failure ([Prerequisite checks](#per-cluster-prerequisites); retried) and none lists an entry with `kind: L2VNI` and `name: osac-sn-<Subnet API ID>` in `status.failedResources`. An entry with reason `ValidationFailed` is final (the task message carries the entry's `message`, for example a VNI that another `L2VNI` on the node uses); any other reason (`DependencyFailed`, `OverlayAttachmentFailed`, `FrrConfigurationFailed`) is retried. The status gives no positive signal for one `L2VNI`, so this wait cannot tell a node that applied it from one that has not reconciled it yet; lab gate 2 settles the signal the wait uses. The bridge that step 3 finds shows only that OpenPERouter created it, not that the VNI and the gateway behind it work. The policy and the network are created without waiting for each other.
7. Publish `osac_result: {compute_instance_supported: true}`.

**Idempotency.** A re-run finds its `L2VNI`, its policy and its network by name and owner labels and verifies them: the `L2VNI`'s `vni`, `routingDomain`, `gatewayIPs`, `hostMaster` and `nodeSelector`, the policy's `nodeSelector` and one mapping, and the network's topology, `physicalNetworkName`, `subnets`, `excludeSubnets`, IPAM mode and lifecycle and `mtu`, must equal what the input gives. A difference is a final failure (drift); the role does not patch a network that VMs may use. It restores missing ownership labels, annotations and the namespace selector. A run stopped between steps leaves an `L2VNI` without a policy, or a policy without a network; the next run continues from what it finds, and `delete_subnet` removes whatever exists.

##### `delete_subnet`

Called after every NetworkAttachment on the Subnet is deleted and before Fabric `delete_subnet`.

1. Remove leftovers by owner. First read the MultiNetworkPolicies whose owner labels name this Subnet: one whose manager, tenant or VirtualNetwork label names another is a final failure, before anything is changed. Then, for every namespace labelled `subnet.osac.openshift.io/<Subnet API ID>`, remove that label, then delete those policies and wait until they are gone. Normally there are none, because `delete_network_attachment` removed them.
2. Delete the ClusterUserDefinedNetwork `osac-sn-<Subnet API ID>` when its owner labels name this Subnet, with its UID as a precondition, and wait until it is gone.
3. Remove the bridge mapping: set the mapping's `state` to `absent` in the policy `osac-sn-<Subnet API ID>`, wait until the policy is `Available` and every VM-capable node's enactment reports the policy's new generation (`status.policyGeneration` equals the policy's `metadata.generation`) with its condition `Available` True, then delete the policy. `Available` alone can still describe the previous generation. Deleting a policy alone would leave the mapping on the nodes, so when the policy is absent while the `L2VNI` still exists (an administrator deleted a `Degraded` policy, or a create stopped before the policy), the step creates the policy with the mapping `absent` and removes it the same way. When the cluster does not serve the NMState API while the `L2VNI` still exists, the mapping cannot be removed: `retryable: true` (`NMState is not installed on cluster <id>, so the bridge mapping of Subnet <ID> cannot be removed`), and the `L2VNI` stays. A node that is not VM-capable while the task runs is outside the policy's `nodeSelector` and can keep the mapping. It has no effect: no later network uses the physical network name, which has the Subnet's API ID. [Support Procedures](#support-procedures) has its removal.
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

Input used: `target.id` (the ComputeInstance), `network_attachment.subnet`, `network_attachment.security_group_ids`, `network_attachment.vm_namespace`, `virtual_network.id`, `tenant`, `cluster.id`, `vm_services`. `interface.name` and `interface.ipv4_address` are not used: KubeMacPool puts the MAC on the VM's interface, OVN-Kubernetes learns it from the VM's pod and, on a DHCP Subnet, assigns the address itself.

```yaml
network_attachment:
  subnet: <Subnet API ID>
  interface: {type: overlay, name: net1}
  security_group_ids: [<SecurityGroup API ID>]
  vm_namespace: osac-vn-<primary VirtualNetwork API ID>
vm_services: {dhcp: kubernetes, default_route: false}
```

1. Check the input: `interface.type` is `overlay` and `vm_namespace` is present; otherwise fail `retryable: false` (`openperouter_evpn attaches only secondary VM interfaces`).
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

Steps 5 and 6 complete before step 7, so the policy objects exist before an interface can attach to the network in the namespace. A MultiNetworkPolicy has no status, so the role cannot confirm that OVN-Kubernetes enforces them; the VM's pod is created only after the task returns, and lab gate 3 checks that a new interface is filtered from its first packets. A re-run repeats every step and changes nothing that is already in place; the result is the same for the same target and Subnet. The task never reads or changes the VM.

##### `delete_network_attachment`

Called after the VM is gone and after the Fabric delete.

1. Namespace `vm_namespace` absent: succeed, its objects went with it.
2. Remove `target.id` from the annotation of `osac-baseline-deny-<Subnet API ID>`.
3. For every MultiNetworkPolicy in the namespace that this manager owns for a SecurityGroup of the attachment's VirtualNetwork (`osac.openshift.io/owner-kind: securitygroup`, `osac.openshift.io/virtualnetwork-id: <VirtualNetwork API ID>`) and that has `target.id` as a member: remove the member. Delete a copy with no member left; otherwise recompute its `policy-for` list. Selecting by VirtualNetwork, not by the input list, also cleans up after a partly applied attachment and leaves the VM's bindings on other VirtualNetworks alone.
4. When the baseline's annotation is now empty, no attachment of the Subnet is left in the namespace: remove the namespace label `subnet.osac.openshift.io/<Subnet API ID>` and wait until the NetworkAttachmentDefinition is gone, reading the baseline deny on every poll. Then delete the baseline with the last read's `resourceVersion` as a precondition, only while its annotation is still empty. An apply for another VM can add that VM to the annotation after step 2. When a read shows a member, also during the wait, or the precondition fails and the next read shows one, the task stops waiting, keeps the baseline and sets the namespace label again, so that VM's network is missing only until the label is back and is never exposed without the baseline. After it set the label, the task reads the baseline once more: when it still has a member, the task succeeds; when it is empty or absent, because another delete removed that VM in between, the task repeats this step from the label removal. No VM is attached in that short time, and a new apply creates the baseline before its VM. A run that was stopped is completed by its retry, which treats an absent baseline as empty: with members and no label it sets the label, and without members it removes the label. The policy outlives the exposure.

The task succeeds when nothing of the attachment is left, also when the apply never ran. It never deletes the namespace.

#### Policy objects

All are `MultiNetworkPolicy` (`k8s.cni.cncf.io/v1beta1`) in the VM's namespace and carry the ownership labels. The annotation `k8s.v1.cni.cncf.io/policy-for` names the NetworkAttachmentDefinitions a policy applies to, so a policy acts only on the interfaces a pod has on those networks. Rules select peers by `ipBlock` only, on DHCP and static Subnets alike, because SecurityGroup rules are CIDRs; the subject is selected by pod label.

**Baseline deny**, one per Subnet per namespace, owned by the Subnet. It selects every pod, for the Subnet's network only, and allows nothing; OVN-Kubernetes passes ARP itself. The guest's DHCP exchange with KubeVirt stays inside the VM's pod and never reaches the policy (lab gate 3).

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
  ingress: []
  egress: []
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
- **`policy-for`.** The copy applies to the group's VirtualNetwork's networks in that namespace: the NetworkAttachmentDefinition of every Subnet of the group's VirtualNetwork to which at least one member is attached. The role computes the list from the namespace's baseline denies (label `osac.openshift.io/virtualnetwork-id` and annotation `attached-compute-instances`) and the copy's members, on every bind and unbind. Each attempt of the guarded update reads the copy first and the baselines after it, and writes with the copy's `resourceVersion`. A bind adds its VM to the baseline before it changes the copy and an unbind removes it from the baseline before it changes the copy, so the baselines read are never older than the members written; a copy changed in between makes the write fail and the role reads both again. A VM bound to groups of two VirtualNetworks gets each group's rules only on its interface in that group's VirtualNetwork.
- **Union.** A VM's interface allows the union of the baseline and of every group bound to it. A VM bound to no group of a Subnet's VirtualNetwork cannot exist: the API requires SecurityGroups for a secondary attachment.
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

A VM with secondary interfaces runs in the namespace its primary interface's Kubernetes Manager returned, `osac-vn-<primary VirtualNetwork API ID>` for `cudn_evpn`. OSAC passes it as `vm_namespace`; the managers never call each other ([contract §4.1](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#41-manager-types)).

| In that namespace | Written by | Removed by |
|---|---|---|
| The namespace, its labels `osac.openshift.io/tenant` and `k8s.ovn.org/primary-user-defined-network`, the NetworkPolicies `osac-baseline-deny` and `osac-sg-<ID>` | `cudn_evpn` | `cudn_evpn` |
| The label `subnet.osac.openshift.io/<Subnet API ID>` | `openperouter_evpn` `apply_network_attachment` | `openperouter_evpn` `delete_network_attachment` (leftovers: `delete_subnet`) |
| The MultiNetworkPolicies `osac-baseline-deny-<Subnet API ID>` and `osac-sg-<SecurityGroup API ID>` | `openperouter_evpn` `apply_network_attachment` | `openperouter_evpn` `delete_network_attachment` (leftovers: `delete_subnet`, `delete_security_group`) |
| The NetworkAttachmentDefinition `osac-sn-<Subnet API ID>` | OVN-Kubernetes, from the label | OVN-Kubernetes, when the label is removed |

- `openperouter_evpn` reads the namespace and its tenant label, and writes only the label and the policies above. It never creates, relabels otherwise, or deletes the namespace.
- The two managers' policies do not interact: a NetworkPolicy acts on the pod's primary network, and a MultiNetworkPolicy only on the networks its `policy-for` names. The names cannot collide, because the kinds differ and a SecurityGroup belongs to one VirtualNetwork.
- The primary-role manager removes the namespace only in its `delete_virtual_network`, which runs after the primary VirtualNetwork has no Subnet, which requires that no VM references one. Every VM of the namespace is then gone, and with it every secondary NetworkAttachment and its objects. If the namespace disappears while the manager's objects are still in it, they are deleted with it and the label is gone; the delete tasks then find nothing.

#### Deletion order

1. The fulfillment service rejects a Subnet or SecurityGroup delete while any workload's stored network attachment references it ([Unified — Deletion dependency guards](/enhancements/OSAC-1433-unified-networking/design.md#deletion-dependency-guards)).
2. **VM delete:** VMaaS removes the VM, then deletes each NetworkAttachment: Fabric `delete_network_attachment` (unbind on the fabric), then Kubernetes `delete_network_attachment` (unbind; when last, remove the namespace label, then the baseline deny).
3. **SecurityGroup delete:** Kubernetes `delete_security_group` (copies, then the rules ConfigMap), then the Fabric delete.
4. **Subnet delete:** Kubernetes `delete_subnet` (leftover label and policies, the network, the bridge mapping, then the `L2VNI` with its bridge), then Fabric `delete_subnet` (segment, `l2_vni`). The network and the `L2VNI` objects are gone before the Fabric frees the VNI. The `IPAMClaim`s of the Subnet's interfaces went with their VMs.
5. **VirtualNetwork delete:** after every Subnet and SecurityGroup of it is gone, Kubernetes `delete_virtual_network` (the `L3VNI` with its VRF), then the Fabric delete. The `L3VNI` is gone before the Fabric frees `l3_vni`.

Within each task the order is: stop exposing, then remove policy, then remove node configuration. Networking never deletes a VM.

#### Limits

- Every secondary-role VirtualNetwork of a cluster, across all tenants, adds a VRF on every VM-capable node, and every secondary-role Subnet adds an OVS bridge, a veth pair to OpenPERouter, a gateway interface in its VRF and a bridge mapping on every VM-capable node, whether or not a VM there uses them. OSAC enforces no number; lab gate 8 measures how many VirtualNetworks and Subnets a node carries, and the installation guide states the tested numbers per cluster.
- On a static Subnet the cluster checks only the source MAC of an interface, and the node routes, so a VM can send from any address and that traffic is routed within its VirtualNetwork. The VRF keeps other VirtualNetworks and tenants out, and egress rules still apply. An ingress SecurityGroup rule that matches an address of the VirtualNetwork, on any of its Subnets, does not separate that address from a VM on a static Subnet of the VirtualNetwork that sends with it. On a DHCP Subnet OVN-Kubernetes drops traffic whose source is not the interface's assigned address.
- No ICMP-only SecurityGroup rules: the manager does not declare `security_group_icmp`.
- No default route, NAT or ExternalIP through a secondary interface. On a DHCP Subnet, a guest that runs no DHCP on the interface has no address on it ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)); on a static Subnet the interface has the address the tenant sets inside the guest, which OSAC does not show ([VMaaS — Static Subnets](/enhancements/OSAC-1435-vmaas-networking/design.md#static-subnets)).
- Every VM-capable node must have an underlay; a node without one has no working secondary interfaces.
- OpenPERouter has one uplink per node. When that NIC, its cable or its leaf fails, the secondary interfaces of the VMs on the node lose the fabric and every other node until it is back; primary interfaces do not depend on it, unless the uplink is a virtual function on the same physical port as `cudn_evpn`'s. The prerequisite check reads whether OpenPERouter applied its configuration, not the link or the BGP session, so it may not report this failure. Two uplinks are a [lab check](#provisional-until-lab-verified).
- Every node of a cluster that offers secondary interfaces uses the same AS, so `evpn.nodes[].asn` cannot give a node another one. This is a [lab check](#provisional-until-lab-verified) too.

#### Provisional until lab-verified

The pairing of an OVN-Kubernetes Localnet network with an OpenPERouter-fed bridge is not documented by either project. This design, like the contract's `evpn` schema, is provisional until OSAC verifies it in a lab against a real EVPN fabric; a gate that fails changes this design, not the contract's concepts. The manager is not released before every gate passes:

1. A VM with an EVPN primary network (`cudn_evpn`) and this secondary network on a DHCP Subnet: both interfaces work; KubeVirt reports the OVN-Kubernetes-assigned address of the secondary interface in the VMI `status.interfaces` without a guest agent, as VMaaS reads it there; KubeVirt hands the OVN-Kubernetes-assigned address to the guest by DHCP on the Localnet bridge interface, without a router option; it also offers the cluster's DNS servers (KubeVirt always does); with a QEMU guest agent and no DHCP on the interface in the guest, the VMI reports no address for it, and the address returns once DHCP runs; the address survives a live migration (the `IPAMClaim`).
2. The Localnet uplink on the OVS bridge that OpenPERouter manages for an `L2VNI`: OVN-Kubernetes attaches the network through the Subnet's bridge mapping, two Subnets on two bridges stay apart, 1500-byte frames pass, the bridge has STP off (live migration), NMState reports the bridge OpenPERouter created in the `NodeNetworkState` of every node within the wait of `create_subnet`, a mapping to a missing bridge is rejected as [`create_subnet`](#create_subnet) states and the recovery in [Support Procedures](#support-procedures) works, OpenPERouter keeps OVN-Kubernetes' port on the bridge it manages, removing one Subnet's mapping keeps the others, deleting an `L2VNI` removes its bridge from every node and deleting an `L3VNI` its VRF, a node that is added, whose `kubevirt.io/schedulable` label flaps or that is down is handled as the Risks state, and a positive signal that a node applied a given `Underlay`, `L3VNI` or `L2VNI` is identified for the waits in `create_virtual_network` and `create_subnet` (`RouterNodeConfigurationStatus` has only a node-wide `Ready` and failures per object).
3. MultiNetworkPolicy allow and deny on the Localnet network, with IPAM (DHCP Subnet) and without (static Subnet), selected by pod label with `ipBlock` peers; the guest's DHCP exchange with KubeVirt works with the baseline deny in place; a VM whose attachment is the first of its Subnet in the namespace is filtered from its first packets; and whether `ovnkube-node` still needs a rollout restart after `useMultiNetworkPolicy` is enabled.
4. Live migration, including MAC mobility through OpenPERouter: the fabric and the other nodes follow the VM's MAC to the destination node. The secondary interface keeps the MAC that KubeMacPool wrote into the VM spec through a restart and a live migration, on a DHCP and on a static Subnet.
5. Same-Subnet traffic between VMs on two nodes over the default MAC-VRF route targets of the `L2VNI`, with the fabric passing the type-2 and type-3 routes between the nodes without importing them.
6. OpenPERouter and OVN-Kubernetes' EVPN on the same node: two FRR instances, two VTEPs, both on VXLAN port 4789 in different network namespaces.
7. A static Subnet: a VM whose secondary interface has an address and a route set inside the guest, through the VM console, reaches another VM on the Subnet and a host behind that route through the node's gateway, with no DHCP on the segment and no default route through the interface; address and connectivity survive a live migration.
8. Scale: the number of secondary-role VirtualNetworks and Subnets a VM-capable node carries (VRFs, bridges, veth pairs, gateway interfaces, bridge mappings) with VirtualNetwork and Subnet create and delete times and NMState enactment staying within the task waits. The installation guide states the tested numbers.
9. A VM on a DHCP Subnet that sends from another address than its assigned one is dropped by OVN-Kubernetes.
10. The anycast gateway has one MAC on every node, recorded for the installation guide with whether it can be configured, and a VM's ARP for `gateway_ipv4` sees only it: the Fabric's gateway, if the Fabric serves one on the Subnet, is either not seen or uses that MAC.
11. Routed traffic between two Subnets of one VirtualNetwork on different nodes, and from a host on the fabric inside the VirtualNetwork's VRF, over route targets `0:<l3_vni>`.

Also verified in the lab, because the upstream sources do not state them: which installed object identifies the KubeVirt IPAM extensions' controller for the prerequisite check; which conditions a Localnet ClusterUserDefinedNetwork reports and when; that an `L3VNI` or `L2VNI` failure is visible in `RouterNodeConfigurationStatus` soon enough for the waits; that per-node `Underlay` objects sharing one VTEP CIDR give each node a distinct VTEP address; that the VMs on a node reach their Subnets again after its underlay interface is replaced; and that the fabric keeps the routes of two VirtualNetworks with the same CIDR on two clusters apart.

**Lab checks that can lift a limit.** These do not block the release. Until one passes, its limit stays:

- **Two uplinks per node.** By its source, OpenPERouter's `Underlay` accepts several interfaces and neighbors. The check: with two uplinks to two leaves, traffic continues when either link fails, and the node does not carry traffic between the leaves (v0.3.0 has no filter for the routes it passes on). If it passes, `secondaryUplinks` accepts more than one entry: one macvlan and one neighbor each, the same VTEP address announced on all, and BGP moves the traffic when a link fails. Spreading traffic over leaves with different ASs needs a BGP setting that is only on OpenPERouter's main branch, and it has no setting for a preferred link.
- **The uplink shared with `cudn_evpn`.** The macvlan is on the device `cudn_evpn`'s endpoint peers over, with both node addresses and the leaf's in one subnet. The check: both endpoints keep their BGP sessions and carry traffic at the same time. If it passes, the chart and the installation guide allow it for nodes without a spare NIC or virtual function.
- **A different AS per node.** By its source, FRR ignores the AS when it matches default MAC-VRF route targets, so same-Subnet traffic between nodes should still work; the leaves must pass the routes too. If it passes, `evpn.nodes[].asn` applies to both endpoints.

**Dependency.** OpenPERouter v0.3.0 has everything this design uses: the `L2VNI` OVS host bridge (`hostMaster.type: OVSBridge`, `lifecycle: Managed`), `routingDomain` and `gatewayIPs` on an `L2VNI`, and route targets on an `L3VNI` (since v0.2.0). No unreleased upstream change is needed. The object shapes above follow that release and are re-checked against the release each OSAC release pins.

**Fabric dependency.** The fabric only carries the segments and the IP-VRF: it extends each secondary-role VirtualNetwork's IP-VRF to this manager's endpoint, as for any `evpn` VirtualNetwork, and passes each Subnet's MAC-VRF routes between the nodes without importing them ([EVPN endpoint](#evpn-endpoint)). On a static Subnet it must also not drop traffic for using an address its DHCP did not hand out (no dynamic ARP inspection or IP source guard there). It has no VM DHCP, gateway or anti-spoofing duty for secondary interfaces, so any Fabric Manager that declares `evpn` pairs with this manager, Netris included, and the lab runs on Netris.

### Security Considerations

**Tenant isolation.**

- Each Subnet is its own L2 segment end to end: its own OVS bridge on each node, its own L2 VNI on the wire. A VM interface is attached only to its Subnet's network and bridge; no VLAN tag separates Subnets, so no tag can be forged.
- Each VirtualNetwork is its own routing domain: its own VRF on each node and its own L3 VNI with route targets `0:<l3_vni>`. A Subnet's gateway lives only in its VirtualNetwork's VRF, so routed traffic never crosses into another VirtualNetwork or tenant.
- A Subnet's network is attachable only in namespaces that carry the Subnet's label. Only this manager sets that label, and only after it checked that the namespace's `osac.openshift.io/tenant` label equals the attachment's tenant; OSAC checks the same before it accepts the result. A tenant has no access to the cluster.
- VirtualNetworks may have overlapping CIDRs. Nothing on the cluster keys on an address: objects are named and selected by API ID.

**Policy.**

- The baseline deny and the SecurityGroup copies exist in a namespace before the namespace label exposes the network, and are removed after it. Two racing deletes can leave the label without the baseline for a moment, with no VM attached, and the task then removes the label. A VM interface is never on the network without the baseline object; that OVN-Kubernetes enforces it from the interface's first packets is lab gate 3.
- Policy is allow-only and stateful; an interface allows the union of its groups. Rules never allow more than the group states; a rule the backend cannot express fails the task.
- On a DHCP Subnet the cluster checks the source MAC and the source address: OVN-Kubernetes drops traffic from any address other than the interface's assigned one. On a static Subnet it checks only the source MAC ([Limits](#limits)): a VM there can send from any address, the node routes that traffic within the VirtualNetwork, and it may match an `ipBlock` rule written for another address of the VirtualNetwork, on any of its Subnets. A tenant that needs address-level trust uses DHCP Subnets.
- The fabric may also enforce SecurityGroups on the interface, or do nothing as a documented no-op; this manager always enforces.
- The baseline allows nothing, so no DHCP server on the segment can answer a VM unless the tenant's own SecurityGroups allow it; a VM's address comes from KubeVirt inside its own pod.

**Node network configuration.** Creating a VirtualNetwork or a Subnet changes the network state of every VM-capable node: OpenPERouter creates a VRF per VirtualNetwork and a bridge and gateway interface per Subnet in its own namespace, and the role writes one NMState policy per Subnet. The policy holds only one OVN bridge mapping, and the role writes no other policy and no interface; the policy's name, mapping and bridge come from the Subnet's API ID and its validated `l2_vni`, and the VRF's name from the validated `l3_vni`. NMState rolls a node back when an enactment fails. The credential `osac-remote-access` already holds `cluster-admin` on the cluster ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)); writing node network configuration adds no permission, and no tenant input reaches the policy except as validated IDs and numbers.

**Credentials and input.** The role uses the per-cluster kubeconfig that the contract mounts and no other secret. Values that reach object names and labels are API IDs (lowercase UUIDs) and integers that OSAC validated (`l2_vni` and `l3_vni` from 1 to 16777215); the gateway and the CIDRs come from the Subnet layout OSAC computed, and the CIDRs and ports of rules from the fulfillment API's validation. No input is evaluated as a template.

**BGP.** Session authentication between OpenPERouter and the leaves is an installation matter of the `Underlay` and the provider; OSAC stores no BGP secret.

### Failure Handling and Recovery

Status is the contract's: the `Ready` condition and `status.jobs` of the resource; retryable and final failures are distinct ([contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors), [§4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)). OSAC retries a retryable failure with backoff (two minutes, doubling to thirty) with no attempt limit, and retries every failed delete.

| Failure | Task | Result | Recovery and what the user sees |
|---|---|---|---|
| No kubeconfig for `cluster.id` | any | `retryable: true` | PENDING; recovers when the cluster's key is distributed |
| A prerequisite is missing or failed | `create_virtual_network`, `create_subnet`, `apply_network_attachment` | `retryable: true`, names it | PENDING; the admin adds it, the next retry succeeds |
| Kubernetes API error or timeout | any | `retryable: true` | PENDING; retried |
| `L3VNI`, `L2VNI`, network, NMState policy, ConfigMap or policy name held by a foreign object | create, apply | `retryable: false` | FAILED; an administrator investigates the foreign object |
| Drift in an owned `L3VNI` | `create_virtual_network` | `retryable: false` | FAILED; delete and recreate the VirtualNetwork |
| Drift in an owned `L2VNI`, NMState policy or network | `create_subnet` | `retryable: false` | FAILED; delete and recreate the Subnet |
| The VirtualNetwork's `status.l3Vni` is missing, or its `L3VNI` is missing | `create_virtual_network`, `create_subnet` | `retryable: false` | FAILED; the hub job entry names the VirtualNetwork |
| The layout needs more than 25 `excludeSubnets` entries | `create_subnet` | `retryable: false` | Subnet FAILED; the message names the limit |
| The bridge mapping policy is `Degraded` | `create_subnet` | `retryable: true`, names the policy | PENDING; the admin fixes the node and deletes the policy; the next retry recreates it and NMState enacts it again |
| OpenPERouter reports the `L3VNI` or `L2VNI` `ValidationFailed` | `create_virtual_network`, `create_subnet` | `retryable: false` | FAILED; the hub job entry has OpenPERouter's message |
| `L3VNI` not ready in time | `create_virtual_network` | `retryable: true` | PENDING; check the node's `RouterNodeConfigurationStatus` |
| The Subnet's bridge is missing on a VM-capable node | `create_subnet` | `retryable: true`, names the bridge and the nodes; no policy and no network is created | PENDING; check OpenPERouter on the node and the node's `NodeNetworkState` |
| Network, policy or `L2VNI` not ready in time | `create_subnet` | `retryable: true` | PENDING; check OVN-Kubernetes, the policy's enactments and the node's `RouterNodeConfigurationStatus` |
| Invalid input: `vm_services` other than `dhcp` `kubernetes` or `none` with `default_route` false, `network_segment.type` other than `evpn`, `interface.type` other than `overlay` | `create_subnet`, `apply_network_attachment` | `retryable: false` | Subnet FAILED, or VM `Failed` with `NetworkAttachmentFailed`; the message names the input, which only an OSAC defect produces |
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
- **The VMI reports no address for a secondary interface** (DHCP Subnets only): not a task failure of this manager. The address in the VM status stays empty, the VM is not Ready (`WaitingForIPAddress`, naming the interface), and VMaaS raises `IPAddressNotFound` after ten minutes ([VMaaS — Network status](/enhancements/OSAC-1435-vmaas-networking/design.md#network-status-and-address-discovery)).
- **A node loses its underlay, or a VirtualNetwork's VRF, or a Subnet's bridge or mapping, after they exist:** VMs on that node lose connectivity on secondary interfaces; OSAC does not detect data-path failures. The cluster's readiness probe reports the prerequisite, and new tasks retry.

### RBAC / Tenancy

No tenant-facing RBAC changes: tenants use only the fulfillment API, which filters by `osac.openshift.io/tenant` through OPA, and have no access to the VM-hosting cluster.

The role's jobs run in the networking instance group and act only on the tenant's assigned VM-hosting cluster, with that cluster's `osac-remote-access` credential ([contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)). This design adds no service account or ClusterRole. The role needs:

**On the VM-hosting cluster:**

- ConfigMaps in the cluster's OSAC namespace: get, list, create, update, delete.
- `l3vnis`, `l2vnis` (`network.openperouter.io`) in `openperouter-system`: get, list, create, patch, delete.
- `underlays`, `routernodeconfigurationstatuses` (`network.openperouter.io`) in `openperouter-system`: get, list.
- `nodenetworkconfigurationpolicies` (`nmstate.io`): get, list, create, patch, delete. `nodenetworkconfigurationenactments` (`nmstate.io`): get, list, for the failure message and the waits in `create_subnet` and `delete_subnet`. `nodenetworkstates` (`nmstate.io`): get, list, for the wait for the bridge in `create_subnet`.
- `clusteruserdefinednetworks` (`k8s.ovn.org`): get, list, create, patch, delete.
- `multi-networkpolicies` (`k8s.cni.cncf.io`), all namespaces: get, list, create, update, patch, delete.
- `network-attachment-definitions` (`k8s.cni.cncf.io`), all namespaces: get, list. `ipamclaims` (`k8s.cni.cncf.io`): no access beyond the API discovery of the prerequisite check; the role never reads or writes an `IPAMClaim`.
- Namespaces: get, list, patch. The role patches only its own label; it needs no create or delete.
- `selfsubjectreviews` (`authentication.k8s.io`): create, to find the cluster's OSAC namespace.
- `mutatingwebhookconfigurations` (`admissionregistration.k8s.io`): get, list, for the KubeMacPool check.
- Nodes: list. `networks` (`operator.openshift.io`): get.

**On the hub:** nothing. The manager reads no OSAC CR and writes no hub object; unlike `cudn_evpn` it needs no Subnet read, because every Subnet has its own network and no ownership is shared between Subnets.

**Tenant isolation metadata.** Every object carries the label and annotation `osac.openshift.io/tenant` and the annotation `osac.openshift.io/owner-reference` (`VirtualNetwork/<name>`, `Subnet/<name>` or `SecurityGroup/<name>`), with the ownership labels of [Rules for every task](#osac-aap-openperouter_evpn-role). They are for traceability and cleanup; `tenant` never authorizes. Cleanup is by the owning task, not by Kubernetes owner references.

### Observability and Monitoring

No new observability changes. Existing monitoring mechanisms apply: the role adds no metric, alert or Kubernetes event. Progress and failures are observed through:

- `status.jobs` of the VirtualNetwork, Subnet, SecurityGroup and NetworkAttachment: `task`, `manager: kubernetes`, `attempt`, `state`, `jobID`, `message`. For a resource under a secondary-role VirtualNetwork, `status.networkManagers.kubernetes` names `openperouter_evpn`.
- The AAP job named by `jobID`. A secondary interface's job label ends in `-<interface name>-<attempt>`.
- On the VM-hosting cluster: the routing domains (`oc -n openperouter-system get l3vni -l osac.openshift.io/k8s-manager=openperouter_evpn`); the network's conditions (`oc get clusteruserdefinednetwork osac-sn-<Subnet ID> -o yaml`); an interface's address claim (`oc -n <namespace> get ipamclaims`); the per-node router status (`oc -n openperouter-system get routernodeconfigurationstatus`); the bridge mapping policies and their enactments (`oc get nncp -l osac.openshift.io/k8s-manager=openperouter_evpn`, `oc get nnce`), whose count is the number of Subnets on the cluster; the policies (`oc -n <namespace> get multi-networkpolicy`).
- The `TenantNetworkingReady` condition of the VM-hosting cluster, which includes this manager's prerequisites when the deployment selects it ([OSAC-7305](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md)).

### Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| The Localnet network and the OpenPERouter-managed bridge do not interoperate as designed (the mapping on a bridge NMState does not manage, KubeVirt's DHCP on a Localnet interface, the anycast gateway beside the fabric, two EVPN stacks on a node). | The design is provisional; eleven lab gates block the release ([Provisional until lab-verified](#provisional-until-lab-verified)). A failed gate changes this design only: the contract knows a Kubernetes Manager with `vm_services`, not this mechanism. |
| A later OpenPERouter release changes the `v1alpha1` API this design uses. | `L3VNI`, `L2VNI` and `Underlay` are `v1alpha1`; the role is validated against one pinned release per OSAC release (v0.3.0 or later), and object shapes are re-checked against it. |
| Many VirtualNetworks and Subnets on a cluster load every node (VRFs, bridges, gateway interfaces, mappings, NMState enactments) and slow creation. | Lab gate 8 measures it and the installation guide states the tested numbers. A failed enactment fails the task retryably and names the policy; NMState rolls the node back. |
| Leaked objects (a VirtualNetwork or Subnet CR force-removed without its delete) keep a VRF, or a bridge and a mapping, on every node. | Every object carries its owner's API ID; [Support Procedures](#support-procedures) describes the check and the removal. |
| A VM on a static Subnet sends from another address, and the node routes it within the VirtualNetwork. | Documented limit. The source MAC is checked, egress rules apply, the VRF keeps other VirtualNetworks and tenants out. On DHCP Subnets OVN-Kubernetes drops such traffic; lab gate 9 checks it. |
| The anycast gateway and a gateway the Fabric serves on the same Subnet answer ARP for `gateway_ipv4` with different MACs. | The contract's gateway MAC rule: a Fabric that serves `gateway_ipv4` uses this manager's gateway MAC or its design states the risk, and it need not serve the gateway on a Subnet without physical attachments, as every secondary-role Subnet is in this release; lab gate 10 checks it. |
| A rule update races a bind and leaves a copy with old rules. | The copy records the hash of the rules it was made from; the bind re-reads the ConfigMap after creating the copy, and `create_security_group` lists the copies after writing the ConfigMap. |
| Two VMs of one namespace bind and unbind at once and lose an update. | Every shared-object update carries a `resourceVersion` precondition and is repeated on conflict. |
| A node lacks an underlay, or a Subnet's bridge or mapping, and a VM scheduled there has a dead secondary interface. | `nodes[]` must list every VM-capable node; the prerequisite checks and the cluster's readiness probe report a failed node. The `L3VNI`s, the `L2VNI`s and the bridge mapping policies select VM-capable nodes by label, so a new node gets them, but its `Underlay` needs a `nodes[]` entry; until it has one, `UnderlayNotReady` blocks creates and applies on that cluster. NMState can give up on the mappings of a new node before its bridges exist, and no task notices for a Subnet that is already Ready. [Support Procedures](#support-procedures) has the node-add steps, with the check of the mappings and their recovery; lab gate 2 checks both. |
| A node's `kubevirt.io/schedulable` label turns false (KubeVirt sets it when virt-handler stops reporting), so OpenPERouter removes the VRFs and Subnet bridges under its running VMs, or a VM-capable node that is down keeps a bridge mapping policy from becoming `Available`. When the label returns, NMState can try the mappings before the bridges are back and leave the policies `Degraded`. | Lab gate 2 checks these cases, among them whether the mapping that stays on the node works again with the bridge. The recovery is the one for a new node. A policy that never becomes `Available` makes `create_subnet` and `delete_subnet` retry, and the support procedure names the node. |
| The Fabric side peers with only one of the cluster's two EVPN endpoints. | The endpoint is part of the installation agreement per cluster; the conformance profile `vm_secondary` exercises the path. |
| The guest runs no DHCP on the secondary interface. | Documented: the image or the tenant turns it on ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)). On a DHCP Subnet the status shows the interface's address, the one OVN-Kubernetes assigned, read from the VMI, or, when a QEMU guest agent reports the interface without an address, none, and the VM waits for it. The interface does not work until the guest uses the address; the platform cannot confirm that it does. |

Security review: the networking working group reviews the isolation and policy model with the OVN-Kubernetes and OpenPERouter owners as part of the lab gates.

### Drawbacks

- **A second EVPN stack per node.** A cluster that offers secondary interfaces runs FRR-K8s for `cudn_evpn` and OpenPERouter for this manager, with separate peering, VTEP CIDR and a dedicated NIC or virtual function per node; they share only the AS and the node list. The provider configures and operates both. This is the cost of not waiting for OVN-Kubernetes' own EVPN on networks of its Secondary role; when that exists, `cudn_evpn` can declare the secondary role and be selected for it ([Alternatives](#alternatives-not-implemented)).
- **A VRF per VirtualNetwork on every node.** Every secondary-role VirtualNetwork of the cluster, across tenants, has a VRF on every VM-capable node, and every Subnet a gateway interface in it, used there or not; VirtualNetwork tasks change the nodes too.
- **Weaker anti-spoofing on static Subnets.** Without IPAM the cluster cannot bind an address to an interface, and the node routes whatever the VM sends within the VirtualNetwork.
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

### OVN-Kubernetes' own EVPN on Secondary-role networks

Build secondary interfaces as OVN-Kubernetes networks of role Secondary with EVPN transport, with one EVPN stack per node.

- **Pros:** one endpoint, one peering, OVN-Kubernetes IPAM and IP source checks.
- **Cons:** not available: EVPN is supported on primary user-defined networks only.
- **Rejected for now.** When it is available, `cudn_evpn` can declare the secondary role and be selected for it by replacing the NetworkClass.

### An OVN-Kubernetes overlay network of role Secondary

Build each secondary-role Subnet as an OVN-Kubernetes Layer2 ClusterUserDefinedNetwork with role Secondary: an overlay inside the cluster, with no fabric segment.

- **Pros:** no OpenPERouter, no node bridge, no second EVPN stack; OVN-Kubernetes IPAM and IP source checks.
- **Cons:** the network stays inside the cluster. OVN-Kubernetes' own EVPN covers only primary networks, not networks of its Secondary role, so the segment never reaches the fabric, and nothing outside the cluster (a provider's management server, a host in the VirtualNetwork's routing domain) can reach the VMs over it.
- **Rejected:** a secondary-role Subnet is an `evpn` segment that the Fabric Manager carries, like every Subnet; a cluster-only overlay is a different kind of network.

### OVN-Kubernetes Localnet DHCP mode

Set the network's `ipam.mode` to `DHCP`, so OVN-Kubernetes learns each interface's address from an external DHCP server on the segment and can check source addresses.

- **Pros:** address-aware policy and source checks with addresses served outside the cluster.
- **Cons:** needs an external DHCP server on every segment, which the fabric would have to provide; upstream states it does not support KubeVirt live migration.
- **Rejected:** live migration is required, and `ipam.mode: Enabled` gives the same source checks without an external server.

### L2 VNI only; the fabric serves the gateway and VM DHCP

The previous revision of this design: each Subnet is an `L2VNI` with no routing domain and no gateway, the Localnet network has IPAM disabled, the fabric serves `gateway_ipv4` and DHCP for the VM interfaces without a router option, and OSAC learns each address through a Fabric lease query.

- **Pros:** no VRF on the nodes; one gateway per Subnet, the fabric's.
- **Cons:** every Fabric Manager needs new duties for VM interfaces: DHCP without a router option that answers only the attachments' MACs, lease queries by MAC, and routing from the segment only sources inside the Subnet. Netris cannot serve that DHCP, so the lab Fabric Manager could not pair with it. It depended on per-`L2VNI` route targets that no OpenPERouter release has, and it left address spoofing within the Subnet open on every Subnet.
- **Rejected:** symmetric IRB and cluster IPAM, as `cudn_evpn` uses on the primary path, need no new Fabric duty and check source addresses on DHCP Subnets.

### L2 and L3 VNI with IPAM disabled and fabric DHCP

This design's L3 VNI and anycast gateway, but with the Localnet IPAM disabled and the fabric serving DHCP for the VM interfaces.

- **Pros:** the routing of this design without the KubeVirt IPAM extensions.
- **Cons:** keeps the fabric's VM DHCP duty and its lease queries; without IPAM the cluster checks no source address, and the node routes spoofed addresses within the VirtualNetwork.
- **Rejected:** it keeps the fabric's VM DHCP duty and routes spoofed addresses.

### Building both roles inside `cudn_evpn`

One Kubernetes Manager that builds the primary network with OVN-Kubernetes EVPN and the secondary ones with OpenPERouter.

- **Pros:** one registration, one role.
- **Cons:** the registration would hide which backend built a network; when the secondary backend changes, existing networks would have no recorded builder to run their deletes.
- **Rejected:** one manager per backend keeps `status.networkManagers.kubernetes` truthful for every resource.

## Open Questions

None. What is not yet confirmed is a lab gate, not an open design choice: see [Provisional until lab-verified](#provisional-until-lab-verified).

## Test Plan

The [test plan](testplan.md) has every case with its tier, lane and coverage status. Summary:

### Unit Tests

- **osac-aap (pytest), `plugins/filter/openperouter_evpn.py`:** the rule mapping for `tcp`, `udp`, `all`, a port range, an empty direction, and the rejection of `icmp`; the bridge name `br-hs-<l2_vni>` and the VRF name `osac-<l3_vni>` within 15 characters for the largest VNI, and the physical network name; the `excludeSubnets` for several layouts and the 25-entry limit; the `policy-for` list for one and several Subnets of a VirtualNetwork and for a VM bound in two VirtualNetworks; the member list with a first bind and a last unbind.
- **osac-installer (render checks):** the registration is rendered exactly when `global.networking.secondaryK8sManager` is `openperouter_evpn`, with `interface_roles: secondary` and no `capabilities`; the installer rejects the value without `k8sManager` or without VMaaS; `evpn.secondaryVtepCIDR` with `evpn.nodes[].secondaryUplinks` renders the `Underlay` objects with the macvlan underlay and the node addresses, and none when it is empty; each invalid combination listed in [Per-cluster prerequisites](#per-cluster-prerequisites) fails the render; `cudn_evpn`'s objects are the same with and without it.
- **osac-operator (Go, Ginkgo):** a NetworkClass with this registration as `secondary_k8s_manager` resolves and records `{name, ansibleRole}`; it is FAILED when the registration is selected as `k8s_manager`. These are the contract's resolution rules, exercised with this registration.

### Integration Tests

- **osac-aap component integration (disposable Kind, real Kubernetes API, the real role through the generic playbook):** each of the eight tasks against CRD fixtures for OpenPERouter, the ClusterUserDefinedNetwork, MultiNetworkPolicy, NetworkAttachmentDefinition, `IPAMClaim`, NMState and the cluster network configuration, with a fixture standing in for OVN-Kubernetes and OpenPERouter status: object shapes (the `L3VNI`, the `L2VNI`'s routing domain and gateway, the network's IPAM on DHCP and static Subnets), ownership labels, re-runs, the bridge mapping policy and its removal, drift and foreign-object refusals, the policy-before-label order, concurrent binds in one namespace, the rule-update race, delete order and leftovers, every prerequisite's retryable failure, and that no `cudn_evpn` object in the shared namespace changes.
- **osac-operator (Envtest, fake AAP):** a secondary-role VirtualNetwork's Kubernetes task gets `status.l3Vni`; a Subnet of it launches the Kubernetes task of the secondary manager with the plan's layout, `network_segment` and `vm_services`; a secondary NetworkAttachment's Kubernetes input has `vm_namespace` and its result must carry `network`.

### E2E Tests

- **Lab (real Netris fabric, OpenShift with OpenShift Virtualization, both Kubernetes Managers), pytest in `tests/e2e/networking/vmaas/`:** only what integration cannot show: the eleven lab gates. A VM with a primary and a secondary interface gets the OVN-Kubernetes-assigned address on the secondary one by DHCP with no default route; a spoofed source on a DHCP Subnet is dropped; a VM on a static Subnet, with an address and a route set inside the guest, reaches a host behind that route; two VMs on different nodes reach each other on the secondary Subnet only when their SecurityGroup allows it, and across two Subnets through the anycast gateway; a rule update takes effect; two VirtualNetworks stay apart; both interfaces and their addresses survive a live migration; teardown leaves no `L3VNI`, `L2VNI`, bridge, bridge mapping, network or policy.
- **Tricky areas:** the bridge mapping on a bridge NMState does not manage; KubeVirt's DHCP on a Localnet interface with persistent IPAM; MAC mobility timing during migration; two EVPN endpoints on one node; the anycast gateway beside a gateway the fabric serves; route target `0:<l3_vni>` import on a fabric whose leaves use another format.

## Graduation Criteria

Release labels are not assigned by this design. The manager is released when every lab gate in [Provisional until lab-verified](#provisional-until-lab-verified) has passed on the OSAC lab, the component and E2E cases of the [test plan](testplan.md) pass, and the limits above are in the installation guide. The contract's conformance profile `vm_secondary` (selector `vmaas_secondary`) is the provider-facing acceptance of the Fabric side.

## Upgrade / Downgrade Strategy

This design follows [contract §8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#8-impact-and-compatibility): upgrading an existing installation is unsupported; use a fresh, compatible installation with the registrations, execution environment, operator and fulfillment service of one tested release.

- **Adding, removing or changing the manager** changes `secondary_k8s_manager`, and the NetworkClass is immutable: it means [Replacing the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass), which deletes every workload, networking resource and Tenant of the deployment. Prepare every VM-hosting cluster before the replacement that adds the manager. For the life of a resource its delete uses the manager it recorded at create, so it reaches this role as long as the role is in the image. After a removal the administrator removes the per-cluster prerequisites.
- **A deployment without `secondary_k8s_manager`** is unaffected: nothing of this design is rendered or run.

## Version Skew Strategy

No cross-release skew is supported: the installer, execution environment, operator and fulfillment service are deployed as a tested set, and the task inputs (`vm_services`, `vm_namespace`) and the result (`vm_attachment.network`) must agree across them.

`L3VNI`, `L2VNI`, `Underlay`, NodeNetworkConfigurationPolicy, ClusterUserDefinedNetwork, `IPAMClaim` and MultiNetworkPolicy are external APIs. Their versions belong to OpenPERouter, OpenShift and KubeVirt. The OpenPERouter API is `v1alpha1` and may change between releases; an OSAC release names the OpenPERouter and OpenShift versions it was validated with, and OSAC provides no migration between external API versions.

## Support Procedures

**Failure detection.**

| Symptom | Likely cause | Check |
|---------|-------------|-------|
| VirtualNetwork or Subnet PENDING, job message names a prerequisite | Cluster not prepared, a node's underlay failed, or OpenPERouter's pods lack the SCC grant | The named object; `oc -n openperouter-system get routernodeconfigurationstatus`; `oc -n openperouter-system get pods` |
| VirtualNetwork PENDING or FAILED, job message names its `L3VNI` | OpenPERouter could not create the VRF on a node | The node's `RouterNodeConfigurationStatus` `status.failedResources`; `oc -n openperouter-system exec <router pod> -c frr -- vtysh -c "show vrf"` |
| Subnet PENDING, job message names a bridge `br-hs-<l2_vni>` | OpenPERouter did not create the bridge on a node, or NMState does not report it | `ovs-vsctl list-br` on the node; `oc get nns <node> -o yaml`; the node's `RouterNodeConfigurationStatus` |
| Subnet PENDING, job message names a bridge mapping policy | NMState could not enact the Subnet's mapping on a node | `oc get nncp osac-sn-<Subnet ID>`; `oc get nnce` for that policy on the failing node |
| VirtualNetwork or Subnet FAILED, `… exists and is not owned by …` | A foreign object holds an `osac-vn-<ID>` or `osac-sn-<ID>` name | Read the object's labels; do not relabel it to make the task pass |
| VM stays provisioning, apply waits for the NetworkAttachmentDefinition | The network is not ready, or the namespace label is missing | The network's conditions; the namespace labels |
| VM not Ready with `WaitingForIPAddress` naming a secondary interface (DHCP Subnet) | OVN-Kubernetes assigned no address: the overlay range is exhausted, the KubeVirt IPAM extensions are missing, or the network is not ready | The VMI's `status.interfaces`; `oc -n <namespace> get ipamclaims`; the launcher pod's `k8s.v1.cni.cncf.io/network-status` annotation; the network's conditions |
| Address in the VM status, but the guest has none or another one on the interface (DHCP Subnet) | The guest runs no DHCP on the interface, or KubeVirt's DHCP did not answer | In the guest, the interface's DHCP log; the VMI's `status.interfaces`; the launcher pod's logs |
| Address assigned, no connectivity between two VMs on one Subnet | SecurityGroup rules; the MAC-VRF routes do not reach the other node; on a DHCP Subnet, a guest using another address than its assigned one; on a static Subnet, no address set in the guest, or one that another VM uses ([VMaaS — Static Subnets](/enhancements/OSAC-1435-vmaas-networking/design.md#static-subnets)) | `oc -n <namespace> get multi-networkpolicy -o yaml`; `oc -n openperouter-system exec <router pod> -c frr -- vtysh -c "show evpn vni"` and `show bgp l2vpn evpn` on both nodes |
| No connectivity to another Subnet of the VirtualNetwork, or to a host in its routing domain | The guest has no route through the secondary interface's gateway; the `L3VNI` is missing on a node; the fabric does not import `0:<l3_vni>` | The guest's routes; `vtysh -c "show bgp vrf osac-<l3_vni> ipv4 unicast"` in the router pod; the leaf's routes in the VirtualNetwork's IP-VRF |
| SecurityGroup rules have no effect on secondary interfaces | MultiNetworkPolicy was enabled, but `ovnkube-node` did not pick it up | `oc get network.operator.openshift.io cluster -o jsonpath='{.spec.useMultiNetworkPolicy}'`; `oc -n openshift-ovn-kubernetes rollout restart daemonset/ovnkube-node` |
| Connectivity lost after live migration | MAC mobility not followed, the address not kept, or the MAC not kept because KubeMacPool did not assign it | The type-2 route for the VM's MAC on source and destination; the interface's `IPAMClaim`; `macAddress` of the interface in the VirtualMachine |
| Subnet stuck PENDING or DELETING, the bridge mapping policy not `Available` | A VM-capable node failed or did not run the enactment | `oc get nnce` for the policy; fix or drain the node; for a `Degraded` policy, delete it so the next retry recreates it. Do not delete the policy of a Subnet that is Ready: no task recreates it ([Adding a VM-capable node](#support-procedures) has its recovery) |
| Works on some nodes only | A node without underlay, with its uplink or BGP session down, or without the VirtualNetwork's VRF or the Subnet's bridge or mapping | `RouterNodeConfigurationStatus`, `vtysh -c "show bgp l2vpn evpn summary"` in the router pod, `ovs-vsctl list-br` and the NMState enactment of that node |

**Leaked Subnet objects.** Objects whose Subnet no longer exists keep a bridge and a mapping on every node until removed. An administrator lists the bridge mapping policies with `osac.openshift.io/k8s-manager=openperouter_evpn`, reads each one's `osac.openshift.io/owner-id`, and confirms on the hub that no Subnet CR has that API ID (`osac.openshift.io/subnet-uuid=<ID>`). Only then remove them in the order of `delete_subnet`: the ClusterUserDefinedNetwork, the mapping (set `absent`, wait, delete the policy), then the `L2VNI`. A leaked `L3VNI` is removed the same way, after no `L2VNI` names it as its routing domain, once the hub has no VirtualNetwork CR with its owner ID. An API error is not proof of absence.

A node that was not VM-capable when a Subnet was deleted can keep that Subnet's bridge mapping, without a policy that names it. An administrator compares `ovs-vsctl get Open_vSwitch . external_ids:ovn-bridge-mappings` on the node with the cluster's bridge mapping policies, and removes an `osac-sn-<ID>` mapping that no policy has with an NMState policy that selects the node and sets the mapping `absent`; once it is `Available`, the policy is deleted.

**Disabling the feature.** Removing `secondary_k8s_manager` replaces the NetworkClass, which deletes every workload, networking resource and Tenant of the deployment, not only those with secondary interfaces.

1. Replace the NetworkClass without `secondary_k8s_manager` ([Replacing the NetworkClass](/enhancements/OSAC-1433-default-networking/design.md#replacing-the-networkclass)), and remove the registration ConfigMap.
2. On each VM-hosting cluster, remove the per-cluster prerequisites (clear `evpn.secondaryVtepCIDR` and remove every node's `secondaryUplinks`, then run the job again as for [adding a node](#support-procedures); without the job, delete the `Underlay` objects) and the fabric peering with the endpoint.

- **Cluster health:** no impact; the objects are inert without Subnets.
- **Running workloads:** every workload is deleted by the NetworkClass replacement, with or without secondary interfaces.
- **New workloads:** the API rejects secondary-role VirtualNetworks once the NetworkClass has no secondary manager.

**Re-enabling.** Prepare the clusters, replace the NetworkClass with the manager selected (which again deletes every workload, networking resource and Tenant), and recreate the networks. Nothing is adopted from before.

**Adding a VM-capable node.** Add the node's `evpn.nodes[]` entry with its `secondaryUplinks` and run the job again, so it gets its `Underlay`: upgrade `osac-infra` on the installer's cluster, or run `setup-remote-cluster.sh prepare` with that cluster's `EVPN_VALUES` on a remote one (without `EVPN_VALUES` the script skips EVPN), and have the provider peer with its OpenPERouter, before or when the node is labelled `kubevirt.io/schedulable: "true"`. Every VirtualNetwork's `L3VNI` and every Subnet's `L2VNI` and bridge mapping policy reach it by label. Until its `Underlay` exists and is not failed, `UnderlayNotReady` makes `create_virtual_network`, `create_subnet` and `apply_network_attachment` on that cluster fail `retryable: true`.

After labelling the node, check its mappings, because NMState can have tried them before the node's bridges existed:

1. Wait until `ovs-vsctl list-br` on the node lists the bridge of every Subnet (`oc -n openperouter-system get l2vni -l osac.openshift.io/k8s-manager=openperouter_evpn`).
2. List the node's enactments (`oc get nnce -l nmstate.io/node=<node>`). When every `osac-sn-<Subnet ID>` policy has one that is `Available` and whose `status.policyGeneration` equals the policy's `metadata.generation`, nothing is left to do. An `Available` one with an older generation says nothing about the current policy.
3. Delete the node's failed `osac-sn-<Subnet ID>` enactments, which hold the count of attempts, and restart the NMState handler pod on that node. The handler then applies every policy again. Leave the policies in place.

This recovery is read from the source of the NMState operator of OpenShift 4.22 and is provisional until lab gate 2 confirms it. Until the mappings are enacted, a VM scheduled on the node has no connectivity on its secondary interfaces.

**Removing a VM-capable node.** Drain the node and delete it from the cluster, then remove its `evpn.nodes[]` entry and run the job again as for adding a node, which deletes its `Underlay`, and have the provider remove its peering. A node that stays in the cluster must first stop being VM-capable: while it still is, removing its entry makes `UnderlayNotReady` fail creates and applies on the whole cluster.

## Infrastructure Needed

- In the OSAC lab, per VM-capable node, a NIC or virtual function toward the leaves dedicated to OpenPERouter with an underlay address, with the matching BGP EVPN peering and a VTEP CIDR on the fabric.
- The lab's Netris Fabric Manager ([Netris design](/enhancements/OSAC-2434-netris-fabric-manager-networking/design.md)), extending each secondary-role VirtualNetwork's IP-VRF to OpenPERouter's endpoint and passing each Subnet's MAC-VRF routes between the nodes.
- OpenPERouter v0.3.0 or later, the KubeVirt IPAM extensions and KubeMacPool on the lab's VM-hosting clusters.
- An osac-aap component-integration target `tests/integration/targets/openperouter_evpn` with CRD fixtures for the external APIs.
