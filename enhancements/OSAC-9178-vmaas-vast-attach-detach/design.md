---
title: vmaas-vast-attach-detach
authors:
  - mbramnik@redhat.com
creation-date: 2026-12-29
last-updated: 2026-12-30
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-9178
prd: "prd.md"
see-also:
  - "/enhancements/OSAC-2872-storage-control-plane"
---

# Volume attachment management

This design adds volume attachment management to Fulfillment. A new `VolumeAttachments` resource in the private API makes Create the publish operation and Delete the unpublish operation. Fulfillment persists each binding row and projects it to a hub CR the osac-operator converges through the vendor CSI controller. The OSAC CSI driver calls it instead of the vendor controller, and its direct-proxy attach code is removed. The driver is the only caller this increment. The first validated backend is VAST block on VMaaS workload clusters.

## High-Level Design

kubevirt starts a VM by scheduling its launcher pod. Kubernetes creates a VolumeAttachment object for that node. external-attacher calls the driver's `ControllerPublishVolume`. The driver calls `VolumeAttachments.Create`, then polls `Get` until the binding is terminal.

Fulfillment validates the request and writes the binding row in PENDING state. Its reconciler projects the row to a hub `VolumeAttachment` CR. The operator's attachment controller moves the binding to ATTACHING, reads backend credentials and calls the vendor `ControllerPublishVolume`. Its feedback controller writes the result back through the `VolumeAttachments` service. The publish context comes from the vendor publish response. The operator writes it into the binding status, Get returns it at READY, and node staging reads it. When the vendor returns none, the volume's vendor context is the fallback. Unpublish runs the same flow, driven by `VolumeAttachments.Delete`.

```mermaid
flowchart LR
    subgraph workload["VMaaS workload cluster"]
        VM["kubevirt VM<br/>(launcher pod)"]
        ATT["external-attacher"]
        DRV["OSAC CSI driver"]
    end
    subgraph hub["Hub"]
        API["VolumeAttachments API<br/>(fulfillment-service) [new]"]
        CR["VolumeAttachment CR [new]"]
        CTL["attachment controller [new]<br/>(osac-operator)"]
        VEN["VAST CSI controller"]
    end
    VM -->|"pod scheduled"| ATT
    ATT -->|"CSI publish"| DRV
    DRV -->|"Create, poll Get"| API
    API -->|"binding row"| CR
    CR -->|"reconcile"| CTL
    CTL -->|"vendor publish"| VEN
    VEN -->|"result via feedback"| API
    DRV -->|"attach done"| ATT
```

The `VolumeAttachments.Create` call completes in milliseconds. The CSI call stays open until the binding is terminal.

The sequence below numbers each call in the attach flow. The CSI call stays open until the binding is READY or FAILED. A FAILED poll returns a CSI error. external-attacher records it on the Kubernetes VolumeAttachment object, whose conditions are the VM workflow's storage status. The operator keeps retrying, and the next retry observes the newer state.

```mermaid
sequenceDiagram
    box Workload cluster
        participant KV as kubevirt (launcher pod)
        participant ATT as external-attacher
        participant DRV as OSAC CSI driver
    end
    box Fulfillment-service (hub)
        participant API as VolumeAttachments API [new]
        participant REC as reconciler [new]
    end
    box osac-operator (hub)
        participant CR as VolumeAttachment CR [new]
        participant OP as attachment controller [new]
        participant FB as feedback controller [new]
    end
    box Vendor (hub)
        participant VEN as VAST CSI controller
    end
    KV->>ATT: 1. pod scheduled, VolumeAttachment object
    ATT->>DRV: 2. CSI ControllerPublishVolume
    DRV->>API: 3. Create (volume, node, capability)
    API-->>DRV: 4. accepted, binding PENDING
    REC->>CR: 5. project binding row
    OP->>CR: 6. move to ATTACHING
    OP->>VEN: 7. vendor publish (backend creds)
    VEN-->>OP: 8. attached
    OP->>CR: 9. status READY, vendor publish context
    FB->>API: 10. Update, Signal
    DRV->>API: 11. Get, poll until terminal
    API-->>DRV: 12. READY, publish context
    DRV-->>ATT: 13. publish context, single response
    Note over ATT,DRV: attacher timeout before step 13: retry from step 2, Create resolves the binding
```

Detach mirrors attach, driven by `VolumeAttachments.Delete`.

