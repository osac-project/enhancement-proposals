---
title: register-an-existing-vmaas-workload-cluster-at-runtime
authors:
  - Ygal Blum
creation-date: 2026-11-30
last-updated: 2026-12-14
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7828
prd:
  - "prd.md"
---

# Register an existing VMaaS workload cluster at runtime

## Summary

An activated WorkloadCluster is the VM execution target for new OSAC 0.6
installations. Fulfillment binds VM work to that registration. The operator,
AAP and console proxy use the selected Hub's approved connection to reach the
registered cluster. See the [PRD](prd.md).

## Motivation

The operator selects its target at startup, AAP mounts a deployment kubeconfig,
and the console proxy can fall back to the Hub. Registration must replace all
three paths to make VM lifecycle independent of installation.
[Current dedicated-cluster design](https://github.com/osac-project/osac/blob/161e425c8/osac-operator/docs/vmaas-dedicated-cluster/README.md)

### Goals

- Use one provider-managed VM target ID from projection through deletion.
- Keep control objects on the OSAC Hub and preserve tenant and owner checks.

### Non-Goals

Multi-target placement, VM adoption or migration, cluster preparation, and
retrofitting existing installations are outside this increment. OSAC-7305
owns provider networking on dedicated VM clusters.
[Remote VM networking](../OSAC-7305-remote-vm-cluster-networking/design.md)

## Proposal

### Workflow Description

1. A Cloud Provider Admin stores a kubeconfig through the provider Secret
   API and registers a prepared cluster through the Workload Clusters UI,
   CLI or private API. Registration submits a capability, source Hub and
   Secret reference.
2. Fulfillment projects the registration to that Hub's configured namespace.
   The Hub operator verifies and activates it, then reports readiness.
3. A Tenant User creates and operates a VM through existing interfaces.
   Fulfillment projects the ComputeInstance to the registration's source Hub.
   Its controller, the jobs it launches and console requests use the same
   registration ID.
4. The provider rotates the source Secret in place. New work uses the
   replacement after Hub approval and watch synchronization.

### API Extensions

API names follow the proposed OSAC-6488 contract. Resolve API-review changes
before implementation. Registration uses private gRPC and
`/api/private/v1/workload_clusters`.
[Shared WorkloadCluster implementation](https://github.com/osac-project/osac/pull/2839)

| Interface | Change |
|---|---|
| IC-1 · WorkloadClusters Create, Get, List and projection | Accept VMaaS alone or with one MaaS role. Require `spec.source_hub` and `spec.secret` for VMaaS. Project the registration ID and resolved OSAC Secret ID. Report pinned identity and credential/target conditions in private status. |
| IC-2 · Update, Delete and Hub feedback | Permit pre-activation cancellation and versioned in-place Secret rotation. First activation commits the UID and staged revision together. Reject stale writes with `Aborted`. Updates to protected fields return `InvalidArgument`. Delete outside the VMaaS-only pending case returns `PermissionDenied` for VMaaS records. |
| IC-3 · Admin CLI and UI | Support create, describe/readiness, cancellation and rotation through the private service and Secret API. Retain `--types vmaas` and `--secret` as the proposed CLI inputs. |
| IC-4 · VM runtime | Add the immutable `osac.openshift.io/vm-cluster` annotation to ComputeInstance CRs and propagate it to VM NetworkAttachments. Target-side AAP jobs receive the same ID as `osac_job_vars.cluster.id`. Tenant VM and console APIs keep their existing request shape. |
| IC-5 · Install | Replace legacy target configuration with runtime registration for fresh installs. |

## UX Alignment

The provider Workload Clusters view shows the registration, source Hub,
target readiness and credential readiness. A failed check identifies the
action the admin can take. The registration form submits the Secret reference
and clears credential input after submission. Tenant VM screens use existing
VM conditions for target unavailability.

### Implementation Details/Notes/Constraints

**Registration.** Fulfillment reserves one installation-wide VMaaS slot
transactionally, including for pending and failed registrations. A competing
Create returns `AlreadyExists`. The record lives in `shared` and references a
typed provider kubeconfig Secret in `system`. A MaaS spoke binds to a MaaS Hub on
the same OSAC Hub. A self-managed `local-cluster` uses a separate spoke record.
Create returns `Unavailable` if any requested capability is disabled. Update
of a disabled capability also returns `Unavailable`. Get and List expose all
types on records with at least one enabled capability. Rotation of the shared
Secret remains available for an enabled type.

**Verify.** The Hub polls private `Secrets.Get` every five minutes and on
initial reconciliation. It checks TLS, the `kube-system` UID, KubeVirt/CDI
discovery, and the target-side RBAC for the paths below. VMaaS checks include
synchronizing VM/VMI and storage watches. A MaaS Hub additionally checks ACM
get/list/watch and label-patch access where used, syncs the watch and refreshes
its spoke snapshot. A MaaS spoke observes ACM using its bound Hub's credential.
The operator holds candidate events until promotion. A dedicated VM target
requires provider networking disabled. Report an unmet prerequisite before
activation. An explicitly registered Hub can use the supported local
networking and storage profile.

**Commit first activation.** Store each verified first candidate in a
separate immutable staging Secret owned by the WorkloadCluster CR. Only the
verification controller can read staging Secrets. Re-read the source revision
before requesting activation. Fulfillment's versioned
activation write commits the UID and exact staged Secret identity and revision
on the registration in one transaction. Require the same eligibility and
registration attempt, and lock the ready canonical NetworkClass assignment
through commit. A pending or incompatible Hub assignment leaves the slot
cancellable. The successful write decides the pin when a source update
overlaps activation. Use the committed tuple after an ambiguous write or restart.

**Publish and rotate.** The operator populates the named runtime Secret only
after reading the committed tuple. Initial publication uses its exact staged
revision. A stale initial candidate has no publication path. Later rotations
read the committed UID and verify a match before checking permissions or
publishing. Read the runtime Secret's `resourceVersion` before rechecking
the current source revision. Update that version atomically with the
kubeconfig, source revision, UID and verification time. A conflict restarts
verification from fresh reads. Initial publication may fill an empty runtime
Secret. A populated Secret takes the rotation path. Clear staging Secrets after
publication or cancellation, including late creates. Keep the winning staged
revision until publication succeeds. A missing staged credential requires a
new candidate proven against the already committed UID.

**Guard rails.** Cancellation and first activation compete on the same
Fulfillment record version. Before activation, Delete a VMaaS-only record
or remove VMaaS from a combined record. Cancellation releases the slot and
discards staged VMaaS credentials. A surviving MaaS Hub keeps its last
approved credential. A surviving spoke keeps its binding and clears the
VMaaS Secret reference. After activation, the registration, named reference
and UID are immutable, including when the target has zero VMs. Cancelled
attempts never acquire a pin. Rotation uses the current private Secret
version. The selected Hub alone writes VMaaS feedback, merging it with MaaS
status by condition type, with versioned retries on both APIs.

**Bind and resolve.** Fulfillment waits for initial readiness before
projecting new VM work. It writes the registration ID once on the CR and
retains the Hub assignment for updates and deletion. The Hub opens the
workload client and watches under that ID after verifying the approved
credential. It registers workload watches through multicluster-runtime
engagement. CR watches, feedback and job bookkeeping stay on the Hub.
Use the existing ComputeInstance provisioning condition for target unavailability.
Activation and rotation requeue affected resources and retire old watches.
After a restart, restore from the approved Secret and check the pinned UID
before declaring the target available. Apply the following boundaries.

| Consumer | Hub | Registered target |
|---|---|---|
| ComputeInstance | Reconcile the CR, tenant and attachments. Dispatch create/update, power, restart and delete via the existing VM jobs. | Watch and read VM/VMI and guest addresses. Confirm VM, VMI, launcher pod, DataVolume and Secret removal before releasing the finalizer. |
| Tenant and storage | Keep Tenant lifecycle, Volume records and vendor dispatch on existing paths. Gate only VM-side storage work on VM registration. | Use the registered target for VM namespaces and StorageClass discovery and cleanup. Record the bound registration ID in Tenant VM cluster-storage status before dispatch, and retain it through cleanup. |
| Networking | Keep control objects, fabric tasks and canonical Hub assignment. | With a registered Hub and provider networking enabled, carry the VM target ID for Kubernetes Manager jobs and namespace checks. With networking disabled, use the tenant namespace and default pod network. |
| AAP and console | Read the persisted CR target and approved credential using Hub identities. | VM create/delete and VM cluster-storage jobs use the explicit client for Kubernetes work. The authorized console proxy uses it to open the VM stream. |

**Job and session startup.** AAP validates `cluster.id` against the
ComputeInstance or Tenant storage binding before fetching the approved kubeconfig.
VM-linked networking jobs check the NetworkAttachment's binding. AAP's Hub
client still handles OSAC CRs and finalizers. The console resolves from the
authorized ComputeInstance. Both require the named Secret's CR ownership,
an available registration, verification within 15 minutes, and matching
pinned UIDs in the credential record and target API. Use one credential
revision for each job or session. A queued job or retry resolves the latest
approved revision at startup. Keep Kubernetes operations explicit in target
roles, including the co-located Hub profile.

**Install.** Remove `operator.remoteClusterKubeconfig*` and
`aap.configAsCode.remoteClusterKubeconfigSecret*`, operator and console target
flags, static AAP mounts and `OSAC_REMOTE_CLUSTER_KUBECONFIG` target wiring.
Move target preflight to registration and verify schema uptake in the Enclave
Wizard. Audit mixed-service startup so CaaS and BMaaS controllers use Hub
paths even alongside dynamic VM watches. Keep Hub credentials scoped to Hub
operations. Document the runtime workflow and supported topology.

### Security Considerations

Require embedded credentials and trust data. Reject kubeconfig exec and
auth-provider plugins, file references and insecure TLS. Keep credentials
out of job vars, API reads and logs. AAP uses `no_log` and keeps credential
material inside the execution environment for the job's lifetime.

### Failure Handling and Recovery

| Failure | Behavior and recovery |
|---|---|
| Missing registration or first check fails | New ComputeInstances report target unavailable and wait. No VM jobs launch. Correct the prerequisite, rotate the source credential or cancel before activation. |
| Candidate rejected or watch sync times out | Keep the approved client and credential if healthy. Report the failed check in `VMaaSCredentialsReady`. Retry on the same pinned target. |
| Target becomes unavailable | Set `VMaaSAvailable=False`. Retain last observed VM state, job identity and cleanup finalizers. Retry and requeue after recovery. No management-cluster fallback. |
| Feedback interrupted | The Hub continues using and checking an activated target. Fulfillment's displayed observation may lag. First activation waits for the commit. |

### RBAC / Tenancy

Restrict WorkloadClusters and Secret mutation to authorized provider admins.
Tenant callers receive `PermissionDenied`. Keep OSAC tenant and owner
metadata on CRs and derived resources. Give only the credential controller
write access to runtime Secrets. Use scoped Hub grants for named CR and Secret
reads by the console and trusted VM jobs. AAP and console keep existing tenant
and resource authorization.

### Observability and Monitoring

Expose `VMaaSAvailable` and `VMaaSCredentialsReady` in Hub CR and API
status with observation time. Report `InvalidKubeconfig`, `ClusterUnreachable`,
`InsufficientAccess`, `PrerequisitesMissing`, `ClusterIdentityMismatch`,
`CredentialUnavailable` or `TargetConnectionUnavailable` with a corrective
message. Log the registration ID and failed check. MaaS reports its own watch
conditions.

### Risks and Mitigations

Test stale publication across operator instances and restart with real DB
and Kubernetes writes. Validate target watch cutover and job credential use
with distinct credential identities before allowing the old access to be
revoked. Operator, AAP and Fulfillment owners review the credential boundary.

### Drawbacks

VM provisioning waits for provider registration. Runtime credential approval
adds Hub Secret and watch reconciliation to VM operation availability.

## Alternatives (Not Implemented)

Retaining the deployment kubeconfig would keep two authorities for the VM
target. Per-tenant placement requires the separate placement feature.

## Test Plan

See the [test plan](testplan.md) for scenarios, suites and prerequisites.

### Unit Tests

Check registration projection, dispatch identity and credential rejection.

### Integration Tests

Exercise activation races, watch replacement, Hub and target RBAC, and AAP
routing against separate Kubernetes APIs.

### E2E Tests

Install without a VM target, register at runtime, and prove create through
delete on the registered cluster, including storage, console and rotation.
Cover the supported co-located and dedicated profiles and MaaS coexistence.

## Graduation Criteria

Require the deployed lifecycle and credential recovery cases for the 0.6
increment. Safe target removal and replacement remain prerequisites for GA.
Publish the provider registration and recovery procedures with the release.

## Upgrade / Downgrade Strategy

The 0.6 increment targets fresh installations. Transition of existing VMs
from deployment configuration to runtime registration is deferred.

## Version Skew Strategy

Ship the Fulfillment projection, operator, console and target-aware AAP
templates together. Use the matched versions before accepting VM work.
The VM job dispatcher requires the target-aware templates at startup.

## Support Procedures

Inspect the registration's target and credential conditions and the VM's
provisioning condition. Correct the reported prerequisite or restore access
to the pinned cluster. Re-enable VMaaS using the existing registration and
wait for verification and watch synchronization before retrying work.

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ 161e425c8
Final: revise @ design 0.17.0 - 88d2544, workspace main @ 161e425c8

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"161e425c8","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","revise","respond","respond","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
