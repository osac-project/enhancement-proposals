---
title: optional-boot-disk-size-minimum-for-vm-images
authors:
  - yblum@redhat.com
creation-date: 2026-12-08
last-updated: 2026-12-30
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8758
prd: "prd.md"
see-also:
  - "/enhancements/vmaas"
---

# Optional boot-disk size minimum for VM images

`DiskImageSpec` gains an optional minimum boot-volume size in GiB. Fulfillment checks the configured image and boot disk on the catalog item it is about to save. On VM creation, fulfillment checks the resolved image and effective boot volume after applying catalog policies and template defaults, before it stores the instance.

Cloud Provider Admins with image Create permission can set the minimum when registering a disk image from the console or a CLI manifest. A blank console field leaves the minimum unset.

## High-Level Design

On catalog save, fulfillment reads the image and boot-disk size from the full candidate, including retained values on Update. For each field, a locked value or an editable default supplies the configured value. An editable field without a default leaves the field unconfigured. Fulfillment resolves the configured image in the catalog item's scope.

On launch, fulfillment uses the image it already resolves and compares its minimum with `spec.boot_disk.size_gib`. The same check runs for launches from a catalog item and directly from a template.

### Definitions

- **Effective boot volume** — The boot volume in the VM specification after fulfillment applies request values, catalog policies and template defaults.

### Guard Rails

1. A set image minimum must be a positive whole number of GiB.
2. The catalog size check requires both configured values and a declared image minimum.
3. The VM size check uses the final image and boot-volume size, and accepts sizes at or above the minimum.
4. Fulfillment rejects an undersized candidate before it creates or changes a stored record.
5. Fulfillment checks the minimum after resolving a caller-visible image under the existing tenant and project rules.

## API and Access Changes

| Interface | Change | Permissions |
|---|---|---|
| IC-1 · `DiskImageSpec` (FR-1, FR-2) | Add `optional int32 minimum_boot_volume_size_gib` to the public and private APIs. It is immutable after Create. Responses preserve its presence. | Existing image write and read permissions for its scope. |
| IC-2 · `osac create -f` with a `DiskImage` (FR-1) | The manifest may include the new spec field. | Existing image Create permission. |
| IC-3 · `ComputeInstanceCatalogItems.Create` (FR-5) | Reject an undersized pair with `InvalidArgument`. | Existing catalog Create permission for the scope. |
| IC-4 · `ComputeInstanceCatalogItems.Update` (FR-5) | Apply the same rule to the merged item. | Existing catalog Update permission for the item. |
| IC-5 · `ComputeInstances.Create` (FR-2, FR-3, FR-4, FR-6) | Reject an undersized effective boot volume with `InvalidArgument`. | Existing VM Create permission in the project. |
| IC-6 · `osac create computeinstance` (FR-6) | Show the server's mismatch message through the existing error path. | Same as IC-5. |
| IC-7 · Web console VM launch (FR-6) | Show the same message in the existing wizard alert. | Same as IC-5. |
| IC-8 · Web console Create disk image (FR-1) | Add an optional minimum boot-volume size field in GiB. Accept positive whole numbers within the API range. Leaving it blank omits the field from Create. | Existing image Create permission for the selected scope. |

## Observability

N/A — Existing RPC metrics record rejected requests.

## Security

The current image, catalog and VM permissions apply. The mismatch response exposes two sizes from the authorized request and image.

## Scale

VM creation reuses its existing image read. Catalog saves do at most one image lookup for the size check and reuse the result during policy validation.

## Upgrade and Compatibility

Fulfillment stores the field in existing `DiskImage` resource JSON. Old rows read with the minimum absent, so they need no backfill.

## Deployment

Finish rolling out fulfillment before registering images with a minimum. Old server replicas skip the check and may drop the field when rewriting an image. Use an updated CLI when supplying the field in a manifest.

## Implementation

- Add a positive-value Buf validation rule to the optional field in the private proto. Generate the public proto and Go bindings with `make generate` from `proto/`.
- On image Update, keep the stored value or absence. Return `InvalidArgument` for attempts to add, change, or clear the minimum. An update mask that selects the field without supplying a value requests a clear.
- Put the size checks in the VM catalog candidate hook and VM Create preparation hook.
- In the console's `DiskImageForm`, validate the optional size and include `spec.minimumBootVolumeSizeGib` in the existing public Create request only when it is supplied. The pinned UI bindings already expose the field. The form explains that the minimum is fixed at creation.

### Failure Handling and Recovery

| Failure | What happens | Recovery | What the user sees |
|---|---|---|---|
| Invalid image minimum | Image registration fails. | Supply a positive integer or omit the field. | `InvalidArgument` identifies `minimum_boot_volume_size_gib`. |
| Invalid image minimum entered in the console | The form stays open and identifies the size field. Fulfillment validates any request it receives. | Supply a positive whole number within the supported range, or leave the field blank. | Inline feedback next to the minimum boot-volume size field. |
| Undersized catalog boot disk | The create or edit fails. | Increase the saved size or select a compatible image. | “The catalog boot disk is set to 20 GiB. The image requires at least 30 GiB. Increase the size or choose a compatible image.” |
| Undersized effective VM boot volume | Creation stops before provisioning. | Submit a valid image and boot-volume pair. | “This disk image requires at least 30 GiB. The boot volume is set to 20 GiB.” |

### Gotchas

- Catalog dependency checks can skip descriptive edits and unpublishing. Keep the size check outside that shortcut, while retaining the existing lifecycle rules for those edits.
- Preserve field presence when reading policies and image metadata. In particular, an explicit zero must reach validation as a supplied value.

## Validation Strategy

- **Component integration** — Use deployed fulfillment to test image metadata, VM catalog saves and VM launch validation. Check the VM error text through the API and CLI.
- **Unit** — Verify the image create form's optional input, Create payload, and validation feedback. Verify that the VM wizard displays the server message from a mocked Connect error.
- **E2E** — Register the minimum through the live console, read it back through the public API, and verify rejection of an undersized VM in the console. The deployed CLI scenario verifies rejection and successful provisioning at the minimum. See [the test plan](testplan.md).

## Alternatives

- **Check at VM creation alone.** This allows a catalog item to save an undersized pair.
- **Allow edits to the registered minimum.** Raising it can invalidate pairs already saved in catalogs that reference the image.

## Tech debt management

None.

## Open questions

None.

---

## Provenance

Authored: draft @ design 0.17.0 - 49da173, workspace main @ a0d2ed385
Final: revise [manual] @ design 0.19.0 - 65f7773, workspace main @ c9a908eb8

> Context changed between draft and revise.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.19.0","ai_workflows":"65f7773","source_repo":"c9a908eb8","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
