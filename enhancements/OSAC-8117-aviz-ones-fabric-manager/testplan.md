# Testplan — OSAC-8117

## Overview

- **Feature:** OSAC-8117 — Aviz ONES Fabric Manager
- **Total test cases:** 50: 47 for phase 1 (bare metal, external addresses
  and NAT) and 3 deferred to phase 2 (VMs)
- **Requirements covered:** 9 of 9 phase 1 requirements (R1–R3, R5–R10);
  R4 is phase 2
- **Anchors:** R1–R10 are the numbered requirements of the
  [PRD](prd.md#requirements).
- **Status:** following the [OSAC integration testing
  policy](https://github.com/osac-project/osac/blob/main/docs/INTEGRATION-TESTING.md),
  a case counts as Covered only when its test is in an OSAC repository and
  runs in OSAC CI.
  - **Covered:** the case's tests are in an OSAC repository, run in OSAC CI
    and pass. No case is Covered yet.
  - **Written:** the case's unit tests exist and pass, but are not upstream
    yet: they are in `osac-aap`, branch `ones-fabric-manager`, which becomes
    the role pull request. They become Covered when that pull request merges
    and they run in CI.
  - **Lab:** the case passes on the ONES lab Aviz provides, with the build
    and date named in the case. It becomes Covered once the suite runs in
    OSAC's lab rotation.
  - **Gap:** the behavior or its test is not written yet; the case says what
    lands it.
  - **Blocked:** the case cannot pass until a named dependency lands: an ONES
    capability ([design](design.md#ones-capabilities)) in the ONES
    development build, or an OSAC feature.
  - **Deferred:** the case belongs to phase 2 and is not counted for phase 1.
  - A case with rows in several tiers takes the status of its weakest row,
    in the order Blocked, Gap, Written, Lab, Covered.
- **Live runs:**
  - ONES live suite, ONES API v4.0 build on the Aviz virtual lab, 2026-11-22,
    18 of 18 passed. v4.5.0 calls the same ONES tenant APIs; the suite is
    rerun on v4.5.0 before Dev Preview and the build named here.
  - NAT through ONES, ONES build on the Aviz lab fabric `NATGW` with the Aviz
    Gateway on `Aviz-GW-R1.1-20261206`, 2026-12-04 and 2026-12-08.
  - Aviz gateway tests, Aviz Gateway `Aviz-GW-R1.1-20261206` called directly,
    2026-12-06, 22 of 22 passed (Aviz report, IDs T01–T22); through ONES 18 of
    23 (IDs N01–N23), the 5 others waiting on O7–O9.
- **Owners:** Unit cases are [DEV]; Live and E2E cases are [QE], run on the
  ONES lab that Aviz provides.

### Tiers

| Tier | Boundary | Real / fake | Command (working directory) |
|---|---|---|---|
| Unit (osac-aap) | Filters and the `aviz.ones` client | No ONES, no Ansible run | `uv run --group development pytest tests/unit/test_ones_contract.py` (`osac-aap/`) |
| Unit (playbook) | The real role through `playbook_osac_network_task.yml` in child Ansible processes | Stateful fake ONES `tests/unit/ones_fake.py` (ONES API, ONES FM and Aviz Gateway); no AAP, Kubernetes, switches or ONES | `uv run --group development pytest tests/unit/test_ones_playbook.py` (`osac-aap/`) |
| Live | The real role through the generic playbook, as AAP launches it, against a real ONES | Real ONES and Aviz Gateway, a Cumulus fabric (spines, compute, border and storage leaves), real servers; no AAP or operator | ONES live suite on the ONES lab |
| E2E | Deployed OSAC on the ONES lab | Real ONES development build, fabric, Aviz Gateway, AAP | Lab workflow; working directory N/A |

### Follow-up owners

| Dependency | Owner | Target |
|---|---|---|
| O3 address plan and Subnet record, O5 same CIDR in two ONES tenants | Aviz (ONES development build) | Dev Preview |
| O7 ONES tenant on the Aviz Gateway from creation, O8 pools and reservations, O9 per-address elastic IPs, O10 active lease read | Aviz (ONES development build) | Tech Preview |
| O11 single-port server assignment | Aviz | GA or later |
| O1 VM-hosting cluster nodes as EVPN VTEPs, O2 route targets `0:<VNI>`, O4 anycast gateway MAC (phase 2) | Aviz (ONES development build) | Phase 2 |
| `security_group_physical_noop` support and NetworkClass status | [OSAC-8126](https://redhat.atlassian.net/browse/OSAC-8126), OSAC networking | Before Tech Preview; release named by OSAC networking |
| BMaaS runs the contract attachment tasks | [OSAC-1437](https://redhat.atlassian.net/browse/OSAC-1437) | Before Tech Preview |
| Registration rendered by the installer; contract §4.1/§4.2 lists ONES | OSAC networking, with this feature | Dev Preview |
| Role in `aviz.ones`; Subnet address plan and record; one-Subnet check; DHCP range plan and capacity check; provisioning tenant required; `https` only; foreign ONES tenants left alone on every delete | ONES Fabric Manager implementation (this feature) | Dev Preview |
| ONES lab in OSAC's lab rotation | osac-test-infra, with Aviz | GA |

| ID | Scenario | Tier | Priority | Status |
|----|----------|------|----------|--------|
| TC-R1-01 | Documented registration and the role's task files | Unit (playbook) | high | Gap |
| TC-R1-02 | A bad setting is retryable and named | per row | high | Gap |
| TC-R1-03 | TLS and URL scheme settings | Unit (playbook) | high | Gap |
| TC-R1-04 | NetworkClass reports `security_group_physical_noop: true` | E2E | high | Blocked |
| TC-R2-01 | VirtualNetwork becomes an ONES tenant and returns its L3 VNI | per row | critical | Written |
| TC-R2-02 | Network type and VNI checks | Unit (osac-aap) | high | Written |
| TC-R2-03 | Two ONES tenants keep their servers apart | Live | critical | Lab |
| TC-R2-04 | Two VirtualNetworks with the same CIDR are isolated | Live | critical | Blocked |
| TC-R2-05 | VNIs stay fixed and are freed on delete | Live | high | Lab |
| TC-R3-01 | Subnet returns the ONES tenant's L2 VNI | Unit (playbook) | critical | Written |
| TC-R3-02 | Subnet sets the address plan, and a rerun restores it | per row | critical | Blocked |
| TC-R3-03 | One Subnet per VirtualNetwork, and its replacement | Unit (playbook) | high | Gap |
| TC-R3-04 | Subnet waits for its ONES tenant and refuses a foreign one | Unit (playbook) | high | Written |
| TC-R3-05 | DHCP pool plan | Unit (osac-aap) | high | Gap |
| TC-R4-01 | VM and bare metal on one Subnet reach each other | E2E | critical | Deferred |
| TC-R4-02 | Stand-in VM-hosting node reaches a GPU server over EVPN | Live | critical | Deferred |
| TC-R4-03 | One gateway MAC for VMs and bare metal | Live | high | Deferred |
| TC-R5-01 | Physical apply moves the server from the provisioning tenant | per row | critical | Written |
| TC-R5-02 | Physical apply rejections | per row | high | Gap |
| TC-R5-03 | Lease query returns the server's address | Unit (playbook) | critical | Written |
| TC-R5-04 | The lease lies in the Subnet's physical range | Live | critical | Blocked |
| TC-R5-05 | Delete returns the server to the provisioning tenant | per row | critical | Written |
| TC-R5-06 | Several servers in one ONES tenant, and a move between ONES tenants | Live | high | Lab |
| TC-R5-07 | BareMetalInstance on an ONES Subnet end to end | E2E | critical | Blocked |
| TC-R5-08 | The lease is reported only after the host has it | Live | critical | Blocked |
| TC-R5-09 | DHCP capacity check before the first write | Unit (playbook) | high | Gap |
| TC-R5-10 | The provisioning tenant is required, and release returns the server to it | Unit (playbook) | critical | Gap |
| TC-R5-11 | `interface.name` does not change what moves | Unit (playbook) | medium | Gap |
| TC-R6-01 | ONES tenants and servers that are not OSAC's are refused on create and apply | per row | critical | Written |
| TC-R6-02 | Deletes leave a foreign ONES tenant alone and succeed | Unit (playbook) | critical | Gap |
| TC-R6-03 | VirtualNetworks created together or with colliding names get separate ONES tenants | per row | critical | Gap |
| TC-R7-01 | VirtualNetwork delete with an attached server retries and completes | Unit (playbook) | high | Written |
| TC-R7-02 | Error classification and sanitized messages | per row | high | Written |
| TC-R7-03 | A job killed midway is completed by its rerun | Live | high | Lab |
| TC-R7-04 | A wait timeout is retryable and the rerun continues | Live | high | Lab |
| TC-R7-05 | Concurrent jobs on one ONES tenant | Live | medium | Lab |
| TC-R8-01 | SecurityGroup and overlay tasks send no write | per row | high | Written |
| TC-R8-02 | FabricDomain tasks fail as final | Unit (playbook) | high | Written |
| TC-R8-03 | Physical apply ignores `security_group_ids` | Unit (playbook) | medium | Gap |
| TC-R9-01 | Timing baseline and many ONES tenants | Live | medium | Lab |
| TC-R9-02 | `baremetal` conformance profile on the ONES lab | E2E | critical | Blocked |
| TC-R10-01 | ExternalIPPool becomes an ONES pool | Unit (playbook) | critical | Written |
| TC-R10-02 | ExternalIP reserves an address by its API ID | Unit (playbook) | critical | Written |
| TC-R10-03 | Attach adds an inbound-only elastic IP | Unit (playbook) | critical | Written |
| TC-R10-04 | Detach removes the elastic IP | Unit (playbook) | high | Written |
| TC-R10-05 | NATGateway sets the ONES tenant's source NAT | per row | critical | Written |
| TC-R10-06 | Foreign ONES tenants on the external address tasks | Unit (playbook) | high | Written |
| TC-R10-07 | An ONES FM without the routes | Unit (playbook) | high | Written |
| TC-R10-08 | External address traffic on the Aviz Gateway | Live | critical | Blocked |
| TC-R10-09 | Tenant onboarding with default networking | E2E | critical | Blocked |

## Test Cases

### R1: Installation from OSAC's release

#### TC-R1-01: Documented registration and the role's task files

**Steps:** 1. Render the registration ConfigMap with `global.networking.fabricManager: ones` → 2. List the task files of `aviz.ones.fabric_manager` in the vendored collection.
**Expected:** Step 1: immutable, labelled `osac.openshift.io/network-fabric-manager: "true"`, with `name: ones`, `ansible_role: aviz.ones.fabric_manager`, `capabilities: security_group_icmp,security_group_physical_noop`, and no `network_types` (phase 1); a NetworkClass with ONES as its Fabric Manager and no Kubernetes Manager. Step 2: a task file for every Fabric task of the contract. Proposed: `test_ones_playbook.py` `test_registration_and_task_files`, and an installer rendering test.

#### TC-R1-02: A bad setting is retryable and named (parameterized)

Every row: `osac_error.retryable: true`, a message starting "Missing or malformed setting in network-fulfillment-ig" that names the variable, no ONES request.

| Setting | Tier | Existing |
|---|---|---|
| `ONES_URL`, `ONES_FABRIC` or `ONES_PASSWORD` unset | Unit (playbook) | `test_missing_settings_are_retryable` |
| `ONES_URL` without a scheme; `ONES_WAIT_TIMEOUT` `0`; `ONES_FABRIC` with a space | Unit (osac-aap) | `test_settings_error` |
| `ONES_BM_PROVISIONING_TENANT` unset, on a physical apply and delete | Unit (playbook) | Gap (setting becomes required) |
| `ONES_GATEWAY` unset on `create_nat_gateway` and `delete_nat_gateway` (until O7) | Unit (playbook) | `test_nat_gateway_without_ones_gateway_setting_is_retryable` |
| Settings missing on a real job | Live | RS-09 |

#### TC-R1-03: TLS and URL scheme settings (parameterized)

| Input | Expected Result |
|---|---|
| `ONES_URL` or `ONES_FM_DIRECT_URL` `http://…`, no opt-in | retryable malformed setting naming it; no request |
| The same with `ONES_ALLOW_INSECURE_HTTP: "true"` | the task runs over `http` |
| `ONES_ALLOW_INSECURE_HTTP` `"yes"` or `"True "` | treated as unset |
| `ONES_VALIDATE_CERTS` unset or `"unexpected"` | TLS verification on, for both URLs |
| `ONES_VALIDATE_CERTS: "false"` | TLS verification off, for both URLs |
| `ONES_CA_PATH` to the fake ONES CA with verification on | the task succeeds over TLS on both URLs |

Gap: the scheme check and opt-in are a role follow-up.

#### TC-R1-04: NetworkClass reports `security_group_physical_noop: true`

**Steps:** 1. Install with `fabricManager: ones` → 2. Read the NetworkClass status.
**Expected:** The registration is accepted; the NetworkClass is READY and reports `security_group_physical_noop: true`. Blocked by OSAC-8126.

### R2: VirtualNetwork isolation

#### TC-R2-01: VirtualNetwork becomes an ONES tenant and returns its L3 VNI (parameterized)

| Case | Expected Result | Tier |
|---|---|---|
| Without network type (phase 1) | ONES tenant `osac<8 base32>` (candidate 0 of the ID) with marker `osac-vn:<id>`, no servers; result has `backend_id` (string) only | Unit (playbook) |
| Rerun | same result, no write | Unit (playbook) |
| With `network_type: evpn` (phase 2 path) | result also has `l3_vni` = the ONES tenant's `nsVniId` (integer) | Unit (playbook) |
| On a real ONES | the ONES tenant reaches `config_status` PASS | Live |

Existing: `test_create_virtual_network_creates_the_tenant_without_servers`, `test_create_virtual_network_rerun_writes_nothing`, `test_create_virtual_network_evpn_returns_the_vrf_vni`; live MT-01.

#### TC-R2-02: Network type and VNI checks (parameterized)

| Condition | Expected Result |
|---|---|
| `network_type: vlan` | final, "ONES supports network type evpn only" |
| `nsVniId` or `vlanVniId` missing | retryable |
| VNI 0, above 16777215, a bool, or not an integer | final |
| `l2_vni` equal to `l3_vni` | final |

Existing: `test_network_type_evpn_or_none`, `test_tenant_vnis`, `test_unknown_network_type_is_final`, `test_result_shape_and_unknown_keys`.

#### TC-R2-03: Two ONES tenants keep their servers apart

**Steps:** 1. Create two VirtualNetworks, each with one server → 2. Attach the server of the first to the second.
**Expected:** Each ONES tenant holds only its server; step 2 is final and leaves both unchanged and PASS. Existing: live MT-02, MT-03.

#### TC-R2-04: Two VirtualNetworks with the same CIDR are isolated

**Steps:** 1. Create two VirtualNetworks with the same CIDR, each with a bare-metal server, an ExternalIP and a NATGateway → 2. Ping and arping from each server to the other network's addresses → 3. Reach each server through its ExternalIP, and an outside host from each.
**Expected:** No reply across the networks; each server gets its lease from its own ONES tenant's pool; each network's inbound and outbound traffic uses its own addresses. Blocked by O5 (the Aviz Gateway half passes in Aviz's report).

#### TC-R2-05: VNIs stay fixed and are freed on delete

**Steps:** 1. Create a VirtualNetwork and read its VNIs → 2. Rerun the create → 3. Delete it and create new VirtualNetworks.
**Expected:** Step 2 returns the same VNIs; after step 3 ONES reuses the freed VLAN and VNIs, never two live ONES tenants with one VNI. Existing: live SC-03.

### R3: Subnet on the ONES tenant

#### TC-R3-01: Subnet returns the ONES tenant's L2 VNI (phase 2 path)

**Steps:** 1. Run `create_virtual_network`, then `create_subnet` with `network_type: evpn` → 2. Rerun `create_subnet`.
**Expected:** Both runs return `network_segment: {type: evpn, l2_vni: <vlanVniId>}`, exactly those keys, `l2_vni` an integer. Without a network type (phase 1) the result has no segment. Existing: `test_create_subnet_evpn_returns_the_vlan_vni`.

#### TC-R3-02: Subnet sets the address plan, and a rerun restores it (parameterized)

| Case | Expected Result | Tier |
|---|---|---|
| `create_subnet` for `10.0.1.0/24`, gateway `10.0.1.1`, physical range `10.0.1.192/26` | Get Tenant reports subnet `10.0.1.0/24`, gateway `10.0.1.1`, DHCP pool `10.0.1.192`–`10.0.1.254`, and `osac-subnet:<id>` in the description | Unit (playbook), Live |
| Plan changed in ONES, then rerun | one update restores the plan | Unit (playbook) |
| Plan differs and ONES refuses the change (servers attached) | final, names the Subnet CIDR | Unit (playbook) |

Blocked by O3. The anycast gateway MAC (O4) is checked in phase 2 (TC-R4-03).

#### TC-R3-03: One Subnet per VirtualNetwork, and its replacement

**Steps:** 1. Run `create_subnet` for Subnet A of a VirtualNetwork → 2. Run it for Subnet B of the same VirtualNetwork → 3. Rerun it for A → 4. Run `delete_subnet` for A → 5. Run `create_subnet` for B.
**Expected:** Step 2 is final, "ONES gives a VirtualNetwork one Subnet", no write; step 3 succeeds with the same result and no write; step 4 removes A's record; step 5 succeeds, records B and sets B's plan. Gap: the Subnet record needs O3 and the role change.

#### TC-R3-04: Subnet waits for its ONES tenant and refuses a foreign one

| Condition | Expected Result |
|---|---|
| ONES tenant not created yet | retryable, "the VirtualNetwork must be created first" |
| ONES tenant with the name but without the owner marker | final; no write |

Existing: `test_create_subnet_waits_for_the_tenant`, `test_create_subnet_refuses_a_foreign_tenant`.

#### TC-R3-05: DHCP pool plan (parameterized)

| Subnet | Expected plan |
|---|---|
| Gateway outside the physical range | pool over the physical range |
| Gateway inside the physical range | pool starts at the address after the gateway |
| Physical range ends the Subnet | pool ends one address before broadcast |
| Empty `physical_ipv4_cidrs` | no pool, no error |

### R4: VMs and bare metal on one Subnet (phase 2, deferred)

These cases run with the phase 2 design; they are kept here so the stand-in
node work already done is not lost.

#### TC-R4-01: VM and bare metal on one Subnet reach each other

**Steps:** 1. Create a VM and a BareMetalInstance on one ONES Subnet → 2. Ping and TCP connect each from the other → 3. Ping the gateway from both.
**Expected:** Replies and connections both ways; the gateway answers both. Needs O1, O2, O4 and OSAC-1437.

#### TC-R4-02: Stand-in VM-hosting node reaches a GPU server over EVPN

**Steps:** 1. Run the role's `create_virtual_network` and `create_subnet` with `network_type: evpn` against ONES and attach a GPU server → 2. Configure a Linux host on a compute leaf as a VM-hosting cluster node: FRR BGP EVPN and the VRF, bridge and VXLAN devices built from `cudn_evpn`'s plan for the same task input, with a network namespace as the VM → 3. Ping the GPU server from the namespace.
**Expected:** The EVPN sessions to both leaves are up; the host imports the ONES tenant's type-2 and type-5 routes with route targets `0:<l2_vni>` and `0:<l3_vni>`; the ping gets replies. Needs O1 and O2.

#### TC-R4-03: One gateway MAC for VMs and bare metal

**Steps:** 1. On the setup of TC-R4-02, read the gateway's ARP entry on the GPU server and in the namespace.
**Expected:** Both show `0a:58` followed by the gateway's four bytes. Needs O4.

### R5: Bare-metal addresses

#### TC-R5-01: Physical apply moves the server from the provisioning tenant (parameterized)

| Case | Expected Result | Tier |
|---|---|---|
| Server in the provisioning tenant | server leaves it and joins the VirtualNetwork's ONES tenant; it reaches PASS | Unit (playbook), Live |
| Rerun | no write | Unit (playbook) |

Existing: `test_physical_attachment_moves_the_host_from_provisioning`; live MT-07.

#### TC-R5-02: Physical apply rejections (parameterized)

| Condition | Expected Result | Existing |
|---|---|---|
| ONES tenant not created yet | retryable | `test_physical_attachment_waits_for_the_tenant`; live RS-12 |
| Server in another ONES tenant | final; no write | `test_physical_attachment_refuses_a_host_of_another_tenant`; live MT-03 |
| Server not in the ONES topology | final | `test_physical_attachment_of_an_unknown_host_is_final`; live RS-12 |
| Invalid attachment input | final | `test_invalid_attachment_input_is_final` |
| Empty `physical_ipv4_cidrs` | final, "no fabric address range for bare-metal DHCP"; no write | Gap |

Gap until the empty `physical_ipv4_cidrs` row has a passing test.

#### TC-R5-03: Lease query returns the server's address (parameterized)

| ONES state | Expected Result |
|---|---|
| Address for the server | `dhcp_lease: {ip_address: <address>, mac_address: <input MAC>}` |
| Address reported for another MAC | retryable |

Existing: `test_query_dhcp_lease_returns_the_ones_address`, `test_query_dhcp_lease_with_another_mac_is_retryable`. Until O10 this reads the ONES IPAM address (documented deviation); TC-R5-08 checks the active lease.

#### TC-R5-04: The lease lies in the Subnet's physical range

**Steps:** 1. Create a Subnet with a physical range → 2. Attach a server and query its lease → 3. Read the address on the server.
**Expected:** The lease and the server's address are the same address, inside `physical_ipv4_cidrs`. Blocked by O3.

#### TC-R5-05: Delete returns the server to the provisioning tenant (parameterized)

| Case | Expected Result | Tier |
|---|---|---|
| Full lifecycle: create, attach, lease, detach, delete | server back in the provisioning tenant; ONES tenant deleted | Unit (playbook) |
| Detach one of two servers; detach the last | the ONES tenant keeps the other server, then none, and stays PASS | Live |
| Detach a server that is already gone | success, no write | Unit (playbook) |

Existing: `test_full_lifecycle_returns_the_host_to_provisioning`; live MT-05, MT-06, MT-07.

#### TC-R5-06: Several servers in one ONES tenant, and a move between ONES tenants

**Steps:** 1. Attach two servers to one VirtualNetwork → 2. Detach one and attach it to a second VirtualNetwork.
**Expected:** Step 1: both servers in the ONES tenant, PASS. Step 2: the first ONES tenant keeps one server, the second holds the moved one, both PASS. Existing: live MT-01, MT-04.

#### TC-R5-07: BareMetalInstance on an ONES Subnet end to end

**Steps:** 1. Order a BareMetalInstance on an ONES Subnet → 2. Release it.
**Expected:** The instance shows its address from the Subnet's physical range and answers on it; after release the server is in the provisioning tenant and can provision again. Blocked by OSAC-1437 and O3.

#### TC-R5-08: The lease is reported only after the host has it

**Steps:** 1. Attach a server whose host has DHCP stopped on the moved port → 2. Run `query_dhcp_lease` → 3. Start DHCP on the host → 4. Run it again.
**Expected:** Step 2 is retryable (ONES IPAM may already hold an address, but Kea has no active lease for the MAC); step 4 returns the address Kea leased, with the input MAC, and it matches the host's address. Blocked by O10.

#### TC-R5-09: DHCP capacity check before the first write (parameterized)

| Condition | Expected Result |
|---|---|
| Physical range with free addresses | apply proceeds |
| Range full of attached servers, some without a confirmed lease | final, "the Subnet's bare-metal address range is full"; no write |
| Range full, rerun for a server already attached | success, reuses its address |

Gap: the check is a role follow-up.

#### TC-R5-10: The provisioning tenant is required, and release returns the server to it

**Steps:** 1. Run a physical apply and delete with `ONES_BM_PROVISIONING_TENANT` unset → 2. Set it and run the full lifecycle → 3. Make ONES fail the move back to the provisioning tenant during the delete.
**Expected:** Step 1 retryable, naming the setting, no write; step 2 ends with the server in the provisioning tenant; step 3 retryable, and the rerun completes once the server is back. Gap: the setting is optional in the role today.

#### TC-R5-11: `interface.name` does not change what moves

**Steps:** 1. Run the physical apply with `interface.name: data-0` → 2. Run it for the same server with another `interface.name`.
**Expected:** Same ONES requests and result; the whole server joins the ONES tenant (documented deviation until O11).

### R6: Ownership

#### TC-R6-01: ONES tenants and servers that are not OSAC's are refused on create and apply (parameterized)

| Object | Expected Result | Existing |
|---|---|---|
| All four candidate names held without the marker, on `create_virtual_network` | final; no write | `test_create_virtual_network_refuses_when_every_candidate_name_is_foreign`; live MT-08 (one name) |
| The same, on `create_subnet`, physical apply, `create_nat_gateway`, `attach_external_ip` | final; no write | `test_tenant_tasks_refuse_a_foreign_tenant` |
| Server in another ONES tenant | final; no write | `test_physical_attachment_refuses_a_host_of_another_tenant`; live MT-03 |

#### TC-R6-02: Deletes leave a foreign ONES tenant alone and succeed (parameterized)

| Task | Expected Result | Existing |
|---|---|---|
| `delete_nat_gateway`, `detach_external_ip` | success; no write; the foreign ONES tenant's NAT and elastic IPs kept | `test_tenant_deletes_leave_a_foreign_tenant_alone` |
| `delete_virtual_network` | success; foreign ONES tenant kept | Gap (`test_delete_virtual_network_never_deletes_a_foreign_tenant` expects final today) |
| `delete_subnet`, `delete_network_attachment` | success; no write | Gap |

#### TC-R6-03: VirtualNetworks created together or with colliding names get separate ONES tenants (parameterized)

ONES tenant names are at most 12 characters (`VRF` + name within Linux's 15),
built from SHA-256 of the full ID, with four candidates per VirtualNetwork
([design: Object naming](design.md#object-naming)).

| Case | Expected Result | Tier | Existing |
|---|---|---|---|
| 200 UUIDv7 IDs from the same millisecond | 200 different names; every candidate matches `osac[a-z2-7]{8}` and `VRF` + name is at most 15 characters | Unit (contract) | `test_ids_made_in_the_same_millisecond_get_different_names`, `test_names_fit_the_vrf_limit_and_keep_the_full_id_as_marker` |
| Candidate 0 held by another VirtualNetwork | create takes candidate 1; `create_subnet` and the delete find it; the other ONES tenant is never changed | Unit (playbook) | `test_create_virtual_network_takes_the_next_name_when_the_first_is_foreign` |
| Candidate 0 freed after our create | rerun finds our ONES tenant on candidate 1; no write, no second ONES tenant | Unit (playbook) | `test_a_freed_first_name_does_not_hide_our_tenant` |
| All four candidates held by others | create final; no write | Unit (playbook) | `test_create_virtual_network_refuses_when_every_candidate_name_is_foreign` |
| Two VirtualNetworks created in the same second on a real ONES | two ONES tenants, both `config_status` PASS, with VRFs `VRFosac…` on Cumulus and SONiC leaves | Live | Gap (also confirms ONES and the NOS accept base32 names) |

### R7: Failure visibility and recovery

#### TC-R7-01: VirtualNetwork delete with an attached server retries and completes

**Steps:** 1. Delete a VirtualNetwork whose ONES tenant holds a server → 2. Detach the server and rerun → 3. Delete again.
**Expected:** Step 1 retryable, ONES tenant kept; step 2 deletes it; step 3 succeeds with no write. Existing: `test_delete_virtual_network_with_attached_host_is_retryable`, `test_delete_virtual_network_deletes_ours_and_tolerates_absent`.

#### TC-R7-02: Error classification and sanitized messages (parameterized)

| Fault | Expected Result | Existing |
|---|---|---|
| ONES unreachable | retryable | `test_unreachable_ones_is_retryable`; live RS-01 |
| Wrong password | retryable; the password is not in the message | `test_wrong_password_is_retryable_and_not_echoed` |
| Token invalidated mid-job | the client logs in once more and the task succeeds | `test_expired_token_is_refreshed_by_login`, `test_client_relogs_once_on_401`; live RS-02 |
| ONES operation fails | retryable | `test_failed_operation_is_retryable` |
| ONES validation error (400) | final | `test_ones_validation_error_is_final` |
| HTML from the API gateway for an ONES FM route | error naming `ONES_FM_DIRECT_URL` | `test_gateway_html_for_a_direct_route_is_an_error` |
| ONES FM request in flight; Aviz Gateway not converged | retryable | `test_create_nat_gateway_request_in_flight_is_retryable`, `test_create_nat_gateway_not_converged_is_retryable` |
| ONES FM error classifiers (missing route, not on the Aviz Gateway, address held by another ONES tenant) | as the design's error classification | `test_client_classifiers` |

Every message carries the step name and no response body, token or password (`test_client_error_message_has_no_secrets`).

#### TC-R7-03: A job killed midway is completed by its rerun

**Steps:** 1. Kill the job during `create_virtual_network` → 2. Rerun → 3. Kill the job during the physical apply → 4. Rerun.
**Expected:** Each rerun finds the ONES tenant or the running ONES operation and ends with one ONES tenant and the server attached, PASS. Existing: live RS-03, RS-04.

#### TC-R7-04: A wait timeout is retryable and the rerun continues

**Steps:** 1. Run the physical apply with a short `ONES_WAIT_TIMEOUT` → 2. Rerun with the default.
**Expected:** Step 1 retryable with a timeout message; step 2 completes the same attachment. Existing: live RS-07; `test_client_wait_config_times_out_as_retryable`.

#### TC-R7-05: Concurrent jobs on one ONES tenant

**Steps:** 1. Start two physical applies for two servers on one ONES tenant at once.
**Expected:** Both end with their server in the ONES tenant; a 409 from ONES is retryable and its rerun succeeds. Existing: live RS-10.

### R8: Documented no-ops and unsupported tasks

#### TC-R8-01: SecurityGroup and overlay tasks send no write (parameterized)

**Steps:** 1. Run `create_security_group`, `delete_security_group`, and the overlay `apply_network_attachment` and `delete_network_attachment`.
**Expected:** Each succeeds with no ONES write. Existing: `test_no_op_tasks_touch_nothing`, `test_overlay_attachment_is_a_no_op`; live E2E-08.

#### TC-R8-02: FabricDomain tasks fail as final

**Steps:** 1. Run `create_fabric_domain` and `delete_fabric_domain`.
**Expected:** Each fails `retryable: false`, "The ONES fabric manager does not support <task>", with no ONES request. Existing: `test_unsupported_tasks_fail_as_final`.

#### TC-R8-03: Physical apply ignores `security_group_ids`

**Steps:** 1. Run the physical apply with `security_group_ids: [<id>]` → 2. Compare with a run with `[]`.
**Expected:** Same requests and result.

### R9: Scale and conformance

#### TC-R9-01: Timing baseline and many ONES tenants

**Steps:** 1. Time each task of one VirtualNetwork lifecycle with one server → 2. Create and delete many VirtualNetworks in sequence.
**Expected:** Every task ends within `ONES_WAIT_TIMEOUT`; on the virtual lab an ONES tenant create takes about 10 seconds and a server move about 50 seconds; every ONES tenant is deleted and no VLAN or VNI leaks. Existing: live SC-01, SC-02.

#### TC-R9-02: `baremetal` conformance profile on the ONES lab

**Steps:** 1. Run the contract conformance suite (§4.11) with ONES as the Fabric Manager and no Kubernetes Manager.
**Expected:** `baremetal` conformant, external address checks included (SSH through an ExternalIP, egress through a NATGateway), with only the blocked-port check skipped as the documented SecurityGroup no-op. Blocked by OSAC-8126, OSAC-1437, O3, O5 and O7–O9. The `vm` profile runs in phase 2.

### R10: External addresses and outbound access

#### TC-R10-01: ExternalIPPool becomes an ONES pool (parameterized)

| Case | Expected Result | Existing |
|---|---|---|
| `create_external_ip_pool` with one CIDR | ONES pool `osac-<pool ID>` with that CIDR | `test_create_external_ip_pool_creates_the_ones_pool` |
| Rerun | no write | same |
| A pool of that name with other CIDRs | final | `test_create_external_ip_pool_with_other_cidrs_is_final` |
| Not exactly one canonical CIDR | final; no request | `test_create_external_ip_pool_with_a_bad_cidr_is_final`, `test_external_plan_refuses_a_bad_pool` |
| `delete_external_ip_pool`, with reservations, then empty, then again | retryable, then deleted, then success with no write | `test_delete_external_ip_pool` |

#### TC-R10-02: ExternalIP reserves an address by its API ID (parameterized)

| Case | Expected Result | Existing |
|---|---|---|
| `create_external_ip` | reservation keyed by the ExternalIP ID; `external_ip.address` in the pool | `test_create_external_ip_reserves_an_address`, `test_result_external_ip` |
| Rerun | the same address | same |
| Full pool | final, "the pool is full" | `test_create_external_ip_in_a_full_pool_is_final` |
| Pool not created yet | retryable | `test_create_external_ip_before_its_pool_is_retryable` |
| ONES returns an address outside the pool, or its network or broadcast address | final | `test_create_external_ip_rejects_an_address_outside_the_pool` |
| `delete_external_ip`, then again | released, then success with no write | `test_delete_external_ip_releases_and_tolerates_absent` |

#### TC-R10-03: Attach adds an inbound-only elastic IP (parameterized)

| Case | Expected Result | Existing |
|---|---|---|
| Destination on a VirtualNetwork with a NATGateway | elastic IP external → attachment address, `inbound_only: true`; NAT pool kept | `test_attach_external_ip_adds_an_inbound_only_elastic_ip` |
| Destination on a VirtualNetwork with no NATGateway | internet access with an empty pool and only this elastic IP | `test_attach_external_ip_without_a_nat_gateway_creates_poolless_access` |
| Address already mapped to another host | final | `test_attach_external_ip_mapped_to_another_host_is_final` |
| Address held by another ONES tenant | final | `test_attach_external_ip_of_another_tenant_is_final` |
| Bad destination type or address | final | `test_attach_external_ip_with_a_bad_destination_is_final`, `test_external_plan_refuses_a_bad_attachment` |
| ONES tenant not on the Aviz Gateway yet (before O7) | retryable | `test_attach_external_ip_before_ones_puts_the_tenant_on_the_gateway_is_retryable` |

#### TC-R10-04: Detach removes the elastic IP (parameterized)

| Case | Expected Result | Existing |
|---|---|---|
| `detach_external_ip`, then again | removed, then success with no write | `test_detach_external_ip_removes_it_and_tolerates_absent` |
| Last elastic IP of an ONES tenant with no NATGateway | the internet access is removed | `test_detach_the_last_elastic_ip_of_a_tenant_without_nat` |
| Address mapped to another host | success; the other mapping kept | `test_detach_external_ip_mapped_to_another_host_leaves_it` |
| ONES tenant already deleted | success | `test_detach_external_ip_after_the_tenant_is_gone` |

#### TC-R10-05: NATGateway sets the ONES tenant's source NAT (parameterized)

| Case | Expected Result | Tier | Existing |
|---|---|---|---|
| `create_nat_gateway` | internet access enabled, pool = the NATGateway address, session limit and announce settings | Unit (playbook) | `test_create_nat_gateway_sets_the_nat_pool_of_the_tenant`, `test_create_nat_gateway_uses_the_session_and_announce_settings` |
| Rerun, with elastic IPs present | no change; elastic IPs kept | Unit (playbook) | `test_create_nat_gateway_keeps_the_elastic_ips_and_reruns` |
| VirtualNetwork with no server (after O7) | succeeds | Unit (playbook) | `test_create_nat_gateway_needs_no_server_once_ones_keeps_the_tenant_on_the_gateway` |
| Before O7, no server yet | retryable | Unit (playbook) | `test_create_nat_gateway_before_ones_puts_the_tenant_on_the_gateway_is_retryable` |
| Address another ONES tenant holds | final | Unit (playbook) | `test_create_nat_gateway_with_an_address_of_another_tenant_is_final` |
| Bad external address | final | Unit (playbook) | `test_create_nat_gateway_with_a_bad_external_ip_is_final` |
| `delete_nat_gateway` with and without elastic IPs, then again | pool removed and elastic IPs kept, or internet access removed; then success with no write | Unit (playbook) | `test_delete_nat_gateway_deletes_the_internet_access`, `test_delete_nat_gateway_keeps_the_elastic_ips`, `test_delete_nat_gateway_with_nothing_to_remove` |
| ONES FM build with only the older per-gateway route | the same through that route | Unit (playbook) | `test_legacy_fm_*` (6 tests) |
| On a real ONES (with a server attached) | the NAT address is announced as a /32 on the border leaf, and withdrawn on delete | Live | NAT through ONES, 2026-12-04, 2026-12-08 |

#### TC-R10-06: Foreign ONES tenants on the external address tasks

**Steps:** 1. Create an ONES tenant with the OSAC name and no marker, with internet access and an elastic IP → 2. Run `create_nat_gateway` and `attach_external_ip` → 3. Run `delete_nat_gateway` and `detach_external_ip`.
**Expected:** Step 2 final with no write; step 3 succeeds with no write and the foreign ONES tenant's NAT and elastic IP kept. Existing: `test_tenant_tasks_refuse_a_foreign_tenant`, `test_tenant_deletes_leave_a_foreign_tenant_alone`.

#### TC-R10-07: An ONES FM without the routes

**Steps:** 1. Run every external address create on an ONES FM that returns 404 for the pool, reservation and elastic IP routes → 2. Run the deletes.
**Expected:** Step 1 retryable, the message naming the missing ONES capability; step 2 succeeds (nothing can exist). Existing: `test_fm_without_the_routes_is_retryable`, `test_fm_without_the_routes_deletes_succeed`.

#### TC-R10-08: External address traffic on the Aviz Gateway

**Steps:** 1. Through the role on the ONES lab, create a pool, an ExternalIP, a NATGateway and an attachment for a server → 2. SSH to the server through the ExternalIP from outside → 3. From the server, ask an outside host for its source address → 4. From a server of another VirtualNetwork, connect to the ExternalIP → 5. Detach, delete everything.
**Expected:** Step 2 succeeds and the server sees the client's address; step 3 shows the NATGateway's address, not the ExternalIP's; step 4 succeeds (hairpin); after step 5 the /32s are withdrawn. The Aviz Gateway half passes in Aviz's report (T02, T07, hairpin). Blocked through ONES by O7–O9.

#### TC-R10-09: Tenant onboarding with default networking

**Steps:** 1. With a READY ExternalIPPool, create a Tenant → 2. Order a bare-metal server with the Tenant's defaults → 3. SSH to it through the default ExternalIP → 4. From the server, ask an outside host for its source address.
**Expected:** Step 1: the default VirtualNetwork, Subnet, ExternalIP and NATGateway become READY and the Tenant reaches `DefaultNetworkingReady=True` before any server exists; step 2 is accepted; step 3 succeeds; step 4 shows the NATGateway's address. Blocked by O3, O5, O7–O9 and OSAC-1437.

## Summary

| Status | Cases |
|---|---|
| Covered | 0 |
| Written | 19 |
| Lab | 7 |
| Gap | 12 |
| Blocked | 9 |
| Deferred (phase 2) | 3 |

| Priority (phase 1 cases) | Cases |
|---|---|
| critical | 22 |
| high | 21 |
| medium | 4 |
