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

This design adds volume attachment management to Fulfillment. A new `VolumeAttachments` resource in the private API makes Create the publish operation and Delete the unpublish operation. Fulfillment persists each attachment as a binding row and projects it to a hub custom resource. The osac-operator converges each binding by calling the vendor CSI controller. The OSAC CSI driver calls this resource instead of the vendor controller directly, and its direct-proxy attach code is removed. The driver is the only caller in this increment. The first validated backend is VAST block on VMaaS workload clusters.

## High-Level Design

kubevirt starts a VM by scheduling its launcher pod. Kubernetes creates a VolumeAttachment object for that node. external-attacher calls the driver's `ControllerPublishVolume`. The driver calls `VolumeAttachments.Create`, then polls `VolumeAttachments.Get` until the binding reaches a terminal state.

Fulfillment validates the request and writes the binding row in PENDING state. Its reconciler projects the row to a hub `VolumeAttachment` CR. The operator's new attachment controller moves the binding to ATTACHING, reads the storage backend credentials and calls the vendor `ControllerPublishVolume`. The operator's feedback controller watches the CR status and writes the result back through the `VolumeAttachments` service, updating the binding row. The driver's poll reads the terminal state and returns the publish context, which the binding carries from the volume's vendor context. Unpublish runs the same flow, driven by `VolumeAttachments.Delete`.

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

The diagram shows the main attach flow. The driver waits in the polling step, so everything before it completes in milliseconds.

The sequence below numbers each call in the attach flow, grouped by where each participant runs. The driver returns at step 5, before the vendor attach converges at step 13.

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
    DRV-->>ATT: 5. OK, attach converging
    REC->>CR: 6. project binding row
    OP->>CR: 7. move to ATTACHING
    OP->>VEN: 8. vendor publish (backend creds)
    VEN-->>OP: 9. attached
    OP->>CR: 10. status READY, publish context
    FB->>API: 11. Update, Signal
    DRV->>API: 12. Get, poll
    API-->>DRV: 13. READY, publish context
    DRV-->>ATT: 14. publish context returned
```

The detach flow mirrors attach, driven by `VolumeAttachments.Delete`.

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
    DRV-->>ATT: 5. OK, unpublish converging
    REC->>CR: 6. project binding row
    OP->>VEN: 7. vendor unpublish (backend creds)
    VEN-->>OP: 8. detached
    OP->>CR: 9. status complete
    FB->>API: 10. Update, Signal, binding archived
    REC->>CR: 11. delete the CR
    DRV->>API: 12. Get, poll
    API-->>DRV: 13. binding archived
    DRV-->>ATT: 14. done, node unstage follows
```

The binding state machine is PENDING → ATTACHING → READY → DELETING, mirroring the volume lifecycle. PENDING means the control plane has not started the work. ATTACHING and DELETING mean the operator is working on it. FAILED is a retryable state that re-enters the in-progress state. The volume record keeps its provisioning-only state machine and stores no attachment data. This replaces the publish-on-Volume-CR workflow of the storage control plane design (see see-also), following the `ExternalIPAttachment` pattern instead.

The driver runs on the hub or on a remote workload cluster, and the flow is identical in both. Nothing in the design co-locates the driver, Fulfillment and the vendor controller. CLaaS workloads use the same resource on the same path, because both services share the OSAC CSI driver.

### Definitions

- **Binding** — One row in `volume_attachments` and one hub CR recording one volume attached to one node.
- **Publish** — `VolumeAttachments.Create`: making a volume available to a node.
- **Unpublish** — `VolumeAttachments.Delete`: the reverse operation.
- **CLaaS** — Cluster as a Service.
- **CSP-managed tenant** — Tenant whose disks the VMaaS controller registers. These disks bypass the OSAC CSI driver.

### Guard Rails

1. A single-writer volume has at most one live binding. A partial unique index on the binding table enforces it, keyed by the volume's access mode.
2. Create is idempotent. A repeated Create for the same volume and node returns the current binding state.
3. The volume record stores no attachment state. Attachment queries read the binding table.
4. A volume with live bindings cannot be deleted. The guard rejects the delete with `FailedPrecondition`.
5. Binding operations validate tenant and project. The caller's project must match the volume's project.
6. Create and Delete return after the row write. Binding rows survive fulfillment restarts, and the operator re-reconciles.
7. Unpublish never deletes the vendor volume. Only the volume deletion flow removes backing storage.
8. A binding in FAILED state is retried with exponential backoff.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · `osac.private.v1.VolumeAttachments` service (List, Get, Create, Delete, Signal) | Added. Create is publish, Delete is unpublish. Get serves polling and returns the publish context once READY. List serves lookup. Error codes mirror the CSI publish contract. | Reads (Get, List) for anyone who can read the volume. Create and Delete are restricted to the CSI driver in this increment. |
| IC-2 · `VolumeAttachment` CRD `osac.openshift.io/v1alpha1` | Added. One CR per binding in the volume CR namespace, with the tenant annotation. | The operator reconciles it. No other writer exists. |
| IC-3 · Event payload `volume_attachment` field | Added. Binding state transitions emit events. | Existing event consumers. |
| IC-4 · osac-csi-driver `ControllerPublishVolume` / `ControllerUnpublishVolume` | Changed. They call the new service and poll `Get` until READY or FAILED. The vendor proxy code and its endpoint map are removed. | Unchanged. |
| IC-5 · csi-attacher `--timeout` in the driver chart | Changed. An explicit value sized for the Fulfillment round trip replaces the 15s default. | Set by the deployer. |
| IC-6 · `Volumes.Delete` | Changed. Rejects a volume with live bindings. | Existing volume delete permission. |