```mermaid
sequenceDiagram
    box Workload cluster
        participant KV as kubevirt (launcher pod)
        participant ATT as external-attacher
        participant DRV as OSAC CSI driver
    end
    box Fulfillment-service (hub)
        participant API as VolumeAttachments API [new]
        participant REC as reconciler [new]
    end
    box osac-operator (hub)
        participant CR as VolumeAttachment CR [new]
        participant OP as attachment controller [new]
        participant FB as feedback controller [new]
    end
    box Vendor (hub)
        participant VEN as VAST CSI controller
    end
    KV->>ATT: 1. pod teardown, VolumeAttachment object deleted
    ATT->>DRV: 2. CSI ControllerUnpublishVolume
    DRV->>API: 3. Delete (volume, node)
    API-->>DRV: 4. accepted, binding DELETING
    REC->>CR: 5. project binding row
    OP->>VEN: 6. vendor unpublish (backend creds)
    VEN-->>OP: 7. detached
    OP->>CR: 8. status complete
    FB->>API: 9. Update, Signal, binding archived
    REC->>CR: 10. delete the CR
    DRV->>API: 11. Get, poll until terminal
    API-->>DRV: 12. binding archived
    DRV-->>ATT: 13. done, single response
    Note over ATT,DRV: attacher timeout before step 13: retry from step 2, Delete of the archived binding succeeds
```

The binding state machine is PENDING → ATTACHING → READY → DELETING, mirroring the volume lifecycle. PENDING means the work has not started. ATTACHING and DELETING mean the operator is working. FAILED is retryable and re-enters the in-progress state. The volume record keeps its provisioning-only state machine and stores no attachment data. This replaces the publish-on-Volume-CR workflow of the storage control plane design (see see-also), following the `ExternalIPAttachment` pattern instead.

The flow is identical on the hub and on a remote workload cluster. CLaaS pods drive the same flow — the trigger is pod scheduling rather than VM scheduling. The binding holds volume-to-node state. `ComputeInstance.status.volumes` holds VM-to-volume mapping. Each answers independently.

### Definitions

- **Binding** — One row in `volume_attachments` and one hub CR for a volume attached to a node.
- **Publish** — `VolumeAttachments.Create`: making a volume available to a node.
- **Unpublish** — `VolumeAttachments.Delete`: the reverse.
- **CLaaS** — Cluster as a Service.
- **CSP-managed tenant** — Tenant whose disks the VMaaS controller registers, bypassing the OSAC CSI driver.

### Guard Rails

1. A single-writer volume has at most one live binding, enforced by a partial unique index keyed by the volume's access mode.
2. Create is idempotent. A repeated Create for the same volume and node returns the current binding state.
3. The volume record stores no attachment state. Attachment queries read the binding table.
4. A volume with live bindings cannot be deleted. The guard rejects with `FailedPrecondition`.
5. Binding operations validate tenant, project, cluster and node: the project must match the volume's, and the node must belong to the volume's cluster.
6. Create and Delete return after the row write. Binding rows survive restarts.
7. Unpublish never deletes the vendor volume. Only volume deletion removes backing storage.
8. A binding in FAILED state is retried with exponential backoff.
9. Create validates and inserts under a shared lock on the volume row. A concurrent delete cannot interleave.
10. The operator serializes vendor operations per binding. Unpublish waits for in-flight publish.
11. A vendor call past its 5-minute deadline moves the binding to FAILED with a timeout reason.
12. Delete of a missing binding succeeds, per CSI idempotency.


## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · `osac.private.v1.VolumeAttachments` service | Added. Create is publish, Delete is unpublish, Get polls and returns the publish context at READY. | Reads for anyone who can read the volume. Create and Delete restricted to the CSI driver this increment. |
| IC-2 · `VolumeAttachment` CRD | Added. One CR per binding, with tenant and owner-reference annotations. | The operator reconciles it. No other writer. |
| IC-3 · Event payload `volume_attachment` | Added. Transitions emit events. | Existing consumers. |
| IC-4 · osac-csi-driver `ControllerPublishVolume` / `ControllerUnpublishVolume` | Changed. They call the new service and poll `Get` until terminal. Vendor proxy code and endpoint map are removed. | Unchanged. |
| IC-5 · csi-attacher `--timeout` in the driver chart | Changed. Set to `120s`, matching csi-provisioner. A timeout is safe: the retry resolves the existing binding. | Set by the deployer. |
| IC-6 · `Volumes.Delete` | Changed. Rejects volumes with live bindings. | Existing permission. |

## Observability

