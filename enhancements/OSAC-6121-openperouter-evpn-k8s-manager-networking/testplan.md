# Testplan — OSAC-6121 OpenPERouter EVPN Kubernetes Manager

## Overview

- **Feature:** OSAC-6121 — OpenPERouter EVPN Kubernetes Manager: Secondary VM Interfaces on the EVPN Fabric
- **Total test cases:** 31
- **Requirements covered:** 12 of 12 (R1-R12)
- **Interface changes covered:** IC-1 to IC-6 of the [design](design.md#api-extensions)
- **Additional operational tests:** 3 EVPN endpoint cases (TC-EVPN-01 to TC-EVPN-03)
- **Lab gates:** the eleven gates of [Provisional until lab-verified](design.md#provisional-until-lab-verified) map to TC-R8-01 (gates 1 and 2), TC-R8-03 (gates 4 and 7), TC-R9-01 (gates 2, 5 and 6), TC-R9-02 (gates 10 and 11), TC-EVPN-02 (gates 2 and 8 and the items the design verifies in the lab besides the gates), TC-R10-03 (gates 3 and 9), TC-R11-01 (gates 1 and 4) and TC-EVPN-01 (gates 5, 6 and 11). The manager is not released while one of these has not passed.
- **Lab suite:** `tests/e2e/networking/vmaas/test_vmaas_secondary_interfaces.py` is one ordered module; the job stops it at the first failed test (`pytest -x`) and fixture finalizers clean up. It holds only what the lower tiers cannot show: traffic, addresses assigned by OVN-Kubernetes and handed to the guest by KubeVirt, addresses set inside the guest on static Subnets, source-address and policy enforcement by OVN-Kubernetes, routing through the anycast gateway, live migration and teardown on a real cluster and fabric. Fixtures create resources of one dependency level in parallel and wait for READY before the next level.
- **Covered elsewhere:** the tenant API for interface roles and its validation ([Unified](/enhancements/OSAC-1433-unified-networking/design.md)), the VM's interface construction and address reporting ([VMaaS](/enhancements/OSAC-1435-vmaas-networking/design.md)), the Fabric side of `vm_services` and the conformance selector `vmaas_secondary` ([contract test plan](/enhancements/OSAC-1433-network-manager-integration-contract-networking/testplan.md)), the readiness probe of a VM-hosting cluster ([OSAC-7305 test plan](/enhancements/OSAC-7305-remote-vm-cluster-networking/testplan.md)), and `cudn_evpn`'s side of the shared namespace ([OSAC-4291 test plan](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/testplan.md)).

R1 to R12 number the user stories of the [PRD](prd.md#user-stories) in document order; R8 covers both Tenant User stories on addressing, the automatic address and the address the tenant sets inside the VM:

| ID | Requirement |
|---|---|
| R1 | The Cloud Infrastructure Admin chooses at installation whether the deployment offers secondary VM interfaces |
| R2 | A choice that cannot work is reported before any tenant uses it |
| R3 | The preparation of a VM-hosting cluster and the agreement with the fabric provider are documented |
| R4 | Each VM-hosting cluster shows whether it is ready, with a reason that names the missing piece |
| R5 | Diagnostics for a secondary interface without address or connectivity are documented |
| R6 | The Cloud Provider Admin sees whether a deployment offers secondary VM interfaces |
| R7 | A Tenant Admin creates a network for secondary interfaces with Subnets and SecurityGroups |
| R8 | A secondary interface gets an address the platform assigns or, on a Subnet without automatic addresses, uses the one the tenant sets inside the VM, and has no default route |
| R9 | VMs on one Subnet of a secondary network reach each other across hosts; nothing outside the network reaches them through it |
| R10 | SecurityGroups apply to a secondary interface from the moment the VM starts; everything else is blocked |
| R11 | Secondary interfaces keep address and connectivity through a live migration |
| R12 | Deleting a VM or a network for secondary interfaces removes everything built for it |

TC IDs use `TC-R<requirement>-<sequence>`. `TC-EVPN-*` is an operational ID outside R1-R12. Automation describes the intended execution method, not evidence that the case already passes.

## Planning evidence and execution

Source references below are relative to the `osac-project/osac` checkout, not this documentation repository. **None of these suites was executed for this revision.** The foundation of the role `osac.templates.openperouter_evpn`, lane U's test file and lane K's target exist; the implementation tasks extend them. Lane L's module does not exist yet. Lanes H and O use existing runners that must be extended with the listed assertions. Preserve the real/faked boundary when recording results.

| Lane | Working directory and proposed command/procedure | Prerequisites and dependency boundary |
|---|---|---|
| H | `osac-installer/`: `python3 scripts/test-networking-values.py`; for the `evpn` values and their job, `python3 scripts/test-evpn-render.py` | Python and Helm; chart render and schema checks, and the job script with a stub `oc`; no cluster. |
| O | `osac-operator/`: `make test` | Go and downloadable Envtest assets. Real ephemeral API server/etcd; fake AAP and fulfillment clients. No Kind, manager role, OVN-Kubernetes, OpenPERouter or fabric. |
| U | `osac-aap/`: `uv run pytest tests/unit/test_openperouter_evpn_role.py` | Python/uv. Pure functions of `plugins/filter/openperouter_evpn.py`; no cluster. |
| K | `osac-aap/tests/integration/`: `uv run ansible-playbook targets/openperouter_evpn/tasks/baseline.yml -e '@common_vars.yml'` | Run `./setup_test_env.sh` first on disposable Kind and `./teardown_test_env.sh` afterward. Real Kubernetes API and the real role through the generic playbook. Fixture CRDs for `L3VNI`, `L2VNI`, `Underlay`, `RouterNodeConfigurationStatus`, ClusterUserDefinedNetwork, MultiNetworkPolicy, NetworkAttachmentDefinition, `IPAMClaim`, NodeNetworkConfigurationPolicy, NodeNetworkConfigurationEnactment, NodeNetworkState and the cluster `Network`; a fixture sets the network's conditions, creates and removes the NetworkAttachmentDefinition when a namespace gains or loses the Subnet's label, and writes `RouterNodeConfigurationStatus`, the NMState policy conditions and enactments, and each node's bridges in its `NodeNetworkState`. No AAP, OVN-Kubernetes, OpenPERouter or EVPN. The target refuses pre-existing CRDs of these groups. |
| L | OSAC root: `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_secondary_interfaces.py` | Deployed Netris VMaaS profile with `secondary_k8s_manager: openperouter_evpn`, every VM-hosting cluster prepared (including the KubeVirt IPAM extensions, KubeMacPool and OpenPERouter v0.3.0 or later), at least two VM-capable nodes, authenticated API client, hub and cluster kubeconfigs, a VM image that runs cloud-init, so user data can turn on DHCP on secondary interfaces ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)), and that accepts a login on the serial console, SSH helper access and a routed external pool. Real fulfillment, operator, AAP, KubeVirt, OVN-Kubernetes, OpenPERouter and Netris. |
| M | Any directory with authenticated `osac`, `oc`, `virtctl` and SSH: follow [Manual lab procedure](#manual-lab-procedure) and the named case | The lab of lane L, plus read access to the provider's Netris controller and to a leaf's EVPN tables, and a host on the fabric inside a VirtualNetwork's routing domain. No mocked completion. |
| D | Enhancement-proposals root and the OSAC installation guide: review the linked sections against the named case | Read-only documentation review. No deployed behavior is claimed. |

| Case | Tier / owner | Lane and concrete source/fixture | Coverage status for this revision |
|---|---|---|---|
| TC-R1-01 | Unit / [DEV] | H registration template `charts/osac/templates/networking/openperouter-evpn-registration.yaml` | Proposed render checks. |
| TC-R1-02 | Unit + Envtest / [DEV] | O `internal/controller/networkclass_controller_test.go` with the rendered registration as fixture | Proposed; exercises the contract's resolution rules with this registration. |
| TC-R2-01 | Unit + Envtest / [DEV] | H schema checks; O NetworkClass fixtures | Proposed. |
| TC-R3-01 | Unit / [DEV] | H `osac-infra` chart values `evpn.secondaryVtepCIDR`, `evpn.nodes[].secondaryUplinks` | Proposed render checks. |
| TC-R3-02 | Documentation review / [DEV] | D [Per-cluster prerequisites](design.md#per-cluster-prerequisites), [EVPN endpoint](design.md#evpn-endpoint); OSAC installation guide | Manual review proposed. |
| TC-R3-03 | Unit / [DEV] | H `osac-infra` job script `files/hooks/configure-evpn.sh` with a stub `oc` | Proposed; extends the script's existing tests. |
| TC-R4-01 | Component integration / [DEV] | K `cases_prerequisites.yaml` | Proposed. The cluster's `TenantNetworkingReady` reasons are OSAC-7305's cases. |
| TC-R5-01 | Documentation review / [DEV] | D [Support Procedures](design.md#support-procedures); M for command execution | Manual review proposed. |
| TC-R6-01 | E2E / [QE] | L session fixture | Proposed fixture check; the API behavior is Unified's. |
| TC-R7-01 | Component integration / [DEV] | K `cases_subnet.yaml` | Proposed; injected readiness proves role handling, not OVN-Kubernetes or OpenPERouter provisioning. |
| TC-R7-02 | Unit + component integration / [DEV] | U bridge name; K `cases_bridge_mapping.yaml` | Proposed. |
| TC-R7-03 | Component integration / [DEV] | K `cases_subnet.yaml` | Proposed. |
| TC-R7-04 | Unit + component integration / [DEV] | U rule mapping; K `cases_security_group.yaml` | Proposed; no traffic. |
| TC-R7-05 | Envtest / [DEV] | O `internal/controller/networking_resources_test.go`, fake AAP results | Proposed. |
| TC-R7-06 | Component integration / [DEV] | K `cases_virtual_network.yaml` | Proposed; injected status, no VRF on a node. |
| TC-R7-07 | Unit + component integration / [DEV] | U `excludeSubnets`; K `cases_subnet_ipam.yaml` | Proposed; no OVN-Kubernetes address assignment. |
| TC-R8-01 | E2E / [QE] | L `test_01` | Proposed; lab gates 1 and 2. |
| TC-R8-02 | Component integration / [DEV] | K `cases_attachment.yaml` | Proposed. |
| TC-R8-03 | E2E / [QE] | L `test_07` | Proposed; lab gates 4 and 7. Needs two VM-capable nodes; otherwise the migration is recorded as not exercised. |
| TC-R9-01 | E2E / [QE] | L `test_02`, `test_04` | Proposed; lab gates 2, 5 and 6. |
| TC-R9-02 | E2E / [QE] | L `test_08` | Proposed; lab gates 10 and 11. Needs two VM-capable nodes; otherwise the cross-node part is recorded as not exercised. |
| TC-R10-01 | Component integration / [DEV] | K `cases_attachment.yaml` | Proposed; order is read from the API audit of the fixture, no traffic. |
| TC-R10-02 | Unit + component integration / [DEV] | U `policy-for` and member lists; K `cases_concurrency.yaml` | Proposed. |
| TC-R10-03 | E2E / [QE] | L `test_02`, `test_03` | Proposed; lab gates 3 and 9. |
| TC-R11-01 | E2E / [QE] | L `test_05` | Proposed; lab gates 1 and 4. Needs two VM-capable nodes; otherwise recorded as not exercised. |
| TC-R12-01 | Component integration / [DEV] | K `cases_delete.yaml` | Proposed. |
| TC-R12-02 | Component integration / [DEV] | K `cases_shared_namespace.yaml`, running the `cudn_evpn` and `openperouter_evpn` roles against one namespace | Proposed. |
| TC-R12-03 | E2E / [QE] | L `test_09` | Proposed. Runs last: it deletes the VMs and networks the other lane L tests use. |
| TC-EVPN-01 | E2E / [QE] | M | Manual case proposed; lab gates 5, 6 and 11. |
| TC-EVPN-02 | E2E / [QE] | M | Manual case proposed; lab gates 2 and 8 and the design's other lab-verified items. |
| TC-EVPN-03 | E2E / [QE] | M | Manual case proposed; the design's lab checks that can lift a limit. Not a release gate. |

### Manual lab procedure

Use this for TC-EVPN-01 to TC-EVPN-03 and for the command checks of TC-R5-01. Substitute deployment-approved IDs and CIDRs; commands are examples to run in the lab, not results of this revision.

1. As Cloud Infrastructure Admin, verify the cluster preparation on the tenant's VM-hosting cluster: `oc -n openperouter-system get underlay`, `oc -n openperouter-system get routernodeconfigurationstatus`, `oc get crd nodenetworkconfigurationpolicies.nmstate.io`, `oc get crd ipamclaims.k8s.cni.cncf.io`, `oc get mutatingwebhookconfiguration kubemacpool-mutator`, and `oc get network.operator.openshift.io cluster -o jsonpath='{.spec.useMultiNetworkPolicy}'`. Every VM-capable node must have a `RouterNodeConfigurationStatus` with `Ready=True`.
2. Authenticate `osac` as the fixture tenant and create the network:

   ```bash
   osac create virtualnetwork --name ep6121-vn --ipv4-cidr <vn-cidr> --interface-role secondary
   osac create subnet --name ep6121-a --virtual-network ep6121-vn --ipv4-cidr <subnet-a-cidr>
   osac create securitygroup --name ep6121-sg --virtual-network ep6121-vn \
     --ingress protocol=all,ipv4-cidr=<subnet-a-cidr> \
     --egress protocol=all,ipv4-cidr=<vn-cidr> \
     --ingress protocol=all,ipv4-cidr=<fabric-host-ip>/32 \
     --egress protocol=all,ipv4-cidr=<fabric-host-ip>/32
   ```

   The first rule lets VM1 and VM2 ping each other in TC-EVPN-01 and TC-EVPN-02; `protocol=all` includes ICMP and opens every protocol inside Subnet A, because this manager rejects ICMP-only rules. The last two rules let the host on the fabric of TC-EVPN-01 ping VM1 and get its replies.

   Wait until each is READY. As administrator, read the VirtualNetwork CR's `status.l3Vni` and the Subnet CR's `status.networkSegment.l2Vni` and `status.ipam`.
3. Create two VMs, each with the default primary interface and one secondary interface, with user data that sets a console password and turns on DHCP on the second interface ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)):

   ```bash
   osac create computeinstance --name ep6121-vm1 --catalog-item <vm-catalog-item> \
     --ssh-key <ssh-key-name> --user-data "$(cat user-data.yaml)" --network-attachment subnet=<subnet-a-id>,security-groups=<sg-id>
   osac create computeinstance --name ep6121-vm2 --catalog-item <vm-catalog-item> \
     --ssh-key <ssh-key-name> --user-data "$(cat user-data.yaml)" --network-attachment subnet=<subnet-a-id>,security-groups=<sg-id>
   ```

   Wait for READY and for the secondary interface's address in `osac describe computeinstance`. If both VMIs run on one node, live-migrate one with `virtctl migrate` so the pair spans two nodes.
4. On the VM-hosting cluster, read the VirtualNetwork's and the Subnet's objects: `oc -n openperouter-system get l3vni osac-vn-<vn-id> -o yaml`, `oc -n openperouter-system get l2vni osac-sn-<subnet-a-id> -o yaml`, `oc get clusteruserdefinednetwork osac-sn-<subnet-a-id> -o yaml`, and the VMs' `oc -n <namespace> get ipamclaims`.
5. For TC-EVPN-01, on each of the two nodes run, in the OpenPERouter router pod's `frr` container, `vtysh -c "show bgp l2vpn evpn summary"`, `vtysh -c "show evpn vni"`, `vtysh -c "show bgp l2vpn evpn route type macip"` and `vtysh -c "show bgp vrf osac-<l3_vni> ipv4 unicast"`. In the FRR-K8s pod of the same node run the first two commands for `cudn_evpn`'s endpoint. On a leaf, read the EVPN table for the Subnet's L2 VNI and the VirtualNetwork's L3 VNI with provider access.
6. After TC-EVPN-01 to TC-EVPN-03 and the command checks of TC-R5-01 have run, clean up through the API: delete the VMs, then the SecurityGroup and Subnet, then the VirtualNetwork. Never bypass finalizers.

## Test Cases

### R1: Choosing the capability at installation

#### TC-R1-01: Registration is rendered when the manager is selected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- **Tier / owner:** Unit / [DEV], lane H.
- Helm-render fixtures: one with `global.networking.secondaryK8sManager: openperouter_evpn`, `k8sManager: cudn_evpn` and VMaaS enabled; one with the value empty

##### Steps

1. Render the hub chart with the value set
2. Verify the ConfigMap `osac-network-k8s-manager-openperouter-evpn` in the OSAC namespace: label `osac.openshift.io/network-k8s-manager: "true"`, `immutable: true`
3. Verify `data` is exactly `name: openperouter_evpn`, `ansible_role: osac.templates.openperouter_evpn`, `network_type: evpn`, `interface_roles: secondary`, with no `capabilities` key
4. Render with the value empty and verify no such ConfigMap

##### Expected Results

- The registration exists exactly when the manager is selected
- The `cudn_evpn` registration is rendered unchanged in both renders

#### TC-R1-02: NetworkClass resolves with the secondary manager

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + Envtest / [DEV], lane O.
- Controller fixtures: a Fabric Manager registration that declares `evpn`, and the rendered registrations of `cudn_evpn` and `openperouter_evpn`; a new NetworkClass selecting all three

##### Steps

1. Create the NetworkClass and wait for resolution
2. Read `status.networkManagers.kubernetes` and `status.networkManagers.secondaryKubernetes`
3. Read `status.security_group_icmp`
4. Create a primary-role and a secondary-role VirtualNetwork and read each one's `status.networkManagers.kubernetes`

##### Expected Results

- The NetworkClass is READY; `secondaryKubernetes` is `{name: openperouter_evpn, ansibleRole: osac.templates.openperouter_evpn}` and `kubernetes` is `{name: cudn_evpn, ansibleRole: osac.templates.cudn_evpn}`
- `status.security_group_icmp` is false, because neither Kubernetes Manager declares it
- The primary-role VirtualNetwork records `cudn_evpn`, the secondary-role one `openperouter_evpn`

### R2: A choice that cannot work is reported early

#### TC-R2-01: Invalid selections fail at installation or at NetworkClass resolution

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + Envtest / [DEV], lanes H and O.
- Render fixtures and NetworkClass fixtures for each invalid combination

##### Steps

1. Lane H: render with `secondaryK8sManager: openperouter_evpn` and no `k8sManager`; then with VMaaS disabled; then with `secondaryK8sManager: cudn_evpn` (not in the schema enum); then with `provisioningEnabled: false`
2. Lane O: resolve a NetworkClass that selects `openperouter_evpn` as `k8s_manager`
3. Lane O: resolve a NetworkClass with `secondary_k8s_manager` and no `fabric_manager`

##### Expected Results

- Every render of step 1 fails with a message naming the setting; with `provisioningEnabled: false` the message is `secondaryK8sManager needs provider networking enabled`
- Each NetworkClass of steps 2 and 3 is FAILED with the reason in `status.message`
- No VirtualNetwork can be created under a FAILED NetworkClass

### R3: Documented preparation

#### TC-R3-01: The `evpn` values render the cluster preparation objects

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

##### Preconditions

- **Tier / owner:** Unit / [DEV], lane H. The render is what the installer applies on the cluster where it runs (the hub, when it hosts VMs); every other VM-hosting cluster gets the same objects, with its own values, as part of its preparation.
- `osac-infra` value fixtures, both with `evpn` configured for `cudn_evpn` on two nodes: (a) with `secondaryVtepCIDR` and one `secondaryUplinks` entry per node; (b) with neither
- Invalid variants of (a), one change each: `evpn.enabled: false`; a node without `secondaryUplinks`; a node with two entries; an entry without `interface`, `address`, `peerAddress` or `peerASN` (one variant each); `secondaryVtepCIDR` empty; a `secondaryUplinks` interface that is also in the node's `uplinks`; `secondaryVtepCIDR` equal to `vtepCIDR`; a node with an `asn` other than `bgp.asn`

##### Steps

1. Render fixture (a)
2. Verify one `Underlay` per node in `openperouter-system` with the node's hostname selector, `asn: <evpn.bgp.asn>`, `routerIDCIDR: <evpn.secondaryVtepCIDR>`, one `CNIDevice` interface, named as the design says, whose raw configuration is a `macvlan` in mode `bridge` with `master: <secondaryUplinks[].interface>` and static IPAM `addresses: [{address: <secondaryUplinks[].address>}]`, one neighbor with the entry's `peerAddress` and `peerASN` and the address families `ipv4unicast` and `evpn`, and `tunnelEndpoint.cidrs: [<evpn.secondaryVtepCIDR>]`
3. Render fixture (b) and verify that (a) adds only the `Underlay` objects and, in each node's NMState policy, the `secondaryUplinks` device, up and without an IP address: everything else of `cudn_evpn`'s is the same in both, and (a) has no bridge, bridge mapping or trunk for secondary interfaces, which the Subnet tasks create per Subnet
4. Render each invalid variant
5. Compare the `Underlay` objects of (a) with the design's [reference manifests](design.md#per-cluster-prerequisites) filled with the same values

##### Expected Results

- The `Underlay` objects are rendered with the values, and nothing but them and the device's NMState entry is added
- The `Underlay` objects equal the reference manifests, so a cluster prepared from them matches one prepared by the installer
- Fixture (b) renders no `Underlay`; every invalid variant fails the render with a message that names the setting and, for a node's setting, the node's index, contains no configured value, and is printed by the installer's error filter

#### TC-R3-02: Installation guide covers the preparation and the fabric agreement

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-6 | high | manual |

##### Preconditions

- **Tier / owner:** Documentation review / [DEV], lane D.
- Access to the OSAC installation guide

##### Steps

1. Read the guide's section for secondary VM interfaces
2. Verify it documents: installing OpenPERouter (v0.3.0 or later), the NMState operator and the KubeVirt IPAM extensions; keeping KubeMacPool enabled and OSAC's VM namespaces not opted out; granting the SCC `privileged` to OpenPERouter's service accounts `controller` and `perouter`, and its chart's `cri` value `crio`; the dedicated NIC or virtual function, its MTU and its second MAC address, and the underlay address per VM-capable node; the size of the VTEP CIDR; `evpn.secondaryVtepCIDR` and every `secondaryUplinks` value; adding every cluster's `evpn.secondaryVtepCIDR` and the uplink subnets to `global.networking.excludedIpv4Cidrs`; adding and removing a VM-capable node; enabling MultiNetworkPolicy and restarting `ovnkube-node` afterwards; that the Fabric Manager has no gateway, DHCP or anti-spoofing duty for secondary interfaces; that the installer renders the objects on its own cluster and that every other VM-hosting cluster is prepared with `setup-remote-cluster.sh prepare` or from the reference manifests, as its `cudn_evpn` prerequisites are
3. Verify it documents the underlay interface's MTU of at least 1550 as an admin check with a command (OSAC does not probe it)
4. Verify it documents the agreement with the fabric provider for this endpoint: AS, BGP sessions per node, the VTEP CIDR and that it overlaps no other cluster's and not `cudn_evpn`'s, the IP-VRF route targets `0:<l3_vni>`, and the default MAC-VRF route targets, which the fabric passes between the nodes without importing them, and that it runs no dynamic ARP inspection or IP source guard on static Subnets
5. Verify it lists the limits of the [design](design.md#limits), including the source-address limit of static Subnets, and that the image or the tenant turns on DHCP on secondary interfaces
6. Verify it gives commands that check each prerequisite

##### Expected Results

- Every prerequisite and every agreed value is documented with an example and a check
- The limits are stated where an administrator sizes the deployment

#### TC-R3-03: The job applies, changes and removes the `Underlay` objects

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

##### Preconditions

- **Tier / owner:** Unit / [DEV], lane H, with a stub `oc` that records calls and holds the objects.
- Fixture (a) of TC-R3-01, already applied

##### Steps

1. Run the job again with the same values
2. Add a third node and run it
3. Change one node's `address`, then in a second run its `peerASN`
4. Remove the third node's entry and run it; then clear `secondaryVtepCIDR` and every `secondaryUplinks` and run it. Keep an `Underlay` without the label `osac.openshift.io/evpn` in the namespace throughout
5. Run it with `secondaryVtepCIDR` set and OpenPERouter's API not served; then with `secondaryVtepCIDR` empty and the API not served; then with a `secondaryVtepCIDR` inside `vtepCIDR`
6. Run it while one VM-capable node reports a failed underlay, once with reason `UnderlayFailed` and once with reason `ConfigurationFailed` and an empty `failedResources`; then with an admission webhook that refuses the first applies; then with a VM-capable node that is not in `evpn.nodes`
7. Render the hook and read its permissions; run `setup-remote-cluster.sh prepare` with fixture (a)

##### Expected Results

- Step 1 deletes nothing and applies the same objects
- Step 2 creates one `Underlay` and applies the others unchanged
- Step 3: both changes update only that node's `Underlay`, in place; the changed `address` gives its interface a new name, the changed `peerASN` does not
- Step 4 deletes the third node's `Underlay`, then all labelled ones, and both runs succeed without waiting for an underlay that is gone; the one without the label stays, and `cudn_evpn`'s objects are not changed
- Step 5: the first run fails and names OpenPERouter; the second succeeds; the third fails before any change
- Step 6: both failed underlays fail the job, which names the node's index, not its name; with the webhook it succeeds after repeating the apply; the node that is not in `evpn.nodes` fails the job with a message that says one is missing, without its name
- Step 7: the ClusterRole has the permissions the design lists, and nothing is rendered into the namespace `openperouter-system`; the script applies the same `Underlay` objects on the remote cluster

### R4: Readiness of a VM-hosting cluster

#### TC-R4-01: Each missing prerequisite is a retryable failure that names it

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-3, IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- A fully prepared fixture cluster; one case per row of the design's prerequisite table

##### Steps

1. For each row in turn, remove or break only that prerequisite: the ClusterUserDefinedNetwork CRD; the `IPAMClaim` CRD; the KubeVirt IPAM extensions' controller with the `IPAMClaim` CRD still served; the KubeMacPool webhook `mutatevirtualmachines.kubemacpool.io`, absent and in opt-in mode; the OpenPERouter CRDs, among them the `L3VNI` CRD alone; every `Underlay`; the `Underlay` of one VM-capable node; a `RouterNodeConfigurationStatus` with `Ready=False`, reason `UnderlayFailed`; one with `Ready=False`, reason `ConfigurationFailed` and an empty `failedResources`; the `RouterNodeConfigurationStatus` of one VM-capable node; the NMState CRD `nodenetworkconfigurationpolicies`; `useMultiNetworkPolicy`
2. Run `create_virtual_network` and `create_subnet`, and for a Subnet created before the break, `apply_network_attachment`
3. Read `osac_error`
4. Restore the prerequisite and run the task again
5. With each prerequisite broken in turn, run every delete task for objects created before the break
6. Remove the kubeconfig for `cluster.id` and run any task

##### Expected Results

- Every case fails with `retryable: true` and the task message of that row, naming the cluster; nothing was created or changed. With two prerequisites broken, the message is the earlier row's
- With only `useMultiNetworkPolicy` off, `create_security_group` also fails `retryable: true`; with only an OpenPERouter prerequisite broken it succeeds
- The predicates are the ones the cluster's readiness probe reports as `CUDNNotAvailable`, `IPAMClaimsNotAvailable`, `KubeMacPoolNotAvailable`, `OpenPERouterNotInstalled`, `UnderlayNotReady`, `NMStateNotInstalled` and `MultiNetworkPolicyNotEnabled`; the probe's own cases are in the OSAC-7305 test plan
- After the restore the same task succeeds
- A missing kubeconfig fails `retryable: true` and names the cluster
- Step 5: every delete task succeeds and removes the objects it owns, because delete tasks run no prerequisite check

### R5: Documented diagnostics

#### TC-R5-01: Diagnostics for an interface without address or connectivity

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| — | medium | manual |

##### Preconditions

- **Tier / owner:** Documentation review / [DEV], lane D; lane M for command execution.
- Access to the OSAC troubleshooting documentation

##### Steps

1. Read the troubleshooting section for secondary VM interfaces
2. Verify it covers each symptom of the design's [Support Procedures](design.md#support-procedures) table with its check
3. In the lab, run each documented command once ([Manual lab procedure](#manual-lab-procedure), steps 1, 4 and 5)
4. Verify the leaked-Subnet-objects procedure is documented with its safety checks and its removal order

##### Expected Results

- Each symptom leads to a check that separates a cluster cause from a fabric cause
- Every documented command runs on the lab and shows the described object

### R6: Discovering the capability

#### TC-R6-01: The deployment reports secondary interfaces as offered

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | medium | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L, session fixture.
- Lab with the manager selected and the NetworkClass READY

##### Steps

1. Call the capabilities API (`osac get capabilities`)
2. Create a secondary-role VirtualNetwork

##### Expected Results

- The networking capability for secondary interfaces is true, and the create is accepted
- The fixture fails the first test of the module otherwise, so no later test runs against a deployment that does not offer the capability

### R7: Networks for secondary interfaces

#### TC-R7-01: Subnet create builds the L2VNI with its gateway, the bridge mapping policy and the Localnet network

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- Prepared fixture cluster; the VirtualNetwork's `L3VNI` created by TC-R7-06 (`l3_vni: 20100`); Subnet input with CIDR `10.0.1.0/24`, the VMaaS-only layout (`gateway_ipv4: 10.0.1.1`, `overlay_ipv4_cidrs: [10.0.1.0/25, 10.0.1.128/26]`, `physical_ipv4_cidrs: [10.0.1.192/26]`), `network_segment: {type: evpn, l2_vni: 10100}` and `vm_services: {dhcp: kubernetes, default_route: false}`

##### Steps

1. Run `create_subnet`
2. Verify the `L2VNI` `osac-sn-<Subnet ID>` in `openperouter-system`: `vni: 10100`, `routingDomain: {type: L3VNI, l3vni: {name: osac-vn-<VirtualNetwork ID>}}`, `gatewayIPs: ["10.0.1.1/24"]`, `hostMaster: {type: OVSBridge, ovsBridge: {lifecycle: Managed}}`, `nodeSelector` `kubevirt.io/schedulable: "true"`, and no `exportRTs`, `importRTs` or `trunk`
3. Verify the `NodeNetworkConfigurationPolicy` `osac-sn-<Subnet ID>`: `nodeSelector` `kubevirt.io/schedulable: "true"`, no `interfaces`, and exactly one bridge mapping `{localnet: osac-sn-<Subnet ID>, bridge: br-hs-10100, state: present}`
4. Verify the ClusterUserDefinedNetwork `osac-sn-<Subnet ID>`: `topology: Localnet`, `role: Secondary`, `physicalNetworkName: osac-sn-<Subnet ID>`, no `vlan`, `ipam: {mode: Enabled, lifecycle: Persistent}`, `subnets: [10.0.1.0/24]`, `excludeSubnets: [10.0.1.1/32, 10.0.1.192/26]`, `mtu: 1500`, and the namespace selector `subnet.osac.openshift.io/<Subnet ID>: "true"`
5. Hold the network's `NetworkCreated` at False, then hold the policy's `Available` at False, then list the `L2VNI` in a node's `failedResources` with reason `OverlayAttachmentFailed`; run the task for each
6. List the `L2VNI` with reason `ValidationFailed`
7. Run with `vm_services: {dhcp: kubernetes, default_route: true}`
8. Run with `network_segment.type` other than `evpn`; then without `virtual_network.status.l3Vni`; then with the VirtualNetwork's `L3VNI` deleted
9. Run for a second Subnet `10.0.2.0/24` with `vm_services: {dhcp: none, default_route: false}` and the static layout (`overlay_ipv4_cidrs: [10.0.2.0/24]`, `physical_ipv4_cidrs: []`)

##### Expected Results

- All three objects carry the ownership labels and annotations; the result is `compute_instance_supported: true`
- Step 5: each case waits and fails `retryable: true`. Step 6 fails `retryable: false` with OpenPERouter's message. Steps 7 and 8 fail `retryable: false` and create nothing; the last two runs of step 8 name the VirtualNetwork
- A second Subnet of the same VirtualNetwork gets its own `L2VNI` (bridge `br-hs-<its VNI>`, the same `routingDomain`, its own gateway), policy and network and also reports `compute_instance_supported: true`
- Step 9 succeeds and builds the same three kinds of objects as step 1, with `gatewayIPs: ["10.0.2.1/24"]` and the network's `ipam: {mode: Disabled}` and no `subnets` or `excludeSubnets`
- This case does not run OVN-Kubernetes or OpenPERouter; deployed behavior belongs to the E2E cases

#### TC-R7-02: Missing bridge, bridge mapping policy failure, removal and interrupted runs

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + component integration / [DEV], lanes U and K.
- Lane K: a prepared fixture cluster; the fixture sets the policy's conditions and writes the enactments and the nodes' `NodeNetworkState`

##### Steps

1. Lane U: the bridge name for `l2_vni` 16777215 is `br-hs-16777215`, at most 15 characters; the physical network name is `osac-sn-<Subnet ID>`
2. Lane K: run `create_subnet` with the policy held at `Degraded=True` and an enactment whose message names a node
3. Stop a `create_subnet` after the `L2VNI` and before the policy; run it again, then run `delete_subnet`
4. Run `delete_subnet` with the policy held at `Available=False` after the role sets the mapping `absent`; release it and run again
5. Create two Subnets, then delete the first
6. Run `delete_subnet` with the policy held at `Degraded=True` after the role sets the mapping `absent`; delete the policy, as the support procedure does, and run again
7. In a fresh case, keep the Subnet's bridge out of one node's `NodeNetworkState` and run `create_subnet`; add the bridge and run again
8. In a fresh case, do the same with the `L2VNI` listed in that node's `failedResources` with reason `ValidationFailed`
9. Create a Subnet, take its bridge out of a node's `NodeNetworkState` while its policy stays `Available` and run `create_subnet` again; add the bridge and run once more
10. In a fresh case, run `create_subnet` with the policy `Available` while one node has no enactment, then with that node's enactment at another `status.policyGeneration` than the policy's `metadata.generation`; then set it to the policy's generation with `Available` True

##### Expected Results

- Step 2: `retryable: true`; the message names the policy and carries the enactment's message; the `L2VNI` and the network stay for the retry
- Step 3: the re-run creates the missing policy and network and keeps the `L2VNI`'s UID; the delete removes all three
- Step 4: the first run fails `retryable: true` with the policy and the `L2VNI` still present and the mapping `absent`; the second deletes the policy, then the `L2VNI`
- Step 5: the second Subnet's policy, mapping and `L2VNI` are unchanged
- Step 6: the first run fails `retryable: true`; the second creates the policy with the mapping `absent`, waits for it, deletes it, then deletes the `L2VNI`
- Step 7: the first run fails `retryable: true`, names the bridge and the node, and leaves only the `L2VNI`; the second keeps the `L2VNI`'s UID and creates the policy and the network
- Step 8: `retryable: false` with OpenPERouter's message; no policy and no network is created
- Step 9: the first run fails `retryable: true`, names the bridge and the node, and changes nothing; the second succeeds and changes nothing
- Step 10: the task keeps waiting while the enactment is missing or has another generation and at the limit fails `retryable: true` with the policy and the node; it succeeds once the enactment reports the policy's generation

#### TC-R7-03: Subnet re-run, drift and foreign objects

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- A Subnet created by TC-R7-01's steps

##### Steps

1. Run `create_subnet` again with the same input
2. Remove an ownership label from the network and change its namespace selector; run again
3. Change the network's `physicalNetworkName`; run again. Separately change the network's `mtu`, its `excludeSubnets`, its IPAM `lifecycle`, the `L2VNI`'s `vni`, its `routingDomain`, its `gatewayIPs`, its `nodeSelector`, and the policy's mapping
4. In a fresh case, pre-create an `L2VNI`, an NMState policy and a network named `osac-sn-<Subnet ID>` without the manager's labels, one at a time; run `create_subnet`

##### Expected Results

- Step 1 changes nothing: same object UIDs, same result
- Step 2 restores the metadata and the selector
- Step 3 fails `retryable: false` as drift and patches nothing
- Step 4 fails `retryable: false`, names the object and its expected owner, and leaves it unchanged

#### TC-R7-04: SecurityGroup create and rule update

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + component integration / [DEV], lanes U and K.
- SecurityGroup input with a `tcp` range, a `udp` port, an `all` rule and an empty egress list

##### Steps

1. Lane U: map each rule and compare with the design's [rule mapping](design.md#rule-mapping); map a rule with protocol `icmp`
2. Lane K: run `create_security_group` with no VM bound
3. Bind two VMs in two namespaces (TC-R8-02), then run `create_security_group` with changed rules
4. Make the update of the second copy fail once (fixture hook), then let the retry run
5. Run `create_security_group` with an `icmp` rule
6. In a fresh case, pre-create a ConfigMap `osac-sg-<SecurityGroup ID>` without the manager's labels; run `create_security_group`

##### Expected Results

- The mapping matches the table; an empty direction gives an empty list with both policy types; `icmp` is rejected
- Step 2 writes only the ConfigMap `osac-sg-<SecurityGroup ID>` with `rules` and `hash`; it needs no Subnet, network or VM
- Step 3 replaces `spec.ingress`, `spec.egress` and the hash annotation in both copies and keeps their members and `policy-for`
- Step 4: the first copy has the new rules, the second the old ones, and the task is `retryable: true`; after the retry both match
- Step 5 fails `retryable: false` and leaves the ConfigMap and the copies unchanged
- Step 6 fails `retryable: false`, names the ConfigMap and its expected owner, and leaves it unchanged

#### TC-R7-05: The operator launches the secondary manager's Subnet task with the segment and VM services

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

##### Preconditions

- **Tier / owner:** Envtest / [DEV], lane O.
- NetworkClass of TC-R1-02; fake AAP results for the Fabric tasks

##### Steps

1. Create a secondary-role VirtualNetwork; complete the Fabric `create_virtual_network` with `l3_vni`; read the Kubernetes `create_virtual_network` input and the launched role
2. Create a DHCP Subnet `10.0.1.0/24` in it under the VMaaS-only address plan 0.75/0.25/0
3. Read the Fabric `create_subnet` input, complete it with `network_segment: {type: evpn, l2_vni}`
4. Read the Kubernetes `create_subnet` input and the launched role
5. Complete the Kubernetes job with `compute_instance_supported: true`
6. Create a static Subnet in the same VirtualNetwork and read both inputs

##### Expected Results

- The VirtualNetwork's Kubernetes job runs `osac.templates.openperouter_evpn` after the Fabric entry is `Succeeded`, and its `resource` carries `status.l3Vni`
- The DHCP Subnet's recorded layout is the plan's: `overlay_ipv4_cidrs: [10.0.1.0/25, 10.0.1.128/26]`, `physical_ipv4_cidrs: [10.0.1.192/26]`
- Both of its inputs carry `vm_services: {dhcp: kubernetes, default_route: false}`; the Kubernetes job runs after the Fabric entry is `Succeeded`, with `ipam`, `virtual_network.status.l3Vni`, `network_segment` and `cluster`
- The Subnet is READY and records VM support true
- The static Subnet's layout has the whole Subnet in `overlay_ipv4_cidrs` and `physical_ipv4_cidrs: []`, and its inputs carry `vm_services: {dhcp: none, default_route: false}`

#### TC-R7-06: VirtualNetwork create and delete build and remove the L3VNI

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- Prepared fixture cluster; VirtualNetwork input with `resource.status.l3Vni: 20100` and `vm_services: {dhcp: kubernetes, default_route: false}`

##### Steps

1. Run `create_virtual_network`
2. Verify the `L3VNI` `osac-vn-<VirtualNetwork ID>` in `openperouter-system`
3. Run it again with the same input
4. Remove an ownership label from the `L3VNI`; run again. Separately change its `vni`, its `vrf`, its `exportRTs` and its `nodeSelector`; run again
5. List the `L3VNI` in a node's `failedResources` with reason `DependencyFailed`, then with reason `ValidationFailed`; run the task for each
6. Run without `resource.status.l3Vni`
7. In a fresh case, pre-create an `L3VNI` named `osac-vn-<VirtualNetwork ID>` without the manager's labels; run `create_virtual_network`, then `delete_virtual_network`
8. Run `delete_virtual_network` for the VirtualNetwork of step 1; run it again

##### Expected Results

- Step 2: `vrf: osac-20100`, `vni: 20100`, `exportRTs` and `importRTs` `["0:20100"]`, `nodeSelector` `kubevirt.io/schedulable: "true"`, no `hostSession`, and the ownership labels and annotations with `owner-kind: virtualnetwork`; the task publishes no result
- Step 3 changes nothing: same UID
- Step 4 restores the metadata; each spec change fails `retryable: false` as drift and patches nothing
- Step 5: `DependencyFailed` waits and fails `retryable: true`; `ValidationFailed` fails `retryable: false` with OpenPERouter's message
- Step 6 fails `retryable: false`, names the VirtualNetwork and creates nothing
- Step 7: both tasks fail `retryable: false`, name the object and its expected owner, and leave it unchanged
- Step 8: the first run deletes the `L3VNI` and waits until it is gone; the second succeeds and changes nothing

#### TC-R7-07: The network's IPAM follows the Subnet's addressing and layout

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + component integration / [DEV], lanes U and K.
- Lane K: a prepared fixture cluster and the VirtualNetwork's `L3VNI`

##### Steps

1. Lane U: compute `excludeSubnets` for a /24 under the plans 0.75/0.25/0 and 0.5/0.25/0.25, for a /28 under 0.75/0.25/0, and for a layout whose outside part needs more than 24 CIDRs
2. Lane K: run `create_subnet` for a DHCP Subnet under the plan 0.5/0.25/0.25
3. Lane K: run `create_subnet` for a DHCP Subnet whose layout needs more than 25 `excludeSubnets` entries (fixture layout)
4. Lane K: run `create_subnet` for a static Subnet

##### Expected Results

- Step 1: each list is `<gateway_ipv4>/32` followed by the fewest aligned CIDRs covering the Subnet outside `overlay_ipv4_cidrs`, in ascending order; for `10.0.1.0/24` under 0.5/0.25/0.25 it is `[10.0.1.1/32, 10.0.1.128/25]`; the last layout is reported as over the limit
- Step 2: the network has `ipam: {mode: Enabled, lifecycle: Persistent}`, `subnets: [<Subnet CIDR>]` and the list of step 1
- Step 3 fails `retryable: false` with a message naming the limit and creates no network
- Step 4: the network has `ipam: {mode: Disabled}` and no `subnets` or `excludeSubnets`
- No step reads or writes an `IPAMClaim`

### R8: Address and routes of a secondary interface

#### TC-R8-01: A VM with a primary and a secondary interface gets an assigned address by DHCP and no default route

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-5, IC-6 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_01`). Lab gates 1 and 2.
- Fixture tenant with its default networking; a secondary-role VirtualNetwork, Subnet A and a SecurityGroup, all READY
- Linux VM image that runs no QEMU guest agent, so every address in the VMI status comes from KubeVirt itself (lab gate 1)

##### Steps

1. Create a VM with `--network-attachment subnet=<Subnet A>,security-groups=<sg>` as its only attachment, `--external-ip-attachment` and user data that turns on DHCP on the second interface ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration)); wait for READY
2. Read the VM's status and the NetworkAttachment `computeinstance-<ID>-net1`
3. Reach the VM over SSH through its primary interface's ExternalIP; read `ip -4 addr`, `ip -4 route` and the resolver configuration
4. On the cluster, read the VMI's interfaces, the launcher pod's network status and the `IPAMClaim` of `net1`
5. In the guest, read the DHCP lease of `net1` (router and DNS server options)
6. Create a second VM the same way from an image that runs the QEMU guest agent, with user data that leaves DHCP off on the second interface; read its status, then turn on DHCP on that interface in the guest and read it again

##### Expected Results

- The VM is Ready with two interfaces: the default primary one and `net1` on `osac-sn-<Subnet A>` with the MAC that KubeMacPool wrote into the VirtualMachine
- `compute_network_attachment_statuses[1].ip_address` is set, lies in Subnet A's `overlay_ipv4_cidrs`, is not `gateway_ipv4`, equals the address of `net1` in the VMI `status.interfaces`, reported there without a guest agent (lab gate 1), and in the `IPAMClaim`, and equals the address in the guest
- The guest has one default route, through the primary interface; `net1` has only the on-link route of Subnet A; the resolver configuration is recorded
- Step 5: the lease has no router option and has the cluster's DNS servers (lab gate 1)
- Step 6: while DHCP is off in the guest with the agent running, the VM's `NetworkReady` reason is `WaitingForIPAddress`, naming `net1`; the same address returns once DHCP runs (lab gate 1)
- The VM became Ready only after `net1`'s address was in the VMI status: before that its `NetworkReady` reason was `WaitingForIPAddress`, naming `net1`; no `query_dhcp_lease` job exists on the NetworkAttachment

#### TC-R8-02: The attachment apply returns the namespace and the network

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- A Subnet and a SecurityGroup created by the role; a namespace `osac-vn-<primary VN ID>` with the tenant label, as `cudn_evpn` creates it

##### Steps

1. Run `apply_network_attachment` with `interface: {type: overlay, name: net1}`, `vm_namespace` and one SecurityGroup
2. Read `osac_result`, the namespace's labels and the NetworkAttachmentDefinition
3. Run it again
4. Run it without `vm_namespace`; with a `vm_namespace` that does not exist; with one whose tenant label differs; with `interface.type: physical`; with `vm_services: {dhcp: kubernetes, default_route: true}`. Then, for another VM, run it with `vm_services: {dhcp: none, default_route: false}`
5. Delete the Subnet's network (fixture) and run the apply for another VM; repeat with the Subnet's bridge mapping policy deleted instead, and with its `L2VNI` deleted instead
6. Delete the SecurityGroup's rules ConfigMap (fixture) and run the apply for another VM
7. Keep the fixture from creating the NetworkAttachmentDefinition and run the apply
8. In a fresh namespace, pre-create a MultiNetworkPolicy `osac-baseline-deny-<Subnet ID>` without the manager's labels and run the apply; repeat with a MultiNetworkPolicy `osac-sg-<SecurityGroup ID>` instead

##### Expected Results

- The result is exactly `vm_attachment: {namespace: <vm_namespace>, network: osac-sn-<Subnet ID>}`; the namespace has `subnet.osac.openshift.io/<Subnet ID>: "true"`; the definition exists
- The re-run changes nothing and returns the same result
- Step 4, first five runs: `retryable: false`, `retryable: true`, `retryable: false`, `retryable: false`, `retryable: false`, in that order, and the last two create nothing; step 5 `retryable: false` naming the Subnet; step 6 `retryable: true`; step 7 waits and fails `retryable: true`
- Step 8: each run fails `retryable: false`, names the policy and its expected owner, leaves it unchanged and does not label the namespace
- Step 4's last run (`dhcp: none`) succeeds with the same kind of result and objects as step 1
- No step reads or changes a VM object

#### TC-R8-03: A VM on a static Subnet uses the address set inside the guest and reaches a host behind a guest route

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-5, IC-6 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_07`). Lab gates 4 and 7.
- Fixture tenant with its default networking; a secondary-role VirtualNetwork with two static Subnets, S1 and S2; a SecurityGroup that allows `all` within the VirtualNetwork; all READY
- Linux VM image with cloud-init; user data gives a user a console password

##### Steps

1. Create VM1 with `--network-attachment subnet=<S1>,security-groups=<sg>`, VM2 the same way on S2, and VM3 the same way on S1; wait for READY
2. Read the VMs' status, their NetworkAttachments `computeinstance-<ID>-net1` and the Subnet CRs' `status.ipam`
3. Open each VM's serial console with the `osac` CLI; find the second interface in the guest's list; set an address of its Subnet on it, a different one per VM, and on VM1 and VM2 a route to the other Subnet's CIDR through the own Subnet's `gateway_ipv4`, with the guest's network manager so they persist
4. On VM1, read `ip -4 addr` and `ip -4 route`, and reach VM3's and VM2's secondary addresses; restart VM1 and repeat; live-migrate VM1 to another node and repeat
5. On the fabric, check that the Subnet segments have no DHCP scope

##### Expected Results

- All three VMs are Ready before any address is set on `net1`; `compute_network_attachment_statuses[1].ip_address` is empty and stays empty after step 3; the NetworkAttachment has only Kubernetes jobs, and its task input has no `interface.ipv4_address`
- Each Subnet's `status.ipam` has `physical_ipv4_cidrs: []` and the whole Subnet in `overlay_ipv4_cidrs`; the segments have no DHCP scope, and no `IPAMClaim` exists for `net1`
- The guest has one default route, through the primary interface; the second interface in the guest's list is `net1` (its MAC address is that of `net1` in the VirtualMachine, unchanged by the restart and the migration); VM1 reaches VM3's secondary address on the on-link route of S1, and VM2's through the routes, routed by the nodes' anycast gateways, before and after the restart and the migration

### R9: Reachability and isolation

#### TC-R9-01: VMs on one Subnet reach each other across nodes; other networks stay apart

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-6 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_02`, `test_04`). Lab gates 2, 5 and 6.
- VM1 and VM2 with a secondary interface on Subnet A and a SecurityGroup that allows TCP 8080 inside Subnet A; the module makes sure they run on two nodes (it live-migrates one when both started on the same node)
- A second secondary-role VirtualNetwork with a Subnet of the same CIDR as Subnet A, and VM3 on it with an allow-all SecurityGroup of that VirtualNetwork

##### Steps

1. From VM1, connect to VM2's secondary address on TCP 8080
2. From VM3, send ARP and TCP 8080 to VM1's secondary address through VM3's secondary interface
3. From VM1, connect to VM2's primary address and from VM2 to an external URL
4. On both nodes, read both EVPN endpoints' session state

##### Expected Results

- Step 1 succeeds between two nodes: the segment crosses OpenPERouter and the fabric with the default MAC-VRF route targets (lab gate 5)
- Step 2 gets no ARP reply and no connection: two Subnets on two bridges, two L2 VNIs and two VRFs are separate even with the same CIDR
- Step 3 succeeds: the primary interface and external access are unaffected by the secondary interface
- Both endpoints of each node have established sessions

#### TC-R9-02: Routing between Subnets of one network through one anycast gateway

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-6 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_08`). Lab gates 10 and 11; the part from a host on the fabric is TC-EVPN-01.
- VM1 on Subnet A of TC-R9-01 and VM4 on Subnet B of the same secondary-role VirtualNetwork (TC-R10-03), on two nodes; SecurityGroups that allow `all` within the VirtualNetwork; in each guest, a route to the other Subnet through its own Subnet's `gateway_ipv4` on the secondary interface

##### Steps

1. From VM1, ping VM4's secondary address and connect to it on TCP 8080; repeat from VM4 to VM1
2. In VM1 and VM4, read the neighbor entry of their Subnet's `gateway_ipv4` (`ip neigh`); live-migrate VM1 to another node and read it again
3. On every VM-capable node, read the MAC of the gateway interface of Subnet A in OpenPERouter's VRF `osac-<l3_vni>`
4. Capture ARP on VM1's secondary interface while it resolves `gateway_ipv4` after flushing its neighbor table

##### Expected Results

- Step 1 succeeds in both directions: the nodes route between the two Subnets in the VirtualNetwork's VRF
- Steps 2 and 3: the gateway has the same MAC on every node, and VM1 sees the same MAC before and after the migration
- Step 4: every ARP reply for `gateway_ipv4` carries that MAC, including any from a gateway the Fabric serves on the segment

### R10: SecurityGroups on a secondary interface

#### TC-R10-01: Policy precedes exposure; binding and unbinding

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- Two Subnets A and B of one secondary-role VirtualNetwork, two SecurityGroups G1 and G2 of it, one VM namespace; the fixture records the order of API writes

##### Steps

1. Run `apply_network_attachment` for VM1 on Subnet A with G1 and G2
2. Read the baseline deny, the two copies and the recorded write order
3. Run the apply for VM2 on Subnet B with G1
4. Run `delete_network_attachment` for VM1, then for VM2

##### Expected Results

- `osac-baseline-deny-<A>` selects every pod, has both policy types with empty `ingress` and `egress`, has `policy-for: <namespace>/osac-sn-<A>` and lists VM1
- Both copies have the group's rules, the hash of the rules ConfigMap, VM1 as the only member and `policy-for` naming Subnet A's network
- The baseline and both copies were written before the namespace label
- After step 3, G1's copy has both VMs and `policy-for` names A and B; G2's copy is unchanged; `osac-baseline-deny-<B>` exists and lists VM2
- After VM1's delete: G2's copy is deleted, G1's copy has VM2 only and names B only, the label for A is removed before `osac-baseline-deny-<A>` is deleted. After VM2's delete nothing of the manager is left in the namespace

#### TC-R10-02: Concurrent binds and the rule-update race

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-5 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + component integration / [DEV], lanes U and K.
- One Subnet, one SecurityGroup, one namespace

##### Steps

1. Lane U: the `policy-for` list for one Subnet, for two Subnets of one VirtualNetwork, and for a VM bound to groups of two VirtualNetworks; the member list on a first bind and a last unbind
2. Lane K: run `apply_network_attachment` for ten VMs of the namespace at once; then `delete_network_attachment` for five of them at once
3. Pause an apply between its read of the rules ConfigMap and its create of the copy (fixture hook); run `create_security_group` with new rules to completion; resume the apply
4. Force six consecutive conflicts on the baseline (fixture hook)
5. Pause a `delete_network_attachment` of the last VM on the Subnet in the namespace after it emptied the baseline's annotation (fixture hook); run `apply_network_attachment` for another VM on the Subnet to completion; resume the delete. Repeat, stopping the delete after it removed the label, and run it again
6. Pause the delete of step 5 after it removed the label and hold the NetworkAttachmentDefinition in place (fixture hook); run `apply_network_attachment` for another VM on the Subnet to completion; resume the delete with the NetworkAttachmentDefinition still present
7. Pause the delete of step 5 after it read the other VM in the baseline and before it sets the label (fixture hook); run `delete_network_attachment` for that VM to completion; resume the first delete. Repeat, stopping the first delete right after it set the label, and run it again

##### Expected Results

- Step 2: the baseline lists exactly the attached VMs and the copy's members are exactly the bound VMs after each wave; no update is lost
- Step 3: the copy ends with the new rules and the new hash
- Step 4: the task fails `retryable: true` after five repeats and succeeds on the next run
- Step 5: the delete, and in the repeat its second run, succeeds; the baseline still exists and lists the other VM, the namespace has the Subnet's label and the NetworkAttachmentDefinition exists
- Step 6: the delete succeeds without waiting for the NetworkAttachmentDefinition to disappear; the baseline lists the other VM and the namespace has the Subnet's label
- Step 7: both deletes, and in the repeat the second run of the first one, succeed; the namespace has neither the Subnet's label nor the baseline, and the NetworkAttachmentDefinition is gone

#### TC-R10-03: Allow, deny and rule update are enforced on the secondary interface

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_02`, `test_03`). Lab gates 3 and 9.
- VM1 and VM2 of TC-R9-01, listeners on TCP 8080, 8081 and 8082 on VM2's secondary address
- The lab cluster was prepared with MultiNetworkPolicy enabled and `ovnkube-node` not restarted afterwards
- Subnet B of the same secondary-role VirtualNetwork and VM4 with a secondary interface on it, an allow-all SecurityGroup and a packet capture on that interface; VM1's SecurityGroup allows egress to Subnet B and to Subnet S
- A static Subnet S of the same VirtualNetwork and VM5 with a secondary interface on it, an address of S and routes to Subnet A and Subnet B through S's gateway set inside the guest (Subnet A for the replies to VM1 in step 7), listeners on TCP 8080 and 8081 on that interface, and a SecurityGroup that allows egress to anywhere and ingress only TCP 8080 from Subnet A

##### Steps

1. From VM1, connect to VM2's secondary address on TCP 8080 and on TCP 8081
2. Update the SecurityGroup to add the TCP port range 8081 to 8082 and wait until it is READY again
3. Connect on TCP 8081 and on TCP 8082
4. Renew the DHCP lease on VM1's secondary interface
5. On VM1, add a route to Subnet B through Subnet A's gateway on the secondary interface and send UDP to VM4's secondary address, once from VM1's own address, once from another free address of Subnet A and once from an address outside Subnet A, each added to the interface by the guest (spoofed sources)
6. Repeat step 5 from VM5 on Subnet S
7. On VM1, add a route to Subnet S through Subnet A's gateway and connect to VM5's address on S on TCP 8080 and on TCP 8081
8. Create VM6 on a DHCP Subnet C of the same VirtualNetwork that no VM of the namespace uses yet, with a SecurityGroup that allows egress only on UDP 5001 to Subnet B; its user data turns on DHCP on the secondary interface, adds a route to Subnet B through Subnet C's gateway and, as soon as the interface has its address, sends to VM4's secondary address one packet on UDP 5000 and one on UDP 5001 every 100 ms for two minutes, and logs the time and port of every packet it sends

##### Expected Results

- Step 1: 8080 connects, 8081 does not. Whether this holds before any `ovnkube-node` restart is recorded (lab gate 3); if 8081 connects, the procedure restarts `ovnkube-node`, repeats step 1, and the installation guide keeps the restart step
- Step 3: 8081 and 8082 connect without recreating a VM
- Step 4: the renewal succeeds with the SecurityGroup's rules unchanged and returns the same address: the guest's DHCP exchange with KubeVirt works with the baseline deny in place
- Step 5: the capture on VM4 shows only the packet from VM1's own address; OVN-Kubernetes drops both spoofed sources on the DHCP Subnet (lab gate 9)
- Step 6 records the documented limit of static Subnets: the packets with other sources reach VM4, routed within the VirtualNetwork; it is not a pass condition beyond being recorded
- Step 7: 8080 connects, 8081 does not: policy is enforced on an interface without IPAM (lab gate 3)
- Step 8: VM6's log shows packets sent on both ports from the start, and the capture on VM4 shows VM6's packets on UDP 5001, so the probe and its route work; without both, the step fails. The capture shows no packet of VM6 on UDP 5000: the policy is enforced from the first packets of an interface on a Subnet new to the namespace (lab gate 3)

### R11: Live migration

#### TC-R11-01: Both interfaces survive a live migration

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5, IC-6 | high | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_05`). Lab gates 1 and 4.
- VM1 and VM2 of TC-R9-01; at least two VM-capable nodes. On a lab with one, record the case as not exercised, not as passed

##### Steps

1. Start a TCP stream from VM2 to VM1's secondary address and one to VM1's primary address
2. Live-migrate VM1 (`virtctl migrate`) and wait until the VMI runs on another node
3. Read VM1's status, the `IPAMClaim` of its secondary interface and its guest addresses; renew the secondary interface's DHCP lease; open new connections on both interfaces
4. On the source and destination nodes, read the EVPN type-2 route for VM1's secondary MAC

##### Expected Results

- The migration completes; both interfaces keep their addresses, also after the renewal; `compute_network_attachment_statuses` and the `IPAMClaim` are unchanged
- New connections succeed on both interfaces within the module's reconnect timeout, and the SecurityGroup still blocks TCP 8081 if it is not allowed
- VM1's secondary MAC is unchanged, and its route moved to the destination node's VTEP

### R12: Deletion

#### TC-R12-01: Delete order and leftovers

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-4, IC-5 | high | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- A Subnet with one attached VM and one SecurityGroup; the fixture records the order of API writes

##### Steps

1. Run `delete_network_attachment`, `delete_security_group`, `delete_subnet`, `delete_virtual_network`, in that order
2. In a fresh case, leave the namespace label and the baseline deny in place (no attachment delete) and run `delete_subnet`; repeat with a test finalizer on the baseline deny, then release it and run again
3. Hold the network in deletion with a test finalizer and run `delete_subnet`; release it and run again
4. Run every delete task for resources whose create never ran
5. Give the Subnet's network foreign owner labels and run `delete_subnet`
6. In a fresh case, keep one node's enactment at the policy's previous `status.policyGeneration` while the policy reports `Available`, run `delete_subnet`, then advance the enactment's generation with its `Available` condition False, then set it True
7. Leave a MultiNetworkPolicy whose owner labels name the Subnet and whose manager label names another manager, and run `delete_subnet`
8. In a fresh case, remove the CRD of the bridge mapping policy and run `delete_subnet`; install it and run again

##### Expected Results

- Step 1: `delete_subnet` removes the network and waits until it is gone, sets the policy's mapping `absent`, waits for `Available` and for every node's enactment to report the policy's new generation with `Available` True, deletes the policy, then removes the `L2VNI` and waits until it is gone; `delete_virtual_network` then removes the `L3VNI` and waits until it is gone
- Step 2: the task removes the label, then the baseline, then proceeds as in step 1; with the finalizer it fails `retryable: true` and leaves the network, the policy and the `L2VNI` until the baseline is gone
- Step 3: the first run fails while the network exists and the policy and the `L2VNI` remain; the second completes
- Step 4: every task succeeds and changes nothing
- Step 5: the task fails and deletes nothing that it does not own
- Step 6: the task keeps waiting and does not delete the policy while the enactment shows the previous generation; it deletes the policy only once the enactment reports the new one with `Available` True
- Step 7: the task fails `retryable: false`, names the policy and changes nothing
- Step 8: the first run removes the network, then fails `retryable: true` with `NMState is not installed on cluster <id>, so the bridge mapping of Subnet <ID> cannot be removed` and keeps the `L2VNI`; the second creates the policy with the mapping `absent`, removes it and then the `L2VNI`

#### TC-R12-02: The primary-role manager's objects in the shared namespace are untouched

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K, with the `cudn_evpn` role's fixtures.
- A namespace `osac-vn-<primary VN ID>` created by `cudn_evpn` `create_virtual_network`, with `osac-baseline-deny` and one `osac-sg-<ID>` NetworkPolicy bound to VM1

##### Steps

1. Record the namespace's labels and annotations and both NetworkPolicies
2. Run `openperouter_evpn` `apply_network_attachment` for VM1 on a secondary Subnet
3. Run `cudn_evpn` `create_virtual_network` and `apply_network_attachment` again for the same inputs
4. Run `openperouter_evpn` `delete_network_attachment`
5. Compare with step 1

##### Expected Results

- After step 2 the namespace has one more label and the manager's MultiNetworkPolicies; every `cudn_evpn` label, annotation and NetworkPolicy is byte-identical
- Step 3 keeps the label `subnet.osac.openshift.io/<Subnet ID>` and the MultiNetworkPolicies
- After step 4 the namespace equals step 1's record
- `openperouter_evpn` never issues a create or delete for a Namespace or a NetworkPolicy

#### TC-R12-03: Teardown leaves nothing on the cluster or the fabric

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-4, IC-5 | high | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_09`, the last test of the module).
- The module's VMs, SecurityGroups, Subnets and secondary-role VirtualNetworks

##### Steps

1. Delete Subnet A while a VM is attached
2. Delete the VMs and wait until their records and NetworkAttachments are gone
3. Delete the SecurityGroups and Subnets, then the VirtualNetworks
4. On the cluster, list the objects with the manager label `osac.openshift.io/k8s-manager=openperouter_evpn` in every namespace, and the tenant's primary namespace's labels
5. Read the Netris V-Nets of the deleted Subnets and the VPCs of the deleted VirtualNetworks

##### Expected Results

- Step 1 is rejected with `FAILED_PRECONDITION`, naming the blocking workload; the VM is untouched
- After step 3 no `L3VNI`, `L2VNI`, bridge mapping policy, ClusterUserDefinedNetwork, MultiNetworkPolicy, `IPAMClaim` or rules ConfigMap of the module remains, and the tenant's namespace has no `subnet.osac.openshift.io/` label
- The V-Nets and the VirtualNetworks' VPCs are gone
- The tenant's default networking and its namespace still exist

### EVPN endpoint: the fabric peers with both endpoints of a node

#### TC-EVPN-01: OpenPERouter's endpoint carries the VirtualNetwork and the Subnet beside `cudn_evpn`'s endpoint

Traces to IC-6 and to lab gates 5, 6 and 11; it adds no PRD requirement.

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | high | manual |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane M and the [manual lab procedure](#manual-lab-procedure).
- Two VMs with secondary interfaces on Subnet A, on two nodes; each node also runs VMs' primary networks through `cudn_evpn`
- A host on the fabric inside the secondary-role VirtualNetwork's routing domain (provider-configured), and a guest route on VM1 to it through Subnet A's gateway

##### Steps

1. On each node, read the OpenPERouter BGP summary and the FRR-K8s BGP summary
2. In OpenPERouter, read the VNI table, the type-2 and type-3 routes for Subnet A's L2 VNI and the routes of the VRF `osac-<l3_vni>`, with their route targets and next hops
3. On a leaf, read the same VNIs' routes and the VTEP addresses they point to
4. Capture on OpenPERouter's underlay interface of one node while VM1 pings VM2's secondary address
5. Capture on the interface that `cudn_evpn`'s endpoint peers over, on the same node, while VM1 reaches VM2's primary address as in TC-R9-01 step 3
6. From VM1, ping the host on the fabric; from the host, ping VM1's secondary address

##### Expected Results

- Both endpoints of each node have established L2VPN EVPN sessions at the same time
- The type-2 and type-3 routes of Subnet A carry OpenPERouter's default MAC-VRF route targets, the same on both nodes; the type-2 MAC/IP routes and the VRF's prefixes also carry `0:<l3_vni>`; the leaf passes each VM's type-2 route between the nodes, with the VTEP address of the node the VM runs on as next hop, from the OpenPERouter VTEP CIDR
- The capture shows VXLAN on UDP 4789 with Subnet A's L2 VNI between OpenPERouter VTEPs; the primary traffic uses `cudn_evpn`'s VTEPs and VNIs
- Step 6 succeeds in both directions over the L3 VNI: the fabric imports and exports `0:<l3_vni>` with this endpoint (lab gate 11)
- No VNI appears on both endpoints of a node

#### TC-EVPN-02: Subnet bridges, VRFs, frame size, VTEP addresses, router status and scale on the lab

Traces to IC-2, IC-3 and IC-6, to lab gates 2 and 8 and to the items the design verifies in the lab besides the gates ([Provisional until lab-verified](design.md#provisional-until-lab-verified)); it adds no PRD requirement.

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-3, IC-6 | high | manual |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane M and the [manual lab procedure](#manual-lab-procedure).
- The lab of TC-EVPN-01: VM1 and VM2 with secondary interfaces on Subnet A, on two nodes

##### Steps

1. From VM1, ping VM2's secondary address with 1472-byte payloads and the don't-fragment bit set (`ping -M do -s 1472`)
2. On each VM-capable node, read the address OpenPERouter took from `secondaryVtepCIDR` (`vtysh -c "show evpn"` in the router pod's `frr` container) and compare the nodes
3. Record the ports of Subnet A's bridge on one node (`ovs-vsctl list-ports br-hs-<VNI of A>`) and the node's `ovn-bridge-mappings`; delete Subnet A's NMState policy and let a re-run of `create_subnet` recreate it, and wait until it is `Available`; delete a second Subnet; record the ports and mappings again and repeat step 1
4. Read the conditions of the new Subnet's ClusterUserDefinedNetwork while `create_subnet` runs for it and after it succeeded, and compare with when the task's wait returns
5. Create an `L2VNI` whose `vni` another `L2VNI` on the nodes uses (fixture object, not through OSAC); measure the time until every node's `RouterNodeConfigurationStatus` lists it in `status.failedResources`; delete it
6. For a new VirtualNetwork and a new Subnet, compare when `create_virtual_network` and `create_subnet` finish their waits with when the VRF and the Subnet's VNI appear in OpenPERouter's `vtysh -c "show vrf"` and `vtysh -c "show evpn vni"` on every node, and record which status field or object, if any, turns positive when a node applied the `L3VNI` or the `L2VNI`; also change one node's `Underlay` and compare when its `RouterNodeConfigurationStatus` changes with when the new underlay is in effect
7. On one node, read `ovs-vsctl get bridge br-hs-<VNI of A> stp_enable`. Create a bridge mapping policy for a new VNI without its `L2VNI` (fixture objects); record the node's nmstate version, the enactment's conditions and message, and the time until the policy is `Degraded`. Create the `L2VNI`, record the time until each node's `NodeNetworkState` lists the bridge, and check whether the policy recovers on its own; if not, follow the recovery in [Support Procedures](design.md#support-procedures). Then create a Localnet network and pass traffic between two VMs on it. Delete that policy and `L2VNI` and list the bridges on every VM-capable node until `br-hs-<VNI>` is gone from all of them; delete a fixture `L3VNI` without `L2VNI`s and list the VRFs until `osac-<l3_vni>` is gone
8. Set `kubevirt.io/schedulable` to false on a node with a running VM on Subnet A, then back, and read the node's bridges, bridge mappings and enactments; separately, power off a VM-capable node and create a Subnet; separately, set the label to false on a node without VMs, create a Subnet, set the label back to add the node, and follow the node-add steps of [Support Procedures](design.md#support-procedures)
9. Create secondary-role VirtualNetworks with two Subnets each, in steps of 25 VirtualNetworks up to 250, or until a create exceeds its wait; at each step record the `create_virtual_network`, `create_subnet`, `delete_subnet` and `delete_virtual_network` durations, the NMState enactment time per node, and repeat step 1
10. Change the `address` of VM1's node in the `evpn` values and on its leaf, upgrade `osac-infra`, and repeat step 1; then edit that node's `Underlay` by hand to a new `interfaceName` and a device that does not exist, read the node's `RouterNodeConfigurationStatus` and create a Subnet, whose `create_subnet` runs while the device is missing; restore both by running the job again
11. When the lab has two VM-hosting clusters, create one secondary-role VirtualNetwork on each with the same CIDR and read both prefixes, with their route distinguishers, on a leaf

##### Expected Results

- Step 1 succeeds without fragmentation: 1500-byte frames pass the secondary interface, the bridge, OpenPERouter and the fabric
- Step 2: every node has a distinct VTEP address inside `secondaryVtepCIDR`
- Step 3: the bridge keeps OpenPERouter's and OVN-Kubernetes' ports after NMState applies the policy again, the other Subnet's removal leaves Subnet A's mapping, and step 1 still succeeds
- Step 4: the conditions match the design's wait (`NetworkCreated` True, `NetworkAllocationSucceeded` not False) once the network is usable
- Step 5: the failure appears on every node well within the wait of `create_subnet` (30 polls, 10 seconds apart); the time is recorded
- Step 6 identifies the positive signal the design's waits and the `UnderlayNotReady` check use; until one is identified, gate 2 stays open
- Step 7: STP is off; the mapping without a bridge is rejected as the design's `create_subnet` step 3 states, the bridge appears in every `NodeNetworkState` within the wait of `create_subnet`, and the mapping is enacted and carries traffic after the recovery (a different result changes the design); the bridge is removed from every node after the `L2VNI` delete and the VRF after the `L3VNI` delete, and the times are recorded
- Step 8: the behavior is recorded (whether the VM's secondary interface keeps working, and whether `create_subnet` retries until the node is back, and which mappings of the relabelled and the added node need the recovery); after the node-add steps every mapping of the added node is enacted, with an `Available` enactment of the policy's current generation; gate 2 passes only when it matches the design's Risks entry
- Step 9 gives the tested numbers of VirtualNetworks and Subnets per cluster that the installation guide states; gate 8 passes once they are recorded
- Step 10: VM1 reaches VM2 again without a change to either VM, and the interruption is recorded; the missing device gives `Ready=False` with an empty `failedResources`, and `create_subnet` fails with `OpenPERouter underlay is not ready` until the job has restored the `Underlay`, then succeeds
- Step 11: the leaf holds both prefixes, with different route distinguishers; with one cluster only, the step is recorded as not exercised

#### TC-EVPN-03: Lab checks that can lift an underlay limit

Traces to IC-2 and IC-6 and to the lab checks of [Provisional until lab-verified](design.md#provisional-until-lab-verified) that do not block the release; it adds no PRD requirement.

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-6 | medium | manual |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane M and the [manual lab procedure](#manual-lab-procedure). Run it after TC-EVPN-01 and TC-EVPN-02, because it changes the underlay.
- The lab of TC-EVPN-01, with VM1 and VM2 on two nodes. The `Underlay` objects are written by hand, because the chart rejects these configurations; a changed interface gets a new `interfaceName`. Each part starts from the lab's normal configuration and restores it.
- Part A: a second link from VM1's node to another leaf. Part B: a leaf port that accepts two BGP peers, with `cudn_evpn`'s uplink moved from its /31 to a subnet with room for both

##### Steps

1. **Part A, two uplinks:** give VM1's node an `Underlay` with a second macvlan, with its own name, on the second link and a neighbor on that link's leaf. Read on each leaf the routes the node announces. While VM1 pings VM2's secondary address, take down the first link, bring it back, then take down the second
2. **Part B, shared uplink:** on VM1's node, put the macvlan on the device `cudn_evpn`'s endpoint peers over, with both node addresses and the leaf's address in one subnet. Read both BGP summaries, then ping VM2's primary and secondary addresses at the same time
3. **Part C, a different AS per node:** give VM1's node another AS, different in its low 16 bits too, in its `Underlay` and on its leaf. Read the route targets of Subnet A's type-2 routes on both nodes, then ping VM2's secondary address

##### Expected Results

- Step 1: traffic continues over the remaining link each time; the interruption is recorded; no traffic between the leaves passes through the node
- Step 2: both endpoints keep their sessions, and both pings succeed
- Step 3: the route targets differ in the AS part, each node imports the other's routes, and the ping succeeds
- A part that fails, or that the lab cannot run, is recorded and its limit stays in the design; it does not block the release

## Summary and gaps

| Priority | Cases |
|---|---:|
| critical | 10 |
| high | 18 |
| medium | 3 |
| low | 0 |
| Total | 31 |

Planned automation: 26 automated cases and 5 manual cases. Runtime execution for this revision: not run. All R1–R12 requirements map to planned cases; this is not a passing coverage claim.

Lane K proves the role's handling of the Kubernetes API with injected status; it does not run OVN-Kubernetes or OpenPERouter. Everything the design marks provisional is decided only by lane L and lane M on the lab: the Localnet uplink on the Subnet's bridge, the per-Subnet NMState mapping and its scale, KubeVirt's DHCP of the assigned address without a router option, policy on the network with and without IPAM, the source-address check, the anycast gateway's MAC, routing over the L3 VNI, MAC mobility, the route targets, and two EVPN endpoints on one node. TC-R11-01, the migration in TC-R8-03 and the cross-node parts of TC-R9-01 and TC-R9-02 need two VM-capable nodes; on a smaller lab they are recorded as not exercised and their gates stay open. The static-Subnet limit in TC-R10-03 step 6 is recorded behavior, not a pass condition. Deployed evidence is owned by [QE] and the new [DEV] targets and assertions by the implementation tasks under [OSAC-6121](https://redhat.atlassian.net/browse/OSAC-6121).
