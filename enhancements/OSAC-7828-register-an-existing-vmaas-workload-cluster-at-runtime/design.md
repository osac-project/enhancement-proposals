---
title: register-an-existing-vmaas-workload-cluster-at-runtime
authors:
  - Ygal Blum
creation-date: 2026-11-30
last-updated: 2026-12-30
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7828
prd:
  - "prd.md"
---

# Register an existing VMaaS workload cluster at runtime

## Summary

An activated WorkloadCluster is the VM execution target.
The elected Hub operator rotates credentials in place.
Fulfillment resolves the VM target by tenant. The operator, AAP jobs and
console proxy use the kubeconfig stored in the registered Fulfillment Secret.
See the [PRD](prd.md).

## Motivation

The operator selects its target at startup, AAP mounts a deployment kubeconfig,
and the console proxy can fall back to the Hub. Registration must replace all
three paths to make VM lifecycle independent of installation.
[Current dedicated-cluster design](https://github.com/osac-project/osac/blob/161e425c8/osac-operator/docs/vmaas-dedicated-cluster/README.md)

### Goals

- Record the tenant's resolved WorkloadCluster registration ID on VM work through deletion.
- Manage VM target connections and watches by WorkloadCluster registration ID.
- Keep control objects on the OSAC Hub and preserve tenant and owner checks.

### Non-Goals

This increment accepts one VMaaS registration to defer placement policy.
OSAC-977 owns per-tenant placement. VM adoption or migration, cluster
preparation, and retrofitting existing installations are outside this increment.
OSAC-7305 owns provider networking for registered VM clusters.
[Placement follow-up](https://redhat.atlassian.net/browse/OSAC-977) ·
[Remote VM networking](../OSAC-7305-remote-vm-cluster-networking/design.md)

## Proposal

### Workflow Description

1. A Cloud Provider Admin stores a kubeconfig through the provider Secret
   API and registers a prepared cluster through the Workload Clusters UI,
   CLI or private API. Registration submits a capability, source Hub and
   Secret reference.
2. Fulfillment projects the registration to that Hub's configured namespace.
   The Hub operator connects using the referenced Secret and reports readiness
   or the failure it encounters.
3. A Tenant User creates and operates a VM through existing interfaces.
   Fulfillment resolves the tenant's VM target and projects the ComputeInstance
   to the registration's source Hub. The VM controller, its jobs and console
   requests use the recorded registration ID.
4. The provider rotates the source Secret in place. The Hub operator switches
   to the current revision. A broken connection stays unavailable until the
   provider restores access.

### API Extensions

This design extends the OSAC-6488 WorkloadCluster API and Hub CRD. Registration
uses the existing private `WorkloadClusters` gRPC service and the REST
collection at `/api/private/v1/workload_clusters`.
[WorkloadCluster API types](https://github.com/osac-project/osac/blob/2b890ed74fe67c9b0425fbf1ab63995b68ba38bd/proto/private/osac/private/v1/workload_cluster_type.proto) ·
[WorkloadClusters service](https://github.com/osac-project/osac/blob/2b890ed74fe67c9b0425fbf1ab63995b68ba38bd/proto/private/osac/private/v1/workload_clusters_service.proto) ·
[Hub WorkloadCluster CRD types](https://github.com/osac-project/osac/blob/2b890ed74fe67c9b0425fbf1ab63995b68ba38bd/osac-operator/api/v1alpha1/workloadcluster_types.go)

| Interface | Change |
|---|---|
| IC-1 · WorkloadClusters Create, Get, List and projection | Accept `CLUSTER_TYPE_VMAAS` alone or with one MaaS role. Require `spec.source_hub` and a `spec.secret` reference for VMaaS and MaaS Hubs. Project the registration ID and resolved Secret ID. Report `VMaaSAvailable`, the observed source revision and the pinned target UID in private status. |
| IC-2 · Update, Delete and Hub feedback | Permit pre-activation cancellation and in-place updates of the source Secret. The Hub reports the current connection through versioned status feedback. Reject stale status writes with `Aborted`. Edits to protected fields return `InvalidArgument`. Delete outside the VMaaS-only pending case returns `PermissionDenied`. |
| IC-3 · Admin CLI and UI | Support create, describe/readiness, cancellation and rotation through the private service and Secret API. Extend the existing `--secret` flag to accept a provider kubeconfig Secret with `--types vmaas`. |
| IC-4 · VM runtime | Project the resolved target as `osac.openshift.io/vm-cluster` on the Hub Tenant CR for VM-side onboarding. Record the same ID as an immutable annotation on ComputeInstance CRs. AAP receives it as `osac_job_vars.cluster.id`. Grant the VM and cluster-storage jobs and Hub console proxy scoped private `Secrets.Get` access to the registered kubeconfig. Tenant VM and console APIs keep their existing request shape. |
| IC-5 · Install | Replace legacy target configuration with runtime registration for fresh installs. Require provider networking disabled when VMaaS is enabled. Use the existing operator leader election and replica configuration. |

## UX Alignment

The provider Workload Clusters view shows the registration, source Hub and
target readiness with an actionable error on failure. The registration form
submits a reference to an existing Secret. Tenant VM screens use existing VM
conditions for target unavailability.

### Implementation Details/Notes/Constraints

#### How does a cluster become usable?

Fulfillment admission reserves one installation-wide VMaaS slot in a
transaction. Pending and failed registrations hold the slot. A competing
Create returns `AlreadyExists`. The record lives in `shared` and references a
typed provider kubeconfig Secret in `system`.

- **Capabilities.** Create returns `Unavailable` if any requested capability is
  disabled. Update returns `Unavailable` for a disabled capability. Get and List
  show all types on records with at least one enabled capability. An enabled
  type can still rotate the shared credential.
- **MaaS.** A spoke binds to a MaaS Hub on the same OSAC Hub and observes ACM
  through that MaaS Hub's credential. A self-managed `local-cluster` uses a
  separate spoke record.
- **Target identity.** On the first VMaaS connection of a combined spoke
  registration, read the accepted ACM ManagedCluster from its configured MaaS
  Hub. Match its live `id.k8s.io` to the saved MaaS identity in Fulfillment's
  `status.maas_spoke_status.managed_cluster.identity`. Match its live
  `id.openshift.io` to `ClusterVersion/version.spec.clusterID` read through
  the current kubeconfig. That credential needs `get` on the
  `config.openshift.io` resource `clusterversions/version`.
  A missing identity reports `PrerequisitesMissing`. A mismatch reports
  `ClusterIdentityMismatch`. Either failure keeps VMaaS unavailable and its
  target UID unpinned.
  [ACM claim generation](https://github.com/stolostron/multicloud-operators-foundation/blob/77302e5aad1dcce59d995b640b4ad389aaa8da35/pkg/klusterlet/clusterclaim/clusterclaimer.go#L187-L199)

  First-ready feedback pins the target's `kube-system` UID and locks the ready
  canonical NetworkClass assignment in Fulfillment. A pending or incompatible
  assignment leaves the registration cancellable. Later connections to a
  VMaaS registration require the pinned UID before opening watches or admitting
  target work. A changed UID reports `ClusterIdentityMismatch`.
- **Cancellation.** Before first readiness, delete a VMaaS-only registration
  or remove VMaaS from a combined record. Cancellation and the first-ready
  status write compete on the same Fulfillment record version. Cancellation
  releases the slot. A surviving MaaS Hub keeps its Secret reference. A
  surviving spoke keeps its Hub binding and clears the VMaaS Secret reference.
  After first readiness, the registration and Secret reference stay fixed
  even during an outage or with zero VMs.

#### How do credentials change?

The elected operator calls private `Secrets.Get` at first reconcile and on
each five-minute refresh. On a new revision or a source read failure, mark
the connection unavailable and retire the previous client and watches.
Connect with the current kubeconfig and start the watches needed by each
enabled capability. Publish the current revision and mark a capability
available when its connection and watches are ready. A kubeconfig, identity,
connection or watch failure leaves that capability unavailable with its
failure reason. Retry with the current Secret on refresh.
Report operation-specific API failures through the affected workload's status.

The referenced Fulfillment Secret is the only durable copy of the target
kubeconfig. The operator keeps its client in memory and publishes connection
status, including the observed revision, on the Hub CR.

On leadership loss, cancel the operator's watches and new work. The new
leader marks the connection unavailable and rebuilds it from Fulfillment.
Discard observations from previous leaders and replaced connections.

#### How does VM work reach the cluster?

After first readiness, Fulfillment resolves the registration and source Hub by
tenant for onboarding and ComputeInstance projection. It updates existing
Tenant CRs. VM namespace and cluster-storage work wait for placement. Jobs and
console use the IC-4 bindings. Updates and deletion use the recorded Hub and
target. The VM provisioning condition reports unavailability. OSAC-977 owns
assignment storage.

The operator resolves an explicit `WorkloadCluster` ID to that registration's
active Kubernetes client, or reports the target as unavailable. Resolution
works the same way with one or multiple registrations, including when the
registered endpoint is the Hub.

The operator engages VM/VMI and storage watches per registration through
multicluster-runtime. Process events only from the current registration
connection and leader. The operator dispatches work once its watches are ready.

| Consumer | Hub and target responsibilities |
|---|---|
| VM lifecycle | Dispatch existing create, update, power, restart and delete jobs. Read VM/VMI and guest addresses on the target. Confirm removal of VM, VMI, launcher pod, DataVolume and Secret before releasing the finalizer. |
| Networking | Keep network objects and canonical Hub assignment on the Hub. Skip VM NetworkAttachments and provider jobs. Use the target tenant namespace and default pod network. |
| Storage controller | Read and watch tenant and provider-managed StorageClasses on the target. Record its registration ID in Tenant cluster-storage status before provisioning and retain it through cleanup. |
| Storage jobs | AAP uses the Tenant storage binding to create and delete StorageClasses and CSI Secrets and run existing target CSI setup. VM jobs use the ComputeInstance binding for just-in-time storage and DataVolumes. |

Tenant and Volume CRs, CR watches, feedback, job bookkeeping and Hub CSI setup
stay on the Hub. Vendor backend jobs keep their dispatch and credentials.
CaaS ClusterOrder storage uses the guest `admin_kubeconfig`.

**Jobs and console.** Before lookup, AAP validates `cluster.id` against the
ComputeInstance or Tenant storage binding. The console uses the authorized
ComputeInstance. Both resolve the bound WorkloadCluster on the selected Hub and
fetch its referenced kubeconfig from private `Secrets.Get` at startup.
Check the pinned target UID before target work. Return a retryable error if
credential lookup, connection or the identity check fails.

Queued jobs, retries and new sessions fetch the current credential. Running
jobs and sessions retain the credential they opened with. The Hub CR's
availability describes the operator's last observation. A job or session
determines access from its own connection.

**Job failures.** For target API `401` or `403` on a required operation, including
revocation after startup, return sanitized `osac_error` with `retryable: true`.
The operator records the failure and uses existing backoff. Retry with the
active credential and the same resource identity to reconcile partial work.
Keep cleanup finalizers until target deletion is confirmed.

#### What does installation require?

- **Render.** With VMaaS enabled, Helm requires
  `global.networking.provisioningEnabled=false`. Use the existing
  `--leader-elect` flag, replica configuration and rollout strategy.
  Set provider networking to false in VMaaS registration test profiles.
  Use the existing Enclave Wizard networking setting and verify schema uptake.
- **Remove legacy settings.** Remove `operator.remoteClusterKubeconfig*`,
  `aap.configAsCode.remoteClusterKubeconfigSecret*`, operator and console target
  flags, static AAP mounts and `OSAC_REMOTE_CLUSTER_KUBECONFIG` target wiring.
  Report target access failures through workload cluster status.
- **Mixed services and documentation.** Audit startup so CaaS and BMaaS
  controllers use their Hub paths alongside dynamic VM watches. Scope Hub
  credentials to Hub operations. Document the runtime workflow and supported
  topology.
- **Credential access.** Configure the trusted AAP templates and Hub console
  proxy with private Fulfillment API connectivity and scoped reader identities.

### Security Considerations

Require embedded credentials and trust data. Reject kubeconfig exec and
auth-provider plugins, file references and insecure TLS. Keep credentials
out of job vars, WorkloadCluster responses and logs. AAP uses `no_log` and keeps
credential material inside the execution environment for the job's lifetime.
AAP puts any temporary kubeconfig files in job-private ephemeral storage and
removes them on success or failure. Execution environment teardown discards
that storage after an abrupt stop.

### Failure Handling and Recovery

| Failure | Behavior and recovery |
|---|---|
| Missing registration or initial connection fails | New ComputeInstances report target unavailable and wait. Correct the prerequisite, update the Secret or cancel before first readiness. |
| Updated credential fails or points to a different cluster | The operator sets `VMaaSAvailable=False` with the reason. New jobs and sessions fail when using that revision. The admin restores access to the registered cluster. |
| Target rejects a running job's credential | Job status shows the sanitized target authentication or authorization failure and the next retry time. |
| The operator leader changes | The new leader reconnects with the current source credential. New target reconciles wait for watch recovery. |
| Target becomes unavailable | Set `VMaaSAvailable=False`. Retain last observed VM state, job identity and cleanup finalizers. Retry and requeue after recovery. No management-cluster fallback. |
| Status feedback interrupted | The operator continues to use the runtime connection and repairs the status mirrors after recovery. |

### RBAC / Tenancy

Fulfillment writes the VM target annotations from the authorized tenant ID
and preserves OSAC tenant and owner metadata on CRs and derived resources.
Use dedicated read-only identities for the Hub console proxy and trusted AAP
VM and cluster-storage jobs. Fulfillment authorizes `Secrets.Get` only for
the kubeconfig referenced by a VMaaS registration on the caller's assigned
Hub. Reuse AAP's private Secret lookup with this scoped grant.

### Observability and Monitoring

`VMaaSAvailable` reports the current connection's observed availability.
Report each capability independently on combined records. A failure in one
capability can leave the other usable with the current credential.

The elected operator's `WorkloadClusterReconciler` owns all `.status` writes
to the Hub WorkloadCluster CR. MaaS and VMaaS submit observations independently
through its shared writer, including MaaS watch and outage updates. The writer
reads the live CR, updates only the reporting capability's fields, merges
conditions by type, and patches using the CR's `resourceVersion`.

For VMaaS, read the current connection observation after reading the CR.
Before writing, check live Lease ownership and discard observations of retired
connections. Feedback reads Fulfillment's `metadata.version` before reading
the live Hub CR and saves with that version. On conflict, repeat both reads.
Retry failed status writes during reconciliation.

Include the observation time and a corrective message in status. Use
`InvalidKubeconfig`, `ClusterUnreachable`, `InsufficientAccess`,
`PrerequisitesMissing`, `ClusterIdentityMismatch`, `CredentialUnavailable`
or `TargetConnectionUnavailable`. Log the registration ID and failed check.

### Risks and Mitigations

Test status delivery, leader handoff and credential replacement with real
Fulfillment and Kubernetes writes. Confirm recovery after the admin fixes a
broken Secret and exercise an in-flight job whose old credential is revoked.

### Drawbacks

VM provisioning waits for provider registration. Each new AAP job and console
session needs access to Fulfillment. Leader handoff pauses operator
reconciliation while the new leader restores watches.

## Alternatives (Not Implemented)

Retaining the deployment kubeconfig would keep two authorities for the VM
target. Per-tenant placement requires the separate placement feature.

## Test Plan

See the [test plan](testplan.md) for scenarios, suites and prerequisites.

### Unit Tests

Check registration projection, dispatch identity and unsafe kubeconfig rejection.

### Integration Tests

Exercise activation races, leader handoff, watch replacement, Hub and target
RBAC, and AAP routing against separate Kubernetes APIs.

### E2E Tests

Install without a VM target, register at runtime, and prove create through
delete on the registered cluster, including storage, console and rotation.
Cover both a registered Hub endpoint and a separate cluster with provider
networking disabled. Include MaaS coexistence.

## Graduation Criteria

Require the deployed lifecycle and credential recovery cases for this increment.
Safe target removal and replacement remain prerequisites for GA.
Publish the provider registration and recovery procedures with the release.

## Upgrade / Downgrade Strategy

This increment targets fresh installations. Transition of existing VMs
from deployment configuration to runtime registration is deferred.

## Version Skew Strategy

Ship the Fulfillment projection, operator, console and target-aware AAP
templates together. Use the matched versions before accepting VM work.
The VM job dispatcher requires the target-aware templates at startup.

## Support Procedures

Inspect the registration's availability and the VM's provisioning condition.
Correct the reported issue or replace the broken kubeconfig in the existing
Secret. Wait for the connection and watches to recover before retrying work.

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ 161e425c8
Final: revise @ design 0.17.0 - 3bf4464, workspace main @ 161e425c8

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"161e425c8","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","revise","respond","respond","revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