Binding state transitions emit events through the new payload field. FAILED carries a structured reason, visible through `Get` and the event stream. Logging matches the volume lifecycle level and stream. No new metrics: the csi-attacher sidecar already counts CSI calls and errors, and the binding events cover the hub side.

## Security

Requests validate IDs, capability, and volume state. Reads inherit volume reads, mutations are restricted to the CSI driver this increment. CSP Admins and Cloud Infrastructure Admins read bindings via the private `VolumeAttachments` API, inheriting volume reads. Tenant visibility arrives with the future public surface. Fulfillment validates the authenticated identity's tenant against the volume record at every mutation, preventing cross-tenant operations regardless of credential strength. The binding inherits tenant and project from the volume_context. The publish context is opaque and credential-free. The operator reads backend credentials from the hub Secret. The hub holds one wide credential set per backend for all tenants.

## Scale

N/A: attach and detach run at VM lifecycle frequency. Each is a row write plus an indexed read. Driver polling and the reconciler and feedback loops add bounded per-binding load.

## Upgrade and Compatibility

Schema changes are additive. Deploy fulfillment-service and osac-operator before the driver. Until then publish returns `Unimplemented` and the attacher retries. The driver's direct vendor-proxy attach path is removed outright — clean cutover in one release, no transition flag.

Pre-cutover attachments have no binding rows. Their unpublish resolves to a missing binding and succeeds (Guard Rail 12). A vendor attachment can remain. The runbook stops VMs first or cleans orphans afterwards. No backfill.

## Deployment

The driver chart sets the csi-attacher timeout and drops the vendor endpoint map. The acceptance environment provides NVMe driver, `nvme-cli`, storage-network reachability, a preconfigured subsystem, view and VIP pool.

## Implementation

- New: the `VolumeAttachments` proto service, the `volume_attachments` tables with archived and active twins, a fulfillment reconciler that projects rows to CRs, the `VolumeAttachment` CRD with its attachment controller and feedback controller in the operator, and the event payload field.
- Changed: the driver controller calls the new service and polls instead of proxying, the driver chart values, and the OPA policy entries, which follow the `Volumes` rules. During CreateVolume, the driver stores `osac.tenant` and `osac.project` in the volumeContext. Kubernetes persists them on the PV and passes them back at publish time.

Binding schema and errors:

Service contract (GenericServer envelope, same as `Volumes`):

```protobuf
service VolumeAttachments {
  rpc Create(VolumeAttachmentsCreateRequest) returns (VolumeAttachmentsCreateResponse);   // publish
  rpc Delete(VolumeAttachmentsDeleteRequest) returns (VolumeAttachmentsDeleteResponse);   // unpublish
  rpc Get(VolumeAttachmentsGetRequest) returns (VolumeAttachmentsGetResponse);             // polling
  rpc List(VolumeAttachmentsListRequest) returns (VolumeAttachmentsListResponse);         // lookup, CEL filter
  rpc Update(VolumeAttachmentsUpdateRequest) returns (VolumeAttachmentsUpdateResponse);   // feedback status write
  rpc Signal(VolumeAttachmentsSignalRequest) returns (VolumeAttachmentsSignalResponse);   // feedback trigger
}
```

The driver derives the binding ID as `{volume-id}-{node-id}`. `Delete` and `Get` take this derived ID. `List` filters on volume, cluster and node ID. Fulfillment inherits the cluster from `volume.spec.cluster` and validates the node belongs to it. The driver reads tenant and project from the CSI `volume_context`, stored on the PV during CreateVolume. Fulfillment validates them against the volume record. `VolumeCapability` and error codes are OSAC platform types defined in the fulfillment proto. The driver maps them to CSI at its own boundary.

```protobuf
message VolumeAttachmentSpec {
  VolumeLocalReference volume = 1;          // required, immutable
  ClusterLocalReference cluster = 2;        // inherited from volume.spec.cluster
  string node_id = 3;                       // required, immutable, unique within the cluster
  VolumeCapability capability = 4;          // required, immutable
  bool readonly = 5;                        // required, immutable
}

message VolumeAttachmentStatus {
  VolumeAttachmentState state = 1;          // PENDING, ATTACHING, READY, DELETING, FAILED
  map<string, string> publish_context = 2;  // copied from the volume's vendor context
  string reason = 3;                        // structured failure reason
}
```

| Operation | Condition | Code |
|---|---|---|
| Create | unknown or foreign volume or node | `NotFound` |
| Create | foreign project | `PermissionDenied` |
| Create | volume not AVAILABLE | `FailedPrecondition` |
| Create | same binding, different capability or readonly | `AlreadyExists` |
| Create | single-writer volume bound elsewhere | `FailedPrecondition`, names the node |
| Delete | binding missing | `OK` |

