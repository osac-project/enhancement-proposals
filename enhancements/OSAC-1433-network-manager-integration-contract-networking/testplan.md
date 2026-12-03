---
title: OSAC-1433 Network Manager Integration Contract Test Plan
last-updated: 2026-12-02
---

# Test Plan — OSAC-1433 Network Manager Integration Contract

> **AgentlessNet evidence boundary (OSAC-6752).** The under-review
> [osac#2170 head `54272aa80e6a56ff1d77b2ee8cf4749267f98cbe`](https://github.com/osac-project/osac/tree/54272aa80e6a56ff1d77b2ee8cf4749267f98cbe)
> includes local generic-playbook fixtures for AgentlessNet in
> `osac-aap/tests/integration/targets/agentless_net_contract/tasks/baseline.yml`.
> Those fixtures substitute provider commands and are not a deployed
> conformance report. No implementation tests were run for this documentation
> revision. The shared cases below remain provider-neutral acceptance goals;
> neither task registration nor typed-output fixtures prove packet delivery,
> VM/CaaS integration or SecurityGroup enforcement. See the
> [AgentlessNet testplan](/enhancements/OSAC-3664-agentless-vlan-fabric-manager/testplan.md#implementation-evidence-and-validation-boundaries)
> for source-level evidence and unsupported paths. No requirement or case ID
> is removed or relaxed for other managers.

## Contents

- [Overview](#overview)
  - [Test layers](#test-layers)
  - [Requirements traceability](#requirements-traceability)
- [Conformance suite](#conformance-suite)
  - [Task tests](#task-tests)
  - [Profiles](#profiles)
  - [Profile setup](#profile-setup)
  - [Follow-up: network behavior tests](#follow-up-network-behavior-tests)
- [Test Cases](#test-cases)
  - [Test fixtures](#test-fixtures)
  - [Manager registration and fixed task set](#manager-registration-and-fixed-task-set)
    - [TC-REG-01: Reject invalid registration and NetworkClass selections](#tc-reg-01-reject-invalid-registration-and-networkclass-selections)
    - [TC-CAP-01: Derive SecurityGroup capabilities and check capability tokens](#tc-cap-01-derive-securitygroup-capabilities-and-check-capability-tokens)
    - [TC-CAP-02: Record SecurityGroup capabilities in NetworkClass status](#tc-cap-02-record-securitygroup-capabilities-in-networkclass-status)
    - [TC-CAP-03: Reject ICMP rules at the SecurityGroup API](#tc-cap-03-reject-icmp-rules-at-the-securitygroup-api)
    - [TC-INVOKE-01: Run every fixed manager task through the generic playbook](#tc-invoke-01-run-every-fixed-manager-task-through-the-generic-playbook)
    - [TC-CONTRACT-02: Exercise task envelope fixtures](#tc-contract-02-exercise-task-envelope-fixtures)
    - [TC-FR2-01: Manually review manager requirements](#tc-fr2-01-manually-review-manager-requirements)
    - [TC-SETTINGS-01: Provide manager settings and credentials through the networking instance group](#tc-settings-01-provide-manager-settings-and-credentials-through-the-networking-instance-group)
    - [TC-SNAPSHOT-01: Send only the listed snapshot fields](#tc-snapshot-01-send-only-the-listed-snapshot-fields)
    - [TC-MANAGER-DELETE-01: Delete with the manager names recorded at create](#tc-manager-delete-01-delete-with-the-manager-names-recorded-at-create)
  - [VM attachment result and VM creation](#vm-attachment-result-and-vm-creation)
    - [TC-DESC-01: Return a valid `vm_attachment` from OSAC's Kubernetes Manager](#tc-desc-01-return-a-valid-vm_attachment-from-osacs-kubernetes-manager)
    - [TC-DESC-02: Build the VM network fields for Linux and Windows VMs](#tc-desc-02-build-the-vm-network-fields-for-linux-and-windows-vms)
    - [TC-DESC-03: Reject malformed `vm_attachment` results](#tc-desc-03-reject-malformed-vm_attachment-results)
    - [TC-VM-02: Create the VM after the attachment is ready](#tc-vm-02-create-the-vm-after-the-attachment-is-ready)
    - [TC-VM-04: Order the attachments of a VM with additional interfaces](#tc-vm-04-order-the-attachments-of-a-vm-with-additional-interfaces)
    - [TC-READY-01: Report readiness after both managers for a VM](#tc-ready-01-report-readiness-after-both-managers-for-a-vm)
    - [TC-POLICY-01: Select policy with the ComputeInstance API ID label](#tc-policy-01-select-policy-with-the-computeinstance-api-id-label)
    - [TC-VM-DELETE-01: Delete the VM before attachment policy cleanup](#tc-vm-delete-01-delete-the-vm-before-attachment-policy-cleanup)
  - [Network segment and results](#network-segment-and-results)
    - [TC-SEGMENT-02: Validate, store, and pass the network segment](#tc-segment-02-validate-store-and-pass-the-network-segment)
    - [TC-FR6-01: Validate typed outputs and task errors](#tc-fr6-01-validate-typed-outputs-and-task-errors)
    - [TC-FR6-02: Accept east-west FabricDomain results](#tc-fr6-02-accept-east-west-fabricdomain-results)
  - [Retries and concurrency](#retries-and-concurrency)
    - [TC-RETRY-03: Retry idempotently and serialize opposite actions](#tc-retry-03-retry-idempotently-and-serialize-opposite-actions)
    - [TC-CONCURRENCY-02: Serialize Subnet tasks per VirtualNetwork](#tc-concurrency-02-serialize-subnet-tasks-per-virtualnetwork)
    - [TC-CONCURRENCY-03: Serialize physical attachment tasks per Fabric Manager](#tc-concurrency-03-serialize-physical-attachment-tasks-per-fabric-manager)
  - [Addressing and lifecycle rules](#addressing-and-lifecycle-rules)
    - [TC-IPAM-01: Compute, record, and honor the Subnet address layout](#tc-ipam-01-compute-record-and-honor-the-subnet-address-layout)
    - [TC-IPAM-02: Handle empty ranges](#tc-ipam-02-handle-empty-ranges)
    - [TC-IPAM-03: Count physical attachments waiting for DHCP capacity](#tc-ipam-03-count-physical-attachments-waiting-for-dhcp-capacity)
    - [TC-IPAM-04: Fold the overlay and LB VIP shares into the fabric range for Fabric DHCP](#tc-ipam-04-fold-the-overlay-and-lb-vip-shares-into-the-fabric-range-for-fabric-dhcp)
    - [TC-IPAM-05: Lay out a static Subnet with an empty fabric range](#tc-ipam-05-lay-out-a-static-subnet-with-an-empty-fabric-range)
    - [TC-RULES-01: Verify the remaining contract rules](#tc-rules-01-verify-the-remaining-contract-rules)
    - [TC-WORKLOAD-01: Exercise bare-metal and Cluster workload flows](#tc-workload-01-exercise-bare-metal-and-cluster-workload-flows)
  - [Suite self-test](#suite-self-test)
    - [TC-CONFORMANCE-01: Report suite outcomes](#tc-conformance-01-report-suite-outcomes)
    - [TC-CONFORMANCE-02: Select `vm_additional` with and without `vm_dhcp`](#tc-conformance-02-select-vm_additional-with-and-without-vm_dhcp)
  - [Edge-case tests (later)](#edge-case-tests-later)
    - [TC-RETRY-02: Treat a lost AAP job as failed and never launch a job twice](#tc-retry-02-treat-a-lost-aap-job-as-failed-and-never-launch-a-job-twice)
    - [TC-EDGE-01: Resolve registrations across operator restarts](#tc-edge-01-resolve-registrations-across-operator-restarts)
    - [TC-EDGE-02: Accept segments under races and restarts](#tc-edge-02-accept-segments-under-races-and-restarts)
    - [TC-EDGE-03: Claim the `cudn_evpn` hub network after the owner's delete](#tc-edge-03-claim-the-cudn_evpn-hub-network-after-the-owners-delete)

## Overview

- **Feature:** OSAC-1433 Network Manager Integration Contract
- **Requirements covered:** FR-1 through FR-15

The [conformance suite](#conformance-suite) is what a provider runs against its Fabric Manager ([contract §4.11](design.md#411-conformance-tests)). The [test cases](#test-cases) are OSAC implementation tests, which OSAC runs, mostly with its mock and no-op managers and its own Kubernetes Managers; they are not part of the provider suite. A skipped required test is never a pass. The standalone profile in §4.14 has no provider Fabric Manager and is outside this suite; OSAC-7436 owns its installed-profile tests.

### Test layers

| Layer | Purpose |
|---|---|
| Task tests | Follow-up. Provider suite: every Fabric task in the manager's EE image with generated inputs, without OSAC ([contract §4.11](design.md#411-conformance-tests)). The core image runs no task test yet. |
| Profiles | Follow-up. Provider suite: the `baremetal`, `vm`, `vm_additional`, and `cluster` scenarios of the services the lab's selectors cover, run through OSAC's APIs in a test Tenant of a shared lab. The core image runs no profile test and creates no test Tenant yet. |
| OSAC implementation tests | OSAC's own tests of registration, task selection, input capture, result validation, retries, and workload sequencing, mostly with the mock and no-op managers. |

TC-FR2-01 is a manual review. TC-CONFORMANCE-01 and TC-CONFORMANCE-02 are OSAC's self-tests of the suite. [Edge-case tests](#edge-case-tests-later) check the proposed handling of [contract edge cases](design.md#edge-cases-that-need-handling) and run once those rules are implemented. Network-behavior tests are a [follow-up](#follow-up-network-behavior-tests). Non-goals: [PRD](prd.md#22-non-goals).

### Requirements traceability

| Requirement | Test cases |
|---|---|
| FR-1 | TC-INVOKE-01, TC-CONTRACT-01, TC-PLAN-01, TC-VM-01, TC-BM-01, TC-CLUSTER-01 |
| FR-2 | TC-FR2-01, TC-CONTRACT-01, TC-CONTRACT-02, TC-SNAPSHOT-01 |
| FR-3 | TC-VM-01, TC-VM-02, TC-VM-03, TC-VM-05, TC-BM-01, TC-CLUSTER-01, TC-WORKLOAD-01 |
| FR-4 | TC-REG-01, TC-CAP-01, TC-CAP-02, TC-INVOKE-01 |
| FR-5 | TC-SEGMENT-01, TC-SEGMENT-02, TC-VM-01, TC-EDGE-02 |
| FR-6 | TC-FR6-01, TC-CONTRACT-02, TC-DESC-01, TC-DESC-03, TC-RESULT-01, TC-FR6-02, TC-VM-04 |
| FR-7 | TC-REG-01, TC-CAP-02, TC-EDGE-01 |
| FR-8 | TC-SETTINGS-01, TC-SNAPSHOT-01 |
| FR-9 | TC-CONFORMANCE-01, TC-VM-01, TC-VM-03, TC-VM-05, TC-SG-01, TC-BM-01, TC-CLUSTER-01 |
| FR-10 | TC-RETRY-01, TC-RETRY-03, TC-DELETE-01, TC-DELETE-02, TC-CONCURRENCY-01, TC-CONCURRENCY-02, TC-CONCURRENCY-03, TC-VM-04, TC-VM-DELETE-01, TC-MANAGER-DELETE-01, TC-RULES-01, TC-RETRY-02, TC-EDGE-03 |
| FR-11 | TC-CONFORMANCE-01, TC-CONFORMANCE-02 |
| FR-12 | TC-IPAM-01, TC-IPAM-02, TC-IPAM-03, TC-IPAM-04, TC-IPAM-05, TC-CONTRACT-01, TC-PLAN-01, TC-VMDHCP-01, TC-VMSTATIC-01, TC-VM-05, TC-VM-01, TC-VM-03, TC-BM-01, TC-EXHAUST-01 |
| FR-13 | TC-POLICY-01, TC-SG-01, TC-SG-02, TC-REJECT-01, TC-CAP-03, TC-READY-01, TC-RULES-01 |
| FR-14 | TC-DESC-02, TC-VM-02, TC-VM-04, TC-READY-01 |
| FR-15 | TC-VMDHCP-01, TC-VMSTATIC-01, TC-VM-03, TC-VM-05, TC-REG-01, TC-CAP-01, TC-CAP-02, TC-IPAM-04, TC-IPAM-05, TC-VM-04, TC-DESC-01, TC-DESC-02, TC-DESC-03, TC-CONFORMANCE-01, TC-CONFORMANCE-02 |

## Conformance suite

These are the networking tests of the [OSAC conformance suite](/enhancements/OSAC-7068-conformance-suite/design.md) (one image per OSAC release, `ghcr.io/osac-project/osac-conformance:<OSAC release>`), run against a Fabric Manager. The suite defines the run, the common configuration, the test Tenant and cleanup, and the report; [contract §4.11](design.md#411-conformance-tests) defines what networking adds: its configuration section, the profiles, and its report entry. Every networking task test and profile test is `blocking`, so a required profile always has blocking tests. The core image that ships first runs none of these cases, and creates no test Tenant; [contract §4.11](design.md#411-conformance-tests) states the core scope and marks the rest as follow-up work.

### Task tests

[Contract §4.11](design.md#411-conformance-tests) defines how a task test runs, its address plans, and which selector covers each run (host, overlay attachment, static VM, VM DHCP, FabricDomain).

| Case ID | Title | Runs when | What it does | Pass condition | Contract section |
|---|---|---|---|---|---|
| TC-CONTRACT-01 | succeeds with valid input and returns exactly its typed output | Always; host, overlay attachment, static VM, VM DHCP, and FabricDomain runs as §4.11 selects them. The ComputeInstance lease run is only in TC-VMDHCP-01, because no guest gives it a lease to return. | Runs each task with valid generated input and fresh API IDs; a documented no-op passes. | The task succeeds. `osac_result` has exactly the task's typed outputs, each passing its §4.10 acceptance rule (`dhcp_lease`: a lease the host obtained after its port moved; `backend_id`: a string). Every object that appeared in `taskTests.namespace` during the job carries both owner labels (the suite lists the namespace before and after each job). | §4.3, §4.6, §4.8, §4.10 |
| TC-RETRY-01 | returns the same result when run again with the same input | As TC-CONTRACT-01. | Runs every create, apply, attach, and `query_dhcp_lease` task again with the same input. | It succeeds with the same result. | §4.7 (Idempotency) |
| TC-DELETE-01 | succeeds twice after its create and once for an API ID never created | As TC-CONTRACT-01. | Runs each delete and detach twice after its create, and once for an API ID that was never created. | Every run succeeds. | §4.6, §4.7 (Idempotency) |
| TC-DELETE-02 | leaves nothing behind when it runs after a killed create | As TC-CONTRACT-01. | For each create, apply, and attach task, three times on new API IDs: starts it, kills the job (as an AAP cancel does) at 25 %, 50 %, and 75 % of the time the same task took in TC-CONTRACT-01, measured from the start of its first task, runs the matching delete or detach at once, and logs `job ended before the kill` when it did. After the three deletes it waits 5 minutes once for any late backend write. | The delete succeeds, and afterwards nothing remains for the API ID: no hub object carries its owner ID, and after a `create_external_ip` killed on a /32 pool, a `create_external_ip` with a new API ID gets the pool's address. | §4.7 (Cancel on delete, Ownership) |
| TC-REJECT-01 | enforces SecurityGroup rules exactly or rejects them as final | Always; the `icmp` group only when the registration declares `security_group_icmp`. | Runs `create_security_group` with rules of each protocol (`tcp`, `udp`, `all`, and `icmp` when declared), one group per protocol, and one group with 1,000 `tcp` ingress rules of distinct ports (capacity). | Each create succeeds (also as a documented no-op), or fails with `osac_error` and `retryable: false` (a rule the backend cannot enforce exactly, or a rule set it cannot hold). The `icmp` create must succeed, because the manager declared it. After a failure, the delete succeeds and no hub object with the group's owner ID remains. | §4.10 (SecurityGroup) |
| TC-SG-02 | reruns SecurityGroup rules and selects attachment groups by SecurityGroup ID | Always; the overlay apply and its delete only when VMaaS is enabled; the physical apply and its delete are host runs. | Runs `create_security_group`, then again with other rules (an enforceable change, then one with a rule or rule set TC-REJECT-01 found unenforceable or too large, if any); runs the overlay `apply_network_attachment` (with an `interface.ipv4_address` from the overlay range) and the physical one, each with that group's ID in `security_group_ids`, their deletes, and then `delete_security_group`. | The create and enforceable re-run succeed, including when the manager documents a no-op; the unenforceable or too large re-run fails with `retryable: false`. Each apply succeeds and receives the selected group ID. An enforcing manager binds it; a manager using an allowed no-op does not filter traffic and does not claim a bind was applied. Every delete succeeds, including a no-op. | §4.10 (SecurityGroup, attachments) |
| TC-EXHAUST-01 | fails as final when an ExternalIPPool is full | Always. | Runs `create_external_ip` on a /31 pool until no address is free, then once more. | The extra call fails with `osac_error` and `retryable: false`; the suite logs the message for review and does not check its wording. | §4.10 |
| TC-SEGMENT-01 | returns a valid and stable L3 VNI and network segment | Always; the `network_type` runs for each declared network type; the runs without `network_type` only when the lab NetworkClass has no Kubernetes Manager. | Runs `create_virtual_network` with each declared network type as `network_type` for two VirtualNetworks, then `create_subnet` with that `network_type` for two Subnets in one VirtualNetwork and one in the second, each with its VirtualNetwork's returned `l3_vni` as `virtual_network.status.l3Vni`; and again without `network_type` (see Runs when). Reruns each create. | With `network_type`, `create_virtual_network` returns `l3_vni`, a YAML/JSON integer (not a string) from 1 to 16777215, and at most the optional `backend_id` besides; `create_subnet` returns exactly `network_segment: {type, l2_vni}`, with `type` equal to the input and `l2_vni` such an integer, and no `l3_vni`. Each rerun returns the same values. The two `l3_vni` and the three `l2_vni` are five different VNIs. Without `network_type`, no `l3_vni` and no `network_segment`. | §4.9 |
| TC-PLAN-01 | accepts both address plans, including empty ranges | Always; the runs without `network_type` only when the lab NetworkClass has no Kubernetes Manager. | Runs `create_subnet`, a rerun, and `delete_subnet` on Subnets laid out from two plans each (overlay/fabric/lbVip): with each declared network type 0.75/0.25/0 and 1/0/0, without `network_type` 0/0.75/0.25 and 0/1/0. | Every run succeeds, also with `[]` for `physical_ipv4_cidrs` or `lb_vip_ipv4_cidrs`, and the rerun returns the same result. | §4.8, §4.10 |
| TC-VMDHCP-01 | serves a VM interface's address from the fabric range by MAC | Profile `vm_additional` (selector `vmaas_additional`), only when the registration declares `vm_dhcp`. | With each declared network type, runs `create_subnet` on a /26 Subnet under the 0.75/0.25/0 plan with `vm_services: {gateway: fabric, dhcp: fabric, default_route: false}` and the folded layout (`overlay_ipv4_cidrs: []`, `physical_ipv4_cidrs` the whole Subnet), and reruns it. Runs the overlay `apply_network_attachment` with `interface.name` and `interface.mac_address` for new ComputeInstance targets with distinct MACs until one fails, at most 62 times: the range has 61 addresses besides the network, broadcast, and gateway addresses, and the provider may use some of them itself. Reruns the first apply, then the failed one. Runs `query_dhcp_lease` for the first target. Deletes one attachment and reruns the failed apply, then deletes everything. | `create_subnet` and its rerun succeed and return the same `network_segment`. At least the first apply succeeds, and by the 62nd one fails with `osac_error` and `retryable: false` and changes nothing. The rerun of the first apply succeeds and the rerun of the failed one fails again, so a re-run keeps its address and takes no other. No guest holds the MAC, so `query_dhcp_lease` fails with `retryable: true` and a message that says no lease exists, and changes nothing. After one delete the failed apply succeeds, so the delete released the address. Every delete succeeds, twice. | §4.8, §4.9, §4.10 (Fabric `create_subnet`, overlay attachment, `query_dhcp_lease`) |
| TC-VMSTATIC-01 | carries a VM interface with an address the tenant set, without DHCP | Profile `vm_additional` (selector `vmaas_additional`). | With each declared network type, runs `create_subnet` on a /26 Subnet with `vm_services: {gateway: fabric, dhcp: none, default_route: false}` and the static layout (`overlay_ipv4_cidrs` the whole Subnet, `physical_ipv4_cidrs: []`), and reruns it. Runs the overlay `apply_network_attachment` with `interface.name`, `interface.mac_address`, and `interface.ipv4_address` for 61 new ComputeInstance targets with distinct MACs, one for each of the Subnet's 61 host addresses after the gateway, so every address is used and no fabric range limits them; reruns the first apply; deletes every attachment twice, then the Subnet. | `create_subnet` and its rerun succeed and return the same `network_segment`; no DHCP scope exists on the segment. Every apply succeeds, so the manager runs no capacity check, and the rerun succeeds and changes nothing. Every delete succeeds, twice. | §4.8, §4.9, §4.10 (Fabric `create_subnet`, overlay attachment, `dhcp: none`) |
| TC-CONCURRENCY-01 | runs parallel jobs on distinct resources with distinct results | Always. | Starts two jobs on distinct resources at once: two `create_external_ip` in one pool, and, with each declared network type, two `create_subnet` in different VirtualNetworks. | Each job succeeds, at once or when the suite reruns it after a failure with `retryable: true` (at most 3 reruns); the two ExternalIP addresses differ; the two Subnets share no VNI. | §4.7 (Concurrency) |
| TC-RESULT-01 | returns only contract-shaped results and errors, with no secret | Always. | Checks every result and error of the run. | No `osac_result` key outside the task's typed outputs; no `osac_result` from a task without one; every `osac_error` is exactly `{message, retryable}`, with a non-empty string and a boolean. No value of the Secret `network-fulfillment-ig` appears in any result, error, or job output. One extra run of `create_virtual_network` with none of the manager's settings set fails with `retryable: true`. | §4.3, §4.6 |

### Profiles

Each case runs as described in [Profile setup](#profile-setup).

| Case ID | Title | Profile | What it does | Pass condition | Contract section |
|---|---|---|---|---|---|
| TC-BM-01 | a bare-metal instance gets a fabric address, SSH, and egress; blocked-port check follows the declared manager behavior | `baremetal` | Creates a bare-metal instance ([BMaaS](/enhancements/OSAC-1437-bmaas-networking/design.md)) with an ExternalIP from the suite's pool, then deletes it. The instance listens with `nc -l` on TCP 8080, which its SecurityGroup does not allow. | Ready within `bareMetalReady`, with the port move done: the lease is found and `NETWORK_READY` is True. Address in `physical_ipv4_cidrs`. The runner reaches it with SSH through its ExternalIP and `curl -sS <egressURL>` run there succeeds through the NATGateway. If `NetworkClass.status.security_group_physical_noop` is false, TCP 8080 does not connect. If it is true, only this blocked-port subcheck is reported `skip`; the task, address, SSH, egress, and cleanup checks still run and pass. | §4.8, §4.10 (physical attachment, `query_dhcp_lease`) |
| TC-VM-01 | two VMs on one Subnet are reachable through their ExternalIPs and reach the outside | `vm` | Creates two VMs on one Subnet ([VMaaS](/enhancements/OSAC-1435-vmaas-networking/design.md)), each with an ExternalIP from the suite's pool, then deletes them. Egress and inbound traffic cross the OVN-Kubernetes VM gateway and the Fabric's IP-VRF, so this also proves the hub extension (§4.9). | Ready within `vmReady`. Addresses in `overlay_ipv4_cidrs`. The runner reaches each VM with SSH through its ExternalIP, and `curl -sS <egressURL>` run there succeeds through the NATGateway. Cleanup as in TC-BM-01. | §4.8, §4.9, §4.10 |
| TC-SG-01 | a SecurityGroup allows and blocks ports between two VMs, and a rule update swaps them | `vm` | Creates two fresh VMs on one Subnet in the test Tenant, itself or through the shared VM fixture, with fresh IDs and different SecurityGroups; it never requires TC-VM-01 to have run. Runs `nc -l` on an allowed and a blocked port in one VM, connects from the other, then updates the listening VM's group rules to allow only the blocked port. Each manager enforces VM SecurityGroups, or documents its Fabric part as a no-op. Deletes its fixtures afterward. | The case passes when selected alone, without running TC-VM-01. The allowed port connects; the blocked port does not. After the Update, the suite waits until the SecurityGroup's `Ready` reason went to `Updating` and back to `Succeeded` (its `create_security_group` re-run done on both managers, with no attachment task); then the two ports swap. Cleanup follows Profile setup below. | §4.10 (SecurityGroup) |
| TC-VM-03 | a VM's additional interface gets a fabric address with no default route, follows its SecurityGroup, has spoofed sources dropped by the Fabric, and survives live migration | `vm_additional` (selector `vmaas_additional`), only when the registration declares `vm_dhcp` | Creates two fresh VMs ([VMaaS](/enhancements/OSAC-1435-vmaas-networking/design.md)), each with its primary interface on the profile's Subnet and one additional interface on a DHCP Subnet of an additional-role VirtualNetwork, with an ExternalIP on the primary interface, then deletes them. The listener VM's additional-interface SecurityGroup allows one TCP port from the Subnet CIDR and not a second one; it runs `nc -l` on both ports on the additional interface's address. The listener VM also has a second additional interface on the second additional Subnet, whose SecurityGroup allows UDP 5000 from anywhere, and captures UDP 5000 on it; the other VM's additional-interface SecurityGroup allows egress `all` to anywhere. Through SSH, the suite adds in the other VM a route to the second Subnet through the first Subnet's `gateway_ipv4` and sends from its additional interface one UDP 5000 packet to the listener's second address with the interface's own source address, and one with a spoofed source address outside both additional Subnets. The suite live-migrates the listener VM and repeats the checks. | Ready within `vmReady`. Each additional interface's address in the VM's status is in its Subnet's `physical_ipv4_cidrs`, equals the address the guest holds on that interface and the NetworkAttachment's recorded lease, and is not the network, broadcast, or gateway address. The guest's only default route is through the primary interface, and `curl -sS <egressURL>` still succeeds through it. From the other VM's additional interface, the allowed port connects and the other port does not. The listener captures the packet with the own source address, so the Fabric routes between the Subnets, and not the one with the spoofed source: it is not routed beyond the first Subnet. After the live migration both interfaces keep their addresses, SSH through the ExternalIP works, and the allowed and blocked ports behave as before. Cleanup as in TC-BM-01; afterwards the additional Subnets and VirtualNetwork delete cleanly. | §4.8, §4.9, §4.10 (overlay attachment, `query_dhcp_lease`) |
| TC-VM-05 | a VM's additional interface on a static Subnet has the address the tenant set, reaches a host behind its host route, follows its SecurityGroup, and survives live migration | `vm_additional` (selector `vmaas_additional`) | Creates two fresh VMs, each with its primary interface on the profile's Subnet and one additional interface with an address the suite sets: the sender's on the first static Subnet, the listener's on the second; each static Subnet's route list holds the other's CIDR. Each VM has an ExternalIP on its primary interface. The listener's additional-interface SecurityGroup allows one TCP port and UDP 5000 from the first static Subnet's CIDR and not a second TCP port; the sender's allows egress `all` to anywhere. The listener runs `nc -l` on both TCP ports and captures UDP 5000 on its additional interface; the sender connects to both ports and sends one UDP 5000 packet to the listener's address, each through its host route. The suite live-migrates the listener VM and repeats the checks, then deletes the VMs. | Ready within `vmReady`, with no lease query. Each additional interface's address in the VM's status equals the address the suite set and the address the guest holds on that interface; the guest has the Subnet's host route through `gateway_ipv4` on that interface and its only default route through the primary interface. The allowed port connects and the other does not; the listener captures the UDP packet and replies through its own host route, so the routes and the Fabric's routing between the static Subnets work. After the live migration the addresses, the route, and the port checks are unchanged. Cleanup as in TC-BM-01; the static Subnets and VirtualNetwork then delete cleanly. | §4.8, §4.10 (overlay attachment, `dhcp: none`) |
| TC-CLUSTER-01 | Cluster workers and endpoints use the tenant network; the blocked-port check follows the declared manager behavior | `cluster` | Creates the smallest Cluster and a probe BareMetalInstance on Subnet B of the same VirtualNetwork, then deletes both. The Cluster selects its baseline SecurityGroup plus a `cluster-listener` group that allows ingress TCP 8080 from Subnet B; the probe selects Subnet B's baseline group. Always checks worker addresses in `physical_ipv4_cidrs`, `api` and `*.apps` from the runner, pod egress through the NATGateway, and an allowed TCP 8080 connection from the probe to a worker. The probe also tries TCP 8081, which the selected worker groups do not allow. | Ready within `clusterReady`; `api` and `*.apps` answer and the API hairpin through the NATGateway works; worker addresses are in `physical_ipv4_cidrs`; a pod reaches `<egressURL>` through the NATGateway; the outside probe reaches TCP 8080. If `NetworkClass.status.security_group_physical_noop` is false, TCP 8081 does not connect. If true, only the TCP 8081 blocked-port subcheck is reported `skip`; the allowed cross-Subnet probe and every other required check still pass. After delete the automatic resources are gone and guest ingress no longer answers on its released LB VIP address. | §4.8, §4.9, §4.10 |

### Profile setup

The [OSAC conformance suite](/enhancements/OSAC-7068-conformance-suite/design.md) defines the test Tenant and the final cleanup, both of which are follow-up work: the core image creates no Tenant and creates no provider resources; [contract §4.11](design.md#411-conformance-tests) defines the suite's ExternalIPPool and the networking configuration errors. Other Tenants and pools may exist in the lab. Creating the test Tenant creates its Default Networking, including the default NAT ExternalIP from a READY lab pool or the suite's pool; the final cleanup deletes the Tenant, with its defaults, before the suite's pool. Every profile:
- creates its resources through the private API with `metadata.tenant` set to the test Tenant;
- waits for the test Tenant's `DefaultNetworkingReady`, and for every networking resource it creates to be READY, within `networkReady`; on a timeout every test of the profile fails with the resource's state, message, and latest job entry, naming its manager (the Fabric Manager or OSAC's Kubernetes Manager);
- creates its own VirtualNetwork `10.200.0.0/16` and Subnet `10.200.0.0/22` (or the next free /16 in `10.0.0.0/8` (a lab that excludes `10.0.0.0/8`, like the Netris lab, uses `172.16.0.0/12`) when that overlaps a lab pool, `excludedIpv4Cidrs`, or a Cluster pod or service CIDR), laid out from the lab's address plan ([contract §4.8](design.md#48-addressing)), its SecurityGroups, and a NATGateway on an ExternalIP from the suite's pool;
- for `vm_additional`, also creates a VirtualNetwork with interface role `additional`, chosen like the profile's own and not overlapping it (`10.201.0.0/16` by default), with two static Subnets for TC-VM-05 (`10.201.2.0/24` and `10.201.3.0/24`, each with the other's CIDR as its host route) and, when the registration declares `vm_dhcp`, two DHCP Subnets for TC-VM-03 (`10.201.0.0/24` and `10.201.1.0/24`), and the three SecurityGroups TC-VM-03 specifies in that VirtualNetwork; it creates no NATGateway and no ExternalIP there, and the VM image runs cloud-init with network configuration enabled ([contract §4.11](design.md#411-conformance-tests));
- for `cluster`, creates Subnet B in the same VirtualNetwork and a separate baseline SecurityGroup for each Subnet; each baseline allows ingress from its own Subnet CIDR and egress to anywhere. It also creates `cluster-listener`, which allows ingress TCP 8080 from Subnet B's CIDR. The Cluster explicitly selects Subnet A's baseline and `cluster-listener`; the probe BMI selects Subnet B's baseline. The test derives whether to skip only the blocked TCP 8081 assertion from `NetworkClass.status.security_group_physical_noop`; the probe and allowed-flow check always run;
- has its workloads select one SecurityGroup that allows `all` from the Subnet CIDR, `tcp` 22 from anywhere, and egress `all` to anywhere; except the fresh VM pair prepared for each of TC-VM-01 and TC-SG-01, which selects from creation only the groups TC-SG-01 specifies (listener: `tcp` 22 from anywhere and the allowed port from the Subnet CIDR; client: `tcp` 22 from anywhere; both egress `all`);
- creates its workloads without automatic external access (a Cluster always has it) and with the suite's SSH public key (through the workload's SSH key or `user_data` field), and waits for Ready within its `timeouts` value;
- gives each VM or bare-metal workload an ExternalIP from the suite's pool through an ExternalIPAttachment, reaches it by SSH through that ExternalIP from the runner, and runs `curl -sS <egressURL>` over that session; for a Cluster, its `api` and `*.apps` names answer through its automatic ExternalIPs, and `curl` runs in a pod started with the Cluster's kubeconfig through the public `api` name;
- deletes its ExternalIPAttachments and checks that the ExternalIPs no longer answer, then deletes its workloads and checks that they, their NetworkAttachments, and a Cluster's automatic resources are gone.

These setup and teardown steps belong to each selected case, directly or through a shared fixture that creates fresh resources for that case, not through another test's execution. TC-VM-01, TC-SG-01, and TC-VM-03 can each run alone with their own fresh pair of VMs; they share fixture code, never leftover VMs.

### Follow-up: network behavior tests

A later suite layer measures network behavior directly; until then these are not conformance cases:

- Isolation: overlapping CIDRs stay apart across VirtualNetworks, also between a VM's primary and additional interfaces; on a Subnet whose gateway is the Fabric's, a routed packet with a source outside the Subnet is dropped; Subnets of one VirtualNetwork route at L3 and stay separate L2 domains; workloads on one Subnet share its L2 domain.
- DHCP: each server hands out only its own range and answers only its own interfaces, with the Subnet's mask and `gateway_ipv4`; on a Subnet whose VM DHCP is the Fabric's, it answers only the MACs of the Subnet's attachments, and a VM's additional interface gets no router option and no DNS servers ([contract §4.8](design.md#48-addressing)). Other DNS servers are not checked: they are an installation matter of the DHCP's owner ([contract §4.8](design.md#48-addressing)).
- SecurityGroups: the full ingress and egress matrix for both managers, measured with probes, including ICMP, enforcement on physical ports for managers that declare enforcement, VM addresses, and the overlay baseline deny. A physical no-op remains a supported provider limitation; these follow-up tests do not require that manager to later add enforcement.
- NAT: the NATGateway source address, no new inbound connections, and hairpin from a NATGateway to an ExternalIP within one VirtualNetwork and across VirtualNetworks, beyond what TC-CLUSTER-01 covers.
- Cleanup audit: no backend state left for deleted API IDs.

## Test Cases

OSAC implementation tests ([Overview](#overview)).

### Test fixtures

- **Reference no-op manager:** an OSAC test role that implements every Fabric task as a documented no-op and returns no typed output, so it passes only the task tests that need none.
- **Mock manager:** an OSAC test role for both manager types that returns deterministic, valid typed outputs keyed by resource API ID. It has a one-shot failpoint keyed by manager type, task, and stable resource API ID. The failpoint can stop a task after its backend side effect but before it publishes `osac_result`, and can also wrap another manager's role (TC-CONFORMANCE-01). Test cases clear the failpoint explicitly before retrying.

Both live in OSAC's test code; providers do not use them.

### Manager registration and fixed task set

#### TC-REG-01: Reject invalid registration and NetworkClass selections

##### Preconditions

- **Tier / owner:** Unit / [DEV].

Test each FAILED condition of [contract §4.2](design.md#42-registration-and-capabilities) as its own case, including `network_type` on a Fabric Manager, `eastWestEthernet` on a Kubernetes Manager, the typo `networkTypes`, invalid `fabric_manager_required` and `egress_guard_required` values, a guard request paired with a Fabric Manager, and a Kubernetes Manager whose `network_type` the Fabric Manager does not declare (the message names both). Each sets the NetworkClass to FAILED with the reason in `status.message` and launches no AAP job. A key with an empty value (for example `capabilities: ""`) is accepted as absent. Verify a standalone registration with `fabric_manager_required: "false"`, no Fabric Manager, and no `network_type` becomes READY with `status.networkManagers.kubernetes` populated, `status.networkManagers.fabric` absent, serialized `status.networkType` omitted (typed value empty), and `status.egressGuardRequired` derived from its registration. Cover `egress_guard_required: "true"`, `"false"`, and an omitted key; the omitted key derives `false`, and neither false case enables the profile guard. With a Fabric Manager selected, the Kubernetes Manager still needs a matching `network_type`. For the additional Kubernetes Manager, one case per condition: `additional_k8s_manager` without `k8s_manager`; `additional_k8s_manager` in a standalone NetworkClass; a `k8s_manager` registration that does not list `primary`, and an `additional_k8s_manager` registration that does not list `additional`, in `interface_roles`; an unknown, empty, or repeated `interface_roles` value; a `vm_gateway` or `vm_dhcp` that is neither `kubernetes` nor `fabric`; a `k8s_manager` registration with `vm_dhcp: fabric` and a Fabric Manager without the capability `vm_dhcp`; an additional manager outside `osac.*`, without `network_type`, with a `network_type` the Fabric Manager does not declare, or with `fabric_manager_required: "false"`. Verify a NetworkClass with `openperouter_evpn` (`vm_dhcp: fabric`) and a Fabric Manager that does not declare the capability `vm_dhcp` becomes READY, with `status.vm_dhcp` false. Verify a NetworkClass with `cudn_evpn`, `openperouter_evpn`, and a Fabric Manager that declares `vm_dhcp` becomes READY with `status.networkManagers.kubernetes` = `{name, ansibleRole, vmGateway: kubernetes, vmDhcp: kubernetes}` and `status.networkManagers.additionalKubernetes` = `{name, ansibleRole, vmGateway: fabric, vmDhcp: fabric}`; that a registration without the three keys resolves to `primary`, `kubernetes`, `kubernetes`; and that one registration listing `primary,additional` can be selected for both roles. Creating or deleting a labelled registration resolves a FAILED NetworkClass again. Create both registrations before the NetworkClass CR and verify it becomes READY. Delete a READY NetworkClass's registration and verify the NetworkClass stays READY. A task outside the manager type's fixed task set is rejected, not routed elsewhere.

#### TC-CAP-01: Derive SecurityGroup capabilities and check capability tokens

##### Preconditions

- **Tier / owner:** Unit / [DEV].
- **Suite and command:** `osac-operator/pkg/networkmanager/networkmanager_test.go`, run with `cd osac-operator && make test`; installer part in `osac-installer/scripts/test-networking-values.py`, run with `cd osac-installer && make helm-networking-test`. No cluster; managers are in-memory registrations.
- **Status:** implemented, run in CI, except the `vm_dhcp` capability and the `openperouter_evpn` installer expectations, which OSAC-6121 adds.

Resolve registrations for each combination and verify the derived ICMP result: Fabric declares and no Kubernetes Manager: true; both declare: true; only the Fabric Manager declares (Netris with `cudn_evpn`): false; only the Kubernetes Manager declares: false; Fabric alone without it: false; with an additional Kubernetes Manager selected, true only when it declares the capability too. Verify `vm_dhcp` is accepted as a capability only on Fabric Manager registrations and rejected on a Kubernetes Manager with `unknown capability "vm_dhcp"` (the `vm_dhcp` registration data key of a Kubernetes Manager, §4.2, is unaffected). Verify `security_group_physical_noop` is accepted only on Fabric Manager registrations and is derived from the selected Fabric registration, independently of `security_group_icmp`. Verify `capabilities: security_group_icmp` is accepted on a Kubernetes Manager registration, `eastWestEthernet` on a Kubernetes Manager is rejected with `unknown capability "eastWestEthernet"`, and an unknown token on either type is rejected. Installer: the rendered Netris registration has `capabilities: eastWestEthernet,security_group_icmp,security_group_physical_noop,vm_dhcp` and the `cudn_evpn` registration has no `capabilities` key and none of `interface_roles`, `vm_gateway`, and `vm_dhcp`; with `global.networking.additionalK8sManager: openperouter_evpn` the chart renders the ConfigMap `osac-network-k8s-manager-openperouter-evpn` with `network_type: evpn`, `interface_roles: additional`, `vm_gateway: fabric`, `vm_dhcp: fabric`, and no `capabilities` key, and sets the NetworkClass `additional_k8s_manager`, while the same value without `global.networking.k8sManager`, with VMaaS disabled, or with `global.networking.provisioningEnabled: false` fails the render (the last with "additionalK8sManager needs provider networking enabled"), and a value other than `openperouter_evpn` or empty fails the schema; with the value empty neither is rendered; a chart render with `cudn_evpn`, provisioning enabled, and an ICMP default rule fails with a message that names `global.networking.networkClass.defaults.<ingressRules|egressRules>[<i>]` and says to use `PROTOCOL_ALL`, while the same rule renders without `cudn_evpn` or with provisioning disabled.

Requirements: FR-4. The deployed E2E check [TC-ICMP-01 of the CUDN EVPN test plan](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/testplan.md#tc-icmp-01-icmp-capability-gate-rejects-icmp-rules-and-accepts-protocol-all) was removed from the E2E job, so this requirement has no deployed check; no case here measures ICMP traffic (the probes are a [follow-up](#follow-up-network-behavior-tests)).

#### TC-CAP-02: Record SecurityGroup capabilities in NetworkClass status

##### Preconditions

- **Tier / owner:** Envtest / [DEV]. Boundary: real API server and etcd with OSAC CRDs; AAP and managers faked.
- **Suite and command:** `osac-operator/internal/controller/networkclass_controller_test.go`, run with `cd osac-operator && make test`.
- **Status:** implemented, run in CI.

Resolve a NetworkClass and verify `status.security_group_icmp`: true when every manager declares the capability (also a Fabric Manager alone), false and non-nil when the Kubernetes Manager or no manager declares it. Verify `status.security_group_physical_noop` is true when the selected Fabric Manager declares the capability and false when it does not, and `status.vm_dhcp` likewise for the capability `vm_dhcp`. The values are written with READY, unset while provisioning is disabled and while FAILED, and remain unchanged on a READY NetworkClass when registrations are added or removed. Verify a NetworkClass whose `spec.defaults` have an `icmp` rule fails with "default SecurityGroup rules use protocol icmp but not every network manager declares security_group_icmp; use protocol all" and its status unset, and the same class becomes READY when the managers declare it.

Requirements: FR-4, FR-7.

#### TC-CAP-03: Reject ICMP rules at the SecurityGroup API

##### Preconditions

- **Tier / owner:** Component integration / [DEV]. Boundary: the fulfillment service with its database; the operator and managers are not involved. The capability state is written to the singleton NetworkClass status through the private API, as the operator's feedback would.
- **Suite and command:** fulfillment IT suite (`SUITE=fulfillment`, label `networking-design`, spec in `fulfillment-service/it`), run by CI; locally only the focused spec, not the full suite. Specs run serially and clear the status when they end, because every suite shares the singleton.
- **Status:** implemented, run in CI.

With `status.security_group_icmp` set to true, false, and unset (provisioning enabled and disabled), create a SecurityGroup with an ICMP ingress rule, an ICMP egress rule, and a tcp rule. Verify true accepts; false rejects with `INVALID_ARGUMENT` and the message "<direction> rule at index <n>: protocol icmp is not supported by this deployment's network managers; use protocol all, which includes ICMP"; unset with provisioning enabled rejects; unset with provisioning disabled accepts; an `all` rule is accepted in every case. Verify a rejected create stores no record, a rule update that keeps an ICMP rule is rejected while replacing it with `all` is accepted, and a stored ICMP group stays readable and deletable.

Requirements: FR-13.

#### TC-INVOKE-01: Run every fixed manager task through the generic playbook

##### Preconditions

- **Tier / owner:** Unit / [DEV].

Run a task against two implementations of a manager type. Verify OSAC selects the manager from NetworkClass and the task from the fixed set, includes the registered `ansible_role` with `tasks_from: <task>`, and sends both the same input; providers add no AAP job templates. In standalone mode, verify `create_external_ip_pool`, `create_external_ip`, `attach_external_ip`, and `create_nat_gateway` plus their delete counterparts run only on the selected Kubernetes Manager, using the generic playbook and no Fabric task. Verify the attachment input carries `external_ip_protocol_ports`. Verify every networking job template sets `ask_labels_on_launch: true` and an AAP job timeout of 60 minutes. Verify every job has the AAP label `osac-<task>-<manager>-<resource API ID>-<attempt>`, and a NetworkAttachment task of an additional interface `osac-<task>-<manager>-<target API ID>-<interface name>-<attempt>`, so the attachments of one VM get distinct labels; `attempt` grows by one per launch, and the `status.jobs` entry is `Running` before the launch and has the `jobID` after it. With the registered role or its task file missing from the image, verify the job fails with `osac_error.retryable: true` and a retry succeeds once the image has it.

#### TC-CONTRACT-02: Exercise task envelope fixtures

##### Preconditions

- **Tier / owner:** Component integration / [DEV].

Run the reference no-op manager for tasks without typed outputs and the mock manager for tasks with them, with at least one fixture per fixed task (including the optional pair when enabled). Verify each fixture supplies the common and task-specific inputs and OSAC accepts a matching result of the expected shape. Verify an unknown task launches no job, and managers neither call one another nor write OSAC workload objects.

#### TC-FR2-01: Manually review manager requirements

Review every task section in the contract's Task reference and verify it defines when it is called, its inputs and the spec fields it uses, the end state it must reach, its typed result, and its delete behavior. Confirm a provider can implement a Fabric Manager from the contract alone.

#### TC-SETTINGS-01: Provide manager settings and credentials through the networking instance group

##### Preconditions

- **Tier / owner:** Component integration / [DEV].

Put a test value in the ConfigMap and Secret `network-fulfillment-ig`, launch a manager task, and verify the manager receives both as environment variables. Verify a task also runs with no ConfigMap and an empty Secret, and secret values are absent from `osac_job_vars`, `osac_result`, and task logs.

#### TC-SNAPSHOT-01: Send only the listed snapshot fields

##### Preconditions

- **Tier / owner:** Unit / [DEV].

For every task fixture, verify each snapshot's `spec` has only the fields the task's [§4.10](design.md#410-task-reference) section lists, and unlisted keys are absent from `osac_job_vars`. Verify `cluster` is exactly `{id: <assigned VM-hosting cluster name>}` for every Kubernetes Manager task and absent from every Fabric Manager task, that its `id` equals the CR's `osac.openshift.io/vm-cluster` annotation and stays the same on retry and delete, and that no key holds a credential, token, server URL, or CA. Verify standalone ExternalIP attachment input also gets the immutable NetworkClass `external_ip_protocol_ports` list, no tenant resource can supply or override it, and no Fabric `network_type`, `network_segment`, or VNI field is present. Verify a physical attachment's `target` is exactly `{kind: BareMetalInstance, id, host_name}`, every attachment's `network_attachment.security_group_ids` holds only the selected groups' API IDs (no rules), the Kubernetes overlay apply gets no `interface.ipv4_address` and, with `vm_services.dhcp: kubernetes`, every later task of the attachment (the Fabric apply and both deletes) gets the same VM address in it, and that `tenant` equals the CR's `osac.openshift.io/tenant` annotation. Verify `vm_services` is exactly `{gateway, dhcp, default_route}`, present in every Fabric and Kubernetes task of a VirtualNetwork, Subnet, and NetworkAttachment whose VirtualNetwork has a Kubernetes Manager and absent otherwise, equal to the recorded `vmGateway` and `vmDhcp` with `default_route` true on a primary-role VirtualNetwork and false on an additional-role one, added at launch and never stored in `status.taskInput`, and the same on retry and delete; and that no Fabric input names an interface role or a Kubernetes Manager. Verify every task of an additional interface's attachment (both applies, `query_dhcp_lease`, both deletes) gets the same `interface.name`, `interface.mac_address`, and `network_attachment.vm_namespace` and never an `interface.ipv4_address`, and that a primary interface's attachment has none of the three. Set secret-bearing CR fields (for example a ClusterOrder pull secret and BareMetalInstance user data) and verify none of them reaches `osac_job_vars` or task logs.

#### TC-MANAGER-DELETE-01: Delete with the manager names recorded at create

##### Preconditions

- **Tier / owner:** Unit / [DEV].

After a resource is created, recreate the manager's registration ConfigMap with a different `ansible_role`, then delete the resource. Verify the delete runs the `{name, ansibleRole}` recorded in `status.networkManagers`. Create an additional-role VirtualNetwork with a Subnet and verify both record the registration of `additional_k8s_manager` as `status.networkManagers.kubernetes`, with its `vmGateway` and `vmDhcp`, while a primary-role VirtualNetwork records that of `k8s_manager`; every task and the delete of each run the recorded role.

### VM attachment result and VM creation

#### TC-DESC-01: Return a valid `vm_attachment` from OSAC's Kubernetes Manager

##### Preconditions

- **Tier / owner:** Unit / [DEV].

Run `cudn_evpn`'s `apply_network_attachment` with valid input. Verify `vm_attachment` has only `namespace`, and that namespace exists on the task's VM-hosting cluster with `osac.openshift.io/tenant` equal to the input `tenant`. Run `openperouter_evpn`'s `apply_network_attachment` with that namespace as `vm_namespace`. Verify `vm_attachment` is exactly `{namespace: <vm_namespace>, network: osac-sn-<Subnet API ID>}`, that this NetworkAttachmentDefinition exists in the namespace, and that every object the task created there carries its own owner labels ([OpenPERouter test plan](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/testplan.md) has the manager's own cases).

#### TC-DESC-02: Build the VM network fields for Linux and Windows VMs

##### Preconditions

- **Tier / owner:** Unit / [DEV].

VMaaS flow ([VMaaS design](/enhancements/OSAC-1435-vmaas-networking/design.md)). Verify VMaaS creates the VM in the `vm_attachment` namespace with exactly `networks: [{name: tenant, pod: {}}]` and `interfaces: [{name: tenant, binding: {name: l2bridge}}]` in both Linux and Windows templates, and that the VM gets its address from the namespace's primary network. With one additional interface, verify exactly `networks: [{name: tenant, pod: {}}, {name: net1, multus: {networkName: <vm_attachment.network>}}]` and `interfaces: [{name: tenant, binding: {name: l2bridge}, macAddress: <primary interface.mac_address>}, {name: net1, bridge: {}, macAddress: <interface.mac_address>}]`, one entry per attachment in stored order, with `net<i>` for the attachment at index i: a VM with an additional interface also has an OSAC-assigned primary MAC, and a VM without one has none. The guest network configuration VMaaS writes for such a VM is tested by the [VMaaS design's test plan](/enhancements/OSAC-1435-vmaas-networking/design.md#test-plan).

#### TC-DESC-03: Reject malformed `vm_attachment` results

##### Preconditions

- **Tier / owner:** Unit / [DEV].

For Kubernetes `apply_network_attachment`, reject: missing `namespace`; nonexistent namespace; namespace without `osac.openshift.io/tenant` equal to the tenant API ID from `osac_job_vars.tenant`; and any additional field such as `binding`, `labels`, or raw `networks`. For `network`, reject: a value that is not a string; a `network` on an interface of a primary-role VirtualNetwork; a missing `network` on an interface of an additional-role VirtualNetwork; a `network` that names no NetworkAttachmentDefinition in the namespace on that cluster, read from the API server; and, for an additional interface, a `namespace` that differs from the input `vm_namespace`. Accept `{namespace}` for a primary-role interface and `{namespace: <vm_namespace>, network: <existing NetworkAttachmentDefinition>}` for an additional-role one. After a rejection the NetworkAttachment stays non-ready and VMaaS creates no VM.

#### TC-VM-02: Create the VM after the attachment is ready

##### Preconditions

- **Tier / owner:** E2E / [QE].

Create an overlay NetworkAttachment with `spec.target` = `{kind: ComputeInstance, id: <API ID>}` and `spec.subnet` = the Subnet API ID. While the Kubernetes apply runs, verify no VirtualMachine exists. After OSAC accepts the `vm_attachment` result, verify VMaaS creates the VM with the mapped network fields and requested run strategy, and the manager never reads or modifies the VM. Verify the Fabric overlay apply starts only once VMaaS reported the VM's address, and the NetworkAttachment becomes Ready only after it succeeds. This is the flow of `vm_services.dhcp: kubernetes`; TC-VM-04 covers `dhcp: fabric`.

#### TC-VM-04: Order the attachments of a VM with additional interfaces

##### Preconditions

- **Tier / owner:** Envtest / [DEV]. Boundary: real API server and etcd with OSAC CRDs; AAP and managers faked.

With the mock manager, create a ComputeInstance with a primary interface and two additional interfaces ([contract §4.7](design.md#47-ordering-concurrency-retries-and-ownership), [§4.10](design.md#fabric-apply_network_attachment--delete_network_attachment)). Verify:
- no additional attachment's job starts before OSAC accepted the primary interface's Kubernetes result; then both additional Kubernetes applies start, in parallel, each with `vm_namespace` equal to the primary result's `namespace`;
- each additional attachment's Fabric apply starts after its own Kubernetes apply succeeded and before any VM exists, with `interface.mac_address` and no `interface.ipv4_address`, and the attachment is Ready when it succeeds;
- the VM is created only when every attachment has its Kubernetes result and both additional attachments are Ready, and the primary interface then follows TC-VM-02;
- `query_dhcp_lease` for an additional attachment starts only once the VirtualMachineInstance is `Running`, repeats every 30 seconds and every 5 minutes from the 20th attempt while no lease is found, never changes the attachment's `Ready`, and an accepted lease is written to the NetworkAttachment's `status.dhcpLease`; a final failure or a rejected lease stops the queries and leaves the attachment Ready; the ComputeInstance's `NetworkReady` stays `WaitingForDHCPLease` until every additional attachment has an accepted lease, and a final failure or rejected lease makes it `NetworkAttachmentFailed`;
- an additional attachment's Fabric apply that fails as final (no free address for the MAC) keeps it not Ready, and no VM is created;
- when the primary interface's Kubernetes apply fails as final, no additional attachment's job ever starts, no VM is created, and deleting the ComputeInstance removes the additional NetworkAttachments' finalizers without a manager task;
- on delete, after the VM is gone each attachment runs its Fabric delete and then its Kubernetes delete, the attachments in any order, and the ComputeInstance's finalizer is removed only when all three NetworkAttachments are gone;
- deleting the ComputeInstance between an additional attachment's Fabric apply and the VM's creation runs that attachment's Fabric delete and Kubernetes delete, and starts no `query_dhcp_lease`.

#### TC-READY-01: Report readiness after both managers for a VM

##### Preconditions

- **Tier / owner:** Component integration / [DEV].

On a Subnet with both managers recorded, verify the Subnet becomes Ready only after both managers' create tasks succeed; a SecurityGroup becomes READY only after both managers' `create_security_group` succeed (Fabric first), whatever services are enabled; an overlay NetworkAttachment becomes Ready only after the Kubernetes and then the Fabric `apply_network_attachment` succeed, which with `vm_services.dhcp: fabric` is before its VM exists; a physical one after the Fabric `apply_network_attachment` succeeds, with no Kubernetes attachment task; an ExternalIP becomes ALLOCATED after its Fabric task alone.

#### TC-POLICY-01: Select policy with the ComputeInstance API ID label

##### Preconditions

- **Tier / owner:** E2E / [QE].

Verify VMaaS sets `osac.openshift.io/compute-instance-id: <ComputeInstance API ID>` in the VM's `spec.template.metadata.labels`. Verify the Kubernetes attachment binds the VM pod by the API ID label, the Fabric overlay attachment gets the VM's address in `interface.ipv4_address`, and a VM pod (`kubevirt.io: virt-launcher`) without that label receives no tenant traffic under the Subnet baseline. Verify a disk import pod on the Subnet's network that no attachment policy selects also receives no tenant traffic. Run `cudn_evpn` `create_security_group` with an `all` rule and verify it allows every protocol, ICMP included, to or from the CIDR. Run it with an `icmp` rule, which OSAC never sends to it (TC-CAP-03), and verify the safety-net failure `cudn_evpn implementation limit: SecurityGroup rules with protocol icmp are not supported` with `retryable: false` and no object left for the group. Verify every NetworkPolicy sets both `Ingress` and `Egress` in `policyTypes`.

#### TC-VM-DELETE-01: Delete the VM before attachment policy cleanup

##### Preconditions

- **Tier / owner:** E2E / [QE].

Verify VMaaS deletes the VM and sees it gone before deleting the NetworkAttachment, and the Fabric `delete_network_attachment` runs before the Kubernetes one. Make the mock manager fail the Kubernetes `delete_network_attachment` once; verify the failure keeps the NetworkAttachment finalizer and blocks ComputeInstance deletion, and after the failpoint is cleared the retry unbinds the VM and removes its per-VM objects. With an additional interface, verify deleting its attachment leaves the primary attachment's backend objects untouched, and the reverse: managers key by `target.id` and `network_attachment.subnet`.

### Network segment and results

#### TC-SEGMENT-02: Validate, store, and pass the network segment

##### Preconditions

- **Tier / owner:** Envtest / [DEV]. Boundary: real API server and etcd with OSAC CRDs; AAP and managers faked.

With the mock manager, verify:
- the Fabric task runs first on create and the Kubernetes task first on delete in paired mode;
- a paired VirtualNetwork records `status.networkType` with its managers and its children copy it; a standalone VirtualNetwork records only its Kubernetes Manager and omits serialized `status.networkType` (typed zero value empty); ExternalIPPool children copy their pool's manager;
- Fabric `create_virtual_network`, `create_subnet`, and their deletes get `network_type` only when a network type is paired;
- OSAC accepts a valid `l3_vni` from Fabric `create_virtual_network` and writes it to `VirtualNetwork.status.l3Vni` in the status update that sets that entry to `Succeeded`; with a network type, a Subnet of a VirtualNetwork without `status.l3Vni` stores no `status.taskInput`, starts no task, and stays `Progressing` with "waiting for the VirtualNetwork's l3_vni";
- OSAC accepts a valid `network_segment` and writes it to `Subnet.status.networkSegment` (`{type, l2Vni}`) in the status update that sets the Fabric `create_subnet` entry to `Succeeded`, and no Kubernetes task of the Subnet or its NetworkAttachments starts without it;
- the stored `virtual_network` snapshot of every Subnet and NetworkAttachment input carries `status: {l3Vni: <integer>}`, which every retry and delete gets unchanged; there is no `l3_vni` launch key;
- the segment goes to every paired Kubernetes task of the Subnet and its NetworkAttachments and to no Kubernetes `create_virtual_network`; standalone tasks get no `network_type`, `network_segment`, or VNI values, and `status.taskInput` stores neither `network_type` nor `network_segment`;
- each acceptance rule of [contract §4.9](design.md#49-network-types-and-the-network-segment) gets one case, for `l3_vni` and for `network_segment`: the boundaries 1 and 16777215 are accepted; 0, 16777216, string VNIs, a missing or extra key (including an `l3_vni` returned by `create_subnet`), a value that differs from the stored one (which stays), and an `l3_vni` or segment returned without `network_type` in the input are rejected. Each is a final failure whose tenant-visible message names only the broken rule, with no VNI or resource ID;
- an L3 or L2 VNI equal to the `status.l3Vni` of another VirtualNetwork CR or the `status.networkSegment.l2Vni` of another Subnet CR without a deletionTimestamp is rejected as final with "VNI already in use";
- a VNI whose only holders are VirtualNetwork or Subnet CRs with a deletionTimestamp (in another VirtualNetwork, or a sibling in the same VirtualNetwork) is not rejected: the Fabric create entry goes to `Retrying` with backoff, and the rerun, which returns the same VNI, is accepted once those CRs are gone; for the sibling, the delete runs while the create's entry is `Retrying`.

The manager side is TC-SEGMENT-01.

#### TC-FR6-01: Validate typed outputs and task errors

##### Preconditions

- **Tier / owner:** Unit / [DEV].

Verify OSAC rejects, before dependent work starts, a result that breaks [contract §4.6](design.md#46-task-result-and-errors) or a [§4.10](design.md#410-task-reference) acceptance rule, one case per rule (ExternalIP, `dhcp_lease` MAC and address for a BareMetalInstance and for a ComputeInstance target, `vm_attachment`), and reads results only from the job it launched. For create, apply, attach, and `query_dhcp_lease`, verify OSAC retries only in the §4.6 cases; for the timeout case the test shortens the job template timeout and verifies OSAC detects it from the AAP job record (status `failed` with AAP's timeout job explanation, no `osac_error`) and records the entry message 'job timed out after 60 minutes'. For create, apply, and attach, verify the CR shows `Ready=False`, reason `Progressing`, meanwhile, and that `retryable: false`, a failed play without `osac_error`, and a rejected result stop retries with `Ready=False`, reason `Failed`, and the message in status. For `query_dhcp_lease`, verify the NetworkAttachment `Ready` condition never changes, while it retries and after a final or rejected result, which stops the queries and sets its `query_dhcp_lease` job entry to state `Failed`. Verify success sets `Ready=True`, reason `Succeeded`. Verify delete tasks are retried after every failure.

#### TC-FR6-02: Accept east-west FabricDomain results

##### Preconditions

- **Tier / owner:** Unit / [DEV].

With Ethernet east-west enabled and the Fabric Manager declaring `eastWestEthernet`, create and delete a FabricDomain. Verify OSAC runs `create_fabric_domain` and `delete_fabric_domain`, accepts results only from the job it launched, and updates status only after each accepted result. Without east-west, the capability, or BMaaS enabled, verify no FabricDomain task is launched.

### Retries and concurrency

#### TC-RETRY-03: Retry idempotently and serialize opposite actions

##### Preconditions

- **Tier / owner:** Unit / [DEV].

With the mock manager, verify:
- Partial create: the mock completes a backend create/apply but fails before OSAC accepts its result. After the job is terminal, the retry gets the same stored input, returns the same typed output, and creates no duplicate backend state.
- Delete/detach during a running create/apply job (separate resource and workload-interface cases): OSAC cancels the job in AAP. Only when AAP reports it ended does OSAC set its `status.jobs` entry to `Cancelled` (also when the job succeeded) and ignore its result. OSAC then launches the delete with the stored input and the managers in `status.networkManagers`, without waiting for the job's work to finish. The delete cleans up the partial state the cancelled job left.
- A delete while an entry is `Retrying`: the entry becomes `Cancelled`, and no retry starts.
- A failing create is retried after 2, 4, 8, 16, 30, and 30 minutes, then every 30 minutes with no attempt limit. Meanwhile the CR shows `Ready=False`, reason `Progressing`, and the tenant API has its fixed progress message; the hub `status.jobs` entry retains the manager diagnostic and next retry time.
- Once the resource, the NetworkAttachment, or its target workload has a deletionTimestamp, OSAC starts no create, apply, attach, or `query_dhcp_lease` job.

#### TC-CONCURRENCY-02: Serialize Subnet tasks per VirtualNetwork

##### Preconditions

- **Tier / owner:** Unit / [DEV].

Create two Subnets in one VirtualNetwork at once. Verify OSAC runs at most one Subnet task at a time per VirtualNetwork, and the second Subnet's task starts only after the first ends. Create two overlay attachments for workloads on one Subnet at once and verify their tasks run in parallel. Verify the two additional attachments of one VM also run in parallel, as separate resources with distinct job labels. On one ClusterOrder, verify two jobs of one task never run at once, while jobs of different tasks run in parallel whenever §4.7 does not order them.

#### TC-CONCURRENCY-03: Serialize physical attachment tasks per Fabric Manager

##### Preconditions

- **Tier / owner:** Component integration / [DEV]. Boundary: two leader-electing operator replicas share the real Kubernetes API and durable task state; AAP is controlled, and no real Fabric is used.
- **Suite and command:** add to `osac-operator/test/integration/`; run with `cd osac-operator && make integration-tests`.

Start physical `apply_network_attachment` and `delete_network_attachment` jobs for different BMaaS and CaaS resources at the same time through two replicas with leader election enabled. Verify only one physical attachment task per Fabric Manager reaches AAP at a time and the next starts after the prior AAP job is terminal. Restart the operator and transfer leadership while a physical task runs; verify the new leader resumes tracking it and starts no second task before the first is terminal. Late provider writes after cancellation are described as a known edge case, not tested as a conformance result.

### Addressing and lifecycle rules

#### TC-IPAM-01: Compute, record, and honor the Subnet address layout

##### Preconditions

- **Tier / owner:** Unit / [DEV].

On a /24, create Subnets with the plans (overlay/fabric/lbVip) 0.5/0.25/0.25, 0.75/0.25/0, 1/0/0, and 0.5625/0.25/0.1875 with a Kubernetes Manager whose `vm_dhcp` is `kubernetes`, and 0/0.75/0.25 and 0/1/0 without one (TC-IPAM-04 has `vm_dhcp: fabric`). Verify `status.ipam` follows [contract §4.8](design.md#48-addressing): ranges in the order overlay, fabric, lbVip from the network address, each the fewest aligned CIDRs in ascending order (0.5625/0.25/0.1875 of `x.0/24`: `[x.0/25, x.128/28]`, `[x.144/28, x.160/27, x.192/28]`, `[x.208/28, x.224/27]`), `[]` for a share of 0, and `gateway_ipv4` the network address plus one; and that both managers receive it unchanged in `osac_job_vars.ipam`. Attach one VM and one bare-metal host to a shared Subnet and verify the VM address is in `overlay_ipv4_cidrs`, the host address is in `physical_ipv4_cidrs`, neither is in `lb_vip_ipv4_cidrs` or equal to `gateway_ipv4`, and both DHCP servers hand out the Subnet's mask and `gateway_ipv4` as the router. Verify the Fabric DHCP does not answer the VM's MAC and the Kubernetes Manager's DHCP does not answer the host's MAC. Verify later tasks, including delete, receive the recorded layout from `status.ipam`, not a recomputed one. Verify a rollout that changes the plan while a VirtualNetwork exists fails and names the field. The bare-metal part on a Subnet with a network type waits for the physical-host gateway question (contract §4.9). Verify fulfillment rejects a Subnet whose prefix length is too long for its plan (for example a /27 with 0.5/0.25/0.25 or a /25 with 0.5625/0.25/0.1875; [Unified — Subnet address layout](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-layout)), and no manager task runs for it.

#### TC-IPAM-02: Handle empty ranges

##### Preconditions

- **Tier / owner:** Unit / [DEV].

With the mock manager, verify Fabric `create_subnet` and `delete_subnet` run and succeed with `[]` lists. On a Subnet with no overlay range (0/1/0), a `dhcp_lease` equal to `gateway_ipv4` (now in the physical range) is rejected. Run `cudn_evpn` `create_subnet` with 0.5/0.25/0.25, 0.75/0.25/0, and 1/0/0 and verify `defaultGatewayIPs` is `[gateway_ipv4]`, `infrastructureSubnets` is `[<gateway_ipv4>/32, <network address + 2>/32]`, and `reservedSubnets` lists exactly the fewest CIDRs outside `overlay_ipv4_cidrs` (none for 1/0/0). Verify the network has MTU 1500, the label `evpn: "true"`, `macVRF` `{vni: <network_segment.l2_vni>, routeTarget: "0:<l2_vni>"}`, and `ipVRF` `{vni: <virtual_network.status.l3Vni>, routeTarget: "0:<l3_vni>"}`, also for VNIs above 65535. A layout that needs more than 25 `reservedSubnets` entries fails with `retryable: false`.

#### TC-IPAM-03: Count physical attachments waiting for DHCP capacity

##### Preconditions

- **Tier / owner:** Component integration / [DEV]. Boundary: the Fabric manager role and its real DHCP/IPAM backend; OSAC API and BMF are not involved.
- **Suite and command:** The contract's task-test harness in the manager EE image; use two configured `taskTests.hosts` and a Subnet whose physical range has exactly one usable address after network, broadcast, and gateway exclusions.

Apply the first host to the Subnet but keep it from requesting DHCP, so it remains attached without a confirmed lease. Then apply the second host. The second apply must fail with `osac_error.retryable: false` before changing its switch port or binding SecurityGroups, because the first attached host already consumes the only address. Start DHCP on the first host and verify it receives that address. Repeat the first apply with the same MAC and verify it reuses the existing allocation rather than counting a second address. Requirements: FR-12.

#### TC-IPAM-04: Fold the overlay and LB VIP shares into the fabric range for Fabric DHCP

##### Preconditions

- **Tier / owner:** Unit / [DEV].

With a Kubernetes Manager recorded with `vmDhcp: fabric`, create Subnets on a /24 with the plans (overlay/fabric/lbVip) 0.75/0.25/0, 0.5/0.25/0.25, and 1/0/0. Verify `status.ipam` follows the fold of [contract §4.8](design.md#48-addressing): `overlay_ipv4_cidrs` and `lb_vip_ipv4_cidrs` are `[]` in every case, and `physical_ipv4_cidrs` is the whole Subnet (`10.200.5.0/24` gives `[10.200.5.0/24]` with each plan); and `gateway_ipv4` is the network address plus one. Verify a Subnet of a Kubernetes Manager with `vmDhcp: kubernetes` in the same deployment keeps the unfolded layout, the NetworkClass address plan is unchanged, the prefix-length limit is the plan's, both managers receive the folded layout unchanged, and later tasks, including delete, get the recorded one. Verify a `dhcp_lease` for a ComputeInstance target is accepted only inside `physical_ipv4_cidrs` and never on the network, broadcast, or gateway address. Requirements: FR-12, FR-15.

#### TC-IPAM-05: Lay out a static Subnet with an empty fabric range

##### Preconditions

- **Tier / owner:** Unit / [DEV].

With a Kubernetes Manager recorded with `vmDhcp: fabric`, create static Subnets on a /24 with the plans (overlay/fabric/lbVip) 0.75/0.25/0, 0.5/0.25/0.25, and 1/0/0. Verify `status.ipam` follows the static layout of [contract §4.8](design.md#48-addressing): `overlay_ipv4_cidrs` is the whole Subnet (`10.200.5.0/24` gives `[10.200.5.0/24]` with each plan), `physical_ipv4_cidrs` and `lb_vip_ipv4_cidrs` are `[]`, and `gateway_ipv4` is the network address plus one. Verify the Subnet's `status.vmServices` is `{gateway: fabric, dhcp: none, default_route: false}`, both managers and every later task of the Subnet and its NetworkAttachments, delete included, receive that layout and those VM services, a NetworkAttachment's stored input has `interface.ipv4_address` from its first job, and no `query_dhcp_lease` is launched for it. Verify a DHCP Subnet of the same VirtualNetwork keeps the folded layout. Requirements: FR-12, FR-15.

#### TC-RULES-01: Verify the remaining contract rules

##### Preconditions

- **Tier / owner:** Unit / [DEV].

With the mock manager, verify OSAC handles each rule; the suite checks the manager side in TC-DELETE-01, TC-DELETE-02, TC-REJECT-01, TC-SG-02, and TC-CONCURRENCY-01:
- An implementation-limit Subnet of a Kubernetes Manager: its Subnet tasks succeed without changes, the attachment apply fails with `retryable: false`, and the attachment delete then succeeds. Run with `cudn_evpn` instead of the mock, only the first Subnet whose Kubernetes `create_subnet` runs gets the hub network (in a tenant's default VirtualNetwork, the default Subnet), which records that Subnet's API ID; a rerun keeps it; a Subnet created after the owner is deleted claims it. A missing VM-hosting cluster prerequisite fails `create_subnet` with `retryable: true`.
- A resource or NetworkAttachment whose create, apply, or attach job never started for a manager is deleted without that manager's matching delete or detach task, and its finalizer is removed once every manager whose create started has deleted. After OSAC rejects a Subnet's `network_segment`, the Subnet delete runs only the Fabric `delete_subnet`.
- A delete succeeds when its create never ran or was cancelled.
- NATGateway dependencies: `create_nat_gateway` input carries `nat_gateway_context` (ExternalIP and VirtualNetwork snapshots, Ready and allocated). A tenant, namespace, identity, or address mismatch fails the NATGateway with no job. A result is rejected as final when the NATGateway, VirtualNetwork, or ExternalIP changed or stopped being Ready during the job; the NATGateway delete then runs `delete_nat_gateway` and removes the finalizer; a dependency that is not yet Ready leaves the NATGateway waiting and starts a job once it is.
- Every object the manager creates on the VM-hosting cluster carries `osac.openshift.io/owner-kind` (lower-case kind) and `osac.openshift.io/owner-id`. An additional-role manager writes into the VM's namespace only objects with its own owner labels, and its delete removes exactly those and leaves the primary-role manager's objects.
- A SecurityGroup rule update captures a new input and runs `create_security_group` on the recorded managers (Fabric, then Kubernetes) as the next attempt (also for a FAILED group), and no attachment task; a READY group shows `Updating` from the Update's own transaction and keeps `Ready=True`, reason `Updating`, until the run on every recorded manager succeeds, then `Succeeded` ([Unified — SecurityGroup](/enhancements/OSAC-1433-unified-networking/design.md#securitygroup)); a final failure sets it FAILED. A workload create that selects a SecurityGroup that is not READY is rejected ([Unified creation gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates)).
- A SecurityGroup records the Fabric Manager, and the Kubernetes Manager when its VirtualNetwork has one, whatever services are enabled (also with only VMaaS); its create, rule updates, and delete run on both.
- `create_external_ip_pool` makes every eligible address available, including both addresses of a /31 and the one address of a /32, and fails when the backend cannot serve every eligible address.
- Parallel `create_external_ip` calls on one pool never return the same address. CaaS guest ingress address uniqueness is covered by the fulfillment allocation tests in the CaaS design.
- A delete requested during a running job recorded in `status.jobs` that is not part of the delete (attach, `query_dhcp_lease`, or a `manager: none` job) cancels that job first.
- With provider networking disabled, OSAC launches no networking job, and every delete removes the finalizer without a task. A delete during a VMaaS `provision` job or a CaaS core install job cancels it, and the deprovision or core delete job starts only after AAP reports it ended.

#### TC-WORKLOAD-01: Exercise bare-metal and Cluster workload flows

##### Preconditions

- **Tier / owner:** E2E / [QE].

With the mock manager, run BMaaS and CaaS worker create/delete flows with the same fixed manager contract (the provider profiles' cases are TC-BM-01 and TC-CLUSTER-01). Verify the NetworkAttachment is Ready before the handoff power cycle, `query_dhcp_lease` follows that power cycle and, while no lease is found, repeats every 30 seconds and every 5 minutes from the 20th attempt, and teardown waits for port restoration. Verify CaaS worker attachment tasks carry the owning Cluster's tenant from the NetworkAttachment annotation. The Cluster flow follows the CaaS workload service design and adds no task fields to the shared input.

### Suite self-test

#### TC-CONFORMANCE-01: Report suite outcomes

##### Preconditions

- **Tier / owner:** E2E / [QE].

Suite self-test of the networking area, run by OSAC for each release ([contract §4.11](design.md#411-conformance-tests), Ownership). The generic behavior (report keys, JUnit XML, result rules, cleanup after a failing profile, focused runs) is tested by the [conformance suite test plan](/enhancements/OSAC-7068-conformance-suite/testplan.md). This case covers only what networking adds:
- In CI, run the task tests against the reference no-op manager: every task test the no-op supports passes.
- In the E2E lab with a real EVPN Fabric Manager and VMaaS, BMaaS, and CaaS enabled, run without `taskTests.hosts`: the host runs are `skip` and `baremetal` does not pass.
- In a second lab installed with only VMaaS enabled and without `taskTests.hosts` (enabling BMaaS or CaaS on a lab with networking resources is not supported): the host runs are not selected; the SecurityGroup and overlay attachment runs (TC-REJECT-01, TC-SG-02 without its physical part) run; only `vm` is required; the report is `conformant`.
- The networking entry in `components[]` matches the lab's registration (§4.11), and `profiles[]` has `required: true` exactly for profiles represented by selected networking profile-layer test names or metadata. A component-only narrowed plan that retains `vmaas` provenance runs no VM profile and reports it `required: false`, `skip`; a plan containing only TC-SG-01 runs that case with fresh fixture VMs, not TC-VM-01 or other profile cases. Enabled services do not expand either plan.
- Fail a profile check and verify the shared client and fixtures supply the allowlisted API exchanges, resource snapshots, and every networking failure-evidence item declared in §4.11. An absent or unreadable object has its identity and collection error recorded; silently omitting a declared item is a test failure, not an optional-artifact path. No test-body evidence API is required.
- The `vmaas_additional` tests (TC-VMSTATIC-01, TC-VM-05, the static VM runs of the per-task cases, and, with `vm_dhcp`, TC-VMDHCP-01, TC-VM-03, and the VM DHCP runs) count toward the profile `vm_additional` only, and the shipped `vm` profile contains none of them; selecting `vm_additional` on a lab without an `additional_k8s_manager` is a configuration error ([TC-CONFORMANCE-02](#tc-conformance-02-select-vm_additional-with-and-without-vm_dhcp)).
- The task tests use the settings and secrets of the lab's ConfigMap and Secret `network-fulfillment-ig`.
- The suite stops with a configuration error for each check of §4.11 (`vm` without `evpn` in the registration, `vm_additional` without an `additional_k8s_manager`, `cluster` without BMaaS enabled, provider networking disabled, an address plan that leaves a required profile a range it uses empty, an overlapping `externalIPPoolCIDR`, too few free hosts).
- In a lab with another Tenant and another READY ExternalIPPool, both stay untouched, except the test Tenant's default NAT address, which the Tenant delete releases. Before the suite ends, verify the suite-owned pool has no remaining holders; if any ExternalIP or other consumer still holds an address (including a test Tenant `default-nat` address), fail cleanup and report the holder instead of silently leaving the pool in use.

#### TC-CONFORMANCE-02: Select `vm_additional` with and without `vm_dhcp`

##### Preconditions

- **Tier / owner:** E2E / [QE].

Checks the selection of `vm_additional` ([contract §4.11](design.md#411-conformance-tests)).
- In a lab with VMaaS enabled whose NetworkClass names no `additional_k8s_manager`: run the suite with profiles `vm` and `vm_additional`. It stops with a configuration error, writes no report, and exits 2. Run it with profile `vm` only. The plan holds no `vmaas_additional` test; `vm_additional` is in neither the plan nor the report; the `vm` profile passes and the report is `conformant`. The report does not support VMs' additional interfaces, because its `vm_additional` profile did not pass.
- In a lab whose NetworkClass names an `additional_k8s_manager` and whose Fabric registration does not declare `vm_dhcp`: selecting `vm_additional` runs TC-VMSTATIC-01, TC-VM-05, and the static VM runs, and no TC-VMDHCP-01, TC-VM-03, or VM DHCP run; the profile can pass, and the report then supports VMs' additional interfaces on static Subnets.
- In a lab whose Fabric registration also declares `vm_dhcp`: the plan also holds TC-VMDHCP-01, TC-VM-03, and the VM DHCP runs, and the profile passes only when they pass too.

Requirements: FR-11, FR-15.

### Edge-case tests (later)

These cases test the proposed handling in [contract edge cases](design.md#edge-cases-that-need-handling). They are not release gates yet; each runs once its rule is implemented.

#### TC-RETRY-02: Treat a lost AAP job as failed and never launch a job twice

##### Preconditions

- **Tier / owner:** Unit / [DEV].

- Lost job: remove a tracked create job's record from AAP. OSAC fails it with `retryable: true` and retries with the contract backoff; with a delete pending, it starts the delete once it marks the lost job failed.
- After one failed launch call, OSAC resolves the entry by its AAP label.
- Restart with an entry `Retrying`: the wait before the retry starts again.
- Restart with an entry `Running` and an empty `jobID`:
  - never launched: OSAC launches it once, only 2 minutes after the restart;
  - never launched and the CR now has a deletionTimestamp: OSAC launches nothing and sets the entry to `Cancelled`;
  - still running: OSAC tracks it;
  - finished: OSAC processes its result.

  In each case OSAC ignores a job of an earlier attempt (for example an earlier `query_dhcp_lease`) and never launches a second job.
- The AAP mock creates the job 30 seconds after the launch call failed: OSAC launches nothing, then tracks that job, also if the CR gets a deletionTimestamp meanwhile and across an operator restart.
- Job not started: the AAP mock keeps a launched create job `pending`. 30 minutes after launch OSAC cancels it in AAP, sets the entry to `Retrying` with the message 'AAP did not start the job within 30 minutes', and retries after the contract backoff, not at once as for `Cancelled`.
- Two jobs with one label: OSAC tracks the lower job ID, cancels the other, and ignores its result.
- Reconcile from a cached CR older than the entry, or older than the deletionTimestamp: no launch.
- A create job cancelled by hand in AAP, with no delete: OSAC retries it.
- A create job that succeeded, deleted before OSAC processes its result: the entry becomes `Cancelled`, and the result is ignored.
- Two Subnets of one VirtualNetwork created at once, with an operator restart while the first Subnet's task runs: the second Subnet's task still starts only after the first ends.

#### TC-EDGE-01: Resolve registrations across operator restarts

##### Preconditions

- **Tier / owner:** Unit / [DEV].

Restart the operator after creating a missing registration while it was down and verify the FAILED NetworkClass is resolved at start. Delete a READY NetworkClass's registration while the operator is down, restart it, and verify the NetworkClass stays READY and is not resolved again. Adding or removing the manager-type label on an existing ConfigMap resolves a FAILED NetworkClass again; any other ConfigMap update triggers nothing.

#### TC-EDGE-02: Accept segments under races and restarts

##### Preconditions

- **Tier / owner:** Envtest / [DEV]. Boundary: real API server and etcd with OSAC CRDs; AAP and managers faked.

With the mock manager, verify:
- with an operator restart around the status update that sets the Fabric `create_virtual_network` entry to `Succeeded`, no Subnet task starts without `VirtualNetwork.status.l3Vni`;
- with an operator restart around the status update that sets the Fabric `create_subnet` entry to `Succeeded`, no Kubernetes task of the Subnet or its NetworkAttachments starts without `status.networkSegment`;
- two results with one VNI processed at once (two `create_virtual_network`, two `create_subnet`, or one of each) are not both accepted.

#### TC-EDGE-03: Claim the `cudn_evpn` hub network after the owner's delete

##### Preconditions

- **Tier / owner:** Unit / [DEV].

Run `cudn_evpn`: a `create_subnet` while the owner Subnet is being deleted fails with `retryable: true` and claims the network once the owner's delete finishes.

---

## Provenance

Authored: draft @ design 0.15.0 - cd88680, workspace main @ 74219998b
Final: revise @ design 0.15.0 - 922de34, workspace main @ 032e75ead

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"922de34","source_repo":"032e75ead","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","respond","respond","respond","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
