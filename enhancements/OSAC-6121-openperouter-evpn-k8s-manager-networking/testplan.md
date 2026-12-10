# Testplan — OSAC-6121 OpenPERouter EVPN Kubernetes Manager

## Overview

- **Feature:** OSAC-6121 — OpenPERouter EVPN Kubernetes Manager: Additional VM Interfaces on the EVPN Fabric
- **Total test cases:** 26
- **Requirements covered:** 12 of 12 (R1-R12)
- **Interface changes covered:** IC-1 to IC-6 of the [design](design.md#api-extensions)
- **Additional operational tests:** 2 EVPN endpoint cases (TC-EVPN-01, TC-EVPN-02)
- **Lab gates:** the eight gates of [Provisional until lab-verified](design.md#provisional-until-lab-verified) map to TC-R8-01 (gates 1 and 2), TC-R8-03 (gate 7), TC-R9-01 (gates 2 and 6), TC-EVPN-02 (gates 2 and 8 and the items the design verifies in the lab besides the gates), TC-R10-03 (gate 3), TC-R11-01 (gate 4) and TC-EVPN-01 (gates 5 and 6). The manager is not released while one of these has not passed.
- **Lab suite:** `tests/e2e/networking/vmaas/test_vmaas_additional_interfaces.py` is one ordered module; the job stops it at the first failed test (`pytest -x`) and fixture finalizers clean up. It holds only what the lower tiers cannot show: traffic, Fabric DHCP, static addresses written into the guest, policy enforcement by OVN-Kubernetes, live migration and teardown on a real cluster and fabric. Fixtures create resources of one dependency level in parallel and wait for READY before the next level.
- **Covered elsewhere:** the tenant API for interface roles and its validation ([Unified](/enhancements/OSAC-1433-unified-networking/design.md)), the VM's interface construction and address reporting ([VMaaS](/enhancements/OSAC-1435-vmaas-networking/design.md)), the Fabric side of `vm_services` and the conformance selector `vmaas_additional` ([contract test plan](/enhancements/OSAC-1433-network-manager-integration-contract-networking/testplan.md)), the readiness probe of a VM-hosting cluster ([OSAC-7305 test plan](/enhancements/OSAC-7305-remote-vm-cluster-networking/testplan.md)), and `cudn_evpn`'s side of the shared namespace ([OSAC-4291 test plan](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/testplan.md)).

R1 to R12 number the user stories of the [PRD](prd.md#user-stories) in document order:

| ID | Requirement |
|---|---|
| R1 | The Cloud Infrastructure Admin chooses at installation whether the deployment offers additional VM interfaces |
| R2 | A choice that cannot work is reported before any tenant uses it |
| R3 | The preparation of a VM-hosting cluster and the agreement with the fabric provider are documented |
| R4 | Each VM-hosting cluster shows whether it is ready, with a reason that names the missing piece |
| R5 | Diagnostics for an additional interface without address or connectivity are documented |
| R6 | The Cloud Provider Admin sees whether a deployment offers additional VM interfaces |
| R7 | A Tenant Admin creates a network for additional interfaces with Subnets and SecurityGroups |
| R8 | An additional interface gets an address from its Subnet automatically and no default route |
| R9 | VMs on one Subnet of an additional network reach each other across hosts; nothing outside the network reaches them through it |
| R10 | SecurityGroups apply to an additional interface from the moment the VM starts; everything else is blocked |
| R11 | Additional interfaces keep address and connectivity through a live migration |
| R12 | Deleting a VM or a network for additional interfaces removes everything built for it |

TC IDs use `TC-R<requirement>-<sequence>`. `TC-EVPN-*` is an operational ID outside R1-R12. Automation describes the intended execution method, not evidence that the case already passes.

## Planning evidence and execution

Source references below are relative to the `osac-project/osac` checkout, not this documentation repository. **None of these suites was executed for this revision.** The role `osac.templates.openperouter_evpn`, lane U's test file, lane K's target and lane L's module do not exist yet; they are part of the implementation. Lanes H and O use existing runners that must be extended with the listed assertions. Preserve the real/faked boundary when recording results.

| Lane | Working directory and proposed command/procedure | Prerequisites and dependency boundary |
|---|---|---|
| H | `osac-installer/`: `python3 scripts/test-networking-values.py` | Python and Helm; chart render and schema checks only, no cluster. |
| O | `osac-operator/`: `make test` | Go and downloadable Envtest assets. Real ephemeral API server/etcd; fake AAP and fulfillment clients. No Kind, manager role, OVN-Kubernetes, OpenPERouter or fabric. |
| U | `osac-aap/`: `uv run pytest tests/unit/test_openperouter_evpn_role.py` | Python/uv. Pure functions of `plugins/filter/openperouter_evpn.py`; no cluster. |
| K | `osac-aap/tests/integration/`: `uv run ansible-playbook targets/openperouter_evpn/tasks/baseline.yml -e '@common_vars.yml'` | Run `./setup_test_env.sh` first on disposable Kind and `./teardown_test_env.sh` afterward. Real Kubernetes API and the real role through the generic playbook. Fixture CRDs for `L2VNI`, `Underlay`, `RouterNodeConfigurationStatus`, ClusterUserDefinedNetwork, MultiNetworkPolicy, NetworkAttachmentDefinition, NodeNetworkConfigurationPolicy and the cluster `Network`; a fixture sets the network's conditions, creates and removes the NetworkAttachmentDefinition when a namespace gains or loses the Subnet's label, and writes `RouterNodeConfigurationStatus` and the NMState policy conditions. No AAP, OVN-Kubernetes, OpenPERouter or EVPN. The target refuses pre-existing CRDs of these groups. |
| L | OSAC root: `uv run pytest -n 0 -x tests/e2e/networking/vmaas/test_vmaas_additional_interfaces.py` | Deployed Netris VMaaS profile with `additional_k8s_manager: openperouter_evpn`, a Netris Fabric Manager that declares `vm_dhcp` (see the design's Fabric dependency), every VM-hosting cluster prepared, at least two VM-capable nodes, authenticated API client, hub and cluster kubeconfigs, a VM image that runs cloud-init with network configuration enabled, so it applies the network configuration VMaaS writes, SSH helper access and a routed external pool. Real fulfillment, operator, AAP, KubeVirt, OVN-Kubernetes, OpenPERouter and Netris. |
| M | Any directory with authenticated `osac`, `oc`, `virtctl` and SSH: follow [Manual lab procedure](#manual-lab-procedure) and the named case | The lab of lane L, plus read access to the provider's Netris controller and to a leaf's EVPN tables. No mocked completion. |
| D | Enhancement-proposals root and the OSAC installation guide: review the linked sections against the named case | Read-only documentation review. No deployed behavior is claimed. |

| Case | Tier / owner | Lane and concrete source/fixture | Coverage status for this revision |
|---|---|---|---|
| TC-R1-01 | Unit / [DEV] | H registration template `charts/osac/templates/networking/openperouter-evpn-registration.yaml` | Proposed render checks. |
| TC-R1-02 | Unit + Envtest / [DEV] | O `internal/controller/networkclass_controller_test.go` with the rendered registration as fixture | Proposed; exercises the contract's resolution rules with this registration. |
| TC-R2-01 | Unit + Envtest / [DEV] | H schema checks; O NetworkClass fixtures | Proposed. |
| TC-R3-01 | Unit / [DEV] | H `osac-infra` chart values `evpn.additionalInterfaces` | Proposed render checks. |
| TC-R3-02 | Documentation review / [DEV] | D [Per-cluster prerequisites](design.md#per-cluster-prerequisites), [EVPN endpoint](design.md#evpn-endpoint); OSAC installation guide | Manual review proposed. |
| TC-R4-01 | Component integration / [DEV] | K `cases_prerequisites.yaml` | Proposed. The cluster's `TenantNetworkingReady` reasons are OSAC-7305's cases. |
| TC-R5-01 | Documentation review / [DEV] | D [Support Procedures](design.md#support-procedures); M for command execution | Manual review proposed. |
| TC-R6-01 | E2E / [QE] | L session fixture | Proposed fixture check; the API behavior is Unified's. |
| TC-R7-01 | Component integration / [DEV] | K `cases_subnet.yaml` | Proposed; injected readiness proves role handling, not OVN-Kubernetes or OpenPERouter provisioning. |
| TC-R7-02 | Unit + component integration / [DEV] | U bridge name; K `cases_bridge_mapping.yaml` | Proposed. |
| TC-R7-03 | Component integration / [DEV] | K `cases_subnet.yaml` | Proposed. |
| TC-R7-04 | Unit + component integration / [DEV] | U rule mapping; K `cases_security_group.yaml` | Proposed; no traffic. |
| TC-R7-05 | Envtest / [DEV] | O `internal/controller/networking_resources_test.go`, fake AAP results | Proposed. |
| TC-R8-01 | E2E / [QE] | L `test_01` | Proposed; lab gates 1 and 2. |
| TC-R8-02 | Component integration / [DEV] | K `cases_attachment.yaml` | Proposed. |
| TC-R8-03 | E2E / [QE] | L `test_07` | Proposed; lab gate 7. |
| TC-R9-01 | E2E / [QE] | L `test_02`, `test_04` | Proposed; lab gates 2 and 6. |
| TC-R10-01 | Component integration / [DEV] | K `cases_attachment.yaml` | Proposed; order is read from the API audit of the fixture, no traffic. |
| TC-R10-02 | Unit + component integration / [DEV] | U `policy-for` and member lists; K `cases_concurrency.yaml` | Proposed. |
| TC-R10-03 | E2E / [QE] | L `test_02`, `test_03` | Proposed; lab gate 3. |
| TC-R11-01 | E2E / [QE] | L `test_05` | Proposed; lab gate 4. Needs two VM-capable nodes; otherwise recorded as not exercised. |
| TC-R12-01 | Component integration / [DEV] | K `cases_delete.yaml` | Proposed. |
| TC-R12-02 | Component integration / [DEV] | K `cases_shared_namespace.yaml`, running the `cudn_evpn` and `openperouter_evpn` roles against one namespace | Proposed. |
| TC-R12-03 | E2E / [QE] | L `test_06` | Proposed. |
| TC-EVPN-01 | E2E / [QE] | M | Manual case proposed; lab gates 5 and 6. |
| TC-EVPN-02 | E2E / [QE] | M | Manual case proposed; lab gates 2 and 8 and the design's other lab-verified items. |

### Manual lab procedure

Use this for TC-EVPN-01, TC-EVPN-02 and for the command checks of TC-R5-01. Substitute deployment-approved IDs and CIDRs; commands are examples to run in the lab, not results of this revision.

1. As Cloud Infrastructure Admin, verify the cluster preparation on the tenant's VM-hosting cluster: `oc -n openperouter-system get underlay`, `oc -n openperouter-system get routernodeconfigurationstatus`, `oc get crd nodenetworkconfigurationpolicies.nmstate.io`, and `oc get network.operator.openshift.io cluster -o jsonpath='{.spec.useMultiNetworkPolicy}'`. Every VM-capable node must have a `RouterNodeConfigurationStatus` with `Ready=True`.
2. Authenticate `osac` as the fixture tenant and create the network:

   ```bash
   osac create virtualnetwork --name ep6121-vn --ipv4-cidr <vn-cidr> --interface-role additional
   osac create subnet --name ep6121-a --virtual-network ep6121-vn --ipv4-cidr <subnet-a-cidr>
   osac create securitygroup --name ep6121-sg --virtual-network ep6121-vn \
     --ingress protocol=tcp,port-from=8080,port-to=8080,ipv4-cidr=<subnet-a-cidr> \
     --egress protocol=all,ipv4-cidr=<vn-cidr>
   ```

   Wait until each is READY. As administrator, read the Subnet CR's `status.networkSegment.l2Vni` and `status.ipam`.
3. Create two VMs, each with the default primary interface and one additional interface:

   ```bash
   osac create computeinstance --name ep6121-vm1 --catalog-item <vm-catalog-item> \
     --ssh-key <ssh-key-name> --network-attachment subnet=<subnet-a-id>,security-groups=<sg-id>
   ```

   Wait for READY and for the additional interface's address in `osac describe computeinstance`. If both VMIs run on one node, live-migrate one with `virtctl migrate` so the pair spans two nodes.
4. On the VM-hosting cluster, read the Subnet's objects: `oc -n <OSAC namespace> get configmap -l osac.openshift.io/owner-id=<subnet-a-id>`, `oc -n openperouter-system get l2vni osac-sn-<subnet-a-id> -o yaml`, `oc get clusteruserdefinednetwork osac-sn-<subnet-a-id> -o yaml`.
5. For TC-EVPN-01, on each of the two nodes run, in the OpenPERouter router pod's `frr` container, `vtysh -c "show bgp l2vpn evpn summary"`, `vtysh -c "show evpn vni"` and `vtysh -c "show bgp l2vpn evpn route type macip"`. In the FRR-K8s pod of the same node run the first two commands for `cudn_evpn`'s endpoint. On a leaf, read the EVPN table for the Subnet's L2 VNI with provider access.
6. Clean up through the API: delete the VMs, then the SecurityGroup and Subnet, then the VirtualNetwork. Never bypass finalizers.

## Test Cases

### R1: Choosing the capability at installation

#### TC-R1-01: Registration is rendered when the manager is selected

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- **Tier / owner:** Unit / [DEV], lane H.
- Helm-render fixtures: one with `global.networking.additionalK8sManager: openperouter_evpn`, `k8sManager: cudn_evpn` and VMaaS enabled; the same with the hub hosting VMs and `evpn.additionalInterfaces.enabled: true`; one with the value empty

##### Steps

1. Render the hub chart with the value set
2. Verify the ConfigMap `osac-network-k8s-manager-openperouter-evpn` in the OSAC namespace: label `osac.openshift.io/network-k8s-manager: "true"`, `immutable: true`
3. Verify `data` is exactly `name: openperouter_evpn`, `ansible_role: osac.templates.openperouter_evpn`, `network_type: evpn`, `interface_roles: additional`, `vm_gateway: fabric`, `vm_dhcp: fabric`, with no `capabilities` key
4. Render the fixture in which the hub hosts VMs and verify the same ConfigMap and the hub's `evpn.additionalInterfaces` objects
5. Render with the value empty and verify no such ConfigMap

##### Expected Results

- The registration exists exactly when the manager is selected
- The `cudn_evpn` registration is rendered unchanged in both renders

#### TC-R1-02: NetworkClass resolves with the additional manager and records its VM services

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + Envtest / [DEV], lane O.
- Controller fixtures: a Fabric Manager registration with `vm_dhcp` in `capabilities`, and the rendered registrations of `cudn_evpn` and `openperouter_evpn`; a new NetworkClass selecting all three

##### Steps

1. Create the NetworkClass and wait for resolution
2. Read `status.networkManagers.kubernetes` and `status.networkManagers.additionalKubernetes`
3. Read `status.security_group_icmp`
4. Create a primary-role and an additional-role VirtualNetwork and read each one's `status.networkManagers.kubernetes`

##### Expected Results

- The NetworkClass is READY; `additionalKubernetes` is `{name: openperouter_evpn, ansibleRole: osac.templates.openperouter_evpn, vmGateway: fabric, vmDhcp: fabric}` and `kubernetes` is `{name: cudn_evpn, ansibleRole: osac.templates.cudn_evpn, vmGateway: kubernetes, vmDhcp: kubernetes}`
- `status.security_group_icmp` is false, because neither Kubernetes Manager declares it
- The primary-role VirtualNetwork records `cudn_evpn`, the additional-role one `openperouter_evpn`

### R2: A choice that cannot work is reported early

#### TC-R2-01: Invalid selections fail at installation or at NetworkClass resolution

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + Envtest / [DEV], lanes H and O.
- Render fixtures and NetworkClass fixtures for each invalid combination

##### Steps

1. Lane H: render with `additionalK8sManager: openperouter_evpn` and no `k8sManager`; then with VMaaS disabled; then with `additionalK8sManager: cudn_evpn` (not in the schema enum); then with `provisioningEnabled: false`; then with the hub hosting VMs and `evpn.additionalInterfaces.enabled: false`
2. Lane O: resolve a NetworkClass whose Fabric registration has no `vm_dhcp` capability; then create, through the API, an additional-role VirtualNetwork with one DHCP and one static Subnet
3. Lane O: resolve a NetworkClass that selects `openperouter_evpn` as `k8s_manager`
4. Lane O: resolve a NetworkClass with `additional_k8s_manager` and no `fabric_manager`

##### Expected Results

- Every render of step 1 fails with a message naming the setting; with `provisioningEnabled: false` the message is `additionalK8sManager needs provider networking enabled`
- Step 2's NetworkClass is READY with `vm_dhcp` false in its status; the DHCP Subnet is rejected with `FAILED_PRECONDITION` ("the fabric serves no VM DHCP; create the Subnet with static addressing") and the static Subnet is accepted
- Each NetworkClass of steps 3 and 4 is FAILED with the reason in `status.message`
- No VirtualNetwork can be created under a FAILED NetworkClass

### R3: Documented preparation

#### TC-R3-01: `evpn.additionalInterfaces` renders the cluster preparation objects

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2 | high | automated |

##### Preconditions

- **Tier / owner:** Unit / [DEV], lane H. The render is what the installer applies on the cluster where it runs (the hub, when it hosts VMs); every other VM-hosting cluster gets the same objects from the design's reference manifests as part of its preparation.
- `osac-infra` value fixtures: enabled with two `nodes[]` entries; disabled; enabled without `vtepCIDR`

##### Steps

1. Render the enabled fixture
2. Verify one `Underlay` per node in `openperouter-system` with the node's hostname selector, `asn`, `interfaces[0].networkDevice.interfaceName`, `neighbors` and `tunnelEndpoint.cidrs: [<vtepCIDR>]`
3. Verify that nothing else is rendered: no bridge, bridge mapping or trunk, which the Subnet tasks create per Subnet
4. Render the disabled fixture and the fixture without `vtepCIDR`
5. Compare the enabled render with the design's [reference manifests](design.md#per-cluster-prerequisites) filled with the same values

##### Expected Results

- The `Underlay` objects are rendered with the values, and nothing else
- The render equals the reference manifests, so a cluster prepared from them matches one prepared by the installer
- Disabled renders none of them; a missing required value fails the render and names the value

#### TC-R3-02: Installation guide covers the preparation and the fabric agreement

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-6 | high | manual |

##### Preconditions

- **Tier / owner:** Documentation review / [DEV], lane D.
- Access to the OSAC installation guide

##### Steps

1. Read the guide's section for additional VM interfaces
2. Verify it documents: installing OpenPERouter and the NMState operator; the dedicated NIC or virtual function per VM-capable node; every `evpn.additionalInterfaces` value; enabling MultiNetworkPolicy; the Fabric Manager's `vm_dhcp` capability; that the installer renders the objects on its own cluster and that every other VM-hosting cluster is prepared from the reference manifests, as its `cudn_evpn` prerequisites are
3. Verify it documents the underlay interface's MTU of at least 1550 as an admin check with a command (OSAC does not probe it)
4. Verify it documents the agreement with the fabric provider for this endpoint: AS, BGP sessions per node, the VTEP CIDR and that it overlaps no other cluster's and not `cudn_evpn`'s
5. Verify it lists the limits of the [design](design.md#limits), including DHCP answers from other VMs and the provider's DHCP snooping, and the guest DHCP requirement
6. Verify it gives commands that check each prerequisite

##### Expected Results

- Every prerequisite and every agreed value is documented with an example and a check
- The limits are stated where an administrator sizes the deployment

### R4: Readiness of a VM-hosting cluster

#### TC-R4-01: Each missing prerequisite is a retryable failure that names it

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-3, IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- A fully prepared fixture cluster; one case per row of the design's prerequisite table

##### Steps

1. For each row in turn, remove or break only that prerequisite: the ClusterUserDefinedNetwork CRD; the OpenPERouter CRDs; every `Underlay`; the `Underlay` of one VM-capable node; a `RouterNodeConfigurationStatus` with `Ready=False`, reason `UnderlayFailed`; the `RouterNodeConfigurationStatus` of one VM-capable node; the NMState CRD `nodenetworkconfigurationpolicies`; `useMultiNetworkPolicy`
2. Run `create_subnet`, and for a Subnet created before the break, `apply_network_attachment`
3. Read `osac_error`
4. Restore the prerequisite and run the task again
5. With each prerequisite broken in turn, run every delete task for objects created before the break
6. Remove the kubeconfig for `cluster.id` and run any task

##### Expected Results

- Every case fails with `retryable: true` and the task message of that row, naming the cluster; nothing was created or changed. With two prerequisites broken, the message is the earlier row's
- With only `useMultiNetworkPolicy` off, `create_security_group` also fails `retryable: true`; with only an OpenPERouter prerequisite broken it succeeds
- The predicates are the ones the cluster's readiness probe reports as `CUDNNotAvailable`, `OpenPERouterNotInstalled`, `UnderlayNotReady`, `NMStateNotInstalled` and `MultiNetworkPolicyNotEnabled`; the probe's own cases are in the OSAC-7305 test plan
- After the restore the same task succeeds
- A missing kubeconfig fails `retryable: true` and names the cluster
- `create_virtual_network` and `delete_virtual_network` succeed in every case, because they are no-ops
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

1. Read the troubleshooting section for additional VM interfaces
2. Verify it covers each symptom of the design's [Support Procedures](design.md#support-procedures) table with its check
3. In the lab, run each documented command once ([Manual lab procedure](#manual-lab-procedure), steps 1, 4 and 5)
4. Verify the leaked-Subnet-objects procedure is documented with its safety checks and its removal order

##### Expected Results

- Each symptom leads to a check that separates a cluster cause from a fabric cause
- Every documented command runs on the lab and shows the described object

### R6: Discovering the capability

#### TC-R6-01: The deployment reports additional interfaces as offered

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-1 | medium | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L, session fixture.
- Lab with the manager selected and the NetworkClass READY

##### Steps

1. Call the capabilities API (`osac get capabilities`)
2. Create an additional-role VirtualNetwork

##### Expected Results

- The networking capability for additional interfaces is true, and the create is accepted
- The fixture fails the first test of the module otherwise, so no later test runs against a deployment that does not offer the capability

### R7: Networks for additional interfaces

#### TC-R7-01: Subnet create builds the L2VNI, the bridge mapping policy and the Localnet network

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- Prepared fixture cluster; Subnet input with `network_segment: {type: evpn, l2_vni: 10100}` and `vm_services: {gateway: fabric, dhcp: fabric, default_route: false}`

##### Steps

1. Run `create_virtual_network`; verify it succeeds and creates nothing on the cluster
2. Run `create_subnet`
3. Verify the `L2VNI` `osac-sn-<Subnet ID>` in `openperouter-system`: `vni: 10100`, `hostMaster: {type: OVSBridge, ovsBridge: {lifecycle: Managed}}`, `exportRTs` and `importRTs` `["0:10100"]`, `nodeSelector` `kubevirt.io/schedulable: "true"`, no `routingDomain`, `gatewayIPs` or `trunk`
4. Verify the `NodeNetworkConfigurationPolicy` `osac-sn-<Subnet ID>`: `nodeSelector` `kubevirt.io/schedulable: "true"`, no `interfaces`, and exactly one bridge mapping `{localnet: osac-sn-<Subnet ID>, bridge: br-hs-10100, state: present}`
5. Verify the ClusterUserDefinedNetwork `osac-sn-<Subnet ID>`: `topology: Localnet`, `role: Secondary`, `physicalNetworkName: osac-sn-<Subnet ID>`, no `vlan`, `ipam.mode: Disabled`, `mtu: 1500`, no `subnets`, and the namespace selector `subnet.osac.openshift.io/<Subnet ID>: "true"`
6. Hold the network's `NetworkCreated` at False, then hold the policy's `Available` at False, then list the `L2VNI` in a node's `failedResources` with reason `OverlayAttachmentFailed`; run the task for each
7. List the `L2VNI` with reason `ValidationFailed`
8. Run with `vm_services.dhcp: kubernetes`
9. Run with `network_segment.type` other than `evpn`
10. Run for a second Subnet with `vm_services: {gateway: fabric, dhcp: none, default_route: false}` and the static layout (`physical_ipv4_cidrs: []`)

##### Expected Results

- All three objects carry the ownership labels and annotations; the result is `compute_instance_supported: true`
- Step 6: each case waits and fails `retryable: true`. Step 7 fails `retryable: false` with OpenPERouter's message. Steps 8 and 9 fail `retryable: false` and create nothing
- A second Subnet of the same VirtualNetwork gets its own `L2VNI`, policy (bridge `br-hs-<its VNI>`) and network and also reports `compute_instance_supported: true`
- Step 10 succeeds and builds the same three kinds of objects as step 2: the manager builds a static Subnet as it builds a DHCP one
- This case does not run OVN-Kubernetes or OpenPERouter; deployed behavior belongs to the E2E cases

#### TC-R7-02: Bridge mapping policy failure, removal and interrupted runs

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

##### Preconditions

- **Tier / owner:** Unit + component integration / [DEV], lanes U and K.
- Lane K: a prepared fixture cluster; the fixture sets the policy's conditions and writes an enactment

##### Steps

1. Lane U: the bridge name for `l2_vni` 16777215 is `br-hs-16777215`, at most 15 characters; the physical network name is `osac-sn-<Subnet ID>`
2. Lane K: run `create_subnet` with the policy held at `Degraded=True` and an enactment whose message names a node
3. Stop a `create_subnet` after the `L2VNI` and before the policy; run it again, then run `delete_subnet`
4. Run `delete_subnet` with the policy held at `Available=False` after the role sets the mapping `absent`; release it and run again
5. Create two Subnets, then delete the first

##### Expected Results

- Step 2: `retryable: true`; the message names the policy and carries the enactment's message; the `L2VNI` and the network stay for the retry
- Step 3: the re-run creates the missing policy and network and keeps the `L2VNI`'s UID; the delete removes all three
- Step 4: the first run fails `retryable: true` with the policy and the `L2VNI` still present and the mapping `absent`; the second deletes the policy, then the `L2VNI`
- Step 5: the second Subnet's policy, mapping and `L2VNI` are unchanged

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
3. Change the network's `physicalNetworkName`; run again. Separately change the network's `mtu`, the `L2VNI`'s `vni`, its `exportRTs`, its `nodeSelector`, and the policy's mapping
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

#### TC-R7-05: The operator launches the additional manager's Subnet task with the segment and VM services

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3 | high | automated |

##### Preconditions

- **Tier / owner:** Envtest / [DEV], lane O.
- NetworkClass of TC-R1-02; an additional-role VirtualNetwork; fake AAP results for the Fabric tasks

##### Steps

1. Create a Subnet with a /24 CIDR under the VMaaS-only address plan 0.75/0.25/0
2. Read the Fabric `create_subnet` input, complete it with `network_segment: {type: evpn, l2_vni}`
3. Read the Kubernetes `create_subnet` input and the launched role
4. Complete the Kubernetes job with `compute_instance_supported: true`

##### Expected Results

- The recorded layout has `overlay_ipv4_cidrs: []` and `physical_ipv4_cidrs: [<the /24>]`
- Both inputs carry `vm_services: {gateway: fabric, dhcp: fabric, default_route: false}`; the Kubernetes job runs `osac.templates.openperouter_evpn` after the Fabric entry is `Succeeded`, with `network_segment` and `cluster`
- The Subnet is READY and records VM support true

### R8: Address and routes of an additional interface

#### TC-R8-01: A VM with a primary and an additional interface gets a Fabric DHCP address and no default route

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-5, IC-6 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_01`). Lab gates 1 and 2.
- Fixture tenant with its default networking; an additional-role VirtualNetwork, Subnet A and a SecurityGroup, all READY
- Linux VM image whose cloud-init applies the network configuration VMaaS writes ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration))

##### Steps

1. Create a VM with `--network-attachment subnet=<Subnet A>,security-groups=<sg>` only; wait for READY
2. Read the VM's status and the NetworkAttachment `computeinstance-<ID>-net1`
3. Reach the VM over SSH through its primary interface's ExternalIP; read `ip -4 addr`, `ip -4 route` and the resolver configuration
4. On the cluster, read the VMI's interfaces and the launcher pod's network status

##### Expected Results

- The VM is Ready with two interfaces: the default primary one and `net1` on `osac-sn-<Subnet A>` with the OSAC-assigned MAC
- `compute_network_attachment_statuses[1].ip_address` is set, lies in Subnet A's `physical_ipv4_cidrs`, equals the address in the guest, and equals the recorded `status.dhcpLease`
- The guest has one default route, through the primary interface; `net1` has only the on-link route of Subnet A; the resolver is the primary interface's
- The VM became Ready only after `net1`'s lease was recorded: before that its `NetworkReady` reason was `WaitingForDHCPLease`, naming `net1`

#### TC-R8-02: The attachment apply returns the namespace and the network

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- A Subnet and a SecurityGroup created by the role; a namespace `osac-vn-<primary VN ID>` with the tenant label, as `cudn_evpn` creates it

##### Steps

1. Run `apply_network_attachment` with `interface: {type: overlay, name: net1, mac_address}`, `vm_namespace` and one SecurityGroup
2. Read `osac_result`, the namespace's labels and the NetworkAttachmentDefinition
3. Run it again
4. Run it without `vm_namespace`; with a `vm_namespace` that does not exist; with one whose tenant label differs; with `interface.type: physical`; with `vm_services: {gateway: kubernetes, dhcp: kubernetes, default_route: true}`. Then, for another VM, run it with `vm_services: {gateway: fabric, dhcp: none, default_route: false}` and `interface.ipv4_address`
5. Delete the Subnet's network (fixture) and run the apply for another VM; repeat with the Subnet's bridge mapping policy deleted instead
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

#### TC-R8-03: A VM on a static Subnet has the tenant's address and reaches a host behind a host route

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-5, IC-6 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_07`). Lab gate 7.
- Fixture tenant with its default networking; an additional-role VirtualNetwork with two static Subnets, S1 and S2, where each lists the other's CIDR as a host route; a SecurityGroup that allows `all` within the VirtualNetwork; all READY
- Linux VM image whose cloud-init applies the network configuration VMaaS writes ([VMaaS — Guest network configuration](/enhancements/OSAC-1435-vmaas-networking/design.md#guest-network-configuration))
- Runs whether or not the lab's Fabric registration declares `vm_dhcp`

##### Steps

1. Create VM1 with `--network-attachment subnet=<S1>,security-groups=<sg>,ip=<an address of S1>` and VM2 the same way on S2, with an address of S2; wait for READY
2. Read both VMs' status, their NetworkAttachments `computeinstance-<ID>-net1` and the Subnet CRs' `status.ipam`
3. Reach VM1 over SSH through its primary interface's ExternalIP; read `ip -4 addr` and `ip -4 route`; from VM1 reach VM2's additional address
4. On the fabric, check that the Subnet segments have no DHCP scope

##### Expected Results

- Both VMs are Ready without a lease query: no `query_dhcp_lease` job exists on either NetworkAttachment, and `NetworkReady` never had reason `WaitingForDHCPLease`
- `compute_network_attachment_statuses[1].ip_address` equals the address given at create and the address in the guest; the NetworkAttachment's task input carries it as `interface.ipv4_address`
- Each Subnet's `status.ipam` has `physical_ipv4_cidrs: []` and the whole Subnet in `overlay_ipv4_cidrs`; the segments have no DHCP scope
- The guest has one default route, through the primary interface; `net1` has the on-link route of S1 and a route to S2's CIDR through S1's `gateway_ipv4`; VM2's `net1` has the matching route to S1's CIDR through S2's `gateway_ipv4`; VM1 reaches VM2's additional address through them

### R9: Reachability and isolation

#### TC-R9-01: VMs on one Subnet reach each other across nodes; other networks stay apart

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-3, IC-6 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_02`, `test_04`). Lab gates 2 and 6.
- VM1 and VM2 with an additional interface on Subnet A and a SecurityGroup that allows TCP 8080 inside Subnet A; the module makes sure they run on two nodes (it live-migrates one when both started on the same node)
- A second additional-role VirtualNetwork with a Subnet of the same CIDR as Subnet A, and VM3 on it with an allow-all SecurityGroup of that VirtualNetwork

##### Steps

1. From VM1, connect to VM2's additional address on TCP 8080
2. From VM3, send ARP and TCP 8080 to VM1's additional address through VM3's additional interface
3. From VM1, connect to VM2's primary address and from VM2 to an external URL
4. On both nodes, read both EVPN endpoints' session state

##### Expected Results

- Step 1 succeeds between two nodes: the segment crosses OpenPERouter and the fabric
- Step 2 gets no ARP reply and no connection: two Subnets on two bridges and two VNIs are separate even with the same CIDR
- Step 3 succeeds: the primary interface and external access are unaffected by the additional interface
- Both endpoints of each node have established sessions

### R10: SecurityGroups on an additional interface

#### TC-R10-01: Policy precedes exposure; binding and unbinding

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K.
- Two Subnets A and B of one additional-role VirtualNetwork, two SecurityGroups G1 and G2 of it, one VM namespace; the fixture records the order of API writes

##### Steps

1. Run `apply_network_attachment` for VM1 on Subnet A with G1 and G2
2. Read the baseline deny, the two copies and the recorded write order
3. Run the apply for VM2 on Subnet B with G1
4. Run `delete_network_attachment` for VM1, then for VM2

##### Expected Results

- `osac-baseline-deny-<A>` selects every pod, has both policy types, allows only egress UDP 67 and ingress UDP 68, has `policy-for: <namespace>/osac-sn-<A>` and lists VM1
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

##### Expected Results

- Step 2: the baseline lists exactly the attached VMs and the copy's members are exactly the bound VMs after each wave; no update is lost
- Step 3: the copy ends with the new rules and the new hash
- Step 4: the task fails `retryable: true` after five repeats and succeeds on the next run

#### TC-R10-03: Allow, deny and rule update are enforced on the additional interface

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-4, IC-5 | critical | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_02`, `test_03`). Lab gate 3.
- VM1 and VM2 of TC-R9-01, listeners on TCP 8080, 8081 and 8082 on VM2's additional address
- Subnet B of the same additional-role VirtualNetwork and VM4 with an additional interface on it, an allow-all SecurityGroup and a packet capture on that interface; VM1's SecurityGroup allows egress to Subnet B

##### Steps

1. From VM1, connect to VM2's additional address on TCP 8080 and on TCP 8081
2. Update the SecurityGroup to add the TCP port range 8081 to 8082 and wait until it is READY again
3. Connect on TCP 8081 and on TCP 8082
4. Renew the DHCP lease on VM1's additional interface
5. On VM1, add a route to Subnet B through Subnet A's gateway on the additional interface and send UDP to VM4's additional address, once from VM1's own address and once from an address outside Subnet A that the guest adds to the interface (spoofed source)
6. Give VM2 a SecurityGroup rule that allows egress to UDP 68 and run a DHCP server on its additional interface; renew VM1's lease. Repeat with DHCP snooping configured on the lab fabric for Subnet A

##### Expected Results

- Step 1: 8080 connects, 8081 does not
- Step 3: 8081 and 8082 connect without recreating a VM
- Step 4: the renewal succeeds with the SecurityGroup's rules unchanged: DHCP passes the baseline
- Step 5: the capture on VM4 shows the packet from VM1's own address and not the one with the spoofed source: the fabric routes from the segment only sources inside Subnet A
- Step 6 records the documented limit: without snooping VM2 can answer VM1's request; with snooping configured VM1 gets only the fabric's address. On a lab fabric without DHCP snooping the second part is recorded as not exercised

### R11: Live migration

#### TC-R11-01: Both interfaces survive a live migration

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5, IC-6 | high | automated |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane L (`test_05`). Lab gate 4.
- VM1 and VM2 of TC-R9-01; at least two VM-capable nodes. On a lab with one, record the case as not exercised, not as passed

##### Steps

1. Start a TCP stream from VM2 to VM1's additional address and one to VM1's primary address
2. Live-migrate VM1 (`virtctl migrate`) and wait until the VMI runs on another node
3. Read VM1's status and guest addresses; open new connections on both interfaces
4. On the source and destination nodes, read the EVPN type-2 route for VM1's additional MAC

##### Expected Results

- The migration completes; both interfaces keep their addresses; `compute_network_attachment_statuses` is unchanged
- New connections succeed on both interfaces within the module's reconnect timeout, and the SecurityGroup still blocks TCP 8081 if it is not allowed
- The MAC's route moved to the destination node's VTEP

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
2. In a fresh case, leave the namespace label and the baseline deny in place (no attachment delete) and run `delete_subnet`
3. Hold the network in deletion with a test finalizer and run `delete_subnet`; release it and run again
4. Run every delete task for resources whose create never ran
5. Give the Subnet's network foreign owner labels and run `delete_subnet`

##### Expected Results

- Step 1: `delete_subnet` removes the network and waits until it is gone, sets the policy's mapping `absent`, waits for `Available`, deletes the policy, then removes the `L2VNI` and waits until it is gone
- Step 2: the task removes the label, then the baseline, then proceeds as in step 1
- Step 3: the first run fails while the network exists and the policy and the `L2VNI` remain; the second completes
- Step 4: every task succeeds and changes nothing
- Step 5: the task fails and deletes nothing that it does not own

#### TC-R12-02: The primary-role manager's objects in the shared namespace are untouched

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-5 | high | automated |

##### Preconditions

- **Tier / owner:** Component integration / [DEV], lane K, with the `cudn_evpn` role's fixtures.
- A namespace `osac-vn-<primary VN ID>` created by `cudn_evpn` `create_virtual_network`, with `osac-baseline-deny` and one `osac-sg-<ID>` NetworkPolicy bound to VM1

##### Steps

1. Record the namespace's labels and annotations and both NetworkPolicies
2. Run `openperouter_evpn` `apply_network_attachment` for VM1 on an additional Subnet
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

- **Tier / owner:** E2E / [QE], lane L (`test_06`).
- The module's VMs, SecurityGroups, Subnets and additional-role VirtualNetworks

##### Steps

1. Delete Subnet A while a VM is attached
2. Delete the VMs and wait until their records and NetworkAttachments are gone
3. Delete the SecurityGroups and Subnets, then the VirtualNetworks
4. On the cluster, list the objects with the manager label `osac.openshift.io/k8s-manager=openperouter_evpn` in every namespace, and the tenant's primary namespace's labels
5. Read the Netris V-Nets of the deleted Subnets

##### Expected Results

- Step 1 is rejected with `FAILED_PRECONDITION`, naming the blocking workload; the VM is untouched
- After step 3 no `L2VNI`, bridge mapping policy, ClusterUserDefinedNetwork, MultiNetworkPolicy or rules ConfigMap of the module remains, and the tenant's namespace has no `subnet.osac.openshift.io/` label
- The V-Nets and their DHCP scopes are gone
- The tenant's default networking and its namespace still exist

### EVPN endpoint: the fabric peers with both endpoints of a node

#### TC-EVPN-01: OpenPERouter's endpoint carries the Subnet with route target `0:<VNI>` beside `cudn_evpn`'s endpoint

Traces to IC-6 and to lab gates 5 and 6; it adds no PRD requirement.

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-6 | high | manual |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane M and the [manual lab procedure](#manual-lab-procedure).
- Two VMs with additional interfaces on Subnet A, on two nodes; each node also runs VMs' primary networks through `cudn_evpn`

##### Steps

1. On each node, read the OpenPERouter BGP summary and the FRR-K8s BGP summary
2. In OpenPERouter, read the VNI table and the type-2 and type-3 routes for Subnet A's L2 VNI, with their route targets and next hops
3. On a leaf, read the same VNI's routes and the VTEP addresses they point to
4. Capture on the underlay interface of one node while VM1 pings VM2's additional address
5. Repeat step 4 for the primary interfaces of the same VMs

##### Expected Results

- Both endpoints of each node have established L2VPN EVPN sessions at the same time
- OpenPERouter exports and imports `0:<l2_vni>` for the Subnet; the leaf holds each VM's MAC behind the VTEP address of the node it runs on, from the OpenPERouter VTEP CIDR
- The capture shows VXLAN on UDP 4789 with Subnet A's L2 VNI between OpenPERouter VTEPs; the primary traffic uses `cudn_evpn`'s VTEPs and VNIs
- No VNI appears on both endpoints of a node

#### TC-EVPN-02: Subnet bridges, frame size, VTEP addresses, router status and scale on the lab

Traces to IC-2, IC-3 and IC-6, to lab gates 2 and 8 and to the items the design verifies in the lab besides the gates ([Provisional until lab-verified](design.md#provisional-until-lab-verified)); it adds no PRD requirement.

| Interface Change | Priority | Automation |
|-----------------|----------|------------|
| IC-2, IC-3, IC-6 | high | manual |

##### Preconditions

- **Tier / owner:** E2E / [QE], lane M and the [manual lab procedure](#manual-lab-procedure).
- The lab of TC-EVPN-01: VM1 and VM2 with additional interfaces on Subnet A, on two nodes

##### Steps

1. From VM1, ping VM2's additional address with 1472-byte payloads and the don't-fragment bit set (`ping -M do -s 1472`)
2. On each VM-capable node, read the address OpenPERouter took from `vtepCIDR` (`vtysh -c "show evpn"` in the router pod's `frr` container) and compare the nodes
3. Record the ports of Subnet A's bridge on one node (`ovs-vsctl list-ports br-hs-<VNI of A>`) and the node's `ovn-bridge-mappings`; delete Subnet A's NMState policy and let a re-run of `create_subnet` recreate it, and wait until it is `Available`; delete a second Subnet; record the ports and mappings again and repeat step 1
4. Read the conditions of Subnet A's ClusterUserDefinedNetwork while `create_subnet` runs for a new Subnet and after it succeeded
5. Create an `L2VNI` whose `vni` another `L2VNI` on the nodes uses (fixture object, not through OSAC); measure the time until every node's `RouterNodeConfigurationStatus` lists it in `status.failedResources`; delete it
6. For a new Subnet, compare when `create_subnet` finishes its wait with when the Subnet's VNI appears in OpenPERouter's `vtysh -c "show evpn vni"` on every node, and record which status field or object, if any, turns positive when a node applied the `L2VNI`
7. On one node, read `ovs-vsctl get bridge br-hs-<VNI of A> stp_enable`. Create a bridge mapping policy for a new VNI before its `L2VNI` (fixture objects), then the `L2VNI` and a Localnet network, and pass traffic between two VMs on it. Delete that `L2VNI` and list the node's bridges until `br-hs-<VNI>` is gone
8. Set `kubevirt.io/schedulable` to false on a node with a running VM on Subnet A, then back; separately, power off a VM-capable node and create a Subnet
9. Create additional-role Subnets in steps of 50 up to 500, or until a create exceeds its wait; at each step record the `create_subnet` and `delete_subnet` durations, the NMState enactment time per node, and repeat step 1

##### Expected Results

- Step 1 succeeds without fragmentation: 1500-byte frames pass the additional interface, the bridge, OpenPERouter and the fabric
- Step 2: every node has a distinct VTEP address inside `vtepCIDR`
- Step 3: the bridge keeps OpenPERouter's and OVN-Kubernetes' ports after NMState applies the policy again, the other Subnet's removal leaves Subnet A's mapping, and step 1 still succeeds
- Step 4: the conditions match the design's wait (`NetworkCreated` True, `NetworkAllocationSucceeded` not False) once the network is usable
- Step 5: the failure appears on every node well within the wait of `create_subnet` (30 polls, 10 seconds apart); the time is recorded
- Step 6 identifies the positive signal the design's wait uses; until one is identified, gate 2 stays open
- Step 7: STP is off; the mapping created first takes effect once the bridge exists; the bridge is removed from every node after the `L2VNI` delete, and the time is recorded
- Step 8: the behavior is recorded (whether the VM's additional interface keeps working, and whether `create_subnet` retries until the node is back); gate 2 passes only when it matches the design's Risks entry
- Step 9 gives the tested number of Subnets per cluster that the installation guide states; gate 8 passes once it is recorded

## Summary and gaps

| Priority | Cases |
|---|---:|
| critical | 8 |
| high | 16 |
| medium | 2 |
| low | 0 |
| Total | 26 |

Planned automation: 22 automated cases and 4 manual cases. Runtime execution for this revision: not run. All R1–R12 requirements map to planned cases; this is not a passing coverage claim.

Lane K proves the role's handling of the Kubernetes API with injected status; it does not run OVN-Kubernetes or OpenPERouter. Everything the design marks provisional is decided only by lane L and lane M on the lab: the Localnet uplink on the Subnet's bridge, the per-Subnet NMState mapping and its scale, policy on a network without IPAM, DHCP through the baseline, MAC mobility, the route targets, and two EVPN endpoints on one node. TC-R11-01 and the cross-node part of TC-R9-01 need two VM-capable nodes; on a smaller lab they are recorded as not exercised and their gates stay open. The address-level limit in TC-R10-03 step 5 is recorded behavior, not a pass condition beyond the two statements listed. Deployed evidence is owned by [QE] and the new [DEV] targets and assertions by the implementation tasks under [OSAC-6121](https://redhat.atlassian.net/browse/OSAC-6121).