The hub CR mirrors the binding:

```yaml
apiVersion: osac.openshift.io/v1alpha1
kind: VolumeAttachment
metadata:
  name: {volume-id}-{node-id}
  annotations:
    osac.openshift.io/tenant: {tenant}
    osac.openshift.io/owner-reference: {volume-id}
spec:
  volume: {id: vol-8f3a91c2}
  nodeId: worker-3
  volumeCapability: {accessMode: SINGLE_NODE_WRITER, accessType: block}
  readonly: false
status:
  state: ATTACHING
  reason: ""
```

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Vendor unreachable | The binding enters FAILED with a reason. | The operator retries. | Error and reason on the binding, in events, and in VM status. |
| Attacher timeout | The binding was accepted. | external-attacher retries. Create is idempotent. | Attach completes after the retry. |
| Volume deleted while binding is live | The delete is rejected. | Unpublish first. | `FailedPrecondition` naming the binding. |
| Fulfillment restarts mid-convergence | Binding rows persist. | The reconciler resumes. | Attach continues, no state lost. |
| Operator restarts mid-publish | The CR persists. Vendor publish is idempotent. | Re-reconcile converges. | Attach completes. |
| Node gone while binding is live | Unpublish proceeds. Target absence does not block it. | The binding is archived. | No binding remains. |

### Gotchas

- Two VolumeAttachments exist: the Kubernetes object on the workload cluster drives the driver, and the hub CR is the binding.
- File volumes (NFS) never attach. Their node plugin mounts from the volume context, so they create no bindings.
- One binding per (volume, node), shared by all workloads on that node. Kubernetes unpublishes only when the last consumer releases the volume.
- The reconciler deletes the binding CR only after the binding row is archived. The CR never leads the row.
- The CSI call stays open until the binding is terminal. external-attacher treats a timeout as "may be attached" and retries. Each retry resolves the existing binding.
- A pending publish is cancelled by Delete, per the CSI negation rule. No cancel API exists.
- VAST raw block supports RWX. The single-binding index is conditional on access mode, unlike the unconditional external-IP index.
- StorageClass parameters carrying tenant and project are unavailable at publish. The volume_context is the transport.
- The driver's current identity has cross-tenant Volume permissions — the same exposure as volume Create/Delete today. The binding inherits this limitation. OSAC-9179 closes it.
- The reverse query (volume → VMs) is a ComputeInstance concern, not a binding one.

## Validation Strategy

- **Unit** — TC-GRAIL-01 through 05 prove the locking, idempotency, retry, and recovery rails. OPA allow/deny, binding validation including project match, controller projections.
- **Contract** — CSI sanity suite with a fulfillment stub for publish and unpublish.
- **E2E** — One deployed VMaaS cluster with a real VAST block tier, both topologies: attach at VM start, read and write, detach on stop and delete, explicit delete cleanup, induced failure visibility, cross-tenant refusal, CSP-path regression. See [the test plan](testplan.md).

## Alternatives

- **Internal verb service.** Fulfillment has no verb-service pattern. The resource reuses the GenericServer machinery.
- **Publish state on the Volume CR.** Binding rows would need merge/split logic. Both existing attachment kinds use per-binding CRs.
- **Do nothing.** Attach stays invisible to Fulfillment and fails on remote clusters.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Multi-attach: several live bindings | OSAC-5888 | Needs a runtime attach operation. The model supports it. |
| Runtime attach/detach (hot-plug) | OSAC-5889 | Needs a trigger outside the VM lifecycle. |
| Bare-metal delivery | OSAC-4605 | The binding model extends to BMaaS. |
| Mutation permissions widen to volume-create | OSAC-5888 | Arrives with attaching existing disks to VMs/CLaaS. |

## Open questions

None.

---

## Provenance

Committed: commit @ design 0.19.0 - 65f7773, workspace design/OSAC-9178 @ 4703fed (dirty)

> Authoring phases not recorded this session (commit-time snapshot only).

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"commit_only","workflow":"design","workflow_version":"0.19.0","ai_workflows":"65f7773","source_repo":"4703fed (dirty)","source_repo_branch":"design/OSAC-9178","commits_behind_main":0,"commits_ahead_main":10,"main_ref":"main","phases":["commit","commit","commit","commit","commit","commit","commit","commit","commit","commit"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
