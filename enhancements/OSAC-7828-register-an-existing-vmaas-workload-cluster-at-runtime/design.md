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
| IC-2 · Update, Delete and Hub feedback | Permit pre-activation cancellation and versioned in-place Secret rotation. A private Hub approval write checks the current source revision and records the approved staged credential. First approval also pins the UID. Reject stale writes with `Aborted`. Updates to protected fields return `InvalidArgument`. Delete outside the VMaaS-only pending case returns `PermissionDenied` for VMaaS records. |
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
initial reconciliation. For any record declaring VMaaS, establish TLS and
read the candidate's `kube-system` UID first. If a committed pin differs, report
`ClusterIdentityMismatch` before opening any candidate watch. This order
also applies to combined VMaaS and MaaS records. For enabled VMaaS, check
KubeVirt/CDI discovery, target RBAC, and VM/VMI and storage watch sync.
For enabled MaaS Hubs, check ACM get/list/watch and label-patch access where
used, sync the watch and refresh the spoke snapshot. A MaaS spoke observes
ACM using its bound Hub's credential.
The operator holds candidate events until promotion. A dedicated VM target
requires provider networking disabled. Report an unmet prerequisite before
activation. An explicitly registered Hub can use the supported local
networking and storage profile.

**Approve a credential.** Store each verified candidate in an immutable
staging Secret owned by the registration CR and readable by the verification
controller. The selected Hub submits the source Secret version, kubeconfig
digest, target UID and staged Secret identity in a versioned approval request.
Fulfillment holds the source Secret row lock shared with `Secrets.Update`
through the approval commit. Under that lock, compare the source version and
the digest of the current Vault payload with the verified candidate. A mismatch
returns `Aborted` and leaves the last approved credential in service.
Keep the digest internal. Verify the registration attempt and eligibility in
the same transaction.

First approval also pins the target UID and locks the ready canonical
NetworkClass assignment through commit. A pending or incompatible assignment
leaves the slot cancellable. Later approvals require the same pinned UID.
The approval commit orders rotation against a provider update. If the update
wins, the superseded candidate cannot be applied. If approval wins, the
credential remains approved until a newer approval commits. A provider waits
for readiness to report the new active generation before revoking the
previous credential.

**Apply the approval.** Read the committed approval after a conflict, ambiguous
response or restart. Project its exact staged bytes, UID, source revision,
monotonic approval generation and verification time into the named Hub Secret
in one `resourceVersion`-guarded update. Require the current leadership
token described below. Skip projection if the runtime Secret already holds
the same or a later generation. Resume unapplied
approvals from staging. Keep referenced
staging Secrets until application succeeds or a newer approval replaces them.
Clean up unreferenced stages after the transaction outcome is known, including
late creates after cancellation. If the committed stage is missing, reverify a
candidate for the pinned UID and approve it through the same transaction.

**Activate the applied connection.** For a registration with a committed
approval, the elected operator reads the runtime Secret and verifies live
Lease ownership. It claims the Secret with a fresh leadership token using
that Secret's `resourceVersion`. Create a named
Secret with the token if it is absent. Retry conflicts from both live reads.
Takeover changes the token and clears the active connection record while
retaining the applied credential.

Prepare and sync each candidate client under its generation and leadership
token. The final switch is one compare-and-swap on the runtime Secret.
Read it directly from the Hub API, require both the candidate's generation
and the leader's token to match, then set the active pair using that
`resourceVersion`. A concurrent credential write or takeover makes the
update conflict. Discard superseded candidates instead of retrying their
switch. When admitting a new workload reconcile or handling a queued event,
require the local client's pair to match both the applied and active pairs
in the live Secret. Cancel retired watches and discard stale events. An
operation admitted before takeover can finish using its existing connection.

Restore the applied credential on takeover, recheck its pinned UID and
sync watches before switching. Publish the active pair with readiness by
versioned CR status write. Recheck the active pair before retrying that
write, and ignore readiness tied to a different pair.

**Revalidate the applied credential.** Probe it every five minutes and on
restart, independently of reading or verifying a replacement. Check the
pinned target identity, required access and watch health. On success, refresh
the applied revision's verification time with a guarded write to the same
Secret. Discard the probe if the generation or leadership token changed or
a newer probe already committed. A refresh leaves the credential and watches in place.
An unsuccessful probe leaves the timestamp
unchanged and marks the target unavailable. Report a rejected candidate
separately through `VMaaSCredentialsReady`.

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
Cutover requeues affected resources and retires old watches. Recheck the
pinned UID before declaring the restored connection available. Apply the
following boundaries.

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
an available registration, and matching pinned UIDs in the credential record
and target API. The applied generation and leadership token must match the
active pair in the Secret and the ready pair in Hub CR status. Retry if
cutover is still in progress. Apply the 15-minute
verification limit to the credential read from the named Secret. Use one
credential revision for each job or session. A queued job or retry resolves
the active revision at startup. Keep Kubernetes operations explicit in
target roles, including the co-located Hub profile.

**Credential rejection during an AAP job.** A target API `401 Unauthorized`
or `403 Forbidden` for a required operation is retryable even after the job
has read and verified the kubeconfig. This includes a credential revoked
after the job starts. End the attempt with a sanitized AAP `osac_error` and
`retryable: true`. The operator records the failure and schedules a new
attempt with the existing job backoff. The new attempt fetches the active
credential and reconciles any partial changes under the same resource
identity. Cleanup keeps its finalizers until target deletion is confirmed.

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
| Target rejects a running job's credential | Job status shows the sanitized target authentication or authorization failure and the next retry time. |
| Target becomes unavailable | Set `VMaaSAvailable=False`. Retain last observed VM state, job identity and cleanup finalizers. Retry and requeue after recovery. No management-cluster fallback. |
| Feedback or approval interrupted | Status delivery failures can delay displayed observations. Approval failures hold the candidate. The Hub continues revalidating the applied credential independently. |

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

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"161e425c8","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","revise","respond","respond","revise","revise","revise","revise"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
