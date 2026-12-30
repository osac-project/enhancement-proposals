# Testplan — OSAC-8758

## Overview

- **Feature** — Optional boot-disk size minimum for VM images
- **Total test cases** — 51, counting each parameter row separately
- **Requirements covered** — 6 of 6
- **Interface changes covered** — 8 of 8

## Test Case Index

| ID | Scenario | IC | Priority |
|---|---|---|---|
| TC-FR1-01 | Register images with and without a minimum | IC-1 | high |
| TC-FR1-02 | Reject malformed minimums through REST | IC-1 | medium |
| TC-FR1-03 | Preserve the registered minimum on image updates | IC-1 | high |
| TC-FR1-04 | Register an image from a CLI manifest | IC-2 | high |
| TC-FR1-06 | Set or omit the minimum on the Create disk image page | IC-8 | high |
| TC-FR2-01 | Launch VMs with existing and newly registered images that omit the minimum | IC-5 | high |
| TC-FR3-01 | Check the size boundary on direct template launches | IC-5 | critical |
| TC-FR4-01 | Recheck catalog values and launch overrides | IC-5 | critical |
| TC-FR4-02 | Check the size inherited from a template | IC-5 | high |
| TC-FR5-01 | Check locked values and editable defaults on catalog Create | IC-3 | critical |
| TC-FR5-02 | Save items without a complete configured pair or minimum | IC-3 | medium |
| TC-FR5-03 | Compare changed and retained fields on catalog Update | IC-4 | critical |
| TC-FR5-04 | Check the merged pair on descriptive edits and unpublishing | IC-4 | high |
| TC-FR6-01 | Show both sizes in CLI launch errors | IC-6 | high |
| TC-FR6-02 | Show both sizes in the VM console alert | IC-7 | high |
| TC-FR6-03 | Register a minimum and show the VM launch rejection through the console | IC-5, IC-7, IC-8 | high |
| TC-FR6-04 | Reject undersized CLI launches and provision a VM at the exact minimum | IC-2, IC-5, IC-6 | high |

## Execution Matrix

