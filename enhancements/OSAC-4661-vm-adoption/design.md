---
title: vm-adoption
authors:
  - msluiter@redhat.com
creation-date: 2026-12-07
last-updated: 2026-12-14
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-4661
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-1435-vmaas-networking"
---

# Adopt an existing OpenShift Virtualization VM

OSAC 0.6 adds `ComputeInstanceAdoption` to Virtual Machines as a Service (VMaaS). It tracks adoption of one OpenShift Virtualization virtual machine (VM) whose only persistent disk is its boot disk. The operator reuses normal VM networking and skips initial provisioning. Fulfillment registers the existing boot disk as a `Volume` and hands the VM off to normal management.

## High-Level Design

```mermaid
graph LR
    Admin[Cloud Provider Admin] --> Control

    subgraph Control[Fulfillment server]
        direction TB
        Fulfillment[Fulfillment] -->|Register existing disk| BootVolume[Boot Volume record]
    end

    subgraph Hub[Hub cluster]
        direction TB
        Records["ComputeInstanceAdoption (new) and ComputeInstance"] --> Operator[OSAC operator]
        Operator -->|Apply NetworkAttachment| VM[Existing VM and boot disk]
    end

    Control -->|Create hub records| Hub
```

The Cloud Provider Admin creates a `ComputeInstanceAdoption` and checks its progress through the OSAC command-line interface (CLI) or application programming interface (API). The admin supplies:

- The VM namespace, name, and unique identifier (UID).
- The target tenant and project.
- An existing `Subnet` and one or more `SecurityGroup`s.
- An `InstanceType` and boot `StorageTier`.

1. Fulfillment checks access and OSAC records. The source VM must already exist in the selected `Subnet`’s namespace on the hub cluster.
2. The operator verifies the VM and disk. Fulfillment checks eligibility.
3. Fulfillment saves the `ComputeInstance` before creating its hub object. The operator saves the original settings, applies any required resize, and sets up the `NetworkAttachment`.
4. Fulfillment creates the boot `Volume` first. It then links the `Volume` to the same `ComputeInstance` and records handoff.

### Definitions

- **Handoff:** Fulfillment records that OSAC takes over from the prior owner and allows normal management.

### Guard Rails

1. Adoption preserves the VM's identity and location, and keeps the original boot disk and guest data.
2. Fulfillment prevents duplicate adoption of the same VM or disk, even across tenants.
3. One OSAC `NetworkAttachment` replaces the source interfaces, regardless of their number.
4. Traffic on the selected OSAC network follows the selected `SecurityGroup`s during setup and on first start.
5. Fulfillment links the boot `Volume` before making the `ComputeInstance` visible.
6. Normal management and billing start after handoff.
7. Resumed work reuses the same `ComputeInstance`, `Volume`, and `NetworkAttachment`.
8. Adoption never provisions a VM or disk, even after an interrupted request.
9. OSAC never forces a stop during adoption or recovery.
10. Recovery before handoff undoes only this request's changes, never deleting the original VM or disk.
11. One storage path reclaims the boot disk.

## API and Access Changes

