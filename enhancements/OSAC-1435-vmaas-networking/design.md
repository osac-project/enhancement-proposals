---
title: vmaas-networking
authors:
  - dmanor@redhat.com
creation-date: 2026-07-08
last-updated: 2026-12-15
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
    - [Static Subnets](#static-subnets)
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

This design connects a ComputeInstance to its tenant Subnets, through one primary interface and zero to seven secondary interfaces, with the [Unified Networking](/enhancements/OSAC-1433-unified-networking/design.md) resources and the [Network Manager Integration Contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md) ("the contract"), and lets a tenant request an ExternalIP for the primary interface in the create call. Requirements: [PRD](prd.md).

## Motivation

A VM needs its tenant networks and SecurityGroup policy before first boot. Some workloads need more than one network: besides the interface that carries the default route, they need interfaces on separate networks, for example a management or a storage network.

### Goals

- One primary interface and zero to seven secondary interfaces per VM, chosen at creation; one network attachment per interface, each prepared before the VM exists.
- The interface role follows from the Subnet's VirtualNetwork ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)); the attachment has no role field.
- One VM shape per interface role for every OSAC Kubernetes Manager of that role.
- The address of every interface whose address OSAC assigns in ComputeInstance status, read only from KubeVirt: the primary interface's and a secondary interface's on a DHCP Subnet. On a static Subnet the tenant sets the address inside the guest, for example through the VM console, and OSAC neither knows nor shows it ([Static Subnets](#static-subnets)).
- Optional automatic external access, on the primary interface, in the create call.

### Non-Goals

- CaaS and BMaaS networking ([CaaS](/enhancements/OSAC-1436-caas-networking/design.md), [BMaaS](/enhancements/OSAC-1437-bmaas-networking/design.md)).
- Manager behavior (the contract, and each Kubernetes Manager's own design).
- Adding, removing or changing an interface of an existing VM (hot-plug).
- A default route, an ExternalIP, or NAT on a secondary interface.
- Network configuration inside the guest: addresses, DHCP, routes, DNS, MTU, IPv6 ([Guest network configuration](#guest-network-configuration)).
- VM runtimes other than KubeVirt, and cross-cluster VM networking: one tenant's VMs on more than one cluster, or moving a tenant's VMs or networking between clusters ([cluster placement boundary](/enhancements/OSAC-1433-unified-networking/design.md#networking-hub-support-boundary)).

## Proposal

A VM has exactly one primary interface and up to seven secondary interfaces. The primary interface is on a Subnet of a VirtualNetwork with interface role `primary`: it carries the default route and is the target of ExternalIPAttachments and automatic external access. Every other interface is secondary, on a Subnet of a VirtualNetwork with interface role `secondary`: it reaches its Subnet and carries no default route. Its address comes from its Kubernetes Manager, as the primary interface's does, or, on a static Subnet, the tenant sets it inside the guest ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)). The set of interfaces is fixed at creation.

The ComputeInstance controller creates one NetworkAttachment per interface before the VM:
- **Primary interface.** Its Kubernetes Manager returns a namespace on the tenant's assigned VM-hosting cluster whose primary network is the Subnet's network, and VMaaS creates the VM there. Once VMaaS discovers the VM's address on that interface, the Fabric Manager binds that address to the interface's SecurityGroups.
- **Secondary interface.** Before the VM exists, its Kubernetes Manager makes the Subnet's network attachable by name in that same namespace and returns the name. On a DHCP Subnet the Kubernetes Manager assigns the interface an address from the Subnet's overlay range; once VMaaS discovers it, the Fabric Manager binds it to the interface's SecurityGroups, as for the primary interface. On a static Subnet the Fabric Manager has no task for the interface, and OSAC knows no address for it ([Static Subnets](#static-subnets)).

OSAC writes no network configuration into the guest; the image or the tenant turns on DHCP on a secondary interface ([Guest network configuration](#guest-network-configuration)). VMaaS creates the VM only when every attachment is prepared. The VM is Ready only when the address of the primary interface and of every DHCP secondary one is discovered and bound on the Fabric; a static one needs only its preparation. Delete removes automatic external access first, then the VM, then every NetworkAttachment.

**Standalone profile exception (OSAC-7436).** The flow below describes the paired-manager path. In a new VMaaS-only hub profile, the Kubernetes Manager alone applies the VM NetworkAttachment; there is no Fabric address bind or `WaitingForFabricBinding` step, and a VM has only its primary interface, because that profile has no secondary-role VirtualNetworks. The OSAC-7436 design specifies standalone networking ownership, the installation-wide ExternalIP protocol/port limit, NATGateway and egress-guard behavior, and tenant-visible status during EgressIP reassignment. This profile does not add remote VM-hosting clusters. See the [OSAC-7436 design](/enhancements/OSAC-7436-kubernetes-only-k8s-manager-networking/design.md).

### Workflow Description

Actors: the Tenant User (public gRPC API or `osac` CLI) and the [components](#component-responsibilities). Starting state: provider networking is enabled, the NetworkClass is READY, and the [creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates) pass (including `DefaultNetworkingReady`); for automatic access, a READY ExternalIPPool has free capacity ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)); for a secondary interface, the NetworkClass selects a Kubernetes Manager for secondary-role VirtualNetworks ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#networkclass)), so the tenant has a READY Subnet and SecurityGroup on such a VirtualNetwork.

#### Create

1. The Tenant User creates a ComputeInstance:
   ```bash
   osac create computeinstance --template rhel9 --name my-vm \
     --network-attachment subnet=my-subnet,security-groups=sg-web,sg-db
   osac create computeinstance --template rhel9 --name my-vm2 --external-ip-attachment
   osac create computeinstance --template rhel9 --name my-vm3 \
     --network-attachment subnet=my-subnet,security-groups=sg-web \
     --network-attachment subnet=oob-subnet,security-groups=oob-sg
   ```
   Form 1 selects a Subnet and two SecurityGroups, each by name or API ID (`security-groups=` last); the CLI resolves a name with a List in the tenant and fails, sending nothing, when none or several match. Form 2 uses the tenant defaults and requests automatic external access (`auto_external_ip_attachment`). Form 3 repeats `--network-attachment`: `my-subnet` belongs to a primary-role VirtualNetwork and becomes the primary interface; `oob-subnet` belongs to a secondary-role VirtualNetwork and becomes the secondary interface `net1`. Without its first flag, form 3 gives the same secondary interface and a primary interface on the tenant's default Subnet with the default SecurityGroup. A static Subnet is selected the same way; the request carries no address.
2. The fulfillment service resolves and validates the attachments, puts them in stored order (the primary attachment first), and checks the gates ([Network attachment and validation](#network-attachment-and-validation)); a failure rejects the create and stores nothing. Otherwise, in one transaction, it stores the ComputeInstance and, with automatic access and provider networking enabled, the automatic ExternalIP (PENDING) ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access)), then creates their CRs.
3. The ComputeInstance feedback controller adds its finalizer `osac.openshift.io/computeinstance-feedback`. The ComputeInstance controller adds its finalizer `osac.openshift.io/computeinstance` and creates one NetworkAttachment per stored attachment, each with the same finalizer, the annotation `osac.openshift.io/tenant` copied from the ComputeInstance, `target` = `{kind: ComputeInstance, id: <API ID>}`, `subnet` = the attachment's Subnet API ID, and `securityGroups` = its SecurityGroup API IDs:
   - the primary interface (stored index 0): `computeinstance-<API ID>`, with `interface` = `{type: overlay}`;
   - the secondary interface at stored index i (1 to 7): `computeinstance-<API ID>-net<i>`, with `interface` = `{type: overlay, name: net<i>}` ([names and MAC addresses](#network-attachment-and-validation)).

   It sets `NetworkReady=False`, reason `NetworkAttachmentProgressing`.
4. **Primary interface.** The networking controller runs Kubernetes `apply_network_attachment` on the primary NetworkAttachment, again after each retryable failure; the manager binds the VM's interface to the policy objects of its SecurityGroups and returns `vm_attachment: {namespace}`.
   - Final failure or rejected result: the NetworkAttachment is `Ready=False`, reason `Failed`. The ComputeInstance controller reads the recorded eligibility of that attachment's Subnet. If `status.computeInstanceSupported` is explicitly `false`, it sets `NetworkReady=False`, reason `SubnetDoesNotSupportVMs`; otherwise it uses `NetworkAttachmentFailed`. It sets phase `Failed`, emits the Warning event matching the selected reason, and creates no VM. The fixed public message and classification rules are defined in [Network status](#network-status-and-address-discovery); eligibility does not gate the create or prevent the apply from running.
   - Result accepted ([Security Considerations](#security-considerations)): the networking controller records `status.vmAttachment`; the NetworkAttachment stays `Ready=False`, reason `Progressing`, until the Fabric bind (step 8).
5. **Secondary interfaces.** Once step 4's result is recorded, the networking controller prepares every secondary NetworkAttachment, in parallel with the others, again after each retryable failure: it runs Kubernetes `apply_network_attachment` on the attachment's own Kubernetes Manager, with the interface name and with `vm_namespace` = the namespace of step 4 ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)). The manager puts the interface's SecurityGroup policy in place in that namespace, makes the Subnet's network attachable there by name, and returns `vm_attachment: {namespace, network}`. The networking controller accepts the result as [Security Considerations](#security-considerations) states and records `status.vmAttachment`. On a DHCP Subnet the NetworkAttachment then stays `Ready=False`, reason `Progressing`, until its Fabric bind (step 8). On a static Subnet (`vm_services.dhcp: none`) this is the only task, and the NetworkAttachment is `Ready=True`, reason `Succeeded`.
   - Final failure or rejected result: the NetworkAttachment is `Ready=False`, reason `Failed`, and the ComputeInstance controller handles it as in step 4, with that attachment's Subnet. No VM is created. The VM's other NetworkAttachments keep their state until the tenant deletes the ComputeInstance.
6. When every NetworkAttachment has `status.vmAttachment`, the ComputeInstance controller sets `NetworkReady=False`, reason `VMNotRunning`. Only then does it run the `ocp_virt_vm` provision job. It tracks the job in the ComputeInstance `status.jobs` (task `provision`, `manager: none`) like a manager job ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)); the job template sets the §4.7 AAP job timeout. The job creates the DataVolumes, Secrets, and VM in the namespace of step 4 with the requested run strategy, one interface per attachment ([VM construction](#vm-construction)). It is idempotent by VM name and the `osac.openshift.io/compute-instance-id` label: a rerun keeps existing objects and creates only missing ones.
   - A failed provision job is final: the entry is `Failed` with the message, phase `Failed`, `Provisioned=False`, reason `ProvisioningFailed`; the tenant deletes the ComputeInstance. A failed job with the same spec stays final; a new spec runs it again as the next attempt.
   - Exception: an infrastructure failure that [contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors) retries (for example AAP `error` or the job timeout) sets the entry to `Retrying`; the job runs again after the §4.7 backoff.
7. When the VirtualMachineInstance (VMI) is `Running`: `NetworkReady=False`, reason `WaitingForIPAddress`, naming every interface whose address KubeVirt reports (the primary interface and every secondary interface on a DHCP Subnet) and that has none in status yet. When the VMI reports such an interface's address, the controller writes it to status ([Network status](#network-status-and-address-discovery)). Once every such address is in status, it sets `NetworkReady=False`, reason `WaitingForFabricBinding`, until step 8 has succeeded for every one.
8. Once an interface's address is in the ComputeInstance status, the networking controller runs Fabric `apply_network_attachment` on its NetworkAttachment with that address in its input ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-apply_network_attachment--delete_network_attachment)), again after each retryable failure; the interfaces run in parallel with each other. The Fabric Manager binds the address to the policy objects of the interface's SecurityGroups, or does nothing when its fabric does not enforce SecurityGroups. No such apply runs for an interface on a static Subnet.
   - Final failure: the NetworkAttachment is `Ready=False`, reason `Failed`. The ComputeInstance controller sets `NetworkReady=False`, reason `NetworkAttachmentFailed`, and phase `Failed`, and emits `NetworkAttachmentFailed`; the VM stays until the tenant deletes the ComputeInstance.
   - Success: the NetworkAttachment is `Ready=True`, reason `Succeeded`. When every NetworkAttachment of the VM is Ready and every interface whose address OSAC assigns has it, the ComputeInstance controller emits `NetworkAttached` and sets `NetworkReady=True`, reason `IPDiscovered`, then `Ready=True`. The VM is not Ready until then; whether a guest that runs no DHCP on a secondary interface holds it back depends on the guest agent ([Guest network configuration](#guest-network-configuration)).
9. In parallel with steps 3–8, the networking controller runs Fabric `create_external_ip`; the automatic ExternalIP becomes ALLOCATED, or FAILED after a final failure.
10. When it is ALLOCATED and the [endpoint is ready](#externalipattachment-target-compute_instance), the fulfillment service's automatic ExternalIPAttachment controller creates the ExternalIPAttachment `auto-eipa-<ExternalIP API ID>` ([Automatic external access](#automatic-external-access)). The networking controller builds `destination` from the primary interface's address, records it in `status.destination`, and runs Fabric `attach_external_ip`; the ExternalIPAttachment becomes READY, or FAILED after a final failure.

```mermaid
sequenceDiagram
    actor U as Tenant User
    participant F as Fulfillment service
    participant CI as ComputeInstance controller
    participant FB as Feedback controllers (per kind)
    participant N as Networking controller
    participant K as AAP: Kubernetes Manager (primary role)
    participant AK as AAP: Kubernetes Manager (secondary role)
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
        CI->>N: Create NetworkAttachment computeinstance-(API ID), and computeinstance-(API ID)-net(i) per secondary interface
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
            opt secondary interfaces, each in parallel with the others
                loop retryable failure, with backoff
                    N->>AK: apply_network_attachment (overlay, net(i), vm_namespace, SecurityGroup API IDs)
                end
                AK-->>N: vm_attachment {namespace, network}
                N-->>CI: status.vmAttachment recorded on computeinstance-(API ID)-net(i)
                opt static Subnet
                    N-->>CI: NetworkAttachment computeinstance-(API ID)-net(i) Ready=True, Succeeded
                end
            end
            alt a secondary interface's apply fails finally or its result is rejected
                N-->>CI: NetworkAttachment computeinstance-(API ID)-net(i) Ready=False, Failed
                CI->>CI: NetworkReady=False, NetworkAttachmentFailed or SubnetDoesNotSupportVMs, phase Failed, no VM
            else every attachment prepared
                CI->>CI: NetworkReady=False, VMNotRunning
                loop retryable infrastructure failure, with backoff
                    CI->>V: Provision job (status.jobs entry provision, manager none), vm_network
                end
                alt provision job fails
                    V-->>CI: Job failed
                    CI->>CI: Entry Failed, phase Failed, Provisioned=False, ProvisioningFailed
                else job succeeds
                    V->>KV: Create DataVolumes, Secrets, VirtualMachine (name = ComputeInstance CR name) in namespace
                    KV-->>CI: VMI Running
                    CI->>CI: NetworkReady=False, WaitingForIPAddress (names the interfaces without an address)
                    loop each interface tenant, and net(i) on a DHCP Subnet, in parallel
                        KV-->>CI: VMI interface reports an IPv4 address in the Subnet's overlay range
                        CI->>CI: Write IP to the interface's status entry; WaitingForFabricBinding once every such address is in status
                        loop retryable failure, with backoff
                            N->>FM: apply_network_attachment (overlay, target, interface, VM address, SecurityGroup API IDs)
                        end
                        alt final failure
                            N-->>CI: NetworkAttachment Ready=False, Failed
                            CI->>CI: NetworkReady=False, NetworkAttachmentFailed, phase Failed
                        else success
                            N-->>CI: NetworkAttachment Ready=True, Succeeded
                        end
                    end
                    CI->>CI: Once every NetworkAttachment is Ready: event NetworkAttached; NetworkReady=True, IPDiscovered, Ready=True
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
5. The controller deletes every NetworkAttachment of the VM: `computeinstance-<API ID>` and each `computeinstance-<API ID>-net<i>`, in any order. For each one, the networking controller cancels a running apply job ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)), runs Fabric `delete_network_attachment`, then Kubernetes `delete_network_attachment` on the Kubernetes Manager the attachment recorded, each until it succeeds and only on a manager whose apply job ever started, then removes its finalizer `osac.openshift.io/networkattachment`. The primary interface's Kubernetes Manager may delete its namespace, but only after every NetworkAttachment of the VM is deleted (`cudn_evpn` removes its namespace only in Kubernetes `delete_virtual_network`). With [provider networking disabled](#provider-networking-disabled) there is no NetworkAttachment, and steps 5 and 6 are skipped.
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
            opt an apply job running (Fabric or Kubernetes)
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

The ExternalIPAttachment always reaches the VM's primary interface; a secondary interface has no external access. The attach needs a [ready endpoint](#externalipattachment-target-compute_instance); before that it fails with `FAILED_PRECONDITION`. `--external-ip-attachment` makes OSAC attach once the endpoint is ready ([Automatic external access](#automatic-external-access)).

### API Extensions

- **fulfillment-service fields:** `ComputeInstanceSpec.network_attachments` (14, `repeated ComputeNetworkAttachment {subnet, security_groups}`, at most 8 entries: the primary attachment and up to seven secondary ones, stored with the primary attachment first) and `auto_external_ip_attachment` (18); `ComputeInstanceStatus.internal_ip_address` (3, the primary interface's address) and `compute_network_attachment_statuses` (8, `{subnet_ref, ip_address}`, one entry per attachment in stored order). No other field or message is added: the interface role comes from the VirtualNetwork ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)), and the addressing mode from the Subnet ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)).
- **osac-cli:** `--network-attachment` may repeat, up to 8 times. `osac describe computeinstance` prints one row per interface, in stored order, with the columns `NAME` (`tenant`, `net1` …), `ROLE` (`primary` or `secondary`), `VIRTUAL NETWORK`, `SUBNET`, and `ADDRESS` (empty until known; `set in guest` on a static Subnet); `osac get computeinstance` keeps one `IP` column, the primary interface's address.
- **fulfillment-service, new:** `COMPUTE_INSTANCE_CONDITION_TYPE_NETWORK_READY = 9` in the public and private `ComputeInstanceConditionType`, mapped from the hub condition `NetworkReady`.
- **osac-operator ComputeInstance CRD:** `spec.networkAttachments` ([validation](#network-attachment-and-validation)); condition type `NetworkReady`; the API ID label `osac.openshift.io/computeinstance-uuid` ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#hub-crs)); `status.jobs` for the `ocp_virt_vm` provision and deprovision jobs, in the `NetworkJobStatus` shape of [contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership), Job tracking. Finalizers: `osac.openshift.io/computeinstance` (ComputeInstance controller; also on the NetworkAttachment) and `osac.openshift.io/computeinstance-feedback` (ComputeInstance feedback controller; removed last).
- **NetworkAttachment** ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#networkattachment)): VMaaS creates and deletes the overlay kind, one per attachment; a secondary interface's has `spec.interface.name`, and its status carries `vmAttachment.network`. The primary interface's has neither. The networking controller runs each one's tasks on the Kubernetes Manager it recorded and on the Fabric Manager.
- **Controllers down:** without the networking controller, no NetworkAttachment becomes Ready and no VM is created.

### Implementation Details/Notes/Constraints

#### Network attachment and validation

The fulfillment service applies the [Unified defaulting table](/enhancements/OSAC-1433-unified-networking/design.md#network-attachment-field-presence-and-defaulting), [creation readiness gates](/enhancements/OSAC-1433-unified-networking/design.md#creation-readiness-gates), and [error codes](/enhancements/OSAC-1433-unified-networking/design.md#error-codes). For a ComputeInstance it resolves and checks the list in this order, before anything is stored:

1. It resolves each entry as the Unified defaulting table states, entry by entry. A secondary entry without SecurityGroups is rejected here (first row of the table below), before the list rules.
2. If no entry uses a primary-role VirtualNetwork, it adds the tenant's default Subnet and default SecurityGroup as the primary attachment. So a request whose only entry is on a secondary-role Subnet gives a VM with the default primary interface and one secondary interface.
3. It applies the remaining checks of the table below, in table order.
4. It applies the gates: every resolved Subnet and SecurityGroup is READY.

| Check | Error |
|---|---|
| A secondary entry without SecurityGroups of its VirtualNetwork (the Unified rule for a Subnet outside the tenant's default VirtualNetwork; rejected in step 1) | `INVALID_ARGUMENT` |
| More than one entry on primary-role VirtualNetworks | `INVALID_ARGUMENT`, message "exactly one network attachment must use a VirtualNetwork with interface role primary" |
| Two entries in one VirtualNetwork | `INVALID_ARGUMENT`, message "at most one network attachment per VirtualNetwork" |
| Two entries whose Subnet CIDRs overlap | `INVALID_ARGUMENT`, message "network attachments have overlapping Subnet CIDRs" |
| More than 8 entries, counting a primary attachment added in step 2 (a request that itself has more than 8 is rejected before step 1, by the API field's own limit) | `INVALID_ARGUMENT`, message "at most 8 network attachments are supported" |
| A ninth `--network-attachment` (CLI, before sending) | Rejected by the CLI |
| Update of `network_attachments` or `auto_external_ip_attachment` (recreate the VM instead) | `INVALID_ARGUMENT` |

The same Subnet twice is two entries in one VirtualNetwork, so a VM attaches at most once to a Subnet, and (`target`, `subnet`) identifies an attachment.

A deployment without a Kubernetes Manager cannot enable VMaaS ([Unified — Subnet address plan](/enhancements/OSAC-1433-unified-networking/design.md#subnet-address-plan) Validation), so a ComputeInstance call there fails with OSAC-3046's `UNAVAILABLE` ("the vmaas service is not enabled on this server"; PRD FR-5).

**Interface roles.** The attachment on a primary-role VirtualNetwork is the VM's primary interface and its default route; every other attachment is a secondary interface. There is no primary field: the role is the interface role of the Subnet's VirtualNetwork, fixed when that VirtualNetwork was created ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork); [Alternatives](#alternatives-not-implemented) explains why).

**Stored order.** The fulfillment service stores the primary attachment first, then the secondary ones in request order. So `network_attachments[0]` and `compute_network_attachment_statuses[0]` are always the primary interface, whatever the request order.

**Interface names and MAC addresses.** The primary interface is named `tenant`. The secondary interface at stored index i (1 to 7) is named `net<i>` (`net1` … `net7`); the list is immutable, so a name never changes. OSAC assigns no MAC address. For a secondary interface, KubeMacPool, which OpenShift Virtualization runs by default, writes a free MAC address into the VM spec when the VM is created. It stays the same across restarts and live migration, so a setting the guest saved for the interface keeps working. KubeMacPool is a prerequisite of a VM-hosting cluster that offers secondary interfaces ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md#per-cluster-prerequisites)). Its addresses are unique in one cluster, which is enough: a tenant's VMs, and so every VirtualNetwork's, run on one cluster.

**Deletion guards.** A Subnet or SecurityGroup delete is rejected while any entry of a ComputeInstance's stored list references it ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#deletion-dependency-guards)).

The CRD mirrors the attachments, in stored order, as `spec.networkAttachments[]` with `subnetRef` and `securityGroupRefs` (API IDs, never names). Two rules check it; the CRD checks no interface role, because the fulfillment service already did:
- on `networkAttachments`: `maxItems: 8`;
- on `spec`, in CEL: `has(self.networkAttachments) == has(oldSelf.networkAttachments) && (!has(self.networkAttachments) || self.networkAttachments == oldSelf.networkAttachments)` (message "networkAttachments are immutable after creation"). It sits on `spec` because a `self == oldSelf` rule on the field does not run when the field is added or removed.

#### VM construction

The primary interface's Kubernetes Manager owns the namespace; VMaaS owns the VM, whose `metadata.name` is the hub ComputeInstance CR name. The controller passes one networking input to `ocp_virt_vm`: `vm_network: {namespace, networks, interfaces, labels}`, and the cluster the job must act on: `cluster: {id: <assigned VM-hosting cluster name>}`, copied from the ComputeInstance's immutable `osac.openshift.io/vm-cluster` annotation ([OSAC-7305 design §4.1.4](/enhancements/OSAC-7305-remote-vm-cluster-networking/design.md#414-network-task-targeting)). The shape is the networking contract's `cluster` key ([contract §4.5](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#45-task-input)): the job reads the kubeconfig mounted for that `id`, never a deployment-wide one, and the input carries no credential, token, server URL, or CA. This document owns that targeting for the VM job.

- `namespace` = the primary NetworkAttachment's `status.vmAttachment.namespace`; every secondary NetworkAttachment records the same namespace. The ComputeInstance's `status.virtualMachineReference` (`namespace` and `kubeVirtVirtualMachineName`, read by [OSAC-55 snapshots](/enhancements/OSAC-55-vm-snapshots/README.md)) holds the VM's namespace and name. The ComputeInstance controller writes it, from `vm_network.namespace` and the CR name, in the same status update that records the CR's first provision entry (before the launch call).
- `networks` = one entry per attachment, in stored order, for `spec.template.spec.networks`: `{name: tenant, pod: {}}` for the primary interface, and `{name: net<i>, multus: {networkName: <network>}}` for each secondary interface, where `<network>` is its NetworkAttachment's `status.vmAttachment.network`.
- `interfaces` = one entry per attachment, in the same order, for `spec.template.spec.domain.devices.interfaces`: `{name: tenant, binding: {name: l2bridge}}` for the primary interface, and `{name: net<i>, bridge: {}}` for each secondary interface. The job sets no `macAddress`, and a rerun keeps the one the VM has.
- `labels` = `{osac.openshift.io/compute-instance-id: <ComputeInstance API ID>}`, merged into `spec.template.metadata.labels` and set on the DataVolumes and Secrets.

For Linux and Windows, the job replaces the template's default `networks` and `interfaces` with these and keeps them on later reconciles. The VM also has the label `osac.openshift.io/computeinstance: <hub CR name>` (not the finalizer of that name), which no manager uses. The template has no other networking logic. A VM with one secondary interface:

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
            - {name: tenant, binding: {name: l2bridge}}
            - {name: net1, bridge: {}}                 # KubeMacPool adds macAddress
      volumes:
        - name: cloudinit
          cloudInitConfigDrive:
            userData: <tenant user data, when given>
```

**How the VM reaches the Subnet: primary interface.** The VM spec never names the network; the Kubernetes Manager makes the Subnet's network the returned namespace's primary network. With OSAC's [`cudn_evpn`](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/design.md), that is a primary Layer2 EVPN ClusterUserDefinedNetwork selecting the namespace ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#osac-kubernetes-manager-tasks-osac-internal)); `pod: {}` is that user-defined network and `l2bridge` gives the VM a plain L2 interface on it.

**How the VM reaches the Subnet: secondary interface.** The Kubernetes Manager for secondary-role VirtualNetworks makes the Subnet's network attachable by name in the VM's namespace: `vm_attachment.network` names a NetworkAttachmentDefinition there ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)). `multus: {networkName: <network>}` plugs the interface into it, and `bridge: {}` gives the VM a plain L2 interface. On such a Subnet the Kubernetes Manager serves the gateway on every VM host; on a DHCP Subnet it also assigns the interface's address from the Subnet's overlay range, which KubeVirt hands to the guest by DHCP without a default route ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)); on a static Subnet the tenant sets the address inside the guest ([Static Subnets](#static-subnets)). OSAC's manager for this role is `openperouter_evpn`; how it builds the network is [its design's](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md).

**Why only a namespace and a network name.** OSAC validates two small values, and one VM shape per interface role works with every OSAC Kubernetes Manager of that role.

**DataVolumes.** The root disk uses a registry source with `source.registry.pullMethod: node`, so the node pulls the image and the import needs no tenant network. Additional disks use `source.blank`. VM create uses no other source type.

#### Guest network configuration

OSAC writes no network configuration into a guest: not for the primary interface, not for a secondary one, on Linux or Windows. The tenant's user data and Unattend.xml are used unchanged. What each interface needs in the guest:

| Interface | In the guest |
|---|---|
| Primary (`tenant`) | DHCP, as on a VM with one interface. It is the first interface of the VM, and images run DHCP on the first interface by default. |
| Secondary, on a DHCP Subnet | DHCP, which the image or the tenant turns on. KubeVirt's DHCP answers with the address the Kubernetes Manager assigned and offers no router ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)), so the guest keeps the default route of the primary interface. KubeVirt also offers the cluster's DNS servers there; the guest should ignore them, because they are reached through the primary interface, which offers its own. |
| Secondary, on a static Subnet | The tenant sets the address ([Static Subnets](#static-subnets)). |

Windows runs DHCP on every interface by default. Some Linux images run it only on the first one; there, the tenant turns on DHCP on each secondary interface on a DHCP Subnet, in the user data or inside the guest, for example through the VM console. The guest must use the assigned address: the cluster drops traffic from any other one.

The VM lists its interfaces to the guest in stored order, the primary one first, so the tenant finds an interface by its position ([lab gate](#graduation-criteria) 1). A secondary interface keeps its MAC address for the life of the VM ([Interface names and MAC addresses](#network-attachment-and-validation)), so a setting that the guest saved for it stays valid across restarts.

**What the status can show.** OSAC cannot see the guest's configuration. A DHCP secondary interface's status shows the address the Kubernetes Manager assigned once KubeVirt reports it, as for the primary interface ([Network status](#network-status-and-address-discovery)). When the guest runs no DHCP on the interface, the result depends on the QEMU guest agent:
- Without the agent, KubeVirt reports the assigned address, so the VM can be Ready while its guest does not use the address yet.
- With the agent, KubeVirt drops the assigned address when the agent reports the interface without one. The VM then stays at `WaitingForIPAddress`, or returns to it when the agent starts, naming the interface, until DHCP runs on it.

#### Static Subnets

On a static Subnet ([Unified — Subnet](/enhancements/OSAC-1433-unified-networking/design.md#subnet)) nothing assigns an address, and OSAC takes no part in addressing. After the VM runs, the tenant sets the interface's address, the Subnet's prefix length, and any routes through the Subnet's gateway inside the guest, for example through the VM console ([console access](https://github.com/osac-project/osac/blob/main/fulfillment-service/docs/VM_CONSOLE.md)) or a session over the primary interface. The gateway is the Subnet's first address (for `10.200.5.0/24`, `10.200.5.1`).

- The console needs a guest login with a password, which the tenant's image or user data provides; an SSH key does not work there, and stock cloud images have no password. OSAC sets none.
- The tenant keeps the setting across reboots with the guest's own network tools. A recreated VM starts without it.
- The tenant plans the addresses: each one inside the Subnet, not its network, broadcast or gateway address, and used once. OSAC does not check this, and two VMs with one address disturb each other.
- The status entry of the interface has no address, and the VM is Ready without one, so Ready does not mean that the interface is reachable. The interface's SecurityGroups apply from the start, whatever address the guest uses.

#### Network status and address discovery

`status.computeNetworkAttachmentStatuses` (API `compute_network_attachment_statuses`) has one entry per attachment, in stored order, from the moment the controller creates the NetworkAttachments: `{subnetRef: <Subnet API ID>, ipAddress: <address>}`, with `ipAddress` empty until the address is known.

**Primary interface.** The Kubernetes Manager's DHCP gives the guest an address from the Subnet's overlay range ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing), recorded in the Subnet CR `status.ipam`); OSAC never queries that DHCP. The controller reads the VMI `status.interfaces` entry whose `name` is the VM's `pod` network name (`tenant`) and takes the first IPv4 address in its `ipAddresses` that lies in the overlay range. It ignores every other entry, including guest-only interfaces from the QEMU guest agent. The NetworkAttachment stores the address only in its Fabric task input. The controller writes the address to:
- `status.computeNetworkAttachmentStatuses[0].ipAddress` (API `compute_network_attachment_statuses[0].ip_address`);
- `status.ipAddress` (API `internal_ip_address`).

**Secondary interfaces on a static Subnet.** Their status entries keep an empty `ipAddress`: OSAC assigned no address, and the controller ignores any address the VMI reports for them, for example from the QEMU guest agent. They never hold the VM at `WaitingForIPAddress` ([Static Subnets](#static-subnets)).

**Secondary interfaces on a DHCP Subnet.** The secondary-role Kubernetes Manager assigns the interface an address from the Subnet's overlay range and keeps it across restarts and live migration; KubeVirt hands it to the guest by DHCP ([contract §4.8](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#48-addressing)). The controller reads it as it reads the primary interface's: from the VMI `status.interfaces` entry whose `name` is the interface's name (`net<i>`), the first IPv4 address in its `ipAddresses` that lies in the Subnet's `overlay_ipv4_cidrs`, which KubeVirt reports because the cluster assigned it. OSAC never queries a DHCP server for it. The controller writes the address to `status.computeNetworkAttachmentStatuses[i].ipAddress` (API `compute_network_attachment_statuses[i].ip_address`), the entry at the attachment's stored index, and the networking controller then runs the NetworkAttachment's Fabric apply with it ([Create](#create) step 8). While it has no address, `NetworkReady` is False with reason `WaitingForIPAddress`, which names the interface, so the VM is not Ready.

With no VMI (for example a `Halted` VM), the controller clears `status.ipAddress` and every `ipAddress` in `status.computeNetworkAttachmentStatuses`; it also clears an interface's address while the VMI reports no matching address for it. When the VMI runs again, the controller reads the primary interface's address and each DHCP secondary interface's address again.

A VM keeps every address across restarts and live migration. The Kubernetes Manager keeps the address of the primary interface and of every DHCP secondary interface ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)), so the Fabric bind of [Create](#create) step 8 runs once per interface; on a static Subnet the address is whatever the guest keeps. When an address that OSAC reads from the VMI changes to a non-empty value that differs from `interface.ipv4_address` in that NetworkAttachment's `status.taskInput`, the controller emits the Warning event `IPAddressChanged` (a manager defect); the Fabric bind and any ExternalIPAttachment destination keep the old address.

| `NetworkReady` | Reason | When |
|---|---|---|
| False | `NetworkAttachmentProgressing` | Some attachment is not prepared yet: a NetworkAttachment does not exist yet, the primary one has no `status.vmAttachment` yet (Kubernetes apply running or retrying), or a secondary one has none yet (waiting for the primary interface's namespace, or its Kubernetes apply running or retrying). The message comes from the `Ready` condition of the first such NetworkAttachment in stored order. |
| False | `SubnetDoesNotSupportVMs` | Kubernetes `apply_network_attachment` of one of the VM's attachments has failed finally (NetworkAttachment `Ready=False`, reason `Failed`) and that attachment's Subnet records `status.computeInstanceSupported: false`. Phase `Failed` (API state FAILED); no VM is created. Fixed public message: `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` |
| False | `NetworkAttachmentFailed` | An attachment failed finally in any other way: every other final apply failure or rejected result of any of the VM's attachments, including a final Kubernetes failure with eligibility true or unknown, and any final Fabric apply failure. Phase `Failed` (API state FAILED); after a Kubernetes failure no VM is created. Fixed public message: `Resource provisioning did not complete.` Raw manager and result-rejection diagnostics remain in administrator-visible hub `status.jobs`. |
| False | `VMNotRunning` | Every attachment is prepared (every NetworkAttachment has `status.vmAttachment`) and no VMI exists or its phase is not `Running` (VM being provisioned or scheduled, or `Halted`). |
| False | `WaitingForIPAddress` | The VMI is `Running` and reports no matching address for the primary interface or for a secondary interface on a DHCP Subnet. The message names every such interface (`tenant`, `net<i>`). An interface on a static Subnet never causes it. |
| False | `WaitingForFabricBinding` | Every address that OSAC reads from the VMI is in status, and the NetworkAttachment of such an interface is not Ready yet (Fabric apply running or retrying). The message comes from the `Ready` condition of the first such NetworkAttachment in stored order. |
| True | `IPDiscovered` | The address of every interface, except those on static Subnets, is in status and every NetworkAttachment is Ready. |
| True | `ProvisioningDisabled` | [Provider networking is disabled](#provider-networking-disabled). |

The reasons and their meaning are the same for one attachment and for several. The ComputeInstance controller selects `SubnetDoesNotSupportVMs` only after observing a terminal failed Kubernetes apply entry on one of the VM's NetworkAttachments; it reads that attachment's Subnet by API ID from the hub API server and distinguishes an explicitly stored `false` from an absent/unknown value. A transient read failure retries the read without changing or rerunning the terminal attachment task. Retryable applies keep `NetworkAttachmentProgressing`, even when eligibility is false. A successful apply is never overridden by eligibility, and a Fabric failure never selects this reason. This is failure classification, not an admission or provisioning gate: no new manager result field, raw-message parsing, CUDN lookup, or subnet-count check is added to VMaaS. OSAC's Kubernetes Manager for secondary-role VirtualNetworks reports every Subnet as supporting VMs, so with it the reason concerns the primary interface's Subnet.

**Accepted classification tradeoff.** The reason reports recorded VM eligibility; it does not prove that ownership caused the task failure. An unrelated final Kubernetes apply failure, such as a non-retryable permission error or a failed play with no `osac_error` ([contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors)), still selects `SubnetDoesNotSupportVMs` when eligibility is explicitly false. Its fixed guidance can therefore direct the tenant to another Subnet where the same failure recurs. This design accepts that imprecision to keep the existing manager contract and classification rule. Administrators use hub `status.jobs` to diagnose and repair the underlying failure; choosing a supported Subnet alone does not guarantee success.

The feedback path maps `NetworkReady` to the existing public/private `COMPUTE_INSTANCE_CONDITION_TYPE_NETWORK_READY` condition, preserves `SubnetDoesNotSupportVMs`, and selects its fixed message above. API, CLI, and UI therefore show the same explanation without clients inferring the cause or copying `osac_error`. The existing Subnet eligibility fields remain available as context. Record the reason when processing the failed attempt; later eligibility changes do not relabel or retry that terminal failure. The tenant deletes the failed ComputeInstance and creates a new one on a supported Subnet.

`Ready=True` requires a ready VM and `NetworkReady=True`, so it waits for the address of every interface that is not on a static Subnet. `WaitingForIPAddress` has no timeout; its message names each interface and its overlay range. 10 minutes after the VMI's transition to `Running`, when an interface still has no address, the controller emits the Warning event `IPAddressNotFound`, once per VMI; its message names every interface without an address (`tenant`, `net<i>`). An interface on a static Subnet never appears there.

#### ExternalIPAttachment target `compute_instance`

| Item | VMaaS definition |
|---|---|
| Endpoints | One per ComputeInstance: its primary interface. A secondary interface is never an endpoint. `target_endpoint` must be `UNSPECIFIED`, else `INVALID_ARGUMENT`. |
| Endpoint ready | API state `COMPUTE_INSTANCE_STATE_RUNNING`, condition `COMPUTE_INSTANCE_CONDITION_TYPE_READY` TRUE (so after the primary interface's Fabric bind, [Network status](#network-status-and-address-discovery)), `compute_network_attachment_statuses[0].ip_address` set, and not being deleted. Because `READY` needs the address of every interface that is not on a static Subnet, automatic external access also waits for the addresses and Fabric binds of the secondary interfaces on DHCP Subnets. |
| `destination.address` | The primary interface's address: the hub ComputeInstance's `status.computeNetworkAttachmentStatuses[0].ipAddress`. While it is empty, the ExternalIPAttachment stays PENDING (`Progressing`) and no job starts. |
| `destination.routing_domain` | `{type: tenant_virtual_network, virtual_network_id: <API ID of the primary attachment's VirtualNetwork>, subnet_id: <API ID of the primary attachment's Subnet>}`. |
| Automatic access | One ExternalIPAttachment for the VM ([Automatic external access](#automatic-external-access)). |

#### Automatic external access

`auto_external_ip_attachment: true` requests one endpoint: the VM's primary interface, whatever secondary interfaces the VM has. Shared rules, including labels and when the attachment is created: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#automatic-external-access). ComputeInstance readiness never waits for it; if the ExternalIP or ExternalIPAttachment fails, the VM keeps working without external access.

#### Provider networking disabled

Shared rules: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#provider-networking-control). With provider networking disabled, OSAC runs no networking job and the VM still runs. The ComputeInstance controller reads the deployment setting and uses this fallback:
- `vm_network` has `namespace` = the Tenant's `status.namespace`, `networks` = `[{name: default, pod: {}}]`, `interfaces` = `[{name: default, masquerade: {}}]`, and the same `labels` (the cluster default pod network).
- The VM has this one interface: no secondary-role VirtualNetwork can be created there ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)), so no request can contain a secondary entry.
- No NetworkAttachment. `NetworkReady=True`, reason `ProvisioningDisabled`.
- `status.ipAddress` is the first IPv4 address of the VMI interface `default`, not a tenant address. `compute_network_attachment_statuses` stays empty, so the endpoint is never ready.
- Delete deprovisions the VM in that namespace; there is no NetworkAttachment to delete.

On a separate VM-hosting cluster the tenant namespace does not exist yet: only the networking `vm_attachment` task creates namespaces on that cluster, and this path runs no networking task. The fallback therefore depends on the tenant-namespace provisioning fix tracked in OSAC-7297 before it can run on an assigned cluster, and until that lands it is exercised only where `Tenant.status.namespace` already exists (the hub, in single-cluster deployments). This design adds no second namespace owner. The job still selects its cluster by `cluster.id` ([VM construction](#vm-construction)), so it never falls back to the hub.

#### Component responsibilities

| Component | Responsibility |
|---|---|
| fulfillment-service | Attachment resolution, validation, and stored order; gates and guards; the automatic ExternalIP and automatic ExternalIPAttachment controller; deletes automatic resources before the ComputeInstance CR; reads status after each signal. |
| ComputeInstance controller | Its finalizer on its CR and every NetworkAttachment; create and delete of one NetworkAttachment per attachment; the name of each secondary interface; `vm_network`; `ocp_virt_vm` jobs, their `status.jobs` entries, retries, and cancel; the target VM-hosting cluster; the address discovery of the primary interface and of each secondary interface on a DHCP Subnet; `NetworkReady` and its events; the disabled fallback. |
| Feedback controllers (per kind) | One per CR kind (ComputeInstance, ExternalIP, ExternalIPAttachment); each signals the fulfillment service on a status change and after it removes its finalizer ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#hub-crs)), and it reads the status. The ComputeInstance one owns `osac.openshift.io/computeinstance-feedback`. |
| Networking controller | Runs and validates the NetworkAttachment tasks. Primary interface: Kubernetes before the VM, Fabric with the VM address from the ComputeInstance status. Secondary interface: Kubernetes with the primary interface's namespace, before the VM; then, on a DHCP Subnet only, Fabric with the VM address from the ComputeInstance status, as for the primary interface. Also runs the Fabric ExternalIP and ExternalIPAttachment tasks; builds `destination` and records it in the ExternalIPAttachment status; keeps its finalizers. |
| `ocp_virt_vm` | Creates and deletes the VM, DataVolumes, and Secrets in `vm_network.namespace`, with the networks and interfaces of `vm_network`. |
| KubeVirt | Runs the VM, hands each DHCP secondary interface's assigned address to the guest by DHCP, and reports the addresses of the primary interface and of every secondary interface on a DHCP Subnet in the VMI `status.interfaces`. |
| Kubernetes Manager for primary-role VirtualNetworks | Subnet network, namespace, policy, DHCP. Never reads or modifies the VM. |
| Kubernetes Manager for secondary-role VirtualNetworks | Subnet network, attachable by name in the VM's namespace; policy there; the Subnet's gateway on every VM host; on a DHCP Subnet, each interface's address, kept across restarts and live migration, with no router offered. Never reads or modifies the VM. |
| Fabric Manager | Binds each interface's address to its SecurityGroups' policy objects (or a documented no-op): the primary interface's and a DHCP secondary interface's, once VMaaS discovers it. Carries the secondary-role VirtualNetworks to the VM hosts; on a static Subnet, no DHCP, no attachment task, and a segment that passes traffic from every address of the Subnet. ExternalIP and DNAT tasks. |

#### Workload service design checklist

| [Checklist](/enhancements/OSAC-1433-unified-networking/design.md#workload-service-design-checklist) item | VMaaS |
|---|---|
| Network attachment field and target identity | `network_attachments`, one primary attachment and up to seven secondary ones ([validation](#network-attachment-and-validation)); `{kind: ComputeInstance, id: <API ID>}` for every attachment, which the target and the Subnet together identify ([Create](#create)) |
| Interface-selection field and default | None; the role follows from each Subnet's VirtualNetwork: one overlay interface `tenant` (primary) and the overlay interfaces `net1` … `net7` (secondary), named by stored order ([validation](#network-attachment-and-validation), [VM construction](#vm-construction)) |
| NetworkAttachment owner and timing | ComputeInstance controller; one per attachment, all before the VM (primary interface and secondary interfaces on DHCP Subnets: Fabric bind after address discovery; secondary interface on a static Subnet: Ready before the VM), all deleted after the VM is gone ([Create](#create), [Delete](#delete)) |
| Waiting and address reporting | [Network status](#network-status-and-address-discovery): the VM waits for the address of every interface that is not on a static Subnet; one address per such interface |
| ExternalIPAttachment target: readiness, `destination.address`, `destination.routing_domain` | [Target `compute_instance`](#externalipattachment-target-compute_instance): the primary interface |
| Automatic external access field and endpoints | [Automatic external access](#automatic-external-access): `auto_external_ip_attachment`, optional; one endpoint, the primary interface |
| Provider networking disabled fallback | [Provider networking disabled](#provider-networking-disabled): one interface, no secondary entry |
| Subnet LB VIP range | Not used. Primary interface and secondary interface on a DHCP Subnet: the overlay range, assigned by the Kubernetes Manager; on a static Subnet, an address the tenant picks and sets inside the guest |

### Security Considerations

- Policy is in place before traffic on every interface. The primary interface's Kubernetes Manager binds the interface to its SecurityGroups' policy objects before the VM exists. A secondary interface's Kubernetes Manager puts that interface's SecurityGroup policy in place in the VM's namespace before it makes the Subnet's network attachable there, and VMaaS creates the VM only when every secondary NetworkAttachment has that result. Each interface has its own SecurityGroups, which belong to its own VirtualNetwork and do not apply to the VM's other interfaces. A pod without the API ID label, such as a CDI importer pod, gets only [the Kubernetes Manager's baseline deny (contract §4.10)](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#osac-kubernetes-manager-tasks-osac-internal); importer pods need no network because the node pulls the image.
- The Fabric Manager binds the address of the primary interface and of every DHCP secondary interface to the same SecurityGroups once VMaaS discovers it ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-apply_network_attachment--delete_network_attachment)), for VM traffic that crosses the physical switches. `NetworkReady`, `Ready` and the ExternalIPAttachment endpoint wait for those binds. A secondary interface on a static Subnet has no Fabric bind, because OSAC knows no address to bind; the Kubernetes Manager enforces its SecurityGroups on the VM host, in both directions.
- Source-address limit of a secondary interface on a static Subnet: on a DHCP Subnet the cluster lets the interface send only from the address the Kubernetes Manager assigned, but on a static Subnet it checks only the source MAC address, so a VM can send from any address, and the VM hosts route that traffic within its VirtualNetwork; other VirtualNetworks and tenants stay isolated. SecurityGroup rules still apply to the interface, but an ingress rule that matches an address of the VirtualNetwork, on any of its Subnets, does not separate that address from a VM on a static Subnet of the VirtualNetwork that sends with it. The limit and its reason are in the [manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md). The primary interface is unaffected.
- OSAC accepts `vm_attachment` only as the [contract task result](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment) allows. For the primary interface: the namespace exists on that cluster with the tenant's label, and the result has no `network`. For a secondary interface: `namespace` equals the primary interface's namespace, which OSAC passed as `vm_namespace`, and the network named by `vm_attachment.network` exists in that namespace on that cluster. So a secondary-role manager cannot move the VM, or plug it into a network of another namespace. The tenant comes from the NetworkAttachment annotation ([Create](#create), step 3).
- The tenant cannot choose a MAC address: KubeMacPool assigns a secondary interface's, and the cluster drops traffic from any other. On a static Subnet the guest chooses its address, and OSAC does not check it (the source-address limit above). OSAC takes a DHCP secondary interface's address only from that interface's VMI entry and only inside the Subnet's `overlay_ipv4_cidrs` ([Network status](#network-status-and-address-discovery)).

### Failure Handling and Recovery

Retries follow [contract §4.6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#46-task-result-and-errors) and [§4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership). Restart, race, and partial-failure cases: [Edge cases](#edge-cases-that-need-handling).

| Failure | What the user sees | Recovery |
|---|---|---|
| Gate or validation fails | Create rejected; nothing stored. | Fix the request. |
| Primary interface: Kubernetes apply fails, retryable | `NetworkAttachmentProgressing`; no VM. | Automatic retry with backoff. |
| Kubernetes apply fails finally and that attachment's Subnet records VM support false | `NetworkReady=False`, reason `SubnetDoesNotSupportVMs`; phase `Failed`; no VM. Fixed public message: `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` | Delete the failed ComputeInstance and create it on a Subnet that supports VMs. |
| Primary interface: other final Kubernetes apply failure or rejected result | `NetworkAttachmentFailed`; phase `Failed`; no VM; fixed public message `Resource provisioning did not complete.` | The tenant deletes the ComputeInstance; the administrator reads hub `status.jobs` for the diagnostic. |
| Secondary interface: Kubernetes apply fails, retryable | `NetworkAttachmentProgressing`; no VM. | Automatic retry with backoff. |
| Secondary interface: Kubernetes apply fails finally, or its result is rejected (for example `namespace` differs from the primary interface's, `network` is missing, or the network named by `vm_attachment.network` does not exist) | `SubnetDoesNotSupportVMs` when that attachment's Subnet records VM support false, else `NetworkAttachmentFailed`; phase `Failed`; no VM. | The tenant deletes the ComputeInstance; the administrator reads that NetworkAttachment's `status.jobs`. |
| Primary interface or secondary interface on a DHCP Subnet: Fabric apply fails, retryable | `WaitingForFabricBinding`; the VM runs but is not Ready and gets no automatic ExternalIPAttachment. | Automatic retry with backoff. |
| Primary interface or secondary interface on a DHCP Subnet: Fabric apply fails finally | `NetworkAttachmentFailed`; phase `Failed`; the VM stays. | The tenant deletes the ComputeInstance. |
| Provision job fails | Phase `Failed`; `Provisioned=False`, reason `ProvisioningFailed`; the `provision` entry in `status.jobs` is `Failed` with the message. | The tenant deletes the ComputeInstance. |
| Provision job ends with an infrastructure failure (AAP `error`, timeout) | The `provision` entry is `Retrying`. | Automatic retry with backoff ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)). |
| Deprovision job fails | The `deprovision` entry is `Retrying` with the message; state DELETING. | Automatic retry with backoff until success; repair the cause. |
| Primary interface or secondary interface on a DHCP Subnet: no address | `WaitingForIPAddress`, naming the interface; the VM runs but is not Ready and gets no automatic ExternalIPAttachment; `IPAddressNotFound` names the interface. | [Support Procedures](#support-procedures). |
| Secondary interface on a DHCP Subnet: the guest runs no DHCP on it | The guest has no address on that interface, and nothing reaches it. Without a QEMU guest agent the VM is Ready and the status shows the assigned address; with one, `WaitingForIPAddress` names the interface. | The tenant turns on DHCP on the interface inside the guest ([Guest network configuration](#guest-network-configuration)); [Support Procedures](#support-procedures). |
| Static interface: the fabric segment drops the VM's traffic because DHCP did not hand out the address | The VM is Ready; nothing reaches the interface. | A static Subnet's segment enforces no such check ([contract task](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#fabric-create_subnet--delete_subnet)); one that does is a Fabric Manager defect. [Support Procedures](#support-procedures). |
| Static interface: the guest has no address, or one another device uses | The VM is Ready; nothing reaches the interface, or two devices disturb each other. | The tenant sets or corrects the address inside the guest ([Static Subnets](#static-subnets)). |
| Primary interface or secondary interface on a DHCP Subnet: address differs from the Fabric-bound address | `IPAddressChanged`; the Fabric bind and any destination keep the old address. | Repair the manager. |
| Any delete step fails, on any NetworkAttachment | Finalizer stays; state DELETING. | Retries until success; admission rejects removing finalizers by hand ([Unified — Non-Goals](/enhancements/OSAC-1433-unified-networking/design.md#non-goals)). |
| ComputeInstance CR or NetworkAttachment deleted or lost outside OSAC | The OSAC admission policy rejects a delete; a loss is unsupported ([Unified — Non-Goals](/enhancements/OSAC-1433-unified-networking/design.md#non-goals)). | None by OSAC. |

### RBAC / Tenancy

Tenant RBAC: OPA scopes ComputeInstances, ExternalIPs, and ExternalIPAttachments by `metadata.tenant`; tenants never see NetworkAttachments. Permissions on the control hub and the tenant's VM-hosting cluster:
- **`osac-operator` service account, on the control hub:** in the hub networking namespace, get, list, watch, create, update (its finalizer), delete on `networkattachments`, and get, list, watch on `externalipattachments`, `externalips` and `subnets`; get, list, watch on `tenants`; create on `events`.
- **The operator's controller, on the tenant's VM-hosting cluster:** it acts with that cluster's registered kubeconfig (the `osac-remote-access` service account, `cluster-admin` in the OSAC namespace, [contract §4.12](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#412-security-rbac-and-tenancy)), not with the `osac-operator` service account, which exists only on the hub. In all namespaces, get, list, watch on `virtualmachines` and `virtualmachineinstances` (kubevirt.io), and get, list, watch on `datavolumes` (cdi.kubevirt.io), `secrets`, and `pods`; get on `namespaces`, for the `vm_attachment` namespace check, and get on `network-attachment-definitions` (k8s.cni.cncf.io) in all namespaces, for the `vm_attachment.network` check of a secondary interface ([contract §4.10](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#kubernetes-apply_network_attachment--delete_network_attachment)). Because that credential is `cluster-admin` for this release, these permissions document intent rather than constrain the controller.
- **`ocp_virt_vm` job, on the tenant's VM-hosting cluster:** it uses that cluster's kubeconfig, selected by `cluster.id` in its input ([VM construction](#vm-construction)), and mounted per registered cluster in the `compute-instance-operations-ig` instance group instead of the single deployment-wide `OSAC_REMOTE_CLUSTER_KUBECONFIG` it mounts today; it never uses OSAC's job service account, which exists only on the hub. It uses create, get, list, patch, delete on `virtualmachines` (kubevirt.io), `datavolumes` (cdi.kubevirt.io), and `secrets` in all namespaces (managers create namespaces at run time). A VM with secondary interfaces needs no further permission: the job only puts the network named by each secondary interface's `vm_attachment.network` in the VM spec. When no kubeconfig is mounted for that `id`, the job fails with `retryable: true`, naming the cluster.

### Observability and Monitoring

- Condition `NetworkReady` ([reasons](#network-status-and-address-discovery)).
- One address per interface in `compute_network_attachment_statuses`; a secondary interface's apply jobs in its NetworkAttachment's `status.jobs`. The AAP job label of a secondary interface's task has the interface name after the API ID, for example `osac-apply_network_attachment-kubernetes-<API ID>-net1-<attempt>` ([contract §4.7](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#47-ordering-concurrency-retries-and-ownership)).
- Events on the hub ComputeInstance. A failure event is named after the condition reason it reports; `IPAddressNotFound` and `IPAddressChanged` are events only.

| Event | Type | When |
|---|---|---|
| `NetworkAttached` | Normal | Every NetworkAttachment of the VM became Ready (the last ones are those whose Fabric bind follows address discovery). |
| `SubnetDoesNotSupportVMs` | Warning | A Kubernetes apply failed finally and that attachment's Subnet records VM support false. |
| `NetworkAttachmentFailed` | Warning | Any other final attachment failure or rejected result, on any of the VM's attachments. |
| `IPAddressNotFound` | Warning | 10 minutes after the VMI's transition to `Running`, when an interface has no address; once per VMI, naming every such interface. |
| `IPAddressChanged` | Warning | An address that OSAC reads from the VMI changed in status to a non-empty value that differs from that interface's Fabric-bound address. |

- Automatic external access logs: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#observability-and-monitoring).
- No new metrics.

### Risks and Mitigations

| Risk | Mitigation |
|---|---|
| A manager returns a namespace whose primary network is not the Subnet's. | OSAC's TC-DESC-01 ([contract test plan](/enhancements/OSAC-1433-network-manager-integration-contract-networking/testplan.md)) and the `vm` conformance profile; `WaitingForIPAddress` and `IPAddressNotFound` show it. |
| The NetworkClass selects no OSAC Kubernetes Manager. | VMaaS cannot be enabled, so ComputeInstance calls fail with `UNAVAILABLE` ([Network attachment and validation](#network-attachment-and-validation)). |
| The NetworkClass selects no Kubernetes Manager for secondary-role VirtualNetworks. | No such VirtualNetwork can be created ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)), so no request can contain a secondary entry; VMs have their primary interface only. |
| A secondary-role manager returns a network that is not the Subnet's, or assigns no address on a DHCP Subnet. | The contract's `vm_secondary` conformance profile ([contract §4.11](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#411-conformance-tests)); the interface gets no address, which `WaitingForIPAddress` and `IPAddressNotFound` show. |
| The guest does not run DHCP on a secondary interface. | Documented ([Guest network configuration](#guest-network-configuration)). The interface is unreachable until the tenant turns on DHCP, and with a QEMU guest agent the VM is not Ready until then; [Support Procedures](#support-procedures) tell this case apart from a network fault. |
| Without a network configuration from OSAC, an image runs DHCP on a secondary interface instead of the primary one, and the VM has no default route. | The primary interface is always the first; lab gate 1 ([Graduation Criteria](#graduation-criteria)) checks it on the supported images. |
| The secondary-role backend, `openperouter_evpn`, is provisional until lab-verified. | Its lab gates are a release condition of that manager ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)). A deployment without it keeps VMs with a primary interface, and the VMaaS flow here depends only on the contract. |
| `cudn_evpn` serves VMs only on each VirtualNetwork's owner Subnet ([contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#osac-kubernetes-manager-tasks-osac-internal)). | The create is accepted and eligibility gates nothing. A final Kubernetes apply failure on a Subnet that records VM support false produces `SubnetDoesNotSupportVMs` and its fixed public guidance to create the VM on a supported Subnet. The API exposes the Subnet eligibility fields; administrator diagnostics can identify the current owner. |
| An unrelated final Kubernetes failure on a VM-ineligible Subnet also selects `SubnetDoesNotSupportVMs`, so switching Subnets may repeat the failure. | Accepted classification tradeoff: eligibility is not a root-cause signal. Keep raw diagnostics in hub `status.jobs` for administrator diagnosis and repair, and test both unrelated final failures and failures without `osac_error` in [TC-R5-01](/enhancements/OSAC-4291-cudn-evpn-k8s-manager-phase-1-networking/testplan.md#tc-r5-01-second-subnet-is-accepted-a-vm-on-it-fails-with-the-limit-error). |

### Drawbacks

- The VM job waits for the manager jobs of every attachment.
- The attachments are fixed; adding, removing, or changing an interface means recreating the VM.
- A network's interface role is fixed: a Subnet that serves primary interfaces cannot be a secondary interface of another VM, and the reverse.
- Whether a guest uses a secondary interface's address depends on the guest. On a DHCP Subnet the status shows the address KubeVirt reports, the one the Kubernetes Manager assigned, and stays empty until KubeVirt reports one; it is not observed in the guest, so without a QEMU guest agent a VM whose guest runs no DHCP on the interface looks Ready.
- On a static Subnet the tenant configures each VM by hand, OSAC shows no address and detects no duplicate, and a Ready VM may have no working address on that interface.
- A secondary interface has no default route, ExternalIP, or NAT.

## Edge cases that need handling

These cases are not normative yet: the body describes the normal flow and does not depend on them. Each entry gives the case, why it matters, and the handling we propose. Job-tracking cases shared by every service (AAP label lookup, failed launch calls, not-started jobs, leader election): [contract](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#edge-cases-that-need-handling). Fulfillment service concurrency and status cases: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#edge-cases-that-need-handling).

### Restarts and job tracking

| Case | Why it matters | Proposed handling |
|---|---|---|
| Restart between creating the VM's several NetworkAttachments, or after the last create and before the status write. | A duplicate NetworkAttachment, a VM that misses one of its interfaces, or a ComputeInstance without `NetworkReady`. | Fixed names (`computeinstance-<API ID>`, `computeinstance-<API ID>-net<i>`), so a rerun builds identical objects. On every reconcile, create each one that is missing; an `AlreadyExists` reply counts as created. Set `NetworkAttachmentProgressing` only after every create succeeded, and start no provision job while one is missing. |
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
| A delete starts while some of the VM's NetworkAttachments are still applying, others are Ready, and others have not started. | A missed attachment leaves backend state behind (a Fabric bind, policy in the VM's namespace) or holds the finalizer forever. | The controller deletes every NetworkAttachment of the stored list that exists, found by its fixed name. Each is cleaned up on its own: a running apply is cancelled, a delete task runs only on a manager whose apply ever started, and one whose Kubernetes apply never started (it was waiting for the primary interface's namespace) loses its finalizer without a task. The ComputeInstance keeps its finalizer until all are gone. |

## Alternatives (Not Implemented)

| Alternative | Why rejected |
|---|---|
| A `primary` field on the attachment, with VirtualNetworks that have no role. | A network built for a VM's primary interface cannot also be attached as a secondary one on the cluster side, so the choice must be made when the network is created, not when a VM attaches. The role therefore lives on the VirtualNetwork ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#virtualnetwork)); each attachment's role follows from its Subnet, and a field on the attachment could only repeat or contradict it. |
| An OSAC-managed management network attached to every VM automatically. | A management network is a purpose, not a platform concept; it is built from a secondary-role VirtualNetwork and attached as a secondary interface. |
| Only the primary interface's address gates `Ready`. | A VM would be reported ready while an interface its workload needs has no address. |
| OSAC assigns the MAC address of each secondary interface and checks it for collisions. | KubeMacPool already does it on OpenShift Virtualization. OSAC would need its own derivation, a check under an operator-wide lock, and a failure case for a collision. |
| Write a cloud-init network configuration that turns on DHCP on the secondary interfaces of Linux guests. | It would serve only cloud-init images, needs OSAC to assign the MAC addresses it matches, and mixes OSAC's settings with the tenant's. The tenant can turn on DHCP in the user data or inside the guest. It can be added later without an API change. |
| Let the tenant give a static interface's address in the API, and write it into the guest at first boot. | Deferred: it needs a new attachment field, address checks and uniqueness, Subnet routes, and a guest format per operating system, including changes to a Windows tenant's Unattend.xml. The tenant can set the address inside the guest without any of it, and the fields can be added later without changing static Subnets. |
| The manager returns KubeVirt fields or patches the VM. | See [contract §6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#6-alternatives-considered). |
| Query the Kubernetes Manager's DHCP for the primary interface's address. | KubeVirt already reports it. |
| On a DHCP Subnet, the Fabric Manager's DHCP serves secondary interfaces, and OSAC reads each address with a lease query. | Every Fabric Manager would need VM DHCP and a lease query, and the cluster could not enforce the address; the Kubernetes Manager assigns the address instead, as on the primary path, and KubeVirt reports it ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md#alternatives-not-implemented)). |

Alternatives at the architecture level (network profiles on the NetworkClass, a separate network type for secondary interfaces, telling the Fabric Manager the interface role): [Unified](/enhancements/OSAC-1433-unified-networking/design.md#alternatives-not-implemented) and [contract §6](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#6-alternatives-considered).

## Test Plan

Shared cases: [contract test plan](/enhancements/OSAC-1433-network-manager-integration-contract-networking/testplan.md) and [Unified](/enhancements/OSAC-1433-unified-networking/design.md#test-plan).

### Unit Tests

- Zero to eight attachments; the CRD's `maxItems: 8` (a ninth entry is rejected) and its immutability rule.
- CLI accepts names and IDs in `--network-attachment`, repeats it up to 8 times, and rejects a ninth. `osac describe computeinstance` prints one row per interface in stored order with its role; the address is empty until known, and `set in guest` on a static Subnet.
- Attachment validation, each with its code and message: a secondary entry without SecurityGroups (rejected in step 1, before the list rules); two entries on primary-role VirtualNetworks; two entries in one VirtualNetwork (also the same Subnet twice); overlapping Subnet CIDRs, also with the added default primary Subnet; nine entries, also eight secondary ones plus the added default. A request that breaks two rules gets the error of the first in the documented order; one that itself has more than 8 entries always gets the error for more than 8 entries.
- Default primary attachment: added exactly when no entry uses a primary-role VirtualNetwork, with the tenant's default Subnet and default SecurityGroup; not added otherwise.
- Stored order: the primary attachment first whatever the request order, the secondary ones in request order.
- Interface names `net1` … `net7` by stored index. `ocp_virt_vm` sets no `macAddress`, and a rerun does not change the one an existing VM has; it writes no `networkData`, and passes the tenant's user data and Unattend.xml unchanged.
- Deletion guards: a Subnet or SecurityGroup referenced by any entry, primary or secondary, cannot be deleted.
- Update of `network_attachments` or `auto_external_ip_attachment` rejected.
- ComputeInstance calls with VMaaS disabled fail with `UNAVAILABLE` (OSAC-3046), also with provider networking disabled.
- NetworkAttachment name, spec, annotation, and finalizer, for the primary attachment and for each secondary one (`-net<i>` suffix, `interface.name`).
- `vm_network` for one, two, and eight attachments: one `networks` and one `interfaces` entry per attachment in stored order (`pod` and `l2bridge` for `tenant`; `multus` with the recorded network name, and `bridge` for `net<i>`); VM name, and the `compute-instance-id` label on template, DataVolumes, and Secrets (Linux and Windows).
- Order between a VM's attachments: a secondary interface's Kubernetes apply starts only after the primary NetworkAttachment has `status.vmAttachment`, and its input has `vm_namespace` and the interface name; on a DHCP Subnet its Fabric apply waits for the address in status, and on a static Subnet none runs; secondary interfaces run in parallel.
- No provision job until every NetworkAttachment has `status.vmAttachment`.
- With provider networking disabled, the controller selects the `masquerade` fallback and the `default` interface address.
- Address choice for the primary interface and each secondary interface on a DHCP Subnet: the VMI entry of that interface's name only; first IPv4 in that Subnet's overlay range; other entries, guest-only interfaces, and IPv6 ignored.
- One status entry per attachment in stored order, with an empty address until known; without a VMI, `status.ipAddress` and every address cleared.
- Static interface: its status entry has no address, also when the VMI reports one for it; no Fabric apply at any time; never named by `WaitingForIPAddress` or `IPAddressNotFound`.
- DHCP secondary interface's address: read from the VMI entry `net<i>` once the VMI is `Running` and written to the entry at the attachment's stored index; an address outside the Subnet's `overlay_ipv4_cidrs` is ignored; its Fabric apply starts only once the address is in status, with that address in its input; after a `Halted` VM runs again the address is read again and no second Fabric apply runs.
- `NetworkReady` stays False, reason `WaitingForIPAddress`, with the message naming every interface without an address (`tenant`, `net<i>`), while the primary interface or any secondary interface on a DHCP Subnet has none; then `WaitingForFabricBinding` until every such NetworkAttachment is Ready; it becomes `IPDiscovered` with the last Fabric bind; `Ready` and endpoint readiness follow it.
- `IPAddressChanged` once per change of an address read from the VMI to a non-empty value that differs from that interface's Fabric-bound address (also after a VMI restart); none without a difference; no event before the Fabric input has an address.
- Failure-classification matrix: final Kubernetes apply with explicit false eligibility selects `SubnetDoesNotSupportVMs`; true or absent eligibility selects `NetworkAttachmentFailed`. Retryable Kubernetes apply stays progressing even with false eligibility, successful apply proceeds regardless of the informational field, and final Fabric apply uses `NetworkAttachmentFailed`. Feedback preserves the dedicated reason and exact fixed public message without forwarding a deliberately different raw manager diagnostic.
- Unrelated final Kubernetes failures: inject a non-retryable permission error and, separately, a failed play without `osac_error`. With false eligibility both select `SubnetDoesNotSupportVMs` and its fixed message; with true eligibility the same failures select `NetworkAttachmentFailed`. Retain administrator diagnostics without copying them to the public condition or automatically retrying the failed attempt.
- Every `NetworkReady` reason and its message source, including `VMNotRunning` for a `Halted` VM and for a VMI not yet `Running`, and `WaitingForFabricBinding` until the Fabric apply succeeds; `Ready` requires `NetworkReady=True`.
- `NetworkReady` with several attachments: `NetworkAttachmentProgressing` while any secondary NetworkAttachment has no `status.vmAttachment`, with the message of the first unprepared one in stored order; `NetworkAttachmentFailed` for a final Kubernetes failure of a secondary interface, with no VM; `IPDiscovered` needs every NetworkAttachment Ready and the address of every interface that is not on a static Subnet.
- `IPAddressNotFound` once per VMI, naming every interface without an address: only `tenant`, only `net<i>`, or both.
- The Fabric `apply_network_attachment` of the primary interface and of each DHCP secondary interface starts only once that interface's address is in status, and its input has the overlay interface, the `ComputeInstance` target, and that address.
- `vm_attachment` rejected: namespace missing, no tenant label, or extra key. For the primary interface, also a `network`. For a secondary interface, also: `network` missing, `namespace` different from `vm_namespace`, or the network named by `vm_attachment.network` does not exist in the namespace on that cluster.
- `provision` and `deprovision` entries; a failed provision is final except the contract's infrastructure-retry cases; a failed deprovision always retries.
- The `ocp_virt_vm` job template sets the 60-minute AAP job timeout; a provision job AAP ended at that timeout is retried.
- Endpoint readiness, `target_endpoint` validation, `destination`; an empty hub address keeps the ExternalIPAttachment PENDING with no job.

### Integration Tests

Management-cluster placement is the regression case. With the tenant assigned to a separate VM-hosting cluster, the same flow runs there; the returned namespace must exist on that cluster, and a same-named namespace on another cluster must not satisfy the check.

- No VM before the Kubernetes apply succeeds. A final Kubernetes apply failure with explicit false eligibility gives `SubnetDoesNotSupportVMs`; with true or unknown eligibility it gives `NetworkAttachmentFailed`. Neither creates a VM.
- The Fabric apply runs only after address discovery; `NetworkReady=True` and the automatic ExternalIPAttachment come only after it succeeds; a final Fabric apply failure gives `NetworkAttachmentFailed` and phase `Failed`.
- An apply retry returns the same namespace; the NetworkAttachment stores no IP.
- A VM with one secondary interface, created with a single entry on a secondary-role Subnet: the default primary attachment is stored first; two NetworkAttachments exist; the tasks run in the order the primary interface's Kubernetes apply, the secondary interface's Kubernetes apply, provision job, then a Fabric apply for each interface once its address is in status; the VM has the interfaces `tenant` and `net1`, the latter with the recorded network name; the VM stays at `WaitingForIPAddress` until KubeVirt reports the secondary address in the Subnet's overlay range; that address then appears in `compute_network_attachment_statuses[1]`, and once both Fabric applies succeeded the VM becomes Ready and gets its automatic ExternalIPAttachment.
- A VM with seven secondary interfaces: eight NetworkAttachments and eight VM interfaces, with the secondary applies running in parallel.
- A secondary interface's final Kubernetes apply failure or rejected `vm_attachment`: `NetworkAttachmentFailed`, phase `Failed`, no VM; the delete then runs, per NetworkAttachment, only the delete tasks of managers whose apply started.
- A secondary interface's apply retry returns the same namespace and network.
- A VM with one secondary interface on a static Subnet: no Fabric apply runs for that interface; its NetworkAttachment is Ready after the Kubernetes apply, before the VM; `compute_network_attachment_statuses[1]` has no address; the VM becomes Ready once the primary interface is bound; the VM spec that the job writes has no `macAddress` and no `networkData`; the delete runs only the Kubernetes delete for it.
- No address for a secondary interface on a DHCP Subnet (the VMI reports none in the overlay range): the VM is not Ready (`WaitingForIPAddress` naming `net1`), has no automatic ExternalIPAttachment, its status entry has no address, and `IPAddressNotFound` names `net1` after 10 minutes. A final Fabric apply failure of that interface: the ComputeInstance gets `NetworkAttachmentFailed` and phase `Failed`, and the VM stays.
- Halt and start a VM with a secondary interface on a DHCP Subnet and one on a static Subnet: the primary and DHCP secondary addresses are cleared and read again, unchanged, with no new Fabric apply; the static interface's entry stays empty.
- Attachment validation through the public API, with nothing stored on a rejection; a Subnet or SecurityGroup referenced only by a secondary entry cannot be deleted while the VM exists.
- On a separate VM-hosting cluster, the check of the network named by `vm_attachment.network` reads that cluster; a same-named one on another cluster does not satisfy it.
- A VM on a non-owner Subnet of a VirtualNetwork that records VM support false: the Kubernetes apply fails finally, `NetworkReady=False`, reason `SubnetDoesNotSupportVMs`, with fixed public message `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` Verify the public/private API condition and CLI/UI rendering preserve that reason and message; raw manager diagnostics remain only in administrator-visible hub status/logs. No VM is created, and deletion runs only Kubernetes `delete_network_attachment`.
- Delete order: automatic ExternalIPAttachment, ExternalIP, VM (with VMI, virt-launcher pod, DataVolumes, Secrets), every NetworkAttachment (each: Fabric delete, then Kubernetes delete on its recorded Kubernetes Manager; none on a manager whose apply never started).
- A delete failure of any NetworkAttachment keeps the ComputeInstance finalizer; the finalizer goes only when all are gone.
- Automatic ExternalIPAttachment or ExternalIP: no Fabric job if its job never started; a running job is cancelled first.
- Deprovision runs in `vmAttachment.namespace` and deletes DataVolumes and Secrets by label.
- Delete during apply cancels it; no VM. With several attachments: delete while one secondary interface is applying, one is Ready, and one has not started cancels the running job, deletes the Ready one through both managers, and removes the unstarted one without a task.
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
- A second `--network-attachment` on a primary-role Subnet is rejected, and so is a second one in the same secondary-role VirtualNetwork.
- A VM created with one `--network-attachment` on a secondary-role Subnet: it has the default primary interface and `net1`; status shows both addresses, the secondary one in the Subnet's overlay range; the guest's only default route is through the primary interface; an ExternalIP reaches the primary interface.
- Two VMs with secondary interfaces on one secondary-role Subnet reach each other over it only when their SecurityGroups allow it, and never before the policy is in place.
- A Linux VM with a secondary interface on a static Subnet becomes Ready with no address for it in status; after the test sets an address and a route inside the guest, through the VM console, the VM reaches another VM on the Subnet and one on a sibling Subnet through that interface, and keeps the primary interface's default route.
- A Linux VM from an image that runs DHCP only on its first interface, with a secondary interface on a DHCP Subnet: without a QEMU guest agent the VM is Ready and the status shows the interface's address, and with one the VM stays at `WaitingForIPAddress`, naming `net1`; after the test turns on DHCP on it inside the guest, the VM is Ready in both cases, the guest gets that address and no default route on it. The primary interface has its address and the default route from the first boot.
- A VM with a primary and a secondary interface keeps both addresses across a restart and a live migration on a DHCP Subnet; on a static Subnet the address set in the guest works again after both.
- Deleting that VM removes both NetworkAttachments; its secondary-role Subnet and SecurityGroup can then be deleted.
- A `Halted` VM is not Ready (`VMNotRunning`) and gets no ExternalIPAttachment.
- Registry import completes on a Subnet with the baseline deny and no NATGateway.
- Teardown deletes a parent (Subnet, SecurityGroup, VirtualNetwork, ExternalIP, ExternalIPPool) only after Get of each child returns `NOT_FOUND`; a parent delete sent after the child's CR is gone but before its record is removed returns `FAILED_PRECONDITION` naming the child.

### Edge-case tests (later)

For the [edge cases](#edge-cases-that-need-handling), once their handling is accepted:
- Restart between writing the provision entry and recording its job ID: entry resolved by label, running job cancelled, deprovision runs, no second provision job.
- Delete before any provision entry: no deprovision job.
- Restart during apply or delete: no second job, no duplicate; a Create step 3 rerun after the NetworkAttachment create finds it and creates no second one. With several attachments: a restart after creating some of them creates only the missing ones, with the same names.
- Delete while some NetworkAttachments apply and others are Ready or not started: every one is removed, and nothing remains on either manager.
- Deleted while its ExternalIP is ALLOCATED and the VM ready: no ExternalIPAttachment.

## Graduation Criteria

Tech Preview:
- Fields, validation, `NetworkReady`, VM construction, secondary interfaces, and automatic external access.
- Unit, integration, and E2E tests pass.
- User documentation for VM networking, secondary interfaces and what the tenant [sets inside the guest](#guest-network-configuration) (DHCP on a DHCP Subnet, ignoring DNS there; an address on a [static Subnet](#static-subnets), and which address is the gateway; a console password), and `--external-ip-attachment`.
- Lab gates, before release of secondary interfaces:
  1. With a secondary interface and no network configuration from OSAC, RHEL, Ubuntu, and Windows Server images run DHCP on the primary interface and get their default route there, at first boot and after a restart, and the guest lists the interfaces in stored order. If an image picks another interface, this design adds a way to name the primary one to the guest.
  2. A VM on a static Subnet, with an address and a route set inside the guest through the VM console, reaches a host behind that route, while its primary interface keeps the default route.

GA:
- The selected Fabric Manager has a conformant report whose `vm` profile passed ([contract §4.11](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#411-conformance-tests)).
- For secondary interfaces: that report's `vm_secondary` profile passed, and the lab gates of the Kubernetes Manager for secondary-role VirtualNetworks passed ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)).
- A verified production deployment.

## Upgrade and Downgrade Strategy

Not supported: delete everything and reinstall ([Unified](/enhancements/OSAC-1433-unified-networking/design.md#upgrade-and-downgrade-strategy)).

## Version Skew Strategy

Shared rules: [Unified](/enhancements/OSAC-1433-unified-networking/design.md#version-skew-strategy). Every supported CLI sends the same field, and the server applies every attachment rule to a request from any CLI. A CLI that sends at most one entry keeps working: one entry on a secondary-role Subnet gives the default primary interface and that secondary interface. Keep osac-cli within one minor version of the fulfillment service.

## Support Procedures

**`SubnetDoesNotSupportVMs`.** The API, CLI and UI show `The selected Subnet does not support VMs. Create the VM on a Subnet that supports VMs.` Inspect the Subnet eligibility fields, delete the failed ComputeInstance, and create it on a supported Subnet. Administrators can inspect the attachment's `status.jobs` for the detailed diagnostic.

**`NetworkAttachmentProgressing`, `WaitingForFabricBinding` or `NetworkAttachmentFailed`.** Run `kubectl get networkattachment computeinstance-<API ID> -n <hub networking namespace> -o yaml`, and the same for each secondary interface's `computeinstance-<API ID>-net<i>`; read the `Ready` condition and the `osac_error` message of the AAP job in `status.jobs` of the one that is not Ready. Retryable failures resume after repair; after a final failure, delete and recreate the ComputeInstance.

**`WaitingForIPAddress`, or `IPAddressNotFound` naming `tenant`.** Check `kubectl get vmi -n <namespace> -o yaml`. Either the namespace's primary network is not the Subnet's, or the guest got no lease from the manager's DHCP. Repair the manager, then restart the VM.

**`WaitingForIPAddress`, or `IPAddressNotFound` naming `net<i>`.** The VM runs and its other interfaces work, but it is not Ready. First check that the guest runs DHCP on the interface: with a QEMU guest agent, KubeVirt reports no address until it does, and turning DHCP on resolves it. Otherwise check the VMI's `status.interfaces` entry `net<i>`, then the network named by `status.vmAttachment.network` of `computeinstance-<API ID>-net<i>` in the VM's namespace: the Kubernetes Manager assigned the interface no address in the Subnet's overlay range ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)). Repair the manager, then restart the VM.

**A secondary interface is unreachable.** The VM is Ready, but nothing reaches the interface. Look up the interface's MAC address (`macAddress` of `net<i>` in the VirtualMachine) in the EVPN MAC/IP table for the Subnet's L2 VNI on a VM host (`show evpn arp-cache vni <l2_vni>` in the OpenPERouter router pod; the fabric's own devices need not import these routes): absent, the guest uses no address on the interface: on a DHCP Subnet, open the VM console and check that the guest runs a DHCP client on the interface with that MAC address; on a static Subnet, check there that the tenant set an address on it. Present, compare the address with the one in status, or on a static Subnet with the tenant's plan (another MAC address with the same address is a duplicate), then check the interface's SecurityGroups, and on a static Subnet that the segment enforces no DHCP-based address check.

**A secondary interface reaches nothing beyond its Subnet.** By design it has no default route ([Guest network configuration](#guest-network-configuration)). A route to another network through the Subnet's gateway comes only from the guest's own configuration.

**Primary interface has an address but no default route.** The manager's DHCP reply lacks the router option for the Subnet gateway. Repair the manager, then renew the lease in the guest. On a VM with secondary interfaces, first check in the guest that the primary interface, the first one, runs DHCP: the image may run it on another interface instead.

**Delete stuck.** The automatic ExternalIPAttachment, ExternalIP, VM, or one of the NetworkAttachments still exists. Check its `Ready` condition and AAP job and repair the provider; retries continue.

## Infrastructure Needed

- An AAP execution environment with the `osac.templates.ocp_virt_vm` Ansible role that builds the VM as in [VM construction](#vm-construction).
- An E2E lab with a real EVPN fabric and `cudn_evpn`; for secondary interfaces, also `openperouter_evpn` with its cluster prerequisites ([manager design](/enhancements/OSAC-6121-openperouter-evpn-k8s-manager-networking/design.md)) and a Fabric Manager that extends secondary-role VirtualNetworks to its EVPN endpoints ([contract §4.9](/enhancements/OSAC-1433-network-manager-integration-contract-networking/design.md#49-network-types-and-the-network-segment)); RHEL, Ubuntu, and Windows Server images.

---

## Provenance

Authored: draft @ design 0.15.0 - cd88680, workspace main @ 74219998b
Final: revise @ design 0.15.0 - 922de34, workspace main @ 032e75ead

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"922de34","source_repo":"032e75ead","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","respond","respond","respond","respond","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
