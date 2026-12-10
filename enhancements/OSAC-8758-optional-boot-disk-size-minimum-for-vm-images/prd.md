---
title: image-management
authors:
  - yblum@redhat.com
creation-date: 2026-12-07
last-updated: 2026-12-09
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-8758
see-also:
  - "/enhancements/vmaas"
replaces:
  - N/A
superseded-by:
  - N/A
---

# Optional boot-disk size minimum for VM images

## Problem Statement

OSAC can accept a `ComputeInstance` creation request with a boot disk smaller than the selected `DiskImage` requires. The request can then fail during image import, after provisioning has already started. OSAC should catch that size mismatch when the instance is created.

A `ComputeInstanceCatalogItem` is one way an undersized configuration can reach instance creation: the item can pair an image with a boot disk that is too small for it. Validating that pair when the catalog item is saved prevents it from being passed on to a new instance, but it does not replace the check at instance creation.

## In Scope

- Add an optional minimum boot-disk size to `DiskImage`. Express it in GiB, matching the [existing volume size unit](https://github.com/osac-project/osac/blob/main/proto/private/osac/private/v1/volume_type.proto).
- Apply the minimum to VM catalog items. The [catalog field policies](https://github.com/osac-project/osac/blob/main/fulfillment-service/docs/CATALOG_ITEMS.md) allow fields to be locked or editable with defaults.
- Apply the minimum at VM creation using the effective image and boot-volume size.

## Out of Scope

- Bare Metal as a Service (BMaaS) enforcement.
- Migration or backfill for existing `DiskImage` resources.

## User Stories

### Cloud Provider Admin

**FR-1 — Declare an optional minimum.** As a Cloud Provider Admin with permission to publish a disk image, I can register a `DiskImage` with or without a minimum boot-volume size. When I supply a minimum, it must be a positive whole number of GiB, matching the existing Volume size convention. OSAC accepts omission without assigning a default and rejects an explicit zero, negative, or otherwise invalid value with a size-specific error.

The minimum stays fixed for the life of the image. An image registered without a minimum keeps it unset. [User]

**FR-2 — Keep existing images usable without changes.** As an admin responsible for published images, I can upgrade without updating or backfilling images that have no minimum. Those images continue to be usable under the same rules as newly published images with no minimum.

**FR-3 — Reject undersized VMs at creation when a minimum is set.** As a Cloud Infrastructure Admin, I want OSAC to reject a VM request on the server before creating the VM instance record or starting provisioning if its effective boot volume is below the selected image’s declared minimum. A request at or above the minimum passes this check. If no minimum is set, OSAC skips this check; all other creation requirements still apply.

### Tenant Admin

**FR-4 — Validate the effective VM configuration from a catalog item.** As a Tenant Admin who manages catalog items, I want VM creation to compare the resolved image’s declared minimum with the effective boot-volume size. OSAC checks the actual combination after applying defaults and any permitted overrides, not just the values originally saved on the catalog item.

**FR-5 — Reject an undersized configuration when saving a VM catalog item.** As a Tenant Admin who manages catalog items, I want OSAC to reject a `ComputeInstanceCatalogItem` Create or Update if the resulting item sets both a `DiskImage` and a boot-disk size below that image’s declared minimum. Locked values and editable defaults both count as configured values: allowing a user to override one or both at VM creation does not make an undersized saved pair valid. An editable field with no default does not supply a value. On a partial update, compare the changed value against the other value retained on the item. If either value is not configured on the item, or the configured image has no minimum, this check does not block the save; existing rules still apply, and OSAC checks the effective pair at VM creation.

The catalog save error identifies the configured boot-disk size and the image minimum in GiB, and tells the admin to increase the configured size or choose a compatible image. A rejected create saves no item, and a rejected update leaves the existing item unchanged. See the [catalog field policy reference](https://raw.githubusercontent.com/osac-project/osac/main/fulfillment-service/docs/CATALOG_ITEMS.md) for locked values, editable defaults, and overrides.

### Tenant User

**FR-6 — Show the VM boot-volume size mismatch.** As a Tenant User with permission to create a VM, I want the error for an undersized boot volume to state only the disk image’s minimum required size and the actual boot-volume size set for the request, both in GiB. The error does not infer which fields are editable or suggest corrective actions. The same two sizes are shown on supported console and CLI VM creation paths.

> Illustrative message: “This disk image requires at least 30 GiB. The boot volume is set to 20 GiB.”

---

## Provenance

Authored: revise @ prd 0.13.0 - 88d2544, workspace main @ a0d2ed385

> This document's phase history does not include an initial /draft — structure was not verified against the template from origin.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.13.0","ai_workflows":"88d2544","source_repo":"a0d2ed385","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["revise"],"authoring_modes":["skill"],"context_changed":false,"origin_untracked":true} -->