| ID | Interface | Change | Permissions |
|---|---|---|---|
| IC-1 | `ComputeInstanceAdoptions.Create` | Add private gRPC and REST support and `osac create computeinstanceadoption`. Return an OSAC-assigned adoption ID. | Only callers with the built-in `cloud-provider-admin` role may submit. |
| IC-1 | `ComputeInstanceAdoptions.Get` | Add private gRPC and REST support and `osac get computeinstanceadoption <id>`. Use the adoption ID. Report progress, required changes, failures, and recovery. Return the resulting instance ID to callers who can see it. | Only callers with the built-in `cloud-provider-admin` role may read status. |
| IC-1 | `ComputeInstanceAdoptions.List` | Add private gRPC and REST support and `osac get computeinstanceadoptions`. List adoption requests and filter by source VM UID. | Only callers with the built-in `cloud-provider-admin` role may list requests. |
| IC-2 | Hub `ComputeInstanceAdoption.spec` | Store fixed inputs and the decision to proceed. | Fulfillment writes. The operator reads. |
| IC-3 | Hub `ComputeInstanceAdoption.status` | Report current findings and setup results. | The operator writes. Fulfillment reads. |
| IC-3 | Hub `ComputeInstance` | Track handoff separately from `Ready` and user labels. | Fulfillment sets handoff. |
| IC-4 | `ComputeInstances` | Before handoff, Get returns `NOT_FOUND` and List omits the instance from results and totals. Refuse updates, power actions, and deletion. | Normal tenant permissions apply after handoff. |
| IC-4 | `Volumes` | Use normal boot disk operations after handoff. Refuse direct deletion of the owned disk, even with the VM stopped. | Normal tenant permissions apply. |
| IC-4 | [Console API](https://github.com/osac-project/osac/blob/main/fulfillment-service/docs/VM_CONSOLE.md) | Refuse access before handoff. Connect to the verified running VM afterward. | Normal console permissions apply. |
| IC-4 | Metering | Use normal accounting and count each resource once. | Existing metering permissions apply. |

## Observability

Include the adoption request ID in existing operator and Ansible Automation Platform (AAP) logs. No new metrics or alerts.

## Security

The operator uses its installed OpenShift access. Add only the permissions adoption needs. The requester supplies no credential or cluster endpoint and needs no OpenShift permissions.

Use [Fulfillment authorization](https://github.com/osac-project/osac/blob/main/fulfillment-service/docs/AUTH.md) to check the role. Require an existing tenant and a project in that tenant. No separate tenant or project assignment is required. Use `osac.openshift.io/tenant` and the applicable `osac.openshift.io/owner-reference` annotation on tenant resources.

Verify the VM's cluster and namespace. Check both its name and UID. Block adoption if a matching OSAC record leaves ownership unclear. Use UID and `resourceVersion` checks for Kubernetes writes. Refuse actions or console sessions that cannot verify the original target.

## Scale

N/A: Each request reads one named VM and its dependencies. Adoption does not scan the cluster.

## Upgrade and Compatibility

Existing instances and volumes do not change. OSAC does not support in-place upgrades. Finish or recover active attempts before changing component versions. Do not run versions that cannot manage previously adopted VMs.

## Deployment

Use the existing installer to deploy compatible OSAC components and AAP. Enable provider networking. Qualify one deployment with VMs on the hub, paired network managers, and a supported boot `StorageTier`.

The provider enables existing [quota enforcement](https://github.com/osac-project/osac/blob/main/fulfillment-service/docs/API.md#error-responses) for qualification with `global.quota.enabled=true`. Enforcement is off by default. Adoption adds no setting or reservation.

## Implementation

- **New:** A Fulfillment request record and matching hub `ComputeInstanceAdoption`. The hub `ComputeInstanceAdoption` carries the `osac.openshift.io/tenant` annotation for the selected tenant. It does not own the VM or boot disk. Store the inputs, verified identities, and changes needed for restart and recovery. Accept feedback only for the current UID, generation, and revision.
- **Fulfillment:** Use the VM's cluster and UID to detect duplicate adoption. Require a verifiable backend disk ID. Reject adoption if OSAC cannot prevent two requests from adopting the same disk. Recheck both identities before handoff and keep them until recovery or normal teardown finishes.
- **ComputeInstance:** Reuse `spec.network_attachments` and the normal database-to-hub flow. Keep private links to the verified VM and disk.
- **Volume:** Set the existing immutable `ComputeInstance` owner on the boot `Volume`. Reuse the disk reference in `status.volumes` and native quota attribution. Manage the existing disk without calling `CreateVolume`. For the proposed deployment, Kubernetes and its Container Storage Interface (CSI) driver handle reclaim.
- **Operator and AAP:** Recheck access and source facts before changes. Stop and recover if they change during setup. Reuse normal lifecycle tasks on the verified VM and disk.
- **Documentation:** Document eligibility, CLI and API use, and recovery.

| Check | Required result |
|---|---|
| Network | The selected Subnet is ready, supports VMs, and matches the VM's namespace and cluster. All groups are ready and from the same tenant and `VirtualNetwork`. Use no defaults or fallback. |
| Boot disk | Follow the VM’s boot disk reference to its `PersistentVolumeClaim` and the bound `PersistentVolume`. Both must match the [normal `StorageClass`](https://github.com/osac-project/osac/blob/main/docs/storage/concepts/storageclass.md) for the selected tier, tenant, and cluster. Apply the disk checks below. |
| Size | Compare the configured and running size with the selected `InstanceType`. Use [normal in-place resize](https://github.com/osac-project/osac/blob/main/docs/guides/developer/computeinstance-resize-guide.md) for CPU or memory only. Require a way to restore the old settings on the same VM and disk. |
| Quota | Adoption may put the tenant or project over quota. At handoff, OSAC counts the VM and its boot disk toward quota. Normal quota rules apply after handoff. |

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Access denied, target cannot be verified, or eligibility check fails | No change to the VM or disk. | Fix the reported issue before retrying. | Normal access error, or a reason such as `WORKLOAD_ACCESS_DENIED` or `STORAGE_CLASS_MISMATCH`. For an already-managed VM or disk, use `ALREADY_EXISTS` only if the caller can see the instance. Otherwise use `ADOPTION_UNAVAILABLE`. |
| The VM already has an unfinished adoption request | Refuse the new Create. Do not start another adoption. | Use List to find the existing request. | `ALREADY_EXISTS`: An adoption request for this VM already exists. |
| Work interrupted | Resume from saved state. Reuse the same records. | Do not repeat changes or undo a completed handoff. | Get reports progress or the saved result. |
| Network or other final failure before handoff | Stop setup. Clean up only the unfinished `ComputeInstance`, `Volume`, and `NetworkAttachment` created by this request. Do not run normal VM or Volume deletion. Keep the request and verified identities until recovery finishes. | Verify the original target and network before restoring settings and power. Leave the VM stopped if restart would be unsafe. | Reason for failure, or `RECOVERY_REQUIRED` with what remains changed. The prior owner and Cloud Provider Admin coordinate repair. |

### Gotchas

- Use [normal VMaaS networking](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-1435-vmaas-networking/design.md#create) for the selected `Subnet` and `SecurityGroup`s. Check that the manager returns the VM's current namespace. Save the original network settings for recovery.
- If the network settings need to change, stop the VM gracefully if it is running. Apply the new settings and restart it only after network policy is in place. For a running VM, finish normal network setup before handoff. A VM that was already stopped stays stopped with `NetworkReady=False` and finishes setup on its first normal start.
- A matching `StorageClass` or inventory entry does not qualify a disk. Check its binding and backend identity. Verify its capacity, access mode, and topology. Require the original boot disk to follow the same lifecycle and reclaim policy as an OSAC-created boot disk for the selected `StorageTier`. Reject shared disks and disks that OSAC already records. Reject disks being deleted or migrated.
- An adopted `ComputeInstance` has no `DiskImage` reference. The hub must accept it without image data. Update AAP so power and resize change the existing VM without image data or guest OS information. AAP delete must check resource ownership instead of using the guest OS to pick what to clean up. The operator must allow deletion without a prior AAP provisioning job. If the VM is missing, OSAC must not create a replacement.
- Do not allow normal operations to reclaim the boot disk before handoff. The Volume controller must not run a second backend delete afterward.

## Validation Strategy

See the [test plan](testplan.md) for cases and execution paths. No deployment has qualified yet.

- **Component integration:** Use PostgreSQL to verify authority, duplicate prevention, and retries. Verify over-quota adoption counts each resource once. Confirm that Get and List hide unfinished instances.
- **Envtest:** Verify guarded writes, stale results, and recovery with a Kubernetes API server and etcd.
- **Contract:** Verify installed OpenShift permissions and the inputs to normal network and AAP jobs.
- **Deployed end-to-end:** Verify one attachment replaces the source interfaces. Check tenant isolation and first start on the selected network. Verify console access and normal VM and Volume operations on the original VM and disk. Check teardown for double reclaim.

## Alternatives

- **Run the usual VM creation job:** It can recreate resources or apply creation defaults.
- **Relabel the VM and create records in one request:** This gives no recovery record across Fulfillment, Kubernetes, and AAP.
- **Keep an inventory entry or copy the disk:** Neither provides full management of the original disk.

## Tech debt management

None.

## Open questions

---

## Provenance

Authored: draft @ design 0.16.0 - 5e62d34, workspace slintes/OSAC-4661 @ 6d1dae702 (405 behind origin/main)
Final: respond @ design 0.17.0 - 88d2544, workspace slintes/OSAC-4661 @ 641925b97 (21 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"641925b97","source_repo_branch":"slintes/OSAC-4661","commits_behind_main":21,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
