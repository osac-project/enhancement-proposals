---
title: register-an-existing-vmaas-workload-cluster-at-runtime
authors:
  - Ygal Blum
creation-date: 2026-11-30
last-updated: 2026-12-02
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7828
prd:
  - "prd.md"
---

# Register an existing VMaaS workload cluster at runtime

For new OSAC 0.6 installations, extend the private `WorkloadClusters`
service from OSAC-6488 with `CLUSTER_TYPE_VMAAS`. For a record declaring VMaaS,
Fulfillment projects the service object to a `WorkloadCluster` CR on the Hub
selected by `spec.source_hub`. That Hub's operator verifies the target and
owns VMaaS registration status.
[PRD](https://github.com/osac-project/enhancement-proposals/pull/571) ·
[OSAC-6488 design](https://github.com/osac-project/enhancement-proposals/blob/0703816/enhancements/OSAC-6488-import-hub-registered-clusters-for-ai-workloads/design.md)

## Registration

- `spec.cluster_types` can include VMaaS, MaaS Hub, and MaaS spoke
  capabilities on the same `WorkloadCluster`. Reserve one VMaaS slot per
  installation for any record that declares VMaaS, including pending or
  failed registrations. An additional Create that declares VMaaS returns
  `AlreadyExists`, including under concurrent requests. Admins can correct
  credentials in place or cancel VMaaS before its first activation. Delete
  a VMaaS-only record to cancel it. To cancel VMaaS on a combined record,
  remove only `CLUSTER_TYPE_VMAAS` from `spec.cluster_types`. The other
  capabilities keep their registration and the admin can retry VMaaS on
  the correct Hub.
- Fulfillment serializes cancellation and first activation using
  `metadata.version`. The same write that cancels VMaaS releases the slot
  and blocks activation of the canceled attempt. On a combined record,
  cancellation clears only VMaaS status. The Fulfillment controller removes
  VMaaS from the Hub CR or deletes a VMaaS-only CR. A replacement Create
  uses a new registration ID.
- All capabilities share the registration name, `shared` tenant, and
  `spec.source_hub`. VMaaS and MaaS Hub use the same `spec.secret` field
  for a typed kubeconfig Secret in the provider `system` scope. On a
  combined record, both read candidates from that Secret. Rotate its
  kubeconfig data and keep the reference immutable.
- `global.services.vmaas.enabled` and `global.services.maas.enabled` each
  control their own capabilities. Create requires all requested capabilities
  to be enabled. On an existing record, a capability-specific Update
  returns `Unavailable` if that service is disabled. Get and List return
  the full capability set on records with at least one enabled capability.
  For example, with MaaS disabled, a combined record remains visible and
  its shared credential can still be rotated for VMaaS.

## Hub reconciliation

1. The Fulfillment controller resolves `spec.source_hub` through the Hub
   cache and applies an `osac.openshift.io/v1alpha1` `WorkloadCluster` in
   that Hub's configured namespace. Use the service object ID as the
   stable key and annotate tenant and owner. The CR spec carries the
   OSAC Secret ID resolved from `spec.secret`.
2. The Hub operator uses its private `Secrets.Get` client to fetch
   the referenced kubeconfig on initial reconciliation, at startup,
   and every five minutes. Verify each new credential in memory over
   HTTPS with certificate validation. Accept embedded credentials and
   trust data and reject exec and auth-provider plugins and file
   references. Check the `kube-system` namespace UID, discover KubeVirt
   and CDI, and check required permissions for VM/VMI, console,
   namespace and storage operations. A dedicated target with provider
   networking enabled reports `PrerequisitesMissing`.
3. Sync the candidate's watches and re-read the source Secret. Retry if
   the source revision changed. The operator atomically saves the kubeconfig,
   source revision, cluster UID, and verification time in a named Kubernetes
   Secret in the WorkloadCluster CR's namespace. Set the CR owner reference
   and tenant annotation. Remove the Secret if VMaaS is removed from a
   combined record. Failed validation or watch sync preserves the approved
   revision. Use `resourceVersion` for updates and re-read the Secret if
   the write outcome is uncertain.
4. On first activation, the Hub saves the credential before committing the
   pinned UID through Fulfillment feedback. Fulfillment commits only while
   the registration declares VMaaS and remains eligible for activation.
   In the same transaction, require `spec.source_hub` to match the ready
   canonical Hub from `NetworkClass.status.hub` in either networking mode.
   Hold the NetworkClass row lock through the activation commit.
   Retry activation while the canonical assignment is unavailable.
   On mismatch, the registration remains cancellable. The operator reports
   `VMaaSAvailable=False` with `PrerequisitesMissing` and the Hub to select.
   The Hub records the committed UID in CR status before enabling VM operations.
   If a restart interrupts this handoff, read the registration to recover the
   committed UID. Validate the current candidate for an uncommitted registration.
5. On startup, revalidate the saved credential against the pinned UID and sync
   its watches to restore service. If the saved credential is missing or unusable,
   verify the current Fulfillment candidate. Require each candidate to match
   the pinned UID after first activation.
   Refresh the saved verification time after a successful active check.
6. The operator owns the CR's `VMaaSAvailable` and
   `VMaaSCredentialsReady` conditions. `VMaaSAvailable` describes the
   active target and becomes true after first activation and watch sync.
   `VMaaSCredentialsReady` reports the fetched revision's result. A
   failed initial verification also sets `VMaaSAvailable=False`. Use corrective
   reasons such as `InvalidKubeconfig`, `ClusterUnreachable`,
   `InsufficientAccess`, `ClusterIdentityMismatch`, and
   `TargetConnectionUnavailable`. If fetching the source fails, report
   `CredentialUnavailable` and keep checking the saved credential.
   A failed active check withdraws the target and retains the pinned UID.

On a combined record, MaaS Hub observation rechecks the same source Secret
through the OSAC-6488 rotation flow and reconnects its watch in place.
A shared kubeconfig must grant the access required for both capabilities.

The Hub feedback controller merges `VMaaSAvailable` and
`VMaaSCredentialsReady` into the service object's `status.conditions`
array. MaaS owns `HubReachable` and `Available` in the same array. Both
writers merge by condition type using `metadata.version`. On conflict,
re-read the object and discard superseded observations. The service
accepts VMaaS feedback from the selected Hub's controller identity while
the record declares VMaaS and has no deletion timestamp.
`status.vmaas` carries the pinned UID and credential revisions. Get and
List return the shared conditions with their observation times.
`VMaaSAvailable` starts at `Unknown`.
The Hub keeps verifying the active target while feedback is interrupted.
Runtime consumers use the Hub state.
[OSAC control loops](https://github.com/osac-project/osac/blob/161e425c8/docs/ARCHITECTURE.md#data-flow)

## User interfaces

The private gRPC service and internal REST collection
`/api/private/v1/workload_clusters` carry VMaaS registration. The CLI and
admin UI use the same service and forward the caller's identity. Tenant
callers receive `PermissionDenied`.

| Interface | VMaaS behavior |
|---|---|
| IC-1 · Create, Get, List | To declare VMaaS, add `CLUSTER_TYPE_VMAAS` to `spec.cluster_types` and set `spec.source_hub` and `spec.secret`. Get and List return the shared Secret reference, pinned UID under `status.vmaas`, and both services' condition entries under `status.conditions`. |
| IC-2 · Credential rotation, Update, Delete | Use private `Secrets.Update` to replace `data.kubeconfig` in the same Secret. Use the Secret's current `metadata.version` with locking. A stale write returns `Aborted`. The Hub reports the result of its asynchronous check through `VMaaSCredentialsReady`. The only permitted change to `spec.cluster_types` is the pre-activation removal described in Registration. Edits to the Secret reference, name, source Hub, or pinned UID return `InvalidArgument`. Delete is allowed only for a VMaaS-only record before its first activation. Other Delete requests return `PermissionDenied`. |
| IC-3 · CLI and admin UI | Extend the private-mode WorkloadCluster CLI and admin Workload Clusters view with the VMaaS type, pre-activation cancellation, shared credential entry and rotation, and status per capability. Store credentials through the provider Secret API. Service identities read credential payloads. The UI, registration responses, and logs use the Secret reference and sanitized messages. |

## VM operations and installation

- **IC-4 · VM operations.** After first activation, project ComputeInstances
  to the Hub selected by the VMaaS WorkloadCluster's `spec.source_hub`.
  Apply the canonical networking Hub check and report a Hub conflict as a
  placement error.
  Start the Hub manager with an empty workload provider. The operator
  uses multicluster-runtime's `Engage` hook to attach the approved client
  and watches under a fixed target key. On rotation, keep the active
  connection until the replacement watches sync and the Secret write succeeds.
  Ignore candidate watch events before promotion. Then switch connections
  in process, cancel the old watches, and requeue affected Hub resources.
  A sync timeout sets `VMaaSCredentialsReady=False` with
  `TargetConnectionUnavailable`. A healthy active target remains available.
  Hub-local controllers and running VMs keep running. Timestamp-only
  updates leave the current connection active.
  [Multicluster-runtime provider API](https://github.com/kubernetes-sigs/multicluster-runtime/blob/v0.25.2/pkg/multicluster/multicluster.go)

  After tenant authorization, the console proxy reads the WorkloadCluster
  CR and its named Hub Secret for each new session. Trusted VM and
  tenant-storage jobs read the same resources at job start through a
  selected-Hub API credential. Job inputs identify the registration.
  Both consumers require an available target and a Secret owned by the CR.
  Read the credential, UID, and verification time from one Secret version.
  Require verification within 15 minutes and check that both the Secret
  and the target API report the pinned UID.
  A failed check or read returns a retryable error. Retries read the current
  Hub Secret. Use `no_log` on credential tasks and keep the kubeconfig
  in the job's execution environment. The operator retains the last
  observed VM status while the target is unavailable.
- An explicitly registered OSAC Hub can serve as the VMaaS target. Keep its
  existing networking and storage paths. A separate VMaaS cluster retains
  the dedicated-cluster prerequisites and the existing restriction on
  provider networking. Run CaaS and BMaaS Hub controllers in a separate
  operator process when using a dedicated target.
  [Dedicated VMaaS cluster](https://github.com/osac-project/osac/blob/161e425c8/osac-operator/docs/vmaas-dedicated-cluster/README.md)
- **IC-5 · Installation.** Grant the operator write access to the Hub
  Secret. Give the console proxy and trusted VMaaS jobs named read access
  to the CR and Secret in the selected Hub's namespace. Remove the
  install-time target inputs from the Helm schema and Enclave Wizard.
  Defer target-side preflight checks to registration. Document registration,
  readiness errors, and credential rotation.

## Verification

Exercise registration on an OpenShift Virtualization cluster without ACM
and on a WorkloadCluster that also declares the MaaS Hub capability.
Verify pre-activation cancellation, CR placement, and status feedback.
Verify that rejected rotations preserve the approved revision across a Hub
operator restart and that all VM consumers switch after approval.

---

## Provenance

Authored: respond @ design 0.15.0 - 760cf64, workspace main @ 161e425c8
Phases: draft, revise, revise, revise, revise, revise, revise, revise, revise, revise, revise, respond, respond, respond

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"161e425c8","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