## Observability

Binding state transitions emit events through the new payload field. FAILED carries a structured reason, visible through `VolumeAttachments.Get` and `osac get volumeattachments --watch`. Logging matches the volume lifecycle level and stream. Existing sidecar metrics count publish and unpublish calls.

## Security

Requests validate the volume and node IDs, the capability, and the volume state. Reads inherit volume reads, and mutations are restricted to the CSI driver in this increment, so no new access surface appears. Any authorized caller gets the same behavior, so future consumers reuse this service unchanged. Tenant and project come from the caller identity, never from request fields. The publish context is opaque and carries no credentials. The operator reads the backend credentials from the hub Secret, as the volume controller does today. The hub holds one wide credential set per backend and serves all tenants.

## Scale

N/A: attach and detach run at VM lifecycle frequency. Each operation is a row write plus an indexed primary-key read.

## Upgrade and Compatibility

The schema changes are additive: three new tables, one CRD, one event payload field. Deploy fulfillment-service before the driver. Until then publish returns `Unimplemented`, and external-attacher retries. The driver's direct vendor-proxy attach path is removed outright — clean cutover in one release, no transition flag.

## Deployment

The driver chart sets the csi-attacher timeout and drops the vendor endpoint map. The acceptance environment provides the VAST prerequisites: NVMe driver and `nvme-cli` on every workload node, storage network reachability, a preconfigured subsystem, view and VIP pool.

## Implementation

- New: the `VolumeAttachments` proto service, the `volume_attachments` tables with archived and active twins, a fulfillment reconciler that projects rows to CRs, the `VolumeAttachment` CRD with its attachment controller and feedback controller in the operator, and the event payload field.
- Changed: the driver controller calls the new service and polls instead of proxying, the driver chart values, and the OPA policy entries for the new service, which follow the `Volumes` rules.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Vendor controller unreachable | The binding enters FAILED with a reason. | The operator retries with backoff. | The error state and reason on the binding, in events, and in the VM storage status. |
| Driver call times out at external-attacher | The binding was accepted before the timeout. | external-attacher retries. Create is idempotent. | The attach completes after the retry. |
| Volume deleted while a binding is live | The delete is rejected. | Unpublish first. | `FailedPrecondition` naming the binding. |
| Fulfillment restarts mid-convergence | Binding rows persist. | The reconciler resumes. | The attach continues with no state lost. |
| Operator restarts mid-publish | The CR persists and the vendor publish is idempotent. | Re-reconcile converges. | The attach completes. |
| The node is gone while a binding is live | Unpublish proceeds. Target absence does not block it. | The binding is archived. | No binding remains for the node. |

### Gotchas

- Two VolumeAttachments exist. The Kubernetes object on the workload cluster drives the driver. The hub CR is the binding. The design never confuses them.
- File volumes (NFS) never attach. Their node plugin mounts from the volume context, so they create no bindings.
- The reconciler deletes the binding CR only after the binding row is archived. The CR never leads the row.
- external-attacher treats a publish timeout as "may be attached" and retries forever. The driver must accept fast and converge by polling.
- A pending publish is cancelled by Delete, following the CSI negation rule. No cancel API exists.
- VAST raw block supports RWX. The single-binding index is conditional on access mode, unlike the unconditional external-IP index.
- The driver runs on its current identity. Least-privilege credentials are a separate track (OSAC-9179) and not a dependency here.

## Validation Strategy

- **Unit** — OPA allow and deny for attachment operations, binding validation including project match and the access-mode constraint, and reconciler and controller projections.
- **Contract** — The CSI sanity suite gains a fulfillment stub for publish and unpublish.
- **E2E** — On one deployed VMaaS workload cluster with a real VAST block tier, in both topologies: attach at VM start, read and write, detach on stop and delete, explicit delete cleanup, induced failure visibility, cross-tenant refusal, CSP-path regression. See [the test plan](testplan.md).

## Alternatives

- **Internal StorageControlPlane verb service.** Fulfillment has no verb-service pattern. The resource reuses the GenericServer machinery and the driver's existing create dance.
- **Publish state on the Volume CR.** Binding rows would need merge and split logic in the reconciler. Both existing attachment kinds use per-binding CRs.
- **Do nothing (keep the direct vendor proxy).** Attach stays invisible to Fulfillment and fails on remote workload clusters.

## Tech debt management

| Deferred item | Jira | Reason |
|---|---|---|
| Multi-attach: several live bindings on one volume | OSAC-5888 | Needs a runtime attach operation. The binding model already supports it. |
| Runtime attach and detach (hot-plug) | OSAC-5889 | Needs a trigger outside the VM lifecycle. |
| Bare-metal attachment delivery | OSAC-4605 | The binding model extends to BMaaS workloads. |
| Tenant-facing attachment API, CLI and UI | to be filed | No tenant-facing surface ships in this increment. The CSI driver is the only caller. |
| Mutation permissions widen to volume-create permissions | OSAC-5888 | Arrives with attaching existing disks to VMs or CLaaS workloads. |
| Force detach for the public API | to be filed | The CSI unpublish reason field is the extension point. |

## Open questions

None.

---

## Provenance

Committed: commit @ design 0.19.0 - 65f7773, workspace design/OSAC-9178 @ e1706ee (2 behind origin/main)

> Authoring phases not recorded this session (commit-time snapshot only).

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"commit_only","workflow":"design","workflow_version":"0.19.0","ai_workflows":"65f7773","source_repo":"e1706ee","source_repo_branch":"design/OSAC-9178","commits_behind_main":2,"commits_ahead_main":16,"main_ref":"main","phases":["commit"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":false} -->
