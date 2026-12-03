---
title: vmaas-networking
authors:
  - dmanor@redhat.com
creation-date: 2026-07-08
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-1435
  - https://redhat.atlassian.net/browse/OSAC-6121
prd: "prd.md"
see-also:
  - "Unified Networking: /enhancements/OSAC-1433-unified-networking"
  - "Default Networking: /enhancements/OSAC-1433-default-networking"
  - "Network Manager Integration Contract: /enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md"
  - "OpenPERouter EVPN Kubernetes Manager: /enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md"
replaces:
  - N/A
superseded-by:
  - N/A
---

# VMaaS Networking

## Contents

- [Summary](#summary)
- [Motivation](#motivation)
  - [Goals](#goals)
  - [Non-Goals](#non-goals)
- [Proposal](#proposal)
  - [Workflow Description](#workflow-description)
    - [Create](#create)
    - [Delete](#delete)
    - [External access](#external-access)
  - [API Extensions](#api-extensions)
  - [Implementation Details/Notes/Constraints](#implementation-detailsnotesconstraints)
    - [Network attachment and validation](#network-attachment-and-validation)
    - [VM construction](#vm-construction)
    - [Guest network configuration](#guest-network-configuration)
    - [Network status and address discovery](#network-status-and-address-discovery)
    - [ExternalIPAttachment target `compute_instance`](#externalipattachment-target-compute_instance)
    - [Automatic external access](#automatic-external-access)
    - [Provider networking disabled](#provider-networking-disabled)
    - [Component responsibilities](#component-responsibilities)
    - [Workload service design checklist](#workload-service-design-checklist)
  - [Security Considerations](#security-considerations)
  - [Failure Handling and Recovery](#failure-handling-and-recovery)
  - [RBAC / Tenancy](#rbac--tenancy)
  - [Observability and Monitoring](#observability-and-monitoring)
  - [Risks and Mitigations](#risks-and-mitigations)
  - [Drawbacks](#drawbacks)
- [Edge cases that need handling](#edge-cases-that-need-handling)
  - [Restarts and job tracking](#restarts-and-job-tracking)
  - [Delete races](#delete-races)
  - [Additional interfaces](#additional-interfaces)
- [Alternatives (Not Implemented)](#alternatives-not-implemented)
- [Test Plan](#test-plan)
  - [Unit Tests](#unit-tests)
  - [Integration Tests](#integration-tests)
  - [E2E Tests](#e2e-tests)
  - [Edge-case tests (later)](#edge-case-tests-later)
- [Graduation Criteria](#graduation-criteria)
- [Upgrade and Downgrade Strategy](#upgrade-and-downgrade-strategy)
- [Version Skew Strategy](#version-skew-strategy)
- [Support Procedures](#support-procedures)
- [Infrastructure Needed](#infrastructure-needed)

## Summary

This design connects a ComputeInstance to its tenant Subnets, through one primary interface and zero to seven additional interfaces, with the [Unified Networking](/enhancements/OSAC-1433-unified-networking/design.md) resources and the [Network Manager Integration Contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md) ("the contract"), and lets a tenant request an ExternalIP for the primary interface in the create call. Requirements: [PRD](prd.md).

## Motivation

A VM needs its tenant networks and SecurityGroup policy before first boot. Some workloads need more than one network: besides the interface that carries the default route, they need interfaces on separate networks, for example a management or a storage network.

### Goals

- One primary interface and zero to seven additional interfaces per VM, chosen at creation; one network attachment per interface, each prepared before the VM exists.
- The interface role follows from the Subnet's VirtualNetwork ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)); the attachment has no role field.
- One VM shape per interface role for every OSAC Kubernetes Manager of that role.
- Every interface's address in ComputeInstance status: the primary interface's read only from KubeVirt, an additional interface's read only from its Fabric DHCP lease, or, on a static Subnet, the address the tenant set.
- Additional interfaces with addresses the tenant sets, on static Subnets, also where the fabric serves no VM DHCP, configured in the guest by OSAC at first boot for Linux and Windows ([Guest network configuration](#guest-network-configuration)).
- Optional automatic external access, on the primary interface, in the create call.

### Non-Goals

- CaaS and BMaaS networking ([CaaS](/enhancements/OSAC-1436-caas-networking/design.md), [BMaaS](/enhancements/OSAC-1437-bmaas-networking/design.md)).
- Manager behavior (the contract, and each Kubernetes Manager's own design).
- Adding, removing or changing an interface of an existing VM (hot-plug).
- A default route, an ExternalIP, or NAT on an additional interface, and tenant-set routes on an additional interface whose Subnet assigns addresses by DHCP.
- Network configuration inside the guest beyond what [Guest network configuration](#guest-network-configuration) writes at create: DNS, MTU, IPv6, or any change after the first boot.
- VM runtimes other than KubeVirt, and cross-cluster VM networking: one tenant's VMs on more than one cluster, or moving a tenant's VMs or networking between clusters ([cluster placement boundary](/enhancements/OSAC-1433-unified-networking/design.md#networking-hub-support-boundary)).

## Proposal

A VM has exactly one primary interface and up to seven additional interfaces. The primary interface is on a Subnet of a VirtualNetwork with interface role `primary`: it carries the default route and is the target of ExternalIPAttachments and automatic external access. Every other interface is additional, on a Subnet of a VirtualNetwork with interface role `additional`: it gets an address and the on-link route, plus the Subnet's host routes on a static Subnet. Its address comes from the Fabric's DHCP, or, on a static Subnet, is the address the tenant set for it ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)). The set of interfaces is fixed at creation.

The ComputeInstance controller creates one NetworkAttachment per interface before the VM:
- **Primary interface.** Its Kubernetes Manager returns a namespace on the tenant's assigned VM-hosting cluster whose primary network is the Subnet's network, and VMaaS creates the VM there. Once VMaaS discovers the VM's address on that interface, the Fabric Manager binds that address to the interface's SecurityGroups.
- **Additional interface.** Its Kubernetes Manager makes the Subnet's network attachable by name in that same namespace and returns the name; the Fabric Manager then makes its DHCP serve the interface's MAC address, which OSAC assigns, from the Subnet's fabric range, as for a bare-metal port. On a static Subnet the Fabric Manager instead gets the address the tenant set and runs no DHCP. Both happen before the VM exists. Once the VM runs, OSAC reads a DHCP interface's address from the Fabric's DHCP lease; a static interface's address is known from the start.

A VM with an additional interface gets its network configuration from OSAC at first boot: every interface by MAC address, DHCP or the static address and routes ([Guest network configuration](#guest-network-configuration)). VMaaS creates the VM only when every attachment is prepared. The VM is Ready only when every interface has its address: the primary one bound on the Fabric, every DHCP additional one leased, and every static one prepared. Delete removes automatic external access first, then the VM, then every NetworkAttachment.

**Standalone profile exception (OSAC-7436).** The flow below describes the paired-manager path. In a new VMaaS-only hub profile, the Kubernetes Manager alone applies the VM NetworkAttachment; there is no Fabric address bind or `WaitingForFabricBinding` step, and a VM has only its primary interface, because that profile has no additional-role VirtualNetworks. The OSAC-7436 design specifies standalone networking ownership, the installation-wide ExternalIP protocol/port limit, NATGateway and egress-guard behavior, and tenant-visible status during EgressIP reassignment. This profile does not add remote VM-hosting clusters. See the [OSAC-7436 design](/enhancements/OSAC-7436-kubernetes-only-k8s-manager-networking/design.md).

### Workflow Description

Actors: the Tenant User (public gRPC API or `osac` CLI) and the [components](#component-responsibilities). Starting state: provider networking is enabled, the NetworkClass is READY, and the [creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates) pass (including `DefaultNetworkingReady`); for automatic access, a READY ExternalIPPool has free capacity ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)); for an additional interface, the NetworkClass selects a Kubernetes Manager for additional-role VirtualNetworks ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#networkclass)), so the tenant has a READY Subnet and SecurityGroup on such a VirtualNetwork.

#### Create

1. The Tenant User creates a ComputeInstance:
   ```bash
   osac create computeinstance --template rhel9 --name my-vm \
     --network-attachment subnet=my-subnet,security-groups=sg-web,sg-db
   osac create computeinstance --template rhel9 --name my-vm2 --external-ip-attachment
   osac create computeinstance --template rhel9 --name my-vm3 \
     --network-attachment subnet=my-subnet,security-groups=sg-web \
     --network-attachment subnet=oob-subnet,security-groups=oob-sg
   osac create computeinstance --template rhel9 --name my-vm4 \
     --network-attachment subnet=static-subnet,security-groups=static-sg,ip=10.200.5.20
   ```
   Form 1 selects a Subnet and two SecurityGroups, each by name or API ID (`security-groups=` last); the CLI resolves a name with a List in the tenant and fails, sending nothing, when none or several match. Form 2 uses the tenant defaults and requests automatic external access (`auto_external_ip_attachment`). Form 3 repeats `--network-attachment`: `my-subnet` belongs to a primary-role VirtualNetwork and becomes the primary interface; `oob-subnet` belongs to an additional-role VirtualNetwork and becomes the additional interface `net1`. Without its first flag, form 3 gives the same additional interface and a primary interface on the tenant's default Subnet with the default SecurityGroup. Form 4 puts an additional interface on a static Subnet with the address `10.200.5.20` (`ip=`, required on a static Subnet and rejected on any other).
2. The fulfillment service resolves and validates the attachments, puts them in stored order (the primary attachment first), and checks the gates ([Network attachment and validation](#network-attachment-and-validation)); a failure rejects the create and stores nothing. Otherwise, in one transaction, it stores the ComputeInstance and, with automatic access and provider networking enabled, the automatic ExternalIP (PENDING) ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)), then creates their CRs.
3. The ComputeInstance feedback controller adds its finalizer `osac.openshift.io/computeinstance-feedback`. The ComputeInstance controller adds its finalizer `osac.openshift.io/computeinstance` and creates one NetworkAttachment per stored attachment, each with the same finalizer, the annotation `osac.openshift.io/tenant` copied from the ComputeInstance, `target` = `{kind: ComputeInstance, id: <API ID>}`, `subnet` = the attachment's Subnet API ID, and `securityGroups` = its SecurityGroup API IDs:
   - the primary interface (stored index 0): `computeinstance-<API ID>`, with `interface` = `{type: overlay}`, or `{type: overlay, name: tenant, macAddress: <MAC>}` when the VM has an additional interface;
   - the additional interface at stored index i (1 to 7): `computeinstance-<API ID>-net<i>`, with `interface` = `{type: overlay, name: net<i>, macAddress: <MAC>}`, plus `ipv4Address: <address>` on a static Subnet ([names and MAC addresses](#network-attachment-and-validation)).

   It sets `NetworkReady=False`, reason `NetworkAttachmentProgressing`.
4. **Primary interface.** The networking controller runs Kubernetes `apply_network_attachment` on the primary NetworkAttachment, again after each retryable failure; the manager binds the VM's interface to the policy objects of its SecurityGroups and returns `vm_attachment: {namespace}`.
   - Final failure or rejected result: the NetworkAttachment is `Ready=False`, reason `Failed`. The ComputeInstance controller reads the recorded eligibility of that attachment's Subnet. If `status.computeInstanceSupported` is explicitly `false`, it sets `NetworkReady=False`, reason `SubnetDoesNotSupportVMs`; otherwise it uses `NetworkAttachmentFailed`. It sets phase `Failed`, emits the Warning event matching the selected reason, and creates no VM. The fixed public message and classification rules are defined in [Network status](#network-status-and-address-discovery); eligibility does not gate the create or prevent the apply from running.
   - Result accepted ([Security Considerations](#security-considerations)): the networking controller records `status.vmAttachment`; the NetworkAttachment stays `Ready=False`, reason `Progressing`, until the Fabric bind (step 8).
5. **Additional interfaces.** Once step 4's result is recorded, the networking controller prepares every additional NetworkAttachment, in parallel with the others, with two tasks, each run again after each retryable failure:
   1. Kubernetes `apply_network_attachment` on the attachment's own Kubernetes Manager, with the interface name and MAC address and with `vm_namespace` = the namespace of step 4 ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)). The manager puts the interface's SecurityGroup policy in place in that namespace, makes the Subnet's network attachable there by name, and returns `vm_attachment: {namespace, network}`. The networking controller accepts the result as [Security Considerations](#security-considerations) states and records `status.vmAttachment`.
   2. Fabric `apply_network_attachment` with the MAC address in its input ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-apply_network_attachment--delete_network_attachment)). On a DHCP Subnet, as for a bare-metal port, the Fabric Manager checks that the Subnet's `physical_ipv4_cidrs` has room and makes sure its DHCP serves that MAC address an address from that range, the same one while the attachment exists. On a static Subnet (`vm_services.dhcp: none`) the input also has `interface.ipv4_address`, the tenant's address; the Fabric Manager runs no DHCP. In both cases it binds the interface to the policy objects of its SecurityGroups, or skips the bind when its fabric does not enforce SecurityGroups.

   - Final failure or rejected result of either task: the NetworkAttachment is `Ready=False`, reason `Failed`, and the ComputeInstance controller handles it as in step 4, with that attachment's Subnet; a Fabric failure always uses `NetworkAttachmentFailed`. No VM is created. The VM's other NetworkAttachments keep their state until the tenant deletes the ComputeInstance.
   - Both succeeded: the NetworkAttachment is `Ready=True`, reason `Succeeded`. On a static Subnet the ComputeInstance controller then writes the tenant's address to that interface's status entry ([Network status](#network-status-and-address-discovery)).
6. When the primary NetworkAttachment has `status.vmAttachment` and every additional NetworkAttachment is Ready, the ComputeInstance controller sets `NetworkReady=False`, reason `VMNotRunning`. Only then does it run the `ocp_virt_vm` provision job. It tracks the job in the ComputeInstance `status.jobs` (task `provision`, `manager: none`) like a manager job ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)); the job template sets the §4.7 AAP job timeout. The job creates the DataVolumes, Secrets, and VM in the namespace of step 4 with the requested run strategy, one interface per attachment ([VM construction](#vm-construction)), and, for a VM with an additional interface, the guest network configuration ([Guest network configuration](#guest-network-configuration)). It is idempotent by VM name and the `osac.openshift.io/compute-instance-id` label: a rerun keeps existing objects and creates only missing ones.
   - A failed provision job is final: the entry is `Failed` with the message, phase `Failed`, `Provisioned=False`, reason `ProvisioningFailed`; the tenant deletes the ComputeInstance. A failed job with the same spec stays final; a new spec runs it again as the next attempt.
   - Exception: an infrastructure failure that [contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors) retries (for example AAP `error` or the job timeout) sets the entry to `Retrying`; the job runs again after the §4.7 backoff.
7. When the VirtualMachineInstance (VMI) is `Running`: `NetworkReady=False`, reason `WaitingForIPAddress`. When the VMI reports the primary interface's address, the controller writes it to status ([Network status](#network-status-and-address-discovery)) and sets `NetworkReady=False`, reason `WaitingForFabricBinding`.
8. Once that address is in the ComputeInstance status, the networking controller runs Fabric `apply_network_attachment` on the primary NetworkAttachment with that address in its input ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-apply_network_attachment--delete_network_attachment)), again after each retryable failure. The Fabric Manager binds the address to the policy objects of the interface's SecurityGroups, or does nothing when its fabric does not enforce SecurityGroups.
   - Final failure: the NetworkAttachment is `Ready=False`, reason `Failed`. The ComputeInstance controller sets `NetworkReady=False`, reason `NetworkAttachmentFailed`, and phase `Failed`, and emits `NetworkAttachmentFailed`; the VM stays until the tenant deletes the ComputeInstance.
   - Success: the NetworkAttachment is `Ready=True`, reason `Succeeded`. The ComputeInstance controller emits `NetworkAttached`. When every additional interface already has its address (step 5 for a static one, step 9 for a DHCP one), or the VM has none, it sets `NetworkReady=True`, reason `IPDiscovered`, then `Ready=True`; otherwise `NetworkReady=False`, reason `WaitingForDHCPLease`.
9. **Additional interface addresses.** Also from the moment the VMI is `Running` (the ComputeInstance's `NetworkReady` reason has left `VMNotRunning`), the networking controller runs Fabric `query_dhcp_lease` for every additional NetworkAttachment on a DHCP Subnet, by its MAC address ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-query_dhcp_lease)), while the VMI is `Running`, until a lease is recorded. It records an accepted lease in the NetworkAttachment's `status.dhcpLease`, and the ComputeInstance controller writes the leased address to that interface's status entry ([Network status](#network-status-and-address-discovery)). This step never changes the NetworkAttachment's `Ready` condition. No query runs for an interface on a static Subnet. The VM is not Ready until every additional interface has its address: when the last lease is recorded and the primary interface is bound, the ComputeInstance controller sets `NetworkReady=True`, reason `IPDiscovered`, then `Ready=True`. A guest that asks for no address on a DHCP interface keeps the VM at `WaitingForDHCPLease` ([Guest network configuration](#guest-network-configuration)). A final query failure or a rejected result sets `NetworkReady=False`, reason `NetworkAttachmentFailed`, and phase `Failed`; the VM stays until the tenant deletes the ComputeInstance.
10. In parallel with steps 3–9, the networking controller runs Fabric `create_external_ip`; the automatic ExternalIP becomes ALLOCATED, or FAILED after a final failure.
11. When it is ALLOCATED and the [endpoint is ready](#externalipattachment-target-compute_instance), the fulfillment service's automatic ExternalIPAttachment controller creates the ExternalIPAttachment `auto-eipa-<ExternalIP API ID>` ([Automatic external access](#automatic-external-access)). The networking controller builds `destination` from the primary interface's address, records it in `status.destination`, and runs Fabric `attach_external_ip`; the ExternalIPAttachment becomes READY, or FAILED after a final failure.

```mermaid
sequenceDiagram
    actor U as Tenant User
    participant F as Fulfillment service
    participant CI as ComputeInstance controller
    participant FB as Feedback controllers (per kind)
    participant N as Networking controller
    participant K as AAP: Kubernetes Manager (primary role)
    participant AK as AAP: Kubernetes Manager (additional role)
    participant FM as AAP: Fabric Manager
    participant V as AAP: ocp_virt_vm
    participant KV as KubeVirt
    U->>F: Create ComputeInstance (network_attachments, auto_external_ip_attachment)
    F->>F: Resolve defaults, validate, order primary first, check gates
    break gate or validation fails
        F-->>U: Error, nothing stored
    end
    F->>F: One transaction: ComputeInstance and, if requested, the automatic ExternalIP (PENDING)
    F-->>U: ComputeInstance
    F->>CI: Create ComputeInstance CR
    FB->>FB: Add finalizer osac.openshift.io/computeinstance-feedback
    par Attachments and VM
        CI->>CI: Add finalizer osac.openshift.io/computeinstance
        CI->>N: Create NetworkAttachment computeinstance-(API ID), and computeinstance-(API ID)-net(i) per additional interface
        CI->>CI: NetworkReady=False, NetworkAttachmentProgressing
        loop retryable failure, with backoff
            N->>K: apply_network_attachment (overlay, target, SecurityGroup API IDs)
        end
        alt final failure or rejected result
            N-->>CI: NetworkAttachment Ready=False, Failed
            alt the attachment's Subnet records VM support false
                CI->>CI: NetworkReady=False, SubnetDoesNotSupportVMs, phase Failed, no VM
            else VM support true or unknown
                CI->>CI: NetworkReady=False, NetworkAttachmentFailed, phase Failed, no VM
            end
        else result accepted
            K-->>N: vm_attachment {namespace}
            N-->>CI: status.vmAttachment recorded, NetworkAttachment Ready=False, Progressing
            opt additional interfaces, each in parallel with the others
                loop retryable failure, with backoff
                    N->>AK: apply_network_attachment (overlay, net(i), MAC, vm_namespace, SecurityGroup API IDs)
                end
                AK-->>N: vm_attachment {namespace, network}
                loop retryable failure, with backoff
                    N->>FM: apply_network_attachment (overlay, net(i), MAC, static Subnet: ipv4_address, SecurityGroup API IDs)
                end
                N-->>CI: NetworkAttachment computeinstance-(API ID)-net(i) Ready=True, Succeeded
                opt static Subnet
                    CI->>CI: Write the tenant's address to the interface's status entry
                end
            end
            alt an additional interface's apply fails finally or its result is rejected
                N-->>CI: NetworkAttachment computeinstance-(API ID)-net(i) Ready=False, Failed
                CI->>CI: NetworkReady=False, NetworkAttachmentFailed or SubnetDoesNotSupportVMs, phase Failed, no VM
            else every attachment prepared
                CI->>CI: NetworkReady=False, VMNotRunning
                loop retryable infrastructure failure, with backoff
                    CI->>V: Provision job (status.jobs entry provision, manager none), vm_network, guest network configuration
                end
                alt provision job fails
                    V-->>CI: Job failed
                    CI->>CI: Entry Failed, phase Failed, Provisioned=False, ProvisioningFailed
                else job succeeds
                    V->>KV: Create DataVolumes, Secrets, VirtualMachine (name = ComputeInstance CR name) in namespace
                    KV-->>CI: VMI Running
                    CI->>CI: NetworkReady=False, WaitingForIPAddress
                    par Primary interface
                        KV-->>CI: VMI tenant interface reports an IPv4 address in the overlay range
                        CI->>CI: Write IP to status, NetworkReady=False, WaitingForFabricBinding
                        loop retryable failure, with backoff
                            N->>FM: apply_network_attachment (overlay, target, VM address, SecurityGroup API IDs)
                        end
                        alt final failure
                            N-->>CI: NetworkAttachment Ready=False, Failed
                            CI->>CI: NetworkReady=False, NetworkAttachmentFailed, phase Failed
                        else success
                            N-->>CI: NetworkAttachment Ready=True, Succeeded
                            CI->>CI: Event NetworkAttached; NetworkReady=True, IPDiscovered, Ready=True once every additional interface has its address
                        end
                    and Each additional interface on a DHCP Subnet (gates NetworkReady and Ready)
                        loop no lease yet, with backoff
                            N->>FM: query_dhcp_lease (overlay, net(i), MAC)
                        end
                        FM-->>N: dhcp_lease {ip_address, mac_address}
                        N-->>CI: status.dhcpLease recorded on computeinstance-(API ID)-net(i)
                        CI->>CI: Write the leased address to the interface's status entry
                    end
                end
            end
        end
        FB->>F: Signal
        F->>F: Read ComputeInstance status
    and Automatic ExternalIP
        opt automatic ExternalIP stored
            F->>N: Create automatic ExternalIP CR
            loop retryable failure, with backoff
                N->>FM: create_external_ip
            end
            alt final failure
                FM-->>N: osac_error
                FB->>F: Signal
                F->>F: ExternalIP FAILED, VM keeps working without external access
            else success
                FM-->>N: external_ip {address}
                FB->>F: Signal
                F->>F: ExternalIP ALLOCATED
            end
        end
    end
    opt automatic ExternalIP ALLOCATED and endpoint ready
        F->>N: Create ExternalIPAttachment CR auto-eipa-(ExternalIP API ID)
        N->>N: Build destination from the primary interface's address, record status.destination
        loop retryable failure, with backoff
            N->>FM: attach_external_ip (destination)
        end
        alt final failure
            FB->>F: Signal
            F->>F: ExternalIPAttachment FAILED, VM keeps working without external access
        else success
            FB->>F: Signal
            F->>F: ExternalIPAttachment READY
        end
    end
```

#### Delete

1. The Tenant User deletes the ComputeInstance. The [deletion guard](/enhancements/OSAC-1433-unified-networking/design.md#deletion-dependency-guards) rejects it with `FAILED_PRECONDITION` while a manual ExternalIPAttachment targets it; otherwise the state becomes DELETING ([until the record is removed](/enhancements/OSAC-1433-unified-networking/design.md#status)). A Delete of a DELETING ComputeInstance returns OK.
2. The fulfillment service deletes the automatic ExternalIPAttachment, then the automatic ExternalIP, then the ComputeInstance CR, each once the previous is gone ([Unified order](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)). Jobs and retries follow [contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership).
3. The ComputeInstance controller sets phase `Deleting` and `Ready=False`, reason `Deleting`. From the deletionTimestamp on, it creates no NetworkAttachment and starts no provision job.
4. The controller removes the VM from its namespace, `status.virtualMachineReference.namespace` ([VM construction](#vm-construction)):
   - It cancels a running provision job and waits until AAP reports it ended.
   - If no provision job ever started, no VM exists and it skips the deprovision job.
   - Otherwise it runs the deprovision job with the provision `vm_network`, tracked like the provision job (task `deprovision`, `manager: none`). The job deletes the VM by name, and its DataVolumes and Secrets by the label `osac.openshift.io/compute-instance-id: <API ID>`. A failed deprovision job, whatever the cause, retries with the §4.7 backoff until it succeeds; the entry shows the message, and the ComputeInstance stays DELETING.
   - Then the controller waits until the VM and VMI (by name) and the virt-launcher pod, DataVolumes, and Secrets (by label) are gone from that namespace.
5. The controller deletes every NetworkAttachment of the VM: `computeinstance-<API ID>` and each `computeinstance-<API ID>-net<i>`, in any order. For each one, the networking controller cancels a running apply or `query_dhcp_lease` job ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)), runs Fabric `delete_network_attachment`, then Kubernetes `delete_network_attachment` on the Kubernetes Manager the attachment recorded, each until it succeeds and only on a manager whose apply job ever started, then removes its finalizer `osac.openshift.io/networkattachment`. An additional interface's Fabric delete also releases the address of its MAC address. The primary interface's Kubernetes Manager may delete its namespace, but only after every NetworkAttachment of the VM is deleted (`cudn_evpn` removes its namespace only in Kubernetes `delete_virtual_network`). With [provider networking disabled](#provider-networking-disabled) there is no NetworkAttachment, and steps 5 and 6 are skipped.
6. When only `osac.openshift.io/computeinstance` remains on a NetworkAttachment, the ComputeInstance controller removes that finalizer from it.
7. When every NetworkAttachment is gone, the controller removes `osac.openshift.io/computeinstance` from the ComputeInstance CR. The ComputeInstance feedback controller removes `osac.openshift.io/computeinstance-feedback` last, as [Unified](/enhancements/OSAC-1433-unified-networking/design.md#hub-crs) defines, and the fulfillment service removes the record. No step patches the VM.

```mermaid
sequenceDiagram
    actor U as Tenant User
    participant F as Fulfillment service
    participant CI as ComputeInstance controller
    participant FB as Feedback controllers (per kind)
    participant N as Networking controller
    participant FM as AAP: Fabric Manager
    participant K as AAP: Kubernetes Managers
    participant V as AAP: ocp_virt_vm
    participant KV as KubeVirt
    U->>F: Delete ComputeInstance
    break a manual ExternalIPAttachment targets it
        F-->>U: FAILED_PRECONDITION with the blocking IDs
    end
    F->>F: State DELETING
    opt automatic ExternalIP exists
        opt automatic ExternalIPAttachment exists
            F->>N: Delete ExternalIPAttachment CR auto-eipa-(ExternalIP API ID)
            alt an attach job started
                opt attach job running
                    N->>FM: Cancel the attach job in AAP, wait until it ended
                end
                loop until success, with backoff
                    N->>FM: detach_external_ip
                end
            else no attach job started
                N->>N: Remove its finalizer without a task
            end
            FB->>F: Signal, ExternalIPAttachment CR gone
        end
        F->>N: Delete automatic ExternalIP CR
        alt a create job started
            opt create job running
                N->>FM: Cancel the create job in AAP, wait until it ended
            end
            loop until success, with backoff
                N->>FM: delete_external_ip
            end
        else no create job started
            N->>N: Remove its finalizer without a task
        end
        FB->>F: Signal, ExternalIP CR gone
    end
    F->>CI: Delete ComputeInstance CR
    CI->>CI: Phase Deleting, Ready=False (Deleting)
    opt provision job running
        CI->>V: Cancel the provision job in AAP, wait until it ended
    end
    opt a provision job ever started
        loop any failure, with backoff, until success
            CI->>V: Deprovision job (status.jobs entry deprovision, manager none), vm_network
        end
        V->>KV: Delete VirtualMachine by name, DataVolumes and Secrets by label osac.openshift.io/compute-instance-id
        CI->>CI: Wait until gone: VM, VMI (by name), virt-launcher pod, DataVolumes, Secrets (by label)
    end
    opt NetworkAttachments exist (never with provider networking disabled)
        loop each NetworkAttachment of the VM, in any order
            CI->>N: Delete NetworkAttachment computeinstance-(API ID) or computeinstance-(API ID)-net(i)
            opt an apply or query_dhcp_lease job running (Fabric or Kubernetes)
                N->>N: Cancel it in AAP, wait until it ended
            end
            opt a Fabric apply job ever started
                loop until success, with backoff
                    N->>FM: delete_network_attachment (overlay)
                end
            end
            opt a Kubernetes apply job ever started
                loop until success, with backoff
                    N->>K: delete_network_attachment (overlay), on the attachment's recorded Kubernetes Manager
                end
            end
            N->>N: Remove osac.openshift.io/networkattachment
            CI->>CI: Remove osac.openshift.io/computeinstance from the NetworkAttachment
        end
    end
    CI->>CI: Remove finalizer osac.openshift.io/computeinstance from the ComputeInstance CR
    FB->>FB: Remove osac.openshift.io/computeinstance-feedback last
    FB->>F: Signal
    F->>F: ComputeInstance CR gone, remove record
```

#### External access

A Tenant User can expose a ready VM through an ExternalIP. `--externalip` and `--compute-instance` take a name or an ID:

```bash
osac create externalip --pool external-pool-1 --name my-ip
osac create externalipattachment --externalip my-ip --compute-instance my-vm --name vm-att
```

The ExternalIPAttachment always reaches the VM's primary interface; an additional interface has no external access. The attach needs a [ready endpoint](#externalipattachment-target-compute_instance); before that it fails with `FAILED_PRECONDITION`. `--external-ip-attachment` makes OSAC attach once the endpoint is ready ([Automatic external access](#automatic-external-access)).

### API Extensions

- **fulfillment-service fields:** `ComputeInstanceSpec.network_attachments` (14, `repeated ComputeNetworkAttachment {subnet, security_groups, ipv4_address}`, at most 8 entries: the primary attachment and up to seven additional ones, stored with the primary attachment first; `ipv4_address` is new, the address the tenant sets for an interface on a static Subnet) and `auto_external_ip_attachment` (18); `ComputeInstanceStatus.internal_ip_address` (3, the primary interface's address) and `compute_network_attachment_statuses` (8, `{subnet_ref, ip_address}`, one entry per attachment in stored order). No other field or message is added: the interface role comes from the VirtualNetwork ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)), and the addressing mode and host routes from the Subnet ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)).
- **osac-cli:** `--network-attachment` may repeat, up to 8 times, and takes `ip=<address>` for an interface on a static Subnet. `osac describe computeinstance` prints one row per interface, in stored order, with the columns `NAME` (`tenant`, `net1` …), `ROLE` (`primary` or `additional`), `VIRTUAL NETWORK`, `SUBNET`, and `ADDRESS` (empty until known); `osac get computeinstance` keeps one `IP` column, the primary interface's address.
- **fulfillment-service, new:** `COMPUTE_INSTANCE_CONDITION_TYPE_NETWORK_READY = 9` in the public and private `ComputeInstanceConditionType`, mapped from the hub condition `NetworkReady`.
- **osac-operator ComputeInstance CRD:** `spec.networkAttachments` ([validation](#network-attachment-and-validation)); condition type `NetworkReady`; the API ID label `osac.openshift.io/computeinstance-uuid` ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#hub-crs)); `status.jobs` for the `ocp_virt_vm` provision and deprovision jobs, in the `NetworkJobStatus` shape of [contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership), Job tracking. Finalizers: `osac.openshift.io/computeinstance` (ComputeInstance controller; also on the NetworkAttachment) and `osac.openshift.io/computeinstance-feedback` (ComputeInstance feedback controller; removed last).
- **NetworkAttachment** ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#networkattachment)): VMaaS creates and deletes the overlay kind, one per attachment; an additional interface's has `spec.interface.name` and `spec.interface.macAddress`, plus `spec.interface.ipv4Address` on a static Subnet, and its status carries `vmAttachment.network` and, on a DHCP Subnet, `dhcpLease`. The primary interface's has `spec.interface.name: tenant` and `spec.interface.macAddress` when the VM has an additional interface. The networking controller runs each one's tasks on the Kubernetes Manager it recorded and on the Fabric Manager.
- **Controllers down:** without the networking controller, no NetworkAttachment becomes Ready, no VM is created, and no additional interface's address is reported.

### Implementation Details/Notes/Constraints

#### Network attachment and validation

The fulfillment service applies the [Unified defaulting table](/enhancements/OSAC-1433-unified-networking/design.md#network-attachment-field-presence-and-defaulting), [creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates), and [error codes](/enhancements/OSAC-1433-unified-networking/design.md#error-codes). For a ComputeInstance it resolves and checks the list in this order, before anything is stored:

1. It resolves each entry as the Unified defaulting table states, entry by entry. An additional entry without SecurityGroups is rejected here (first row of the table below), before the list rules.
2. If no entry uses a primary-role VirtualNetwork, it adds the tenant's default Subnet and default SecurityGroup as the primary attachment. So a request whose only entry is on an additional-role Subnet gives a VM with the default primary interface and one additional interface.
3. It applies the remaining checks of the table below, in table order.
4. It applies the gates: every resolved Subnet and SecurityGroup is READY.

| Check | Error |
|---|---|
| An additional entry without SecurityGroups of its VirtualNetwork (the Unified rule for a Subnet outside the tenant's default VirtualNetwork; rejected in step 1) | `INVALID_ARGUMENT` |
| More than one entry on primary-role VirtualNetworks | `INVALID_ARGUMENT`, message "exactly one network attachment must use a VirtualNetwork with interface role primary" |
| Two entries in one VirtualNetwork | `INVALID_ARGUMENT`, message "at most one network attachment per VirtualNetwork" |
| Two entries whose Subnet CIDRs overlap | `INVALID_ARGUMENT`, message "network attachments have overlapping Subnet CIDRs" |
| More than 8 entries, counting a primary attachment added in step 2 | `INVALID_ARGUMENT`, message "at most 8 network attachments are supported" |
| A ninth `--network-attachment` (CLI, before sending) | Rejected by the CLI |
| An entry on a static Subnet without `ipv4_address`, an entry on any other Subnet with one, an address outside the Subnet or equal to its network, broadcast or gateway address, an address another stored attachment on the Subnet holds, or host routes of the VM's static Subnets that overlap each other or another attachment's Subnet CIDR | The errors of the [Unified rules](/enhancements/OSAC-1433-unified-networking/design.md#network-attachment-field-presence-and-defaulting) (`INVALID_ARGUMENT`, or `ALREADY_EXISTS` for an address in use) |
| A Windows guest whose tenant Unattend.xml already has a `Microsoft-Windows-TCPIP` component in the `specialize` pass, or does not parse, when an entry is on a static Subnet ([Guest network configuration](#guest-network-configuration)) | `INVALID_ARGUMENT`, message "the Unattend.xml already configures TCP/IP; remove it or use DHCP Subnets" (unparseable: "the Unattend.xml is not valid XML") |
| Update of `network_attachments` or `auto_external_ip_attachment` (recreate the VM instead) | `INVALID_ARGUMENT` |

The same Subnet twice is two entries in one VirtualNetwork, so a VM attaches at most once to a Subnet, and (`target`, `subnet`) identifies an attachment.

A deployment without a Kubernetes Manager cannot enable VMaaS ([Unified — Subnet address plan](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-plan) Validation), so a ComputeInstance call there fails with OSAC-3046's `UNAVAILABLE` ("the vmaas service is not enabled on this server"; PRD FR-5).

**Interface roles.** The attachment on a primary-role VirtualNetwork is the VM's primary interface and its default route; every other attachment is an additional interface. There is no primary field: the role is the interface role of the Subnet's VirtualNetwork, fixed when that VirtualNetwork was created ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork); [Alternatives](#alternatives-not-implemented) explains why).

**Stored order.** The fulfillment service stores the primary attachment first, then the additional ones in request order. So `network_attachments[0]` and `compute_network_attachment_statuses[0]` are always the primary interface, whatever the request order.

**Interface names and MAC addresses.** The primary interface is named `tenant`. The additional interface at stored index i (1 to 7) is named `net<i>` (`net1` … `net7`); the list is immutable, so a name never changes. The ComputeInstance controller assigns each additional interface's MAC address: `02:` followed by the first five bytes of SHA-256("<ComputeInstance API ID>/<Subnet API ID>"), a locally administered unicast address that is the same after every controller restart. On a VM that has an additional interface it assigns the primary interface's MAC address the same way, from the primary Subnet's API ID, because the [guest network configuration](#guest-network-configuration) names every interface by MAC address; on any other VM, KubeVirt assigns it. Two interfaces in one Subnet can derive the same MAC address (40 hashed bits: below one in a million for a Subnet with 1,000 such interfaces). Before the first task of a NetworkAttachment whose MAC address OSAC assigned, the networking controller checks that no other NetworkAttachment on the same Subnet has its MAC address; when one has, the second attachment fails finally without a task: `NetworkReady=False`, reason `NetworkAttachmentFailed`, phase `Failed`, and no VM is created; the first VM is unaffected. The tenant deletes the ComputeInstance and creates it again; the new API ID gives a new MAC address.

**Deletion guards.** A Subnet or SecurityGroup delete is rejected while any entry of a ComputeInstance's stored list references it ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#deletion-dependency-guards)).

The CRD mirrors the attachments, in stored order, as `spec.networkAttachments[]` with `subnetRef`, `securityGroupRefs` (API IDs, never names), and `ipv4Address` on a static Subnet. Two rules check it; the CRD checks no interface role, because the fulfillment service already did:
- on `networkAttachments`: `maxItems: 8`;
- on `spec`, in CEL: `has(self.networkAttachments) == has(oldSelf.networkAttachments) && (!has(self.networkAttachments) || self.networkAttachments == oldSelf.networkAttachments)` (message "networkAttachments are immutable after creation"). It sits on `spec` because a `self == oldSelf` rule on the field does not run when the field is added or removed.

#### VM construction

The primary interface's Kubernetes Manager owns the namespace; VMaaS owns the VM, whose `metadata.name` is the hub ComputeInstance CR name. The controller passes one networking input to `ocp_virt_vm`: `vm_network: {namespace, networks, interfaces, labels}`, and the cluster the job must act on: `cluster: {id: <assigned VM-hosting cluster name>}`, copied from the ComputeInstance's immutable `osac.openshift.io/vm-cluster` annotation ([OSAC-7305 design §4.1.4](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#414-network-task-targeting)). The shape is the networking contract's `cluster` key ([contract §4.5](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#45-task-input)): the job reads the kubeconfig mounted for that `id`, never a deployment-wide one, and the input carries no credential, token, server URL, or CA. This document owns that targeting for the VM job.

- `namespace` = the primary NetworkAttachment's `status.vmAttachment.namespace`; every additional NetworkAttachment records the same namespace. The ComputeInstance's `status.virtualMachineReference` (`namespace` and `kubeVirtVirtualMachineName`, read by [OSAC-55 snapshots](/enhancements/OSAC-55-vm-snapshots/README.md)) holds the VM's namespace and name. The ComputeInstance controller writes it, from `vm_network.namespace` and the CR name, in the same status update that records the CR's first provision entry (before the launch call).
- `networks` = one entry per attachment, in stored order, for `spec.template.spec.networks`: `{name: tenant, pod: {}}` for the primary interface, and `{name: net<i>, multus: {networkName: <network>}}` for each additional interface, where `<network>` is its NetworkAttachment's `status.vmAttachment.network`.
- `interfaces` = one entry per attachment, in the same order, for `spec.template.spec.domain.devices.interfaces`: `{name: tenant, binding: {name: l2bridge}}` for the primary interface, with `macAddress: <MAC>` added when the VM has an additional interface, and `{name: net<i>, bridge: {}, macAddress: <MAC>}` for each additional interface, with its NetworkAttachment's `spec.interface.macAddress`.
- for a VM with an additional interface, the guest network configuration ([Guest network configuration](#guest-network-configuration)): `network_data` for a Linux guest, or `unattend_tcpip` for a Windows guest.
- `labels` = `{osac.openshift.io/compute-instance-id: <ComputeInstance API ID>}`, merged into `spec.template.metadata.labels` and set on the DataVolumes and Secrets.

For Linux and Windows, the job replaces the template's default `networks` and `interfaces` with these and keeps them on later reconciles. The VM also has the label `osac.openshift.io/computeinstance: <hub CR name>` (not the finalizer of that name), which no manager uses. The template has no other networking logic. A VM with one additional interface:

```yaml
metadata:
  name: <hub CR name>
  namespace: osac-vn-<VirtualNetwork API ID>              # from the primary interface's vmAttachment
spec:
  runStrategy: Always                   # as requested
  template:
    metadata:
      labels:
        osac.openshift.io/computeinstance: <hub CR name>
        osac.openshift.io/compute-instance-id: <ComputeInstance API ID>
    spec:
      networks:
        - {name: tenant, pod: {}}
        - {name: net1, multus: {networkName: <network>}}             # from net1's vmAttachment.network
      domain:
        devices:
          interfaces:
            - {name: tenant, binding: {name: l2bridge}, macAddress: "02:6f:7e:8d:9c:0b"}   # from the primary spec.interface.macAddress
            - {name: net1, bridge: {}, macAddress: "02:1a:2b:3c:4d:5e"}   # from net1's spec.interface.macAddress
      volumes:
        - name: cloudinit
          cloudInitConfigDrive:
            userData: <tenant user data, when given>
            networkData: <network_data, Guest network configuration>
```

**How the VM reaches the Subnet: primary interface.** The VM spec never names the network; the Kubernetes Manager makes the Subnet's network the returned namespace's primary network. With OSAC's [`cudn_evpn`](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md), that is a primary Layer2 EVPN ClusterUserDefinedNetwork selecting the namespace ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#osac-kubernetes-manager-tasks-osac-internal)); `pod: {}` is that user-defined network and `l2bridge` gives the VM a plain L2 interface on it.

**How the VM reaches the Subnet: additional interface.** The Kubernetes Manager for additional-role VirtualNetworks makes the Subnet's network attachable by name in the VM's namespace: `vm_attachment.network` names a NetworkAttachmentDefinition there ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)). `multus: {networkName: <network>}` plugs the interface into it, and `bridge: {}` gives the VM a plain L2 interface with the MAC address OSAC assigned. On such a Subnet the fabric serves the gateway, and on a DHCP Subnet also DHCP, which offers no default route ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)); on a static Subnet the guest gets its address from the guest network configuration. OSAC's manager for this role is `openperouter_evpn`; how it builds the network is [its design's](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md).

**Why only a namespace and a network name.** OSAC validates two small values, and one VM shape per interface role works with every OSAC Kubernetes Manager of that role.

**DataVolumes.** The root disk uses a registry source with `source.registry.pullMethod: node`, so the node pulls the image and the import needs no tenant network. Additional disks use `source.blank`. VM create uses no other source type.

#### Guest network configuration

OSAC writes the network configuration of every VM that has an additional interface, once, at create; the guest applies it at its first boot. OSAC never changes it afterwards: the attachments and the Subnet's mode and host routes are immutable. A VM with only its primary interface gets no network configuration from OSAC, and its guest uses DHCP on that interface as it would anyway. The guest OS family of the ComputeInstance selects the format: Windows uses the Unattend.xml answer file; any other family, an unset one included, is treated as a cloud-init Linux guest.

Every interface is named by the MAC address OSAC assigned to it ([Interface names and MAC addresses](#network-attachment-and-validation)), so the configuration does not depend on how the guest names its interfaces:

| Interface | Configuration |
|---|---|
| Primary (`tenant`) | DHCP, with the default route and the DNS servers it offers. |
| Additional, on a DHCP Subnet | DHCP. The Fabric DHCP offers no router and no DNS servers on it ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)), so the guest keeps the default route and resolver of the primary interface. |
| Additional, on a static Subnet | The address the tenant set, with the Subnet's prefix length; no gateway and no DNS servers; one route per entry of the Subnet's `ipv4_host_routes`, each through the Subnet's `gateway_ipv4` ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)). |

The MTU is the guest's default for every interface.

**Linux (cloud-init).** The ComputeInstance controller renders the table as cloud-init network configuration matched by MAC address, and `ocp_virt_vm` puts it in the `networkData` of the VM's cloud-init volume, `cloudInitConfigDrive`, next to the tenant's user data and SSH key. A VM without user data or an SSH key still gets the ConfigDrive volume, carrying only `networkData`. The image must run cloud-init with network configuration enabled; an image that disables it, or one that boots with Ignition instead of cloud-init, ignores the configuration: its static interfaces have no address in the guest and its DHCP additional interfaces depend on the image's own network settings.

**Windows (Unattend.xml).** Windows runs DHCP on every interface it is not told about, so OSAC writes only the static interfaces: a `Microsoft-Windows-TCPIP` component in the `specialize` pass with one `Interface` per additional interface on a static Subnet: `Identifier` = its MAC address in the Windows form (`02-1A-2B-3C-4D-5E`), `Ipv4Settings` with DHCP off, `UnicastIpAddresses` = `<address>/<prefix length>`, and one `Route` per host route with `NextHopAddress` = `gateway_ipv4`. The ComputeInstance controller renders the component, and `ocp_virt_vm` writes it into the sysprep Secret it creates for the VM: into the tenant's Unattend.xml ([OSAC-4705](/enhancements/OSAC-4705-windows-vm-unattend-xml/design.md)), inline or from the tenant's user-data Secret, or, without one, into an Unattend.xml with only that component. The tenant's Secret is never changed. The fulfillment service rejects the create when the tenant's file does not parse, or already has a `Microsoft-Windows-TCPIP` component in the `specialize` pass, because OSAC would have to guess how to merge two interface configurations ([validation](#network-attachment-and-validation)). A VM without a static interface keeps the tenant's file unchanged. This component is the one exception to OSAC-4705's goal G-4 (no platform-generated Unattend.xml) and non-goal N-1 (no Unattend.xml content from OSAC-managed fields); that design needs the same exception. Windows reads the file only on a sysprepped (generalized) image; a non-sysprepped image ignores it, and its static interfaces have no address in the guest.

**What the status can show.** OSAC cannot see whether the guest applied the configuration. A DHCP interface's address appears only once the guest has a lease, so a guest that asks for no address keeps the VM not Ready ([Network status](#network-status-and-address-discovery)). A static interface's status shows the address the tenant set as soon as its NetworkAttachment is Ready, whether or not the guest uses it.

#### Network status and address discovery

`status.computeNetworkAttachmentStatuses` (API `compute_network_attachment_statuses`) has one entry per attachment, in stored order, from the moment the controller creates the NetworkAttachments: `{subnetRef: <Subnet API ID>, ipAddress: <address>}`, with `ipAddress` empty until the address is known.

**Primary interface.** The Kubernetes Manager's DHCP gives the guest an address from the Subnet's overlay range ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing), recorded in the Subnet CR `status.ipam`); OSAC never queries that DHCP. The controller reads the VMI `status.interfaces` entry whose `name` is the VM's `pod` network name (`tenant`) and takes the first IPv4 address in its `ipAddresses` that lies in the overlay range. It ignores every other entry, including the additional interfaces' entries and guest-only interfaces from the QEMU guest agent. The NetworkAttachment stores no address. The controller writes the address to:
- `status.computeNetworkAttachmentStatuses[0].ipAddress` (API `compute_network_attachment_statuses[0].ip_address`);
- `status.ipAddress` (API `internal_ip_address`).

**Additional interfaces on a static Subnet.** The address is the one the tenant set, known before the VM exists. When the NetworkAttachment is Ready, the ComputeInstance controller copies `spec.interface.ipv4Address` to `status.computeNetworkAttachmentStatuses[i].ipAddress` (API `compute_network_attachment_statuses[i].ip_address`), the entry at the attachment's stored index. No query runs, and the interface never holds the VM at `WaitingForDHCPLease`. The status shows the configured address, not one OSAC observed ([Guest network configuration](#guest-network-configuration)).

**Additional interfaces on a DHCP Subnet.** The Fabric Manager's DHCP gives the guest an address from the Subnet's `physical_ipv4_cidrs`, as it does for a bare-metal port; the Fabric apply prepared it for the interface's MAC address before the VM existed ([Create](#create) step 5). KubeVirt reports such an address only when the guest runs an agent, so OSAC never reads it from the VMI. Once the VMI is `Running`, the networking controller runs Fabric `query_dhcp_lease` for the NetworkAttachment ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-query_dhcp_lease)); it accepts the result only when its `mac_address` equals the interface's MAC address and its `ip_address` lies in `physical_ipv4_cidrs`, other than the network, broadcast or gateway address ([contract `query_dhcp_lease`](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-query_dhcp_lease)).
- While the guest has no lease, the query fails retryably and the networking controller keeps querying while the VMI is `Running` ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)).
- The networking controller records an accepted lease in the NetworkAttachment's `status.dhcpLease`. The ComputeInstance controller copies its address to `status.computeNetworkAttachmentStatuses[i].ipAddress` (API `compute_network_attachment_statuses[i].ip_address`), the entry at the attachment's stored index.
- A final query failure or a rejected result stops the queries: the NetworkAttachment stays Ready, its `query_dhcp_lease` entry in `status.jobs` is `Failed` with the diagnostic, and the status entry keeps no address. The ComputeInstance gets `NetworkReady=False`, reason `NetworkAttachmentFailed`, and phase `Failed`.
- While any additional interface on a DHCP Subnet has no address, `NetworkReady` is False with reason `WaitingForDHCPLease` (once the primary interface is bound), so the VM is not Ready.

With no VMI (for example a `Halted` VM), the controller clears `status.ipAddress` and every `ipAddress` in `status.computeNetworkAttachmentStatuses`; it also clears the primary interface's address while the VMI reports no matching address. When the VMI runs again, the controller reads the primary interface's address again and restores each additional interface's address from the recorded lease, or from `spec.interface.ipv4Address` on a static Subnet, with no new query.

A VM keeps every address across restarts and live migration. The Kubernetes Manager keeps the primary interface's ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)), so the Fabric bind of [Create](#create) step 8 runs once. An additional interface keeps its MAC address; on a static Subnet its address is fixed in the guest configuration, and on a DHCP Subnet the Fabric DHCP gives that MAC address the same address while the attachment exists ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-apply_network_attachment--delete_network_attachment)). When the primary interface's address in status changes to a non-empty value that differs from `interface.ipv4_address` in the primary NetworkAttachment's `status.taskInput`, the controller emits the Warning event `IPAddressChanged` (a manager defect); the Fabric bind and any ExternalIPAttachment destination keep the old address.

| `NetworkReady` | Reason | When |
|---|---|---|
| False | `NetworkAttachmentProgressing` | Some attachment is not prepared yet: a NetworkAttachment does not exist yet, the primary one has no `status.vmAttachment` yet (Kubernetes apply running or retrying), or an additional one is not Ready yet (waiting for the primary interface's namespace, or its Kubernetes or Fabric apply running or retrying). The message comes from the `Ready` condition of the first such NetworkAttachment in stored order. |
| False | `SubnetDoesNotSupportVMs` | Kubernetes `apply_network_attachment` of one of the VM's attachments has failed finally (NetworkAttachment `Ready=False`, reason `Failed`) and that attachment's Subnet records `status.computeInstanceSupported: false`. Phase `Failed` (API state FAILED); no VM is created. Fixed public message: `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` |
| False | `NetworkAttachmentFailed` | An attachment failed finally in any other way: every other final apply failure or rejected result of any of the VM's attachments, including a final Kubernetes failure with eligibility true or unknown, any final Fabric apply failure, and a final `query_dhcp_lease` failure or rejected lease of an additional interface. Phase `Failed` (API state FAILED); after a Kubernetes failure, or the Fabric failure of an additional interface, no VM is created. Fixed public message: `Resource provisioning did not complete.` Raw manager and result-rejection diagnostics remain in administrator-visible hub `status.jobs`. |
| False | `VMNotRunning` | Every attachment is prepared (the primary NetworkAttachment has `status.vmAttachment`, every additional one is Ready) and no VMI exists or its phase is not `Running` (VM being provisioned or scheduled, or `Halted`). |
| False | `WaitingForIPAddress` | The VMI is `Running` and reports no matching address for the primary interface. |
| False | `WaitingForFabricBinding` | The primary interface's address is in status and the primary NetworkAttachment is not Ready yet (Fabric apply running or retrying). The message comes from its `Ready` condition. |
| False | `WaitingForDHCPLease` | The primary NetworkAttachment is Ready and an additional interface on a DHCP Subnet has no address in status yet (no accepted lease, or the query is retrying). The message names every such interface (`net<i>`). An interface on a static Subnet never causes it. |
| True | `IPDiscovered` | Every interface's address is in status and every NetworkAttachment is Ready. |
| True | `ProvisioningDisabled` | [Provider networking is disabled](#provider-networking-disabled). |

The reasons and their meaning are the same for one attachment and for several. The ComputeInstance controller selects `SubnetDoesNotSupportVMs` only after observing a terminal failed Kubernetes apply entry on one of the VM's NetworkAttachments; it reads that attachment's Subnet by API ID from the hub API server and distinguishes an explicitly stored `false` from an absent/unknown value. A transient read failure retries the read without changing or rerunning the terminal attachment task. Retryable applies keep `NetworkAttachmentProgressing`, even when eligibility is false. A successful apply is never overridden by eligibility, and a Fabric failure never selects this reason. This is failure classification, not an admission or provisioning gate: no new manager result field, raw-message parsing, CUDN lookup, or subnet-count check is added to VMaaS. OSAC's Kubernetes Manager for additional-role VirtualNetworks reports every Subnet as supporting VMs, so with it the reason concerns the primary interface's Subnet.

**Accepted classification tradeoff.** The reason reports recorded VM eligibility; it does not prove that ownership caused the task failure. An unrelated final Kubernetes apply failure, such as a non-retryable permission error or a failed play with no `osac_error` ([contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors)), still selects `SubnetDoesNotSupportVMs` when eligibility is explicitly false. Its fixed guidance can therefore direct the tenant to another Subnet where the same failure recurs. This design accepts that imprecision to keep the existing manager contract and classification rule. Administrators use hub `status.jobs` to diagnose and repair the underlying failure; choosing a supported Subnet alone does not guarantee success.

The feedback path maps `NetworkReady` to the existing public/private `COMPUTE_INSTANCE_CONDITION_TYPE_NETWORK_READY` condition, preserves `SubnetDoesNotSupportVMs`, and selects its fixed message above. API, CLI, and UI therefore show the same explanation without clients inferring the cause or copying `osac_error`. The existing Subnet eligibility fields remain available as context. Record the reason when processing the failed attempt; later eligibility changes do not relabel or retry that terminal failure. The tenant deletes the failed ComputeInstance and creates a new one on a supported Subnet.

`Ready=True` requires a ready VM and `NetworkReady=True`, so it waits for every interface's address. `WaitingForIPAddress` and `WaitingForDHCPLease` have no timeout; its message names the interface and the overlay range. 10 minutes after the VMI's transition to `Running`, when an interface still has no address, the controller emits the Warning event `IPAddressNotFound`, once per VMI; its message names every interface without an address (`tenant`, `net<i>`). An interface on a static Subnet has its address from the start, so it never appears there.

#### ExternalIPAttachment target `compute_instance`

| Item | VMaaS definition |
|---|---|
| Endpoints | One per ComputeInstance: its primary interface. An additional interface is never an endpoint. `target_endpoint` must be `UNSPECIFIED`, else `INVALID_ARGUMENT`. |
| Endpoint ready | API state `COMPUTE_INSTANCE_STATE_RUNNING`, condition `COMPUTE_INSTANCE_CONDITION_TYPE_READY` TRUE (so after the primary interface's Fabric bind, [Network status](#network-status-and-address-discovery)), `compute_network_attachment_statuses[0].ip_address` set, and not being deleted. Because `READY` needs every interface's address, automatic external access also waits for the leases of the additional interfaces on DHCP Subnets. |
| `destination.address` | The primary interface's address: the hub ComputeInstance's `status.computeNetworkAttachmentStatuses[0].ipAddress`. While it is empty, the ExternalIPAttachment stays PENDING (`Progressing`) and no job starts. |
| `destination.routing_domain` | `{type: tenant_virtual_network, virtual_network_id: <API ID of the primary attachment's VirtualNetwork>, subnet_id: <API ID of the primary attachment's Subnet>}`. |
| Automatic access | One ExternalIPAttachment for the VM ([Automatic external access](#automatic-external-access)). |

#### Automatic external access

`auto_external_ip_attachment: true` requests one endpoint: the VM's primary interface, whatever additional interfaces the VM has. Shared rules, including labels and when the attachment is created: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access). ComputeInstance readiness never waits for it; if the ExternalIP or ExternalIPAttachment fails, the VM keeps working without external access.

#### Provider networking disabled

Shared rules: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#provider-networking-control). With provider networking disabled, OSAC runs no networking job and the VM still runs. The ComputeInstance controller reads the deployment setting and uses this fallback:
- `vm_network` has `namespace` = the Tenant's `status.namespace`, `networks` = `[{name: default, pod: {}}]`, `interfaces` = `[{name: default, masquerade: {}}]`, and the same `labels` (the cluster default pod network).
- The VM has this one interface: no additional-role VirtualNetwork can be created there ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)), so no request can contain an additional entry.
- No NetworkAttachment. `NetworkReady=True`, reason `ProvisioningDisabled`.
- `status.ipAddress` is the first IPv4 address of the VMI interface `default`, not a tenant address. `compute_network_attachment_statuses` stays empty, so the endpoint is never ready.
- Delete deprovisions the VM in that namespace; there is no NetworkAttachment to delete.

On a separate VM-hosting cluster the tenant namespace does not exist yet: only the networking `vm_attachment` task creates namespaces on that cluster, and this path runs no networking task. The fallback therefore depends on the tenant-namespace provisioning fix tracked in OSAC-7297 before it can run on an assigned cluster, and until that lands it is exercised only where `Tenant.status.namespace` already exists (the hub, in single-cluster deployments). This design adds no second namespace owner. The job still selects its cluster by `cluster.id` ([VM construction](#vm-construction)), so it never falls back to the hub.

#### Component responsibilities

| Component | Responsibility |
|---|---|
| fulfillment-service | Attachment resolution, validation, and stored order; gates and guards; the automatic ExternalIP and automatic ExternalIPAttachment controller; deletes automatic resources before the ComputeInstance CR; reads status after each signal. |
| ComputeInstance controller | Its finalizer on its CR and every NetworkAttachment; create and delete of one NetworkAttachment per attachment; the name and MAC address of each additional interface, and of the primary interface of a VM with one; `vm_network` and the guest network configuration; `ocp_virt_vm` jobs, their `status.jobs` entries, retries, and cancel; the target VM-hosting cluster; the primary interface's address discovery, the copy of each DHCP additional interface's lease and each static one's address into status; `NetworkReady` and its events; the disabled fallback. |
| Feedback controllers (per kind) | One per CR kind (ComputeInstance, ExternalIP, ExternalIPAttachment); each signals the fulfillment service on a status change and after it removes its finalizer ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#hub-crs)), and it reads the status. The ComputeInstance one owns `osac.openshift.io/computeinstance-feedback`. |
| Networking controller | Runs and validates the NetworkAttachment tasks. Primary interface: Kubernetes before the VM, Fabric with the VM address from the ComputeInstance status. Additional interface: Kubernetes with the primary interface's namespace, then Fabric with the MAC address, and the address on a static Subnet, both before the VM; on a DHCP Subnet, `query_dhcp_lease` once the VM runs, recorded in `status.dhcpLease`. Also runs the Fabric ExternalIP and ExternalIPAttachment tasks; builds `destination` and records it in the ExternalIPAttachment status; keeps its finalizers. |
| `ocp_virt_vm` | Creates and deletes the VM, DataVolumes, and Secrets in `vm_network.namespace`, with the networks and interfaces of `vm_network` and the guest network configuration in the cloud-init volume or the Unattend.xml. |
| KubeVirt | Runs the VM and reports the primary interface's address in the VMI `status.interfaces`. |
| Kubernetes Manager for primary-role VirtualNetworks | Subnet network, namespace, policy, DHCP. Never reads or modifies the VM. |
| Kubernetes Manager for additional-role VirtualNetworks | Subnet network, attachable by name in the VM's namespace; policy there. No gateway and no DHCP. Never reads or modifies the VM. |
| Fabric Manager | Binds the primary interface's address to its SecurityGroups' policy objects (or a documented no-op). For an additional interface: the gateway and the SecurityGroup bind (or a documented no-op); on a DHCP Subnet, DHCP with one fixed address per MAC address and the lease query; on a static Subnet, no DHCP, and a segment that passes the tenant's addresses. ExternalIP and DNAT tasks. |

#### Workload service design checklist

| [Checklist](/enhancements/OSAC-1433-unified-networking/design.md#workload-service-design-checklist) item | VMaaS |
|---|---|
| Network attachment field and target identity | `network_attachments`, one primary attachment and up to seven additional ones ([validation](#network-attachment-and-validation)); `{kind: ComputeInstance, id: <API ID>}` for every attachment, which the target and the Subnet together identify ([Create](#create)) |
| Interface-selection field and default | None; the role follows from each Subnet's VirtualNetwork: one overlay interface `tenant` (primary) and the overlay interfaces `net1` … `net7` (additional), named by stored order ([validation](#network-attachment-and-validation), [VM construction](#vm-construction)) |
| NetworkAttachment owner and timing | ComputeInstance controller; one per attachment, all before the VM (primary interface: Fabric bind after address discovery; additional interface: Ready before the VM), all deleted after the VM is gone ([Create](#create), [Delete](#delete)) |
| Waiting and address reporting | [Network status](#network-status-and-address-discovery): the VM waits for every interface's address; one address per interface |
| ExternalIPAttachment target: readiness, `destination.address`, `destination.routing_domain` | [Target `compute_instance`](#externalipattachment-target-compute_instance): the primary interface |
| Automatic external access field and endpoints | [Automatic external access](#automatic-external-access): `auto_external_ip_attachment`, optional; one endpoint, the primary interface |
| Provider networking disabled fallback | [Provider networking disabled](#provider-networking-disabled): one interface, no additional entry |
| Subnet LB VIP range | Not used. Primary interface: the overlay range. Additional interface: `physical_ipv4_cidrs`, served by the Fabric DHCP; on a static Subnet, the address the tenant set in the overlay range |

### Security Considerations

- Policy is in place before traffic on every interface. The primary interface's Kubernetes Manager binds the interface to its SecurityGroups' policy objects before the VM exists. An additional interface's Kubernetes Manager puts that interface's SecurityGroup policy in place in the VM's namespace before it makes the Subnet's network attachable there, and VMaaS creates the VM only when every additional NetworkAttachment is Ready. Each interface has its own SecurityGroups, which belong to its own VirtualNetwork and do not apply to the VM's other interfaces. A pod without the API ID label, such as a CDI importer pod, gets only [the Kubernetes Manager's baseline deny (contract §4.10)](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#osac-kubernetes-manager-tasks-osac-internal); importer pods need no network because the node pulls the image.
- The Fabric Manager binds the primary interface's address to the same SecurityGroups once VMaaS discovers it ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-apply_network_attachment--delete_network_attachment)), for VM traffic that crosses the physical switches. `NetworkReady`, `Ready` and the ExternalIPAttachment endpoint wait for that bind. For an additional interface the Fabric apply, with its bind or documented no-op, succeeds before the VM exists.
- Source-address limit of an additional interface: the cluster checks only the source MAC address of its traffic, so a VM can use another address of that interface's own Subnet. SecurityGroup rules still apply to the interface, and the fabric routes from the Subnet only packets whose source address is inside the Subnet's CIDR. The limit and its reason are in the [manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md); the Fabric duty is in the [contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#49-network-types-and-the-network-segment). The primary interface is unaffected.
- OSAC accepts `vm_attachment` only as the [contract task result](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment) allows. For the primary interface: the namespace exists on that cluster with the tenant's label, and the result has no `network`. For an additional interface: `namespace` equals the primary interface's namespace, which OSAC passed as `vm_namespace`, and the network named by `vm_attachment.network` exists in that namespace on that cluster. So an additional-role manager cannot move the VM, or plug it into a network of another namespace. The tenant comes from the NetworkAttachment annotation ([Create](#create), step 3).
- OSAC assigns an additional interface's MAC address, and the primary one's on a VM with an additional interface, and sets it in the VM spec; the tenant cannot choose it. On a static Subnet the tenant chooses the address, and the fulfillment service accepts it only inside the Subnet, not its network, broadcast or gateway address, and not held by another attachment on the Subnet; like any address of the Subnet, it is still subject to the source-address limit above. The Unattend.xml insertion adds only the TCP/IP component and changes nothing else in the tenant's file. OSAC accepts a lease only for that MAC address and only with an address in the Subnet's `physical_ipv4_cidrs` other than the network, broadcast or gateway address ([contract `query_dhcp_lease`](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-query_dhcp_lease), [Network status](#network-status-and-address-discovery)).

### Failure Handling and Recovery

Retries follow [contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors) and [§4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership). Restart, race, and partial-failure cases: [Edge cases](#edge-cases-that-need-handling).

| Failure | What the user sees | Recovery |
|---|---|---|
| Gate or validation fails | Create rejected; nothing stored. | Fix the request. |
| Primary interface: Kubernetes apply fails, retryable | `NetworkAttachmentProgressing`; no VM. | Automatic retry with backoff. |
| Kubernetes apply fails finally and that attachment's Subnet records VM support false | `NetworkReady=False`, reason `SubnetDoesNotSupportVMs`; phase `Failed`; no VM. Fixed public message: `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` | Delete the failed ComputeInstance and create it on a Subnet that supports VMs. |
| Primary interface: other final Kubernetes apply failure or rejected result | `NetworkAttachmentFailed`; phase `Failed`; no VM; fixed public message `Resource provisioning did not complete.` | The tenant deletes the ComputeInstance; the administrator reads hub `status.jobs` for the diagnostic. |
| Additional interface: Kubernetes or Fabric apply fails, retryable | `NetworkAttachmentProgressing`; no VM. | Automatic retry with backoff. |
| Additional interface: Kubernetes apply fails finally, or its result is rejected (for example `namespace` differs from the primary interface's, `network` is missing, or the network named by `vm_attachment.network` does not exist) | `SubnetDoesNotSupportVMs` when that attachment's Subnet records VM support false, else `NetworkAttachmentFailed`; phase `Failed`; no VM. | The tenant deletes the ComputeInstance; the administrator reads that NetworkAttachment's `status.jobs`. |
| Additional interface: Fabric apply fails finally (for example the Subnet's DHCP range has no address left) | `NetworkAttachmentFailed`; phase `Failed`; no VM. | The tenant deletes the ComputeInstance; the administrator reads that NetworkAttachment's `status.jobs`. |
| Any interface whose MAC address OSAC assigned: another NetworkAttachment on the Subnet already has its MAC address ([MAC addresses](#network-attachment-and-validation)) | `NetworkAttachmentFailed`; phase `Failed`; no VM; no task runs. | The tenant deletes the ComputeInstance and creates it again; the new API ID gives a new MAC address. |
| Primary interface: Fabric apply fails, retryable | `WaitingForFabricBinding`; the VM runs but is not Ready and gets no automatic ExternalIPAttachment. | Automatic retry with backoff. |
| Primary interface: Fabric apply fails finally | `NetworkAttachmentFailed`; phase `Failed`; the VM stays. | The tenant deletes the ComputeInstance. |
| Provision job fails | Phase `Failed`; `Provisioned=False`, reason `ProvisioningFailed`; the `provision` entry in `status.jobs` is `Failed` with the message. | The tenant deletes the ComputeInstance. |
| Provision job ends with an infrastructure failure (AAP `error`, timeout) | The `provision` entry is `Retrying`. | Automatic retry with backoff ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)). |
| Deprovision job fails | The `deprovision` entry is `Retrying` with the message; state DELETING. | Automatic retry with backoff until success; repair the cause. |
| Primary interface: no address | `WaitingForIPAddress`; `IPAddressNotFound`. | [Support Procedures](#support-procedures). |
| Windows guest: the tenant's Unattend.xml does not parse or already configures TCP/IP, and an attachment is on a static Subnet | Create rejected (`INVALID_ARGUMENT`); nothing stored. | Remove the `Microsoft-Windows-TCPIP` component from the file, or use DHCP Subnets. |
| Static interface: the image ignores the guest network configuration (cloud-init network configuration disabled, Ignition, or a non-sysprepped Windows image) | The VM is Ready and the status shows the address the tenant set, but the guest has no address on that interface; nothing reaches it. | [Support Procedures](#support-procedures); recreate the VM from an image that applies the configuration. |
| Static interface: the fabric segment drops the VM's traffic because DHCP did not hand out the address | The VM is Ready; nothing reaches the interface. | A static Subnet's segment enforces no such check ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-create_subnet--delete_subnet)); one that does is a Fabric Manager defect. [Support Procedures](#support-procedures). |
| Additional interface on a DHCP Subnet: no lease (the guest asked for no address, or the query fails retryably) | `WaitingForDHCPLease`; the VM runs but is not Ready and gets no automatic ExternalIPAttachment; that interface's status entry has no address; `IPAddressNotFound` names the interface. | The query keeps retrying; the address appears once the guest has a lease. [Support Procedures](#support-procedures). |
| Additional interface on a DHCP Subnet: `query_dhcp_lease` fails finally, or its result is rejected | `NetworkAttachmentFailed`; phase `Failed`; the VM stays; the NetworkAttachment stays Ready; that interface's status entry has no address. | No retry. The tenant deletes the ComputeInstance; the administrator reads the `query_dhcp_lease` entry in that NetworkAttachment's `status.jobs`. [Support Procedures](#support-procedures). |
| Primary interface: address differs from the Fabric-bound address | `IPAddressChanged`; the Fabric bind and any destination keep the old address. | Repair the manager. |
| Any delete step fails, on any NetworkAttachment | Finalizer stays; state DELETING. | Retries until success; admission rejects removing finalizers by hand ([Unified — Non-Goals](/enhancements/OSAC-1433-unified-networking/design.md#non-goals)). |
| ComputeInstance CR or NetworkAttachment deleted or lost outside OSAC | The OSAC admission policy rejects a delete; a loss is unsupported ([Unified — Non-Goals](/enhancements/OSAC-1433-unified-networking/design.md#non-goals)). | None by OSAC. |

### RBAC / Tenancy

Tenant RBAC: OPA scopes ComputeInstances, ExternalIPs, and ExternalIPAttachments by `metadata.tenant`; tenants never see NetworkAttachments. Permissions on the control hub and the tenant's VM-hosting cluster:
- **`osac-operator` service account, on the control hub:** in the hub networking namespace, get, list, watch, create, update (its finalizer), delete on `networkattachments`, and get, list, watch on `externalipattachments`, `externalips` and `subnets`; get, list, watch on `tenants`; create on `events`.
- **The operator's controller, on the tenant's VM-hosting cluster:** it acts with that cluster's registered kubeconfig (the `osac-remote-access` service account, `cluster-admin` in the OSAC namespace, [contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)), not with the `osac-operator` service account, which exists only on the hub. In all namespaces, get, list, watch on `virtualmachines` and `virtualmachineinstances` (kubevirt.io), and get, list, watch on `datavolumes` (cdi.kubevirt.io), `secrets`, and `pods`; get on `namespaces`, for the `vm_attachment` namespace check, and get on `network-attachment-definitions` (k8s.cni.cncf.io) in all namespaces, for the `vm_attachment.network` check of an additional interface ([contract §4.10](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)). Because that credential is `cluster-admin` for this release, these permissions document intent rather than constrain the controller.
- **`ocp_virt_vm` job, on the tenant's VM-hosting cluster:** it uses that cluster's kubeconfig, selected by `cluster.id` in its input ([VM construction](#vm-construction)), and mounted per registered cluster in the `compute-instance-operations-ig` instance group instead of the single deployment-wide `OSAC_REMOTE_CLUSTER_KUBECONFIG` it mounts today; it never uses OSAC's job service account, which exists only on the hub. It uses create, get, list, patch, delete on `virtualmachines` (kubevirt.io), `datavolumes` (cdi.kubevirt.io), and `secrets` in all namespaces (managers create namespaces at run time). A VM with additional interfaces needs no further permission: the job only puts the network named by each additional interface's `vm_attachment.network` in the VM spec. When no kubeconfig is mounted for that `id`, the job fails with `retryable: true`, naming the cluster.

### Observability and Monitoring

- Condition `NetworkReady` ([reasons](#network-status-and-address-discovery)).
- One address per interface in `compute_network_attachment_statuses`; an additional interface's lease in its NetworkAttachment's `status.dhcpLease`, and its apply and `query_dhcp_lease` jobs in that NetworkAttachment's `status.jobs`. The AAP job label of an additional interface's task has the interface name after the API ID, for example `osac-apply_network_attachment-kubernetes-<API ID>-net1-<attempt>` ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)).
- Events on the hub ComputeInstance. A failure event is named after the condition reason it reports; `IPAddressNotFound` and `IPAddressChanged` are events only.

| Event | Type | When |
|---|---|---|
| `NetworkAttached` | Normal | Every NetworkAttachment of the VM became Ready (the last one is the primary interface's, when its Fabric bind succeeds). |
| `SubnetDoesNotSupportVMs` | Warning | A Kubernetes apply failed finally and that attachment's Subnet records VM support false. |
| `NetworkAttachmentFailed` | Warning | Any other final attachment failure or rejected result, on any of the VM's attachments, including a final `query_dhcp_lease` failure or rejected lease. |
| `IPAddressNotFound` | Warning | 10 minutes after the VMI's transition to `Running`, when an interface has no address; once per VMI, naming every such interface. |
| `IPAddressChanged` | Warning | The primary interface's address in status changed to a non-empty value that differs from the Fabric-bound address. |

- Automatic external access logs: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#observability-and-monitoring).
- No new metrics.

### Risks and Mitigations

| Risk | Mitigation |
|---|---|
| A manager returns a namespace whose primary network is not the Subnet's. | OSAC's TC-DESC-01 ([contract test plan](/enhancements/OSAC-1433-network-manager-integration-contract-networking/testplan.md)) and the `vm` conformance profile; `WaitingForIPAddress` and `IPAddressNotFound` show it. |
| The NetworkClass selects no OSAC Kubernetes Manager. | VMaaS cannot be enabled, so ComputeInstance calls fail with `UNAVAILABLE` ([Network attachment and validation](#network-attachment-and-validation)). |
| The NetworkClass selects no Kubernetes Manager for additional-role VirtualNetworks. | No such VirtualNetwork can be created ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)), so no request can contain an additional entry; VMs have their primary interface only. |
| An additional-role manager returns a network that is not the Subnet's, or the fabric does not serve DHCP on a DHCP Subnet. | The contract's `vm_additional` conformance profile ([contract §4.11](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#411-conformance-tests)); the interface never gets a lease, which `IPAddressNotFound` shows. |
| The guest image ignores OSAC's guest network configuration. | Documented requirement ([Guest network configuration](#guest-network-configuration)). On a DHCP Subnet the VM is not Ready (`WaitingForDHCPLease`) and gets no automatic external access; the missing address is visible in status and `IPAddressNotFound` names the interface. On a static Subnet the status shows the configured address and the interface is unreachable; [Support Procedures](#support-procedures) tell the two cases apart. |
| Matching interfaces by MAC address needs the primary interface's MAC address set in the VM spec, and `cudn_evpn` must keep it. | Lab gate 1 ([Graduation Criteria](#graduation-criteria)); if it fails, the Linux configuration names the primary interface by its guest interface name instead, OSAC no longer sets the primary MAC address, and the image's interface naming becomes a documented requirement. |
| Two tenants' requests take the same static address on one Subnet at once. | The fulfillment service enforces the address's uniqueness on the Subnet in its database, so one request fails with `ALREADY_EXISTS` ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#network-attachment-field-presence-and-defaulting)). |
| The additional-role backend, `openperouter_evpn`, is provisional until lab-verified. | Its lab gates are a release condition of that manager ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)). A deployment without it keeps VMs with a primary interface, and the VMaaS flow here depends only on the contract. |
| Two interfaces in one Subnet derive the same MAC address. | Very unlikely with 40 hashed bits; the second VM fails with `NetworkAttachmentFailed` and is created again ([Interface names and MAC addresses](#network-attachment-and-validation)). |
| `cudn_evpn` serves VMs only on each VirtualNetwork's owner Subnet ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#osac-kubernetes-manager-tasks-osac-internal)). | The create is accepted and eligibility gates nothing. A final Kubernetes apply failure on a Subnet that records VM support false produces `SubnetDoesNotSupportVMs` and its fixed public guidance to create the VM on a supported Subnet. The API exposes the Subnet eligibility fields; administrator diagnostics can identify the current owner. |
| An unrelated final Kubernetes failure on a VM-ineligible Subnet also selects `SubnetDoesNotSupportVMs`, so switching Subnets may repeat the failure. | Accepted classification tradeoff: eligibility is not a root-cause signal. Keep raw diagnostics in hub `status.jobs` for administrator diagnosis and repair, and test both unrelated final failures and failures without `osac_error` in [TC-R5-01](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/testplan.md#tc-r5-01-second-subnet-is-accepted-a-vm-on-it-fails-with-the-limit-error). |

### Drawbacks

- The VM job waits for the manager jobs of every attachment.
- The attachments are fixed; adding, removing, or changing an interface means recreating the VM.
- A network's interface role is fixed: a Subnet that serves primary interfaces cannot be an additional interface of another VM, and the reverse.
- An additional interface's address depends on the guest. On a DHCP Subnet, a guest that ignores the configuration shows no address and the VM never becomes Ready, and OSAC cannot tell a silent guest from a broken network. On a static Subnet the status shows the configured address, not an observed one, so a guest that ignores the configuration looks Ready.
- OSAC adds a component to a Windows tenant's Unattend.xml when the VM has a static interface, and rejects a file that already configures TCP/IP.
- An additional interface has no default route, ExternalIP, or NAT.

## Edge cases that need handling

These cases are not normative yet: the body describes the normal flow and does not depend on them. Each entry gives the case, why it matters, and the handling we propose. Job-tracking cases shared by every service (AAP label lookup, failed launch calls, not-started jobs, leader election): [contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#edge-cases-that-need-handling). Fulfillment service concurrency and status cases: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#edge-cases-that-need-handling).

### Restarts and job tracking

| Case | Why it matters | Proposed handling |
|---|---|---|
| Restart between creating the VM's several NetworkAttachments, or after the last create and before the status write. | A duplicate NetworkAttachment, a VM that misses one of its interfaces, or a ComputeInstance without `NetworkReady`. | Fixed names (`computeinstance-<API ID>`, `computeinstance-<API ID>-net<i>`) and a MAC address derived from the API IDs, so a rerun builds identical objects. On every reconcile, create each one that is missing; an `AlreadyExists` reply counts as created. Set `NetworkAttachmentProgressing` only after every create succeeded, and start no provision job while one is missing. |
| Restart between writing the `provision` entry and recording its job ID. | The provision job runs twice, or a delete misses a running job. | Resolve the empty `jobID` by the AAP label `osac-provision-none-<API ID>-<attempt>` as the contract does for manager jobs; a delete cancels that job and waits for a terminal AAP state before deprovisioning. |
| Provision job lost by AAP, or cancelled in AAP without a delete. | An infrastructure problem would fail the VM finally. | Set the entry `Retrying` and run the job again after the backoff, as for AAP `error` and the timeout. |
| `IPAddressNotFound` after a controller restart. | The warning may repeat once. | Accepted. |
| NetworkAttachment read from a stale cache during delete. | The ComputeInstance finalizer goes while a NetworkAttachment still exists. | Read every NetworkAttachment of the VM by name from the API server before deleting it and before removing `osac.openshift.io/computeinstance`. |

### Delete races

| Case | Why it matters | Proposed handling |
|---|---|---|
| A provision job result or a VM address arrives after the delete started. | A deleting ComputeInstance would show `Running` or `Ready=True`. | Phase `Deleting` and `Ready=False` (`Deleting`) stay; a late job or address is only recorded in `status.jobs` and status. |
| The ComputeInstance CR is deleted while an automatic ExternalIPAttachment or ExternalIP CR for it still exists (out of order). | The VM's address could be reused while a DNAT still points at it. | The ComputeInstance controller's finalizer holds the CR until no automatic CR for it remains; it deletes none ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)). |
| The automatic ExternalIP becomes ALLOCATED while the ComputeInstance is being deleted. | An ExternalIPAttachment would be created for a VM that is going away. | The automatic ExternalIPAttachment controller creates none for a ComputeInstance that is FAILED or being deleted. |
| A delete starts while some of the VM's NetworkAttachments are still applying, others are Ready, and others have not started. | A missed attachment leaves backend state behind (a DHCP allocation, policy in the VM's namespace) or holds the finalizer forever. | The controller deletes every NetworkAttachment of the stored list that exists, found by its fixed name. Each is cleaned up on its own: a running apply is cancelled, a delete task runs only on a manager whose apply ever started, and one whose Kubernetes apply never started (it was waiting for the primary interface's namespace) loses its finalizer without a task. The ComputeInstance keeps its finalizer until all are gone. |
| An additional interface's lease result arrives after the delete started. | A deleting ComputeInstance would gain an address. | The delete cancels the query ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)); a result that still arrives is not copied to the ComputeInstance status. |

### Additional interfaces

| Case | Why it matters | Proposed handling |
|---|---|---|
| The VM is `Halted` before an additional interface has a recorded lease. | The query would keep retrying for a guest that is not running. | The query runs only while the VMI is `Running`, until a lease is recorded: it stops when the VMI goes away and starts again when the VMI runs again. |
| A ComputeInstance is deleted and another takes its static address on the Subnet. | Two running VMs could use one address while the first is still being torn down. | The address stays held until the first ComputeInstance's record is removed after its finalizers, so the second request fails with `ALREADY_EXISTS` until then ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#network-attachment-field-presence-and-defaulting)). |

## Alternatives (Not Implemented)

| Alternative | Why rejected |
|---|---|
| A `primary` field on the attachment, with VirtualNetworks that have no role. | A network built for a VM's primary interface cannot also be attached as an additional one on the cluster side, so the choice must be made when the network is created, not when a VM attaches. The role therefore lives on the VirtualNetwork ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)); each attachment's role follows from its Subnet, and a field on the attachment could only repeat or contradict it. |
| An OSAC-managed management network attached to every VM automatically. | A management network is a purpose, not a platform concept; it is built from an additional-role VirtualNetwork and attached as an additional interface. |
| Only the primary interface's address gates `Ready`. | A VM would be reported ready while an interface its workload needs has no address. |
| Leave the guest's network configuration to the image. | Without DHCP the guest cannot learn a static address, and the tenant cannot log in to set it when that interface is how they reach the VM; many Linux images run DHCP only on their first interface. |
| Static addresses as DHCP reservations on the Fabric. | Still needs DHCP on the Subnet, so a fabric without VM DHCP could not offer fixed addresses. |
| The manager returns KubeVirt fields or patches the VM. | See [contract §6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#6-alternatives-considered). |
| Query the Kubernetes Manager's DHCP for the primary interface's address. | KubeVirt already reports it. |
| Read an additional interface's address from KubeVirt. | KubeVirt knows it only through a guest agent, which not every image runs. On a DHCP Subnet the Fabric DHCP that hands out the address knows it, and the contract already has the lease query; on a static Subnet OSAC already knows it. |

Alternatives at the architecture level (network profiles on the NetworkClass, a separate network type for additional interfaces, telling the Fabric Manager the interface role): [Unified](/enhancements/OSAC-1433-unified-networking/design.md#alternatives-not-implemented) and [contract §6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#6-alternatives-considered).

## Test Plan

Shared cases: [contract test plan](/enhancements/OSAC-1433-network-manager-integration-contract-networking/testplan.md) and [Unified](/enhancements/OSAC-1433-unified-networking/design.md#test-plan).

### Unit Tests

- Zero to eight attachments; the CRD's `maxItems: 8` (a ninth entry is rejected) and its immutability rule.
- CLI accepts names and IDs in `--network-attachment`, repeats it up to 8 times, and rejects a ninth.
- Attachment validation, each with its code and message: an additional entry without SecurityGroups (rejected in step 1, before the list rules); two entries on primary-role VirtualNetworks; two entries in one VirtualNetwork (also the same Subnet twice); overlapping Subnet CIDRs, also with the added default primary Subnet; nine entries, also eight additional ones plus the added default. A request that breaks two rules gets the error of the first in the documented order.
- Default primary attachment: added exactly when no entry uses a primary-role VirtualNetwork, with the tenant's default Subnet and default SecurityGroup; not added otherwise.
- Stored order: the primary attachment first whatever the request order, the additional ones in request order.
- Interface names `net1` … `net7` by stored index; the MAC address is `02:` plus the first five bytes of SHA-256("<ComputeInstance API ID>/<Subnet API ID>"), the same on every computation and different per Subnet; the primary interface gets one, from the primary Subnet, exactly when the VM has an additional interface.
- Static addresses through the public API, each with its code and message: `ip=` missing on a static Subnet, present on a DHCP or primary-role Subnet, outside the Subnet, or the network, broadcast or gateway address; an address another stored attachment on the Subnet holds (`ALREADY_EXISTS`); host routes of two static Subnets of one VM that overlap each other or another attachment's Subnet CIDR.
- Guest network configuration rendering: no configuration for a VM with only its primary interface; for Linux, one entry per interface by MAC address (primary DHCP; DHCP additional ignoring default route and DNS; static additional with address and prefix, no gateway, one route per host route through `gateway_ipv4`), and a ConfigDrive with only `networkData` when the VM has no user data or SSH key; for Windows, one `Interface` per static interface with the MAC address in `02-1A-…` form, DHCP off, the address and the routes, inserted into the tenant's Unattend.xml or alone in a new one, a file without static interfaces left unchanged, and a file that does not parse or already has a `Microsoft-Windows-TCPIP` component in `specialize` rejected with its message; an unset guest OS family rendered as Linux.
- Deletion guards: a Subnet or SecurityGroup referenced by any entry, primary or additional, cannot be deleted.
- Update of `network_attachments` or `auto_external_ip_attachment` rejected.
- ComputeInstance calls with VMaaS disabled fail with `UNAVAILABLE` (OSAC-3046), also with provider networking disabled.
- NetworkAttachment name, spec, annotation, and finalizer, for the primary attachment and for each additional one (`-net<i>` suffix, `interface.name`, `interface.macAddress`).
- `vm_network` for one, two, and eight attachments: one `networks` and one `interfaces` entry per attachment in stored order (`pod` and `l2bridge` for `tenant`; `multus` with the recorded network name, `bridge`, and the MAC address for `net<i>`); VM name, and the `compute-instance-id` label on template, DataVolumes, and Secrets (Linux and Windows).
- Order between a VM's attachments: an additional interface's Kubernetes apply starts only after the primary NetworkAttachment has `status.vmAttachment`, and its input has `vm_namespace`, the interface name, and the MAC address; its Fabric apply follows with `mac_address`, and with `ipv4_address` exactly on a static Subnet; additional interfaces run in parallel.
- No provision job until the primary NetworkAttachment has `status.vmAttachment` and every additional one is Ready.
- With provider networking disabled, the controller selects the `masquerade` fallback and the `default` interface address.
- Address choice for the primary interface: `pod` network interface only; first IPv4 in the overlay range; `net<i>` entries, guest-only interfaces, and IPv6 ignored.
- One status entry per attachment in stored order, with an empty address until known; every address and `status.ipAddress` cleared without a VMI.
- Static interface's address: copied from `spec.interface.ipv4Address` to its status entry once the NetworkAttachment is Ready; no `query_dhcp_lease` job; never `WaitingForDHCPLease` or named by `IPAddressNotFound`; restored without a query after a `Halted` VM runs again.
- DHCP additional interface's address: `query_dhcp_lease` starts only once the VMI is `Running`, for the `ComputeInstance` target; an accepted lease is recorded in `status.dhcpLease` and copied to the entry at the attachment's stored index; a lease with another MAC address or an address outside `physical_ipv4_cidrs` is rejected; a final failure or rejected result leaves the NetworkAttachment Ready and the address empty and sets `NetworkAttachmentFailed` and phase `Failed` on the ComputeInstance; after a `Halted` VM runs again the address is restored with no new query.
- `NetworkReady` stays False, reason `WaitingForDHCPLease`, with the message naming the interfaces, while the primary NetworkAttachment is Ready and any additional interface on a DHCP Subnet has no address; it becomes `IPDiscovered` with the last lease; `Ready` and endpoint readiness follow it. After a `Halted` VM runs again, the restored leases need no new query.
- `IPAddressChanged` once per change of the address to a non-empty value that differs from the Fabric-bound address (also after a VMI restart); none without a difference; no event before the Fabric input has an address.
- Failure-classification matrix: final Kubernetes apply with explicit false eligibility selects `SubnetDoesNotSupportVMs`; true or absent eligibility selects `NetworkAttachmentFailed`. Retryable Kubernetes apply stays progressing even with false eligibility, successful apply proceeds regardless of the informational field, and final Fabric apply uses `NetworkAttachmentFailed`. Feedback preserves the dedicated reason and exact fixed public message without forwarding a deliberately different raw manager diagnostic.
- Unrelated final Kubernetes failures: inject a non-retryable permission error and, separately, a failed play without `osac_error`. With false eligibility both select `SubnetDoesNotSupportVMs` and its fixed message; with true eligibility the same failures select `NetworkAttachmentFailed`. Retain administrator diagnostics without copying them to the public condition or automatically retrying the failed attempt.
- Every `NetworkReady` reason and its message source, including `VMNotRunning` for a `Halted` VM and for a VMI not yet `Running`, and `WaitingForFabricBinding` until the Fabric apply succeeds; `Ready` requires `NetworkReady=True`.
- `NetworkReady` with several attachments: `NetworkAttachmentProgressing` while any additional NetworkAttachment is not Ready, with the message of the first unprepared one in stored order; `NetworkAttachmentFailed` for a final Kubernetes or Fabric failure of an additional interface, with no VM; `IPDiscovered` needs every NetworkAttachment Ready and every interface's address.
- `IPAddressNotFound` once per VMI, naming every interface without an address: only `tenant`, only `net<i>`, or both.
- The primary interface's Fabric `apply_network_attachment` starts only once the address is in status, and its input has the overlay interface, the `ComputeInstance` target, and that address.
- `vm_attachment` rejected: namespace missing, no tenant label, or extra key. For the primary interface, also a `network`. For an additional interface, also: `network` missing, `namespace` different from `vm_namespace`, or the network named by `vm_attachment.network` does not exist in the namespace on that cluster.
- `provision` and `deprovision` entries; a failed provision is final except the contract's infrastructure-retry cases; a failed deprovision always retries.
- The `ocp_virt_vm` job template sets the 60-minute AAP job timeout; a provision job AAP ended at that timeout is retried.
- Endpoint readiness, `target_endpoint` validation, `destination`; an empty hub address keeps the ExternalIPAttachment PENDING with no job.

### Integration Tests

Management-cluster placement is the regression case. With the tenant assigned to a separate VM-hosting cluster, the same flow runs there; the returned namespace must exist on that cluster, and a same-named namespace on another cluster must not satisfy the check.

- No VM before the Kubernetes apply succeeds. A final Kubernetes apply failure with explicit false eligibility gives `SubnetDoesNotSupportVMs`; with true or unknown eligibility it gives `NetworkAttachmentFailed`. Neither creates a VM.
- The Fabric apply runs only after address discovery; `NetworkReady=True` and the automatic ExternalIPAttachment come only after it succeeds; a final Fabric apply failure gives `NetworkAttachmentFailed` and phase `Failed`.
- An apply retry returns the same namespace; the NetworkAttachment stores no IP.
- A VM with one additional interface, created with a single entry on an additional-role Subnet: the default primary attachment is stored first; two NetworkAttachments exist; the tasks run in the order primary Kubernetes apply, additional Kubernetes apply, additional Fabric apply, provision job; the VM has the interfaces `tenant` and `net1`, the latter with the recorded network name and MAC address; the VM stays at `WaitingForDHCPLease` until the lease is recorded; the leased address then appears in `compute_network_attachment_statuses[1]`, and the VM becomes Ready and gets its automatic ExternalIPAttachment.
- A VM with seven additional interfaces: eight NetworkAttachments and eight VM interfaces, with the additional applies running in parallel.
- An additional interface's final Kubernetes apply failure, rejected `vm_attachment`, or final Fabric apply failure: `NetworkAttachmentFailed`, phase `Failed`, no VM; the delete then runs, per NetworkAttachment, only the delete tasks of managers whose apply started.
- An additional interface's apply retry returns the same namespace and network, and the Fabric reuses the MAC address's existing allocation.
- A VM with one additional interface on a static Subnet: the Fabric apply input has the tenant's address; no `query_dhcp_lease` job runs; the address is in `compute_network_attachment_statuses[1]` before the VM starts; the VM becomes Ready once the primary interface is bound; the VM spec sets the primary and additional MAC addresses and carries the guest network configuration.
- Two concurrent creates that request one static address on a Subnet: one succeeds and the other fails with `ALREADY_EXISTS`; the address is free again only after the first ComputeInstance's record is removed.
- MAC address collision in one Subnet (a second NetworkAttachment with the MAC address of another on the same Subnet): the second one fails before any task runs, giving `NetworkAttachmentFailed` and phase `Failed`, and no VM is created; the first VM is unaffected.
- No lease for an additional interface: the VM is not Ready (`WaitingForDHCPLease`), has no automatic ExternalIPAttachment, its status entry has no address, and `IPAddressNotFound` names `net1` after 10 minutes. A final `query_dhcp_lease` failure: the NetworkAttachment stays Ready, the entry is `Failed`, no further query runs, and the ComputeInstance gets `NetworkAttachmentFailed` and phase `Failed`.
- Halt and start a VM with an additional interface: every address is cleared, then the primary one is read again and the additional one restored with no new `query_dhcp_lease` job.
- Attachment validation through the public API, with nothing stored on a rejection; a Subnet or SecurityGroup referenced only by an additional entry cannot be deleted while the VM exists.
- On a separate VM-hosting cluster, the check of the network named by `vm_attachment.network` reads that cluster; a same-named one on another cluster does not satisfy it.
- A VM on a non-owner Subnet of a VirtualNetwork that records VM support false: the Kubernetes apply fails finally, `NetworkReady=False`, reason `SubnetDoesNotSupportVMs`, with fixed public message `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` Verify the public/private API condition and CLI/UI rendering preserve that reason and message; raw manager diagnostics remain only in administrator-visible hub status/logs. No VM is created, and deletion runs only Kubernetes `delete_network_attachment`.
- Delete order: automatic ExternalIPAttachment, ExternalIP, VM (with VMI, virt-launcher pod, DataVolumes, Secrets), every NetworkAttachment (each: Fabric delete, then Kubernetes delete on its recorded Kubernetes Manager; none on a manager whose apply never started).
- A delete failure of any NetworkAttachment keeps the ComputeInstance finalizer; the finalizer goes only when all are gone.
- Automatic ExternalIPAttachment or ExternalIP: no Fabric job if its job never started; a running job is cancelled first.
- Deprovision runs in `vmAttachment.namespace` and deletes DataVolumes and Secrets by label.
- Delete during apply cancels it; no VM. With several attachments: delete while one additional interface is applying, one is Ready, and one has not started cancels the running job, deletes the Ready one through both managers, and removes the unstarted one without a task.
- Delete during provisioning cancels the job, waits for its end, deprovisions; no provision job after the deletionTimestamp; no VM remains.
- A failing deprovision job retries with backoff; the ComputeInstance stays DELETING until it succeeds.
- The feedback finalizer goes last; the record is removed only after every NetworkAttachment is gone.
- Failed ExternalIP allocation: VM Ready, no ExternalIPAttachment.
- `IPAddressNotFound` once after 10 minutes; again for a new VMI.
- A provision job rerun keeps the existing DataVolumes, Secrets, and VM.
- Provider networking disabled: a ComputeInstance gets no NetworkAttachment, and its delete deprovisions in the tenant namespace.
- Provider networking disabled: ExternalIP and ExternalIPAttachment creates are rejected with `FAILED_PRECONDITION`; `--external-ip-attachment` creates no automatic ExternalIP.

### E2E Tests

- No attachment plus `--external-ip-attachment`: VM reachable through its ExternalIP; delete removes everything.
- One `--network-attachment` on a primary-role Subnet with two SecurityGroups: default route uses it; a manual ExternalIPAttachment reaches the VM.
- Two VMs on one Subnet with different SecurityGroups get their own policies before traffic; a VM pod without the API ID label gets only the baseline deny.
- A second `--network-attachment` on a primary-role Subnet is rejected, and so is a second one in the same additional-role VirtualNetwork.
- A VM created with one `--network-attachment` on an additional-role Subnet: it has the default primary interface and `net1`; status shows both addresses, the additional one in the Subnet's fabric range; the guest's only default route is through the primary interface; an ExternalIP reaches the primary interface.
- Two VMs with additional interfaces on one additional-role Subnet reach each other over it only when their SecurityGroups allow it, and never before the policy is in place.
- A Linux VM and a Windows VM, each with an additional interface on a static Subnet with a host route: the guest has the tenant's address and no default route on it, reaches a host behind the host route through it, and keeps the primary interface's default route; the address shown in status is the one set.
- A Linux VM from an image that runs DHCP only on its first interface, with an additional interface on a DHCP Subnet: OSAC's configuration makes the guest ask, and the VM becomes Ready.
- A VM with a primary and an additional interface keeps both addresses across a restart and a live migration, on a DHCP and on a static Subnet.
- Deleting that VM removes both NetworkAttachments; its additional-role Subnet and SecurityGroup can then be deleted.
- A `Halted` VM is not Ready (`VMNotRunning`) and gets no ExternalIPAttachment.
- Registry import completes on a Subnet with the baseline deny and no NATGateway.
- Teardown deletes a parent (Subnet, SecurityGroup, VirtualNetwork, ExternalIP, ExternalIPPool) only after Get of each child returns `NOT_FOUND`; a parent delete sent after the child's CR is gone but before its record is removed returns `FAILED_PRECONDITION` naming the child.

### Edge-case tests (later)

For the [edge cases](#edge-cases-that-need-handling), once their handling is accepted:
- Restart between writing the provision entry and recording its job ID: entry resolved by label, running job cancelled, deprovision runs, no second provision job.
- Delete before any provision entry: no deprovision job.
- Restart during apply or delete: no second job, no duplicate; a Create step 3 rerun after the NetworkAttachment create finds it and creates no second one. With several attachments: a restart after creating some of them creates only the missing ones, with the same names and MAC addresses.
- Delete while some NetworkAttachments apply and others are Ready or not started: every one is removed, and nothing remains on either manager.
- Deleted while its ExternalIP is ALLOCATED and the VM ready: no ExternalIPAttachment.

## Graduation Criteria

Tech Preview:
- Fields, validation, `NetworkReady`, VM construction, additional interfaces, and automatic external access.
- Unit, integration, and E2E tests pass.
- User documentation for VM networking, additional interfaces with their [guest network configuration](#guest-network-configuration) and its image requirements, static addresses, and `--external-ip-attachment`.
- Lab gates, before release of the guest network configuration:
  1. The `cudn_evpn` primary interface (`l2bridge` on a primary user-defined network) keeps a MAC address set in the VM spec, and its DHCP and live migration still work. If not, the Linux configuration names the primary interface by its guest interface name, OSAC stops setting the primary MAC address, and the image's interface naming becomes a documented requirement.
  2. The `networkData` format that cloud-init reads from the KubeVirt ConfigDrive, matched by MAC address, on RHEL and Ubuntu cloud images.
  3. A sysprepped Windows Server image applies the `Microsoft-Windows-TCPIP` component by MAC address, with DHCP off and the routes.
  4. A VM on a static Subnet reaches a host behind a host route, while its primary interface keeps the default route.

GA:
- The selected Fabric Manager has a conformant report whose `vm` profile passed ([contract §4.11](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#411-conformance-tests)).
- For additional interfaces: that report's `vm_additional` profile passed, and the lab gates of the Kubernetes Manager for additional-role VirtualNetworks passed ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)).
- A verified production deployment.

## Upgrade and Downgrade Strategy

Not supported: delete everything and reinstall ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#upgrade-and-downgrade-strategy)).

## Version Skew Strategy

Shared rules: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#version-skew-strategy). Every supported CLI sends the same field, and the server applies every attachment rule to a request from any CLI. A CLI that sends at most one entry keeps working: one entry on an additional-role Subnet gives the default primary interface and that additional interface. Keep osac-cli within one minor version of the fulfillment service.

## Support Procedures

**`SubnetDoesNotSupportVMs`.** The API, CLI and UI show `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` Inspect the Subnet eligibility fields, delete the failed ComputeInstance, and create it on a supported Subnet. Administrators can inspect the attachment's `status.jobs` for the detailed diagnostic.

**`NetworkAttachmentProgressing`, `WaitingForFabricBinding` or `NetworkAttachmentFailed`.** Run `kubectl get networkattachment computeinstance-<API ID> -n <hub networking namespace> -o yaml`, and the same for each additional interface's `computeinstance-<API ID>-net<i>`; read the `Ready` condition and the `osac_error` message of the AAP job in `status.jobs` of the one that is not Ready. Retryable failures resume after repair; after a final failure, delete and recreate the ComputeInstance.

**`WaitingForIPAddress`, or `IPAddressNotFound` naming `tenant`.** Check `kubectl get vmi -n <namespace> -o yaml`. Either the namespace's primary network is not the Subnet's, or the guest got no lease from the manager's DHCP. Repair the manager, then restart the VM.

**An additional interface without an address (`WaitingForDHCPLease`, `IPAddressNotFound` naming `net<i>`).** The VM runs and its other interfaces work, but it is not Ready. Run `kubectl get networkattachment computeinstance-<API ID>-net<i> -n <hub networking namespace> -o yaml` and read `status.dhcpLease` and the `query_dhcp_lease` entry in `status.jobs`.
- Entry `Retrying`, no lease yet: the guest has not asked for an address. Check in the guest that the interface with the MAC address of `spec.interface.macAddress` is up and runs a DHCP client, and that the image applied OSAC's configuration ([Guest network configuration](#guest-network-configuration)); once it has a lease, the next query reports it.
- The guest asks and gets no answer: the Subnet's network on the cluster or the Fabric's DHCP is at fault. Check the network named by `vm_attachment.network` (recorded in `status.vmAttachment.network`) in the VM's namespace and the Fabric Manager's DHCP for the Subnet; repair the manager, then renew the lease in the guest.
- Entry `Failed`: the query failed finally or its result was rejected; the message says why, and the ComputeInstance is `NetworkAttachmentFailed`. Repair the Fabric Manager, then delete and recreate the ComputeInstance.

**A static interface is unreachable.** The VM is Ready and its status shows the address the tenant set, but nothing reaches it. Look up the interface's MAC address (`spec.interface.macAddress`) in the fabric's ARP or EVPN MAC/IP table for the Subnet: absent, the guest did not apply the configuration (check the image runs cloud-init with network configuration enabled, or is a sysprepped Windows image, and read `networkData` or the Unattend.xml on the VM); present with that address, check that the segment enforces no DHCP-based address check and the interface's SecurityGroups. A guest cannot pick up a changed configuration: recreate the VM.

**An additional interface reaches nothing beyond its Subnet.** By design it has no default route ([Guest network configuration](#guest-network-configuration)). On a static Subnet the Subnet's host routes add routes through the gateway; on a DHCP Subnet a route to another network comes from the provider's Fabric DHCP settings or from the guest's own configuration.

**Primary interface has an address but no default route.** The manager's DHCP reply lacks the router option for the Subnet gateway. Repair the manager, then renew the lease in the guest.

**Delete stuck.** The automatic ExternalIPAttachment, ExternalIP, VM, or one of the NetworkAttachments still exists. Check its `Ready` condition and AAP job and repair the provider; retries continue.

## Infrastructure Needed

- An AAP execution environment with the `osac.templates.ocp_virt_vm` Ansible role that builds the VM as in [VM construction](#vm-construction).
- An E2E lab with a real EVPN fabric and `cudn_evpn`; for additional interfaces, also `openperouter_evpn` with its cluster prerequisites ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)) and a Fabric Manager that declares `vm_dhcp` for DHCP Subnets ([contract §4.2](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#42-registration-and-capabilities)); Linux cloud images and a sysprepped Windows Server image for the guest network configuration.

---

## Provenance

Authored: draft @ design 0.15.0 - cd88680, workspace main @ 74219998b
Final: revise @ design 0.15.0 - 922de34, workspace main @ 032e75ead

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"922de34","source_repo":"032e75ead","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","respond","respond","respond","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
