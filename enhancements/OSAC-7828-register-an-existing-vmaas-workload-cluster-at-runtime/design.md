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

For new OSAC 0.6 installations, enable runtime VMaaS registration on the
private `WorkloadClusters` service proposed in OSAC-6488. PR #2839 already
defines `CLUSTER_TYPE_VMAAS`, the Hub projection, and a feedback controller.
OSAC-7828 adds VMaaS verification and activation to that path. The operator
on the Hub selected by `spec.source_hub` owns VMaaS status.
[PRD](https://github.com/osac-project/enhancement-proposals/pull/571) ·
[OSAC-6488 implementation PR](https://github.com/osac-project/osac/pull/2839)

The API names below follow the unmerged PR at `008b2a08`. The linked review
raises configuration shape (`oneof`), reference scope and naming, provider
tenancy (`shared` or `system`), and type and role naming. Confirm the final
API against that review before implementing the VMaaS extension.
[API review](https://github.com/osac-project/osac/pull/2839#pullrequestreview-6329273507)

## Registration

- `spec.cluster_types` can declare VMaaS alone or with one MaaS role. At
  creation a MaaS spoke binds to an existing MaaS Hub with the same
  `spec.source_hub`. A self-managed `local-cluster` uses a separate spoke
  registration. The binding is immutable.
- Reserve one VMaaS slot per installation, including pending or failed
  registrations. Another VMaaS Create returns `AlreadyExists`, even under
  concurrent requests. Before first activation, admins can delete a VMaaS-only
  record or remove `CLUSTER_TYPE_VMAAS` from a combined record.
- Fulfillment serializes cancellation and first activation using
  `metadata.version`. The same write that cancels VMaaS releases the slot
  and blocks activation of the canceled attempt. On a combined record,
  cancellation clears only VMaaS status. The Fulfillment controller removes
  VMaaS from the Hub CR or deletes a VMaaS-only CR. A replacement Create
  uses a new registration ID.
- Capabilities share the name, `shared` tenant, and `spec.source_hub`.
  Extend API, CRD, and CLI validation to require `spec.secret` for VMaaS or
  MaaS Hub. It references a typed kubeconfig Secret in the provider `system`
  scope. A MaaS spoke uses its selected MaaS Hub's approved credential
  for Advanced Cluster Management (ACM) observation.
  Cancellation clears `spec.secret` from a combined spoke record and retains
  it on a combined Hub record. Rotate the Secret data in place.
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
2. One credential reconciler on the selected OSAC Hub reads the candidate
   via private `Secrets.Get` on initial reconciliation and every five
   minutes. Verify it over HTTPS with certificate validation. Accept embedded
   credentials and trust data. Reject exec and auth-provider plugins and file
   references. For VMaaS, read the `kube-system` UID and compare it with any
   pinned UID. Report `ClusterIdentityMismatch` before opening candidate watches
   or saving a mismatched credential. Check each enabled type that uses it.

   - **VMaaS.** Discover KubeVirt and CDI. Verify VM/VMI, console, namespace
     and storage permissions. Sync the VM watches. A dedicated target with
     provider networking enabled reports `PrerequisitesMissing`.
   - **MaaS Hub.** Verify ACM `ManagedCluster` get, list and watch access,
     plus patch access for label reconciliation where used. Open and sync
     the watch. Hold candidate events until approval. Refresh the spoke
     snapshot before reporting the replacement watch available.

3. After all applicable checks pass, get or create the named Hub Secret in the
   CR namespace. Create it empty with a CR owner reference and tenant annotation.
   Read its `resourceVersion`, then re-read the source revision and check the
   live CR's identity, deletion state and types. Update that Secret version
   with the kubeconfig, revision and applicable VMaaS UID and verification time.
   Retry from fresh reads on change, conflict or uncertainty. Keep the approved
   revision and healthy watches until the update succeeds.
   On cancellation, delete the VMaaS-only Secret and watch for late empty creates.
   For a remaining MaaS Hub, use a versioned update to record the CR generation
   and clear the VMaaS fields while retaining the approved MaaS credential.
4. On first activation, the Hub saves the credential before committing the
   pinned UID through Fulfillment feedback. Fulfillment commits only while
   the registration declares VMaaS and remains eligible for activation.
   In the same transaction, require `spec.source_hub` to match the ready
   canonical Hub from `NetworkClass.status.hub` in either networking mode.
   Hold the NetworkClass row lock through the activation commit.
   Retry activation while the canonical assignment is unavailable.
   A mismatch leaves the registration cancellable. Report `VMaaSAvailable=False`
   with `PrerequisitesMissing` and the Hub to select.
   The Hub records the committed UID in CR status before enabling VM operations.
   After a restart, read the registration to recover the committed UID or
   validate the current candidate for pending activation.
5. At startup or re-enable, restore each type from the Hub Secret after
   its checks and watch sync pass. Require the pinned UID for VMaaS after
   activation. If the saved credential is missing or unusable for a type,
   keep that type unavailable and try the current Fulfillment candidate
   through shared approval. A failed source read preserves healthy watches.
   Refresh the VMaaS verification time after a successful active VMaaS check.
6. The operator owns the CR's `VMaaSAvailable` and
   `VMaaSCredentialsReady` conditions. `VMaaSAvailable` describes the
   active target and becomes true after first activation and watch sync.
   `VMaaSCredentialsReady` reports the shared approval result, including
   a failed MaaS check on a combined registration. A failed initial
   verification also sets `VMaaSAvailable=False`. Use corrective
   reasons such as `InvalidKubeconfig`, `ClusterUnreachable`,
   `InsufficientAccess`, `ClusterIdentityMismatch`, and
   `TargetConnectionUnavailable`. If fetching the source fails, report
   `CredentialUnavailable` and keep checking the saved credential.
   A failed active check withdraws the target and retains the pinned UID.

MaaS owns `Available`, `Unreachable`, `CapabilityMissing`, and spoke
`LabelsReconciled`. MaaS availability describes the approved watch.
Report rejected candidates with a sanitized failed check in operator logs.
Both controllers merge by condition type in the Hub
CR. Extend the feedback controller to preserve both sets in
`status.conditions` and carry the pinned UID and revisions in `status.vmaas`.
Write with `metadata.version`. On conflict, re-read and discard superseded
observations. Accept VMaaS feedback from the selected Hub's controller
identity while the record declares VMaaS and has no deletion timestamp.
Get and List return condition observation times. `VMaaSAvailable` starts at
`Unknown`. The Hub keeps verifying the target during a feedback interruption.
Runtime consumers use the Hub state.
[OSAC control loops](https://github.com/osac-project/osac/blob/161e425c8/docs/ARCHITECTURE.md#data-flow)

## User interfaces

The private gRPC service and internal REST collection
`/api/private/v1/workload_clusters` carry VMaaS registration. The CLI and
admin UI use the same service and forward the caller's identity. Tenant
callers receive `PermissionDenied`.

| Interface | VMaaS behavior |
|---|---|
| IC-1 · Create, Get, List | To declare VMaaS, add `CLUSTER_TYPE_VMAAS` to `spec.cluster_types` and set `spec.source_hub` and `spec.secret`. Get and List return the Secret reference, pinned UID under `status.vmaas`, and conditions for the declared capabilities under `status.conditions`. |
| IC-2 · Credential rotation, Update, Delete | Use private `Secrets.Update` to replace `data.kubeconfig` in the same Secret. Lock on the current `metadata.version`. A stale write returns `Aborted`. Watch `VMaaSCredentialsReady` for the result. Update permits the pre-activation cancellation in Registration. Other edits to types, Secret reference, name, source Hub, or pinned UID return `InvalidArgument`. Delete permits pre-activation cancellation for VMaaS-only records. Other Delete requests return `PermissionDenied`. |
| IC-3 · CLI and admin UI | Extend private `create workloadcluster` to accept `--secret` with `--types vmaas`. Add VMaaS status to `describe workloadcluster`. Support pre-activation cancellation and rotation in the CLI and admin Workload Clusters view. Store credentials through the provider Secret API. Service identities read payloads. The UI, registration responses, and logs use references and sanitized messages. |

## VM operations and installation

- **IC-4 · VM operations.** After first activation, project ComputeInstances
  to the Hub selected by the VMaaS WorkloadCluster's `spec.source_hub`.
  Apply the canonical networking Hub check and report a Hub conflict as a
  placement error.
  Start the Hub manager with an empty workload provider. The operator
  uses multicluster-runtime's `Engage` hook to attach the approved client
  and watches under a fixed target key. On rotation, keep the active
  connection until the shared approval step succeeds.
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
Verify that a candidate with VMaaS access but a rejected ACM watch leaves
both services using the approved revision, including across Hub operator
restart. Verify that all consumers switch after approval.

---

## Provenance

Authored: draft @ design 0.15.0 - 760cf64, workspace main @ 161e425c8
Final: respond @ design 0.17.0 - 88d2544, workspace main @ 161e425c8

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.17.0","ai_workflows":"88d2544","source_repo":"161e425c8","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","revise","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
