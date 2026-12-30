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
Fulfillment resolves the VM target by tenant. The operator,
AAP and console proxy use the selected Hub's approved connection to reach the
registered cluster. See the [PRD](prd.md).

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
   The Hub operator verifies and activates it, then reports readiness.
3. A Tenant User creates and operates a VM through existing interfaces.
   Fulfillment resolves the tenant's VM target and projects the ComputeInstance
   to the registration's source Hub. The VM controller, its jobs and console
   requests use the recorded registration ID.
4. The provider rotates the source Secret in place. New work uses the
   replacement after the running operator activates it in the runtime Secret.

### API Extensions

This design extends the OSAC-6488 WorkloadCluster API and Hub CRD. Registration
uses the existing private `WorkloadClusters` gRPC service and the REST
collection at `/api/private/v1/workload_clusters`.
[WorkloadCluster API types](https://github.com/osac-project/osac/blob/2b890ed74fe67c9b0425fbf1ab63995b68ba38bd/proto/private/osac/private/v1/workload_cluster_type.proto) ·
[WorkloadClusters service](https://github.com/osac-project/osac/blob/2b890ed74fe67c9b0425fbf1ab63995b68ba38bd/proto/private/osac/private/v1/workload_clusters_service.proto) ·
[Hub WorkloadCluster CRD types](https://github.com/osac-project/osac/blob/2b890ed74fe67c9b0425fbf1ab63995b68ba38bd/osac-operator/api/v1alpha1/workloadcluster_types.go)

| Interface | Change |
|---|---|
| IC-1 · WorkloadClusters Create, Get, List and projection | Accept the existing `CLUSTER_TYPE_VMAAS` value alone or with one MaaS role. Use the required `spec.source_hub` and extend Secret validation in the API and CRD to require `spec.secret` for VMaaS or MaaS Hub registrations. Project the registration ID and resolved OSAC Secret ID. Add VMaaS conditions to validation and report them with the pinned identity and active revision in private status. |
| IC-2 · Update, Delete and Hub feedback | Permit pre-activation cancellation and versioned in-place Secret rotation. A private Hub approval write checks the current source revision and records the approved staged credential. First approval also pins the UID. Reject stale writes with `Aborted`. Updates to protected fields return `InvalidArgument`. Delete outside the VMaaS-only pending case returns `PermissionDenied` for VMaaS records. |
| IC-3 · Admin CLI and UI | Support create, describe/readiness, cancellation and rotation through the private service and Secret API. Extend the existing `--secret` flag to accept a provider kubeconfig Secret with `--types vmaas`. |
| IC-4 · VM runtime | Project the resolved target as `osac.openshift.io/vm-cluster` on the Hub Tenant CR for VM-side onboarding. Record the same ID as an immutable annotation on ComputeInstance CRs. Target-side AAP jobs receive the recorded ID as `osac_job_vars.cluster.id`. Tenant VM and console APIs keep their existing request shape. |
| IC-5 · Install | Replace legacy target configuration with runtime registration for fresh installs. Require provider networking disabled when VMaaS is enabled. Use the existing operator leader election and replica configuration. |

## UX Alignment

The provider Workload Clusters view shows the registration, source Hub,
target readiness and credential readiness. A failed check identifies the
action the admin can take. The registration form submits a reference to an
existing Secret. Tenant VM screens use existing VM conditions for target
unavailability.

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
- **First approval.** For a combined MaaS spoke and VMaaS registration, the
  OSAC Hub reads the accepted spoke's `id.openshift.io` claim from its
  configured MaaS Hub. It compares the claim with
  `ClusterVersion/version.spec.clusterID` read through the candidate
  kubeconfig. That credential needs `get` on `config.openshift.io` resource
  `clusterversions` named `version`. A missing ID reports
  `PrerequisitesMissing`. A mismatch reports `ClusterIdentityMismatch`.
  Both leave the slot cancellable.
  [ACM claim generation](https://github.com/stolostron/multicloud-operators-foundation/blob/77302e5aad1dcce59d995b640b4ad389aaa8da35/pkg/klusterlet/clusterclaim/clusterclaimer.go#L187-L199)

  Fulfillment pins the target UID after verification and locks the ready
  canonical NetworkClass assignment through commit. A pending or incompatible
  assignment leaves the slot cancellable. Each later approval requires the
  same UID.
- **Cancellation.** Before first approval, Delete a VMaaS-only record or remove
  VMaaS from a combined record. Cancellation and first approval compete on the
  same Fulfillment record version. Pin the UID only if approval wins.
  Cancellation releases the slot and discards
  staged VMaaS credentials. A surviving MaaS Hub keeps its last approved
  credential. A surviving spoke keeps its binding and clears the VMaaS Secret
  reference. After the pin commits, the registration, Secret reference and UID
  are immutable, even with zero VMs.

#### How do credentials change safely?

The elected operator runs one worker per registration. It records the source
revision and queues newer ones until the attempt resolves. The runtime Secret
stores the writer token and sanitized candidate results, even before activation.

1. **Verify.** Read private `Secrets.Get` at first reconcile and every five
   minutes. For any VMaaS record, verify TLS and check the `kube-system` UID
   against any existing pin before opening watches. Report
   `ClusterIdentityMismatch` on mismatch. For enabled VMaaS, check KubeVirt/CDI
   discovery and target RBAC, including StorageClass read/watch and storage-job
   permissions. Sync VM/VMI and StorageClass watches. For enabled MaaS Hubs, check ACM
   get/list/watch and required label-patch access, sync ACM and refresh spokes.
   Verification checks access without provisioning storage.
2. **Approve.** Stage the kubeconfig in an immutable, registration-owned Secret
   readable by the verifier. Send a versioned approval with the source version,
   internal kubeconfig digest, target UID and stage identity. Fulfillment holds
   the source Secret row lock shared with `Secrets.Update` through commit.
   Check attempt eligibility and compare the submitted version and digest with
   the live source version and Vault payload digest. Return `Aborted` on mismatch.
   Committed approvals stand until superseded.
3. **Activate.** Keep candidate watches passive while healthy access continues.
   In one versioned write, publish the newer approval generation, source
   revision, staged credential, UID, and per-capability availability and
   verification time. Use the published generation's client and events.
   Retire old watches and events and requeue affected work. Admitted jobs and
   sessions keep their credential. The provider revokes the old credential
   after the new generation reports ready.

**Interrupted rotation.** On conflict or an ambiguous response, reread the
committed approval and runtime Secret before proceeding. Cancel failed
candidate watches and preserve healthy access. Keep committed stages until
activation or supersession. Clean up applied, superseded and cancelled stages.

**Leader handoff.** Run the worker and watches under manager leader election.
Stop admitting work and cancel watches on loss of leadership. On graceful exit,
try to mark the connection unavailable with the current token before stopping
watches. On election, read the Secret, then verify live Lease ownership.
In one `resourceVersion`-guarded write, claim it with a fresh token and mark it
unavailable. Create it without credentials if absent. Repeat both reads on
conflict. Later writes require a matching live token and observed `resourceVersion`.

Recheck the saved UID and sync watches before restoring availability, even if
the source is unreadable. After that attempt, resume any newer approval from
its exact stage. If that stage is missing, reverify the current candidate
against the pin and approve it again. After an unexpected stop, AAP and console
can use a fresh, available snapshot until the leader claims it.

#### How does VM work reach the cluster?

After first approval, Fulfillment resolves the pinned registration and source
Hub by tenant for onboarding and ComputeInstance projection. It updates existing
Tenant CRs. VM namespace and cluster-storage work wait for placement. Jobs and
console use the IC-4 bindings. Updates and deletion use the recorded Hub and
target. The VM provisioning condition reports unavailability. OSAC-977 owns
assignment storage.

The operator resolves an explicit `WorkloadCluster` ID to that registration's
active Kubernetes client, or reports the target as unavailable. Resolution
works the same way with one or multiple registrations, including when the
registered endpoint is the Hub.

The operator engages VM/VMI and storage watches per registration through
multicluster-runtime. Events carry the registration ID, writer token and
generation. Before processing an event or admitting VM work, match all three
to the available live snapshot.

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
ComputeInstance. Both use Hub identities to read the runtime Secret and verify
its registration CR owner. Read the credential and verification time from the
same live snapshot. Require availability, verification within 15 minutes and a
target UID matching the pin. Return a retryable error for missing, unavailable
or stale snapshots. Resolve one revision at startup for each job or session,
including queued jobs and retries.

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
  Move target preflight to registration.
- **Mixed services and documentation.** Audit startup so CaaS and BMaaS
  controllers use their Hub paths alongside dynamic VM watches. Scope Hub
  credentials to Hub operations. Document the runtime workflow and supported
  topology.

### Security Considerations

Require embedded credentials and trust data. Reject kubeconfig exec and
auth-provider plugins, file references and insecure TLS. Keep credentials
out of job vars, API reads and logs. AAP uses `no_log` and keeps credential
material inside the execution environment for the job's lifetime.
AAP puts any temporary kubeconfig files in job-private ephemeral storage and
removes them on success or failure. Execution environment teardown discards
that storage after an abrupt stop. Cleanup preserves the approved Hub runtime
Secret for recovery.

### Failure Handling and Recovery

| Failure | Behavior and recovery |
|---|---|
| Missing registration or first check fails | New ComputeInstances report target unavailable and wait. No VM jobs launch. Correct the prerequisite, rotate the source credential or cancel before activation. |
| Candidate rejected or watch sync times out | Keep the approved client and credential if healthy. Report the failed check in `VMaaSCredentialsReady`. Retry on the same pinned target. |
| Target rejects a running job's credential | Job status shows the sanitized target authentication or authorization failure and the next retry time. |
| The operator leader changes | The new leader restores the saved runtime credential. New target reconciles wait for watch recovery. |
| Target becomes unavailable | Set `VMaaSAvailable=False`. Retain last observed VM state, job identity and cleanup finalizers. Retry and requeue after recovery. No management-cluster fallback. |
| Feedback or approval interrupted | Status delivery failures delay displayed observations. The operator continues to admit work from a healthy runtime snapshot and repairs the mirrors after recovery. Approval failures hold the candidate. |

### RBAC / Tenancy

Fulfillment writes the VM target annotations from the authorized tenant ID
and preserves OSAC tenant and owner metadata on CRs and derived resources.
Only the Hub credential controller writes runtime Secrets. The console proxy
and trusted AAP VM and cluster-storage workers get read-only access to the
named runtime Secret and its owning CR.

### Observability and Monitoring

Probe the active credential every five minutes, separately from candidate
verification. Check identity, access and watch health. Apply the same watch
sync rule when restoring or re-enabling a capability. A failed probe clears
that capability's availability and retains its last successful verification time.
Publish both fields together using the [runtime Secret write
guard](#how-do-credentials-change-safely). Discard results superseded by a
leader change, credential switch or newer observation.

`VMaaSAvailable` reflects active availability and freshness.
`VMaaSCredentialsReady` reflects the latest candidate check. Report availability
per capability on combined records.

The elected operator's `WorkloadClusterReconciler` owns all `.status` writes
to the Hub WorkloadCluster CR. MaaS and VMaaS submit observations independently
through its shared writer, including MaaS watch and outage updates. The writer
reads the live CR, updates only the reporting capability's fields, merges
conditions by type, and patches using the CR's `resourceVersion`.

For VMaaS, the writer reads the live runtime Secret after reading the CR.
Feedback reads Fulfillment's `metadata.version` before reading the live Hub CR
and saves with that version. On conflict, repeat both reads. Resync on Secret
changes and periodically.

Include the observation time and a corrective message in status. Use
`InvalidKubeconfig`, `ClusterUnreachable`, `InsufficientAccess`,
`PrerequisitesMissing`, `ClusterIdentityMismatch`, `CredentialUnavailable`
or `TargetConnectionUnavailable`. Log the registration ID and failed check.

### Risks and Mitigations

Test interrupted publication and leader handoff with real Fulfillment and
Kubernetes writes. Validate target watch cutover and job credential use
with distinct credential identities before allowing the old access to be
revoked. Operator, AAP and Fulfillment owners review the credential boundary.

### Drawbacks

VM provisioning waits for provider registration. VM operation admission
requires a live Hub Secret read. Leader handoff pauses workload reconciliation
while the new leader restores watches.

## Alternatives (Not Implemented)

Retaining the deployment kubeconfig would keep two authorities for the VM
target. Per-tenant placement requires the separate placement feature.

## Test Plan

See the [test plan](testplan.md) for scenarios, suites and prerequisites.

### Unit Tests

Check registration projection, dispatch identity and credential rejection.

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

Inspect the registration's target and credential conditions and the VM's
provisioning condition. Correct the reported prerequisite or restore access
to the pinned cluster. Re-enable VMaaS using the existing registration and
wait for verification and watch synchronization before retrying work.

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ 161e425c8
Final: revise @ design 0.17.0 - 3bf4464, workspace main @ 161e425c8

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"3bf4464","source_repo":"161e425c8","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","revise","respond","respond","revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