| Behavior and cases | Tier and owner | Existing suite to extend | Execution and dependencies |
|---|---|---|---|
| Image metadata (FR-1, IC-1/2, TC-FR1-01 through 04) | Component integration · Fulfillment [DEV] | `fulfillment-service/it/it_disk_images_api_test.go` | Fulfillment command below. Real authenticated gRPC and REST, PostgreSQL and checkout CLI. An image reference fixture supplies the URI. Image import stays outside this test. |
| Console image creation (FR-1, IC-8, TC-FR1-06) | Unit · OSAC UI [UI] | `osac-ui/libs/ui-components/src/components/DiskImage/DiskImageForm.test.tsx` | From `osac-ui/`, run `pnpm --filter @osac/app-frontend run test DiskImageForm.test.tsx`. Vitest runs the real form in jsdom with a mock Connect transport to check validation and the Create payload. |
| VM Create and catalog Create/Update (FR-2/3/4/5, IC-3/4/5, TC-FR2-01, TC-FR3-01, TC-FR4-01/02, TC-FR5-01 through 03) | Component integration · Fulfillment [DEV] | `fulfillment-service/it/it_compute_instance_catalog_items_test.go` | Fulfillment command below. Real authenticated APIs, PostgreSQL and the Kind fixture environment. Use the suite's tenant, project, template, storage-tier and network fixtures. For the legacy image, use the existing read-only PostgreSQL access pattern in `it_service_accounts_fixtures_test.go` to verify the stored shape. Provider networking is disabled. AAP, KubeVirt execution and CSI stay outside the assertions. |
| Descriptive edits and unpublishing (FR-5, IC-4, TC-FR5-04) | Component integration · Fulfillment [DEV] | `fulfillment-service/internal/servers/private_compute_instance_catalog_items_server_test.go` | From `fulfillment-service/`, run `ginkgo run --timeout 10m internal/servers` with a container runtime. Use the existing test transaction and seed helpers and real PostgreSQL testcontainer. Exercise private Update in process with test attribution and tenancy, without deployed gRPC, proxy or providers. |
| CLI launch error (FR-6, IC-6, TC-FR6-01) | Component integration · Fulfillment [DEV] | `fulfillment-service/it/it_catalog_items_cli_test.go` | Fulfillment command below. Real checkout CLI, authenticated API and PostgreSQL. Existing VM launch fixtures provide the subnet and security group. Provider execution stays outside the assertions. |
| VM wizard launch error (FR-6, IC-7, TC-FR6-02) | Unit · OSAC UI [DEV] | `osac-ui/libs/ui-components/src/components/vm/CreateWizard/VmCreateWizard.test.tsx` | UI command below. Vitest renders the real React wizard in jsdom. A mock Connect transport supplies the Create error. This test covers alert rendering. The API test covers the real fulfillment response. |
| Console image creation and live VM rejection (FR-1/3/4/6, IC-5/7/8, TC-FR6-03) | E2E · VMaaS [QE] | `osac-ui/apps/e2e-tests/src/vmaas/create.vm.spec.ts`, existing `vm-flow` project | From `osac-ui/`, run `pnpm --filter @osac/playwright exec playwright test --project=vm-flow --reporter=line` in full flow mode. Use a reachable deployment with updated Fulfillment and UI, real Go proxy, Keycloak, PostgreSQL, and a compatible checkout CLI for API assertions and setup. Set up workspace dependencies, Chromium, provider-admin and tenant identities, and the documented project, template, network, storage tier and SSH-key fixtures. The rejection stops at admission. The browser harness runs on demand. CI execution is tracked by [OSAC-4847](https://redhat.atlassian.net/browse/OSAC-4847). |
| CLI image registration and VM launch (FR-1/3/4/6, IC-2/5/6, TC-FR6-04) | E2E · VMaaS [QE] | `tests/e2e/vmaas/sanity/test_compute_instance_disk_image.py` | From the repository root, run `uv run pytest -n 0 tests/e2e/vmaas/sanity/test_compute_instance_disk_image.py`. Point `OSAC_CLI_PATH` at the updated CLI. Use the deployed VMaaS fixture environment with real Fulfillment, PostgreSQL, operator, AAP, KubeVirt/CDI, public API auth, hub and VM-cluster access, a pullable image, and usable template, project, storage and network inputs. Rejected requests stop at Fulfillment admission. The accepted launch must produce a live VMI. |

From the repository root, provision disposable Kind infrastructure with `make -C osac-installer install-infra PLATFORM=kind PROFILE=dev NS=osac`. Set `KUBECONFIG` to that cluster. Run `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`. See [the fulfillment suite guide](https://github.com/osac-project/osac/blob/main/docs/testing/fulfillment-service.md).

From `osac-ui/`, install workspace dependencies with `pnpm install --frozen-lockfile`. Run `pnpm --filter @osac/app-frontend run test VmCreateWizard.test.tsx`. See [the UI suite guide](https://github.com/osac-project/osac/blob/main/docs/testing/osac-ui.md).

## Test Cases

### FR-1: Declare an optional minimum

##### Shared Preconditions

- Use an authorized image publisher and an otherwise valid registered-image payload with a distinct name for each Create.

#### TC-FR1-01: Register images with and without a minimum

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

##### Steps

1. Submit the image through public gRPC with the specified minimum field.
2. For success, read the image with `Get`. For failure, search by the requested name with `List`.

##### Expected Results

| Minimum in GiB | Expected result |
|---|---|
| Omitted | Create succeeds and the minimum is absent from Get. |
| 30 | Create succeeds and Get returns a minimum of 30 GiB. |
| 0 | `InvalidArgument` names `minimum_boot_volume_size_gib`. List is empty. |
| −1 | `InvalidArgument` names `minimum_boot_volume_size_gib`. List is empty. |

#### TC-FR1-02: Reject malformed minimums through REST

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | medium | automated |

##### Steps

1. POST the image as JSON to the public DiskImages collection with the supplied value.
2. List images filtered by the requested name.

##### Expected Results

| JSON value | Expected result |
|---|---|
| `30.5` | HTTP 400 identifies the minimum field. List is empty. |
| `2147483648` | HTTP 400 identifies the minimum field. List is empty. |

#### TC-FR1-03: Preserve the registered minimum on image updates

| Interface Change | Priority | Automation |
|---|---|---|
| IC-1 | high | automated |

##### Steps

1. Register the image with the starting value shown below.
2. Send the specified Update and read the image with `Get`.

##### Expected Results

| Starting minimum | Update | Expected result |
|---|---|---|
| 30 GiB | Select the minimum field and supply 40. | `InvalidArgument` names the minimum field. Get still returns 30 GiB. |
| 30 GiB | Select the minimum field and omit its value. | `InvalidArgument` names the minimum field. Get still returns 30 GiB. |
| Omitted | Select the minimum field and supply 30. | `InvalidArgument` names the minimum field. Get still shows the field absent. |
| 30 GiB | Change an image label without selecting the minimum. | Get shows the new label and 30 GiB. |
| 30 GiB | Supply 40 GiB in an Update with no mask. | `InvalidArgument` names the minimum field. Get still returns 30 GiB. |
| 30 GiB | Select the parent `spec` field and send an otherwise valid replacement spec with 40 GiB. | `InvalidArgument` names the minimum field. Get still returns 30 GiB. |

#### TC-FR1-04: Register an image from a CLI manifest

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2 | high | automated |

**Steps:** Run `osac create -f` with a public `DiskImage` manifest containing `spec.minimum_boot_volume_size_gib: 30`, then read it through public Get.

**Expected:** Get returns the registered image with a 30 GiB minimum.

<!-- Retired test case ID: TC-FR1-05 -->

#### TC-FR1-06: Set or omit the minimum on the Create disk image page

| Interface Change | Priority | Automation |
|---|---|---|
| IC-8 | high | automated |

##### Preconditions

- Render the real disk image form as a Cloud Provider Admin with Create permission. Supply valid values for all other fields and use a mock Connect Create handler that captures requests.

##### Steps

1. Enter the indicated minimum and click Create.
2. Check the public Create payload or the validation feedback. For the final case, have the mock service return `InvalidArgument` identifying `minimum_boot_volume_size_gib`.

##### Expected Results

| Minimum input | Expected result |
|---|---|
| Blank | Create succeeds and the request omits the minimum. |
| 30 | Create succeeds and the request includes `minimumBootVolumeSizeGib: 30`. |
| 0 | The size field shows an error. The form sends no Create request. |
| −1 | The size field shows an error. The form sends no Create request. |
| 30.5 | The size field shows an error. The form sends no Create request. |
| 2147483648 | The size field shows an error. The form sends no Create request. |
| 30, with server rejection | The form stays open and displays the returned minimum-size error beside the field. |

### FR-2: Keep existing images usable without changes

#### TC-FR2-01: Launch VMs with existing and newly registered images that omit the minimum

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | high | automated |

##### Preconditions

- Create a fixture image with the minimum absent and confirm its resource JSON has the pre-feature shape, with no minimum key. Leave that row in place. Use matching image properties, a valid template and a storage tier.

##### Steps

1. Register a second image with the minimum omitted. Read both images through public Get.
2. Launch a VM with a 20 GiB boot disk from each image and read both VMs through public Get.

##### Expected Results

- Both image responses omit the minimum. Both VMs persist with the selected image ID and a 20 GiB boot disk. Get still returns the original image version after the launch.

### FR-3: Reject undersized VMs before provisioning

#### TC-FR3-01: Check the size boundary on direct template launches

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

##### Preconditions

- Use a valid direct template and an image with a 30 GiB minimum. Give each VM a distinct name.

##### Steps

1. Submit a normal public Create with the given boot-disk size.
2. List by exact name in the caller's project.

##### Expected Results

| Boot disk | Expected result |
|---|---|
| 20 GiB | `InvalidArgument` returns the exact server text specified in FR-6 below. List is empty. |
| 30 GiB | Create returns a VM ID. List shows a 30 GiB boot disk. |
| 40 GiB | Create returns a VM ID. List shows a 40 GiB boot disk. |

### FR-4: Validate the effective catalog launch configuration

##### Shared Preconditions

- Use a published VM catalog item, an authorized tenant launcher and valid launch inputs outside the image and size under test. Use an image with a 30 GiB minimum and an alternate image with a 50 GiB minimum.

#### TC-FR4-01: Recheck catalog values and launch overrides

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | critical | automated |

##### Additional Preconditions

- Set editable defaults to the 30 GiB minimum image and a 40 GiB boot disk.

##### Steps

1. Launch a VM from this catalog item using the given overrides.
2. List by the VM name and check the stored image and disk size for accepted requests.

##### Expected Results

| Image override | Size override | Expected result |
|---|---|---|
| Omitted | Omitted | List returns the default image and a 40 GiB boot disk. |
| Omitted | 20 GiB | `InvalidArgument` gives 30 GiB required and 20 GiB actual. List is empty. |
| 50 GiB minimum image | Omitted | `InvalidArgument` gives 50 GiB required and 40 GiB actual. List is empty. |
| 50 GiB minimum image | 50 GiB | List returns the override image and a 50 GiB boot disk. |

#### TC-FR4-02: Check the size inherited from a template

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5 | high | automated |

##### Additional Preconditions

- Lock the 30 GiB minimum image in the catalog item. Leave the size editable without a default and set the template's boot disk to 20 GiB.

##### Steps

1. Save and publish the catalog item. Confirm Create returns its ID.
2. Launch without a size override and list VMs by the requested name.

##### Expected Results

- VM Create returns `InvalidArgument` with 30 GiB required and 20 GiB actual. List is empty.

### FR-5: Reject undersized pairs on catalog save

##### Shared Preconditions

- Use a tenant admin with catalog write permission, a valid template, an image with a 30 GiB minimum, an image with a 50 GiB minimum and an image with the minimum absent. Give each item a distinct name.

#### TC-FR5-01: Check locked values and editable defaults on catalog Create

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | critical | automated |

##### Steps

1. Send Create with the 30 GiB minimum image and the indicated catalog policies.
2. List by the item's exact name.

##### Expected Results

| Image policy | Size policy | Expected result |
|---|---|---|
| Locked | Locked at 20 GiB | Rejected. |
| Locked | Editable with a 20 GiB default | Rejected. |
| Editable with a default | Locked at 20 GiB | Rejected. |
| Editable with a default | Editable with a 20 GiB default | Rejected. |
| Locked | Locked at 30 GiB | List returns one item with a locked 30 GiB disk. |
| Editable with a default | Editable with a 40 GiB default | List returns one item with a 40 GiB disk default. |

Each rejected request returns `InvalidArgument`. Its message identifies the catalog boot disk, gives 20 GiB and 30 GiB, and says to increase the size or choose a compatible image. List returns no item.

#### TC-FR5-02: Save items without a complete configured pair or minimum

| Interface Change | Priority | Automation |
|---|---|---|
| IC-3 | medium | automated |

##### Steps

1. Send Create with the indicated policies.
2. Get the returned item.

##### Expected Results

| Image policy | Size policy | Expected result |
|---|---|---|
| Locked 30 GiB minimum image | Editable with no default | Get shows the image policy and an editable size without a default. |
| Editable with no default | Locked at 20 GiB | Get shows an editable image without a default and the locked 20 GiB size. |
| Locked image with no minimum | Locked at 20 GiB | Get shows both configured values. |

#### TC-FR5-03: Compare changed and retained fields on catalog Update

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | critical | automated |

##### Additional Preconditions

- Save an item with the 30 GiB minimum image and a 40 GiB editable size default. Read its initial state through Get.

##### Steps

1. Update `title` and either `fields.boot_disk.size_gib` or `fields.disk_image` in one request. Leave the other policy outside the mask.
2. Get the item after Update.

##### Expected Results

| Updated policy | Expected result |
|---|---|
| Size to a 20 GiB editable default | `InvalidArgument` gives 20 GiB actual and 30 GiB required with the catalog correction. Get returns the original title and policies. |
| Image to the 50 GiB minimum image | `InvalidArgument` gives 40 GiB actual and 50 GiB required with the catalog correction. Get returns the original title and policies. |
| Size to a 30 GiB editable default | Get returns the new title, the same image and a 30 GiB size default. |
| Size to editable without a default | Get returns the new title and same image. The size policy has no default. |

#### TC-FR5-04: Check the merged pair on descriptive edits and unpublishing

| Interface Change | Priority | Automation |
|---|---|---|
| IC-4 | high | automated |

##### Preconditions

- Use the private server's test PostgreSQL database and transaction fixtures. Seed each catalog item with `published: true`, both policies configured, and a resolvable image with a 30 GiB minimum. Seed the 20 GiB item directly to represent already-stored incompatible data. For the 30 GiB item, use an obsolete image that the owner can still resolve.

##### Steps

1. Get each item and confirm it is published.
2. Send a title-only Update and Get the item in a readable transaction. Confirm it is still published.
3. Send a separate Update with `published: false` and Get the item again in a readable transaction.

##### Expected Results

| Stored pair | Expected result |
|---|---|
| 20 GiB with available image | Both updates return `InvalidArgument` with 20 GiB actual, 30 GiB required and the catalog correction. Get confirms the item remains published and retains its original title and policies. |
| 30 GiB with obsolete image | Both updates succeed. The title changes while the item is still published. After the unpublish Update, Get confirms publication changed from true to false and the image and size policies are intact. |

### FR-6: Show the VM boot-volume mismatch

The expected server text is “This disk image requires at least 30 GiB. The boot volume is set to 20 GiB.”

#### TC-FR6-01: Show both sizes in CLI launch errors

| Interface Change | Priority | Automation |
|---|---|---|
| IC-6 | high | automated |

##### Preconditions

- Use an image with a 30 GiB minimum and a tenant user with VM Create permission.

##### Steps

1. Run `osac create computeinstance --boot-disk-size 20` with the indicated source flag and its ID. Use a published item with an editable size for catalog launch.

##### Expected Results

| CLI source | Expected result |
|---|---|
| `--template` | Command exits nonzero. Its error includes the expected server text with the CLI's normal error prefix. |
| `--catalog-item` | Command exits nonzero. Its error includes the same server text with the CLI's normal error prefix. |

#### TC-FR6-02: Show both sizes in the VM console alert

| Interface Change | Priority | Automation |
|---|---|---|
| IC-7 | high | automated |

##### Preconditions

- Use a published catalog fixture with an editable 40 GiB size default. Configure the mock Connect Create handler to return `Code.InvalidArgument` with the expected server text.

##### Steps

1. Open the VM wizard as a test tenant user and select the catalog item.
2. Enter a name and override the boot-disk size to 20 GiB.
3. Submit from the review step.

##### Expected Results

- The wizard stays on the review step and the alert body matches the expected server text.

#### TC-FR6-03: Register a minimum and show the VM launch rejection through the console

| Interface Change | Priority | Automation |
|---|---|---|
| IC-5, IC-7, IC-8 | high | automated |

##### Preconditions

- Use a deployed VMaaS environment with separately authorized provider-admin and tenant identities. Prepare an otherwise-valid image reference and VM template, project, storage tier, network and SSH-key fixtures.

##### Steps

1. As the provider admin, open Infrastructure → Disk images → Create. Register a run-owned image with a 30 GiB minimum. Read back the new image with public Get and publish a run-owned VM catalog item using the image and an editable 40 GiB boot-volume default.
2. Sign in to the live console with the tenant identity. Open the published item and override the size to 20 GiB. Submit from the review step with a run-specific VM name.
3. List by the requested name in the caller's project after the response. Clean up the fixture catalog item and image by their recorded IDs in dependency order.

##### Expected Results

- The saved image has a 30 GiB minimum in public Get. The real VM Create response appears as the exact expected server text in the wizard alert. The wizard stays on the review step and List returns no VM record.

#### TC-FR6-04: Reject undersized CLI launches and provision a VM at the exact minimum

| Interface Change | Priority | Automation |
|---|---|---|
| IC-2, IC-5, IC-6 | high | automated |

##### Preconditions

- Use the deployed VMaaS sanity environment and an authorized tenant identity. Register a run-owned, importable image with `spec.minimum_boot_volume_size_gib: 30` via `osac create -f`. Confirm public Get returns the 30 GiB minimum. Publish a run-owned VM catalog item using this image and an editable 40 GiB boot-volume default. Use a valid template, project, storage tier and network fixtures.

##### Steps

1. Run both CLI launch forms with distinct names and `--boot-disk-size 20`. Supply the image explicitly on the template launch and use the catalog image on the catalog launch.
2. After each rejection, List by the exact name in the caller's project through the public API.
3. Retry the catalog launch with a fresh name and `--boot-disk-size 30`. Use the returned instance ID to Get the saved spec and observe the hub ComputeInstance through the existing waits in `tests/e2e/core/helpers.py`. Check for the actual VMI on the VM cluster. After the assertions, delete the created VM and wait for its removal, then clean up the catalog item and image by their recorded IDs.

##### Expected Results

| CLI launch | Expected result |
|---|---|
| Direct template, 20 GiB | Command exits nonzero. The usual CLI prefix is followed by “This disk image requires at least 30 GiB. The boot volume is set to 20 GiB.” A successful List returns no matching record. |
| Catalog override, 20 GiB | Command exits nonzero with the same message. A successful List returns no matching record. |
| Catalog override, 30 GiB | CLI returns a VM ID. Public Get returns the registered image and a 30 GiB boot volume. The hub CR appears within 30 observations at 2-second intervals, becomes Provisioned within 120 observations at 5-second intervals, and reaches Running within 90 observations at 10-second intervals. A live KubeVirt VMI belongs to the instance. |

## Gaps

### Requirement Coverage Gaps

All PRD requirements have planned cases. FR-2 uses the legacy stored image format in the current service. A rolling binary upgrade is outside this test.

### Interface Change Coverage Gaps

All interface changes have planned cases in existing suites. The new cases and their fixtures are pending implementation and execution.

## Summary

| Metric | Count |
|---|---|
| Total test cases | 51 |
| Critical | 17 |
| High | 29 |
| Medium | 5 |
| Low | 0 |
| Automated | 51 |
| Manual | 0 |
| Requirements with test cases | 6 / 6 |
| Interface changes with test cases | 8 / 8 |
