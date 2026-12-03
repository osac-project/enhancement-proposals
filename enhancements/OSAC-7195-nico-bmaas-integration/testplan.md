# Testplan — OSAC-7895

## Overview

- Feature: [OSAC-7195 — NICo Backend Integration for BMaaS](https://redhat.atlassian.net/browse/OSAC-7195).
- Design: [design.md](design.md).
- Total test cases: 14 across 12 TC IDs; TC-NETWORKING-02 has three parameter rows.
- Requirements covered: 6 of 6 PRD user stories, plus disabled networking, installer setup, and user direction on direct BMF inventory and management.
- Interface changes covered: 8 of 8.
- Status: planned coverage; no implementation or provider test execution is claimed.

The published PRD has no FR/NFR numbering. Cases use local scenario names and
cite the PRD's actual sections. Documentation is checked by review, not a
behavioral test. Component cases belong to [DEV]; deployed user journeys belong
to [QE]. The coverage matrix assigns each boundary without requiring duplicate
end-to-end tests.

## Design references

| ID | Design section |
|----|----------------|
| IC-2 | BareMetalInstanceType selector (§4.1.2) |
| IC-3 | DiskImage source (§4.3) |
| IC-4 | BareMetalInstance lifecycle (§4.1) and Flat VPC lookup (§4.1.1) |
| IC-5 | Installer values (§4.2) and Enclave schema delivery (§7) |
| IC-6 | Provisioning request (§4.3) |
| IC-8 | BMF power operations (§4.1) |
| IC-9 | BMF inventory client (§4.1) |
| IC-10 | NICo Operating System lifecycle (§4.1.3) |

## Test Case Index

| ID | Scenario | IC | Priority |
|----|----------|----|----------|
| TC-SETUP-01 | Configure shared NICo API access and Machine pool | IC-5 | high |
| TC-SETUP-02 | Configure NICo through the Enclave Wizard | IC-5 | high |
| TC-HARDWARE-01 | Selected OSAC type determines eligible NICo hardware | IC-2, IC-9 | critical |
| TC-IMAGE-01 | Selected DiskImage determines the installed OS | IC-3, IC-6, IC-9, IC-10 | critical |
| TC-LIFECYCLE-01 | Create from a catalog offering and release the host | IC-4, IC-6, IC-9 | critical |
| TC-PROGRESS-01 | Observe provisioning progress and its outcome | IC-4, IC-6, IC-9 | high |
| TC-ISOLATION-01 | Enforce OSAC isolation within the shared NICo tenant | IC-4, IC-6, IC-8, IC-9, IC-10 | critical |
| TC-OWNERSHIP-01 | Resume work without duplicating or redirecting an allocation | IC-4, IC-6, IC-9, IC-10 | critical |
| TC-NETWORKING-01 | Provision with OSAC networking disabled | IC-4, IC-5 | critical |
| TC-NETWORKING-02 | Resolve the named VPC and require Flat mode | IC-4 | high |
| TC-POWER-01 | Manage power directly from BMF | IC-4, IC-5, IC-8 | high |
| TC-INVENTORY-01 | Select, assign, and release hosts directly from BMF | IC-2, IC-5, IC-9 | critical |

## Test Cases

### PRD / Cloud Infrastructure Admin: configure NICo

##### Shared Preconditions

An administrator-prepared NICo environment includes one tenant allocated to
OSAC, a labeled Machine pool dedicated to BMF, and credentials for the installer.
The shared OAuth client has `TENANT_ADMIN` in the NICo tenant org and
`PROVIDER_ADMIN` in the org that owns the Machines. The tenant account has
`targetedInstanceCreation` for each Machine pool site as described in design
§4.7. The administrator prepares the Flat VPC and HostInband networking
described in design §4.1.1. Two OSAC tenants exist. The candidate installer,
private API, and AAP project are available.

#### TC-SETUP-01: Configure shared NICo API access and Machine pool

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-5 | high | automated |

**Steps:** 1. Install with the settings in design §4.2 in a namespace without a NICo credential Secret. → 2. Submit requests for both OSAC tenants and inspect BMF selection and the provisioning job target.

**Expected:** Helm creates the NICo credential Secret. BMF reads the Secret, and AAP uses the same credentials through its protected credential configuration. Both provisioning requests use the configured NICo tenant org and the same API identity. BMF selects within the configured pool and the requested hardware type. Provisioning uses the VPC found at each selected Machine's site. Public API responses and diagnostics omit credential values.

#### TC-SETUP-02: Configure NICo through the Enclave Wizard

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-5 | high | manual |

**Steps:** 1. Load the candidate schema in the Enclave plugin/Wizard and enter the NICo settings. → 2. Save and inspect the generated installation configuration.

**Expected:** The Wizard renders and validates the NICo settings. The installer receives the endpoint, org, credentials, Machine pool selector, and explicit `global.networking.provisioningEnabled=false`.

### PRD / Cloud Infrastructure Admin mappings and Tenant User hardware/image selection

##### Shared Preconditions

Shared NICo backend configuration, approved DiskImages with HTTP URL sources, and
BareMetalInstanceTypes exist. Each OSAC type's private selector provides the
UUID of a NICo Instance Type with Machines assigned to it.
NICo boot facilities are prepared, and AAP can create OS definitions from image
URLs and digests. The provider has capacity for the selected type.

#### TC-HARDWARE-01: Selected OSAC type determines eligible NICo hardware

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-2, IC-9 | critical | automated |

**Steps:** Submit a BMI using the selected BareMetalInstanceType. Inspect the
projected selector, BMF's Machine query and claim, and the AAP Instance request.
In the component fixture, use two NICo type UUIDs for the same hardware at two
sites. Include a Machine of the requested type outside the pool.

**Expected:** Fulfillment projects the private `instanceTypeId` selector. BMF
filters the Machine list by that UUID and claims an available Machine inside
the pool at the selected type's site. AAP sends the claimed `machineId` and
uses the `osac-provisioning` VPC from that Machine's site. The provider run
verifies that the resulting Instance uses a Machine assigned to the requested
NICo type and matches the OSAC hardware offering.

#### TC-IMAGE-01: Selected DiskImage determines the installed OS

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-3, IC-6, IC-9, IC-10 | critical | automated |

##### Preconditions

The Machine's site exposes the built-in `qcow-image` template. The test image
and Machine work with the imager's default disk and filesystem selection.

##### Steps

1. Register a DiskImage using `SOURCE_TYPE_HTTP_URL`, the QCOW2 image's HTTP(S) URL, and its SHA-256 digest.
2. Provision a BMI with that image, an SSH public key, and user data. Inspect the template lookup, Operating System and Instance requests, and the installed guest through a provider-authorized test access path.
3. Provision another BMI at the same site with the same image. Compare the OS definitions, then delete the first BMI.
4. Through the Fulfillment API, try creating an `http-url` DiskImage with a missing or invalid URL or a missing or malformed digest.
5. Select a valid `registry` DiskImage in a NICo-backed BMI create request.
   Repeat with a legacy `registry` DiskImage whose `source_ref` is an HTTPS
   URL, and supply `imageChecksum` in the tenant template parameters.
6. Select the HTTP URL image in an instance create request for a provisioning
   path that supports registry images only.

##### Expected Results

- AAP finds `qcow-image` at the claimed Machine's site. The definition sends
  the registered URL as `image_url`, the digest as `image_sha`, and sets
  `allowOverride=true`. After site sync, the Instance request references the
  definition and carries the instance-specific `userData`.
- The guest boots the selected OS, accepts the supplied SSH key, and applies the user data. The installation artifact agrees with the DiskImage URL and digest.
- The two NICo Instances reference different Operating System definitions. Deleting the first BMI removes its definition after its Instance is gone and preserves the second definition.
- Fulfillment accepts the valid registry DiskImage and rejects the invalid DiskImage create requests.
- Fulfillment excludes the tenant-supplied checksum from the NICo image
  inputs. BMF reports a provider-neutral provisioning failure for both
  registry images before launching AAP.
- A registry-only instance Create rejects the HTTP URL image.

### PRD / Cloud Provider Admin catalog and Tenant User provision/release stories

#### TC-LIFECYCLE-01: Create from a catalog offering and release the host

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-4, IC-6, IC-9 | critical | automated |

##### Preconditions

A provider-published catalog offering selects the supported template, image,
and hardware type. The tenant has access and provider capacity is available.

##### Steps

1. Create a BMI through the normal API/CLI using the offering and OSAC references.
2. Observe BMF's saved Machine ID and ownership claim before the OS provisioning job starts. Observe the NICo Instance status, AAP job result, and BMI status. Verify that the selected OS boots on the claimed Machine.
3. Delete the BMI through OSAC and observe the AAP deprovisioning job, then BMF's inventory release.

##### Expected Results

- The request contains no NICo identifiers or provider credentials, and the selected OS boots on eligible hardware.
- AAP completes provisioning when the NICo Instance reports `Ready`.
- AAP creates the NICo Instance on BMF's claimed Machine. During deletion, the AAP job deletes the Instance and waits for Machine availability. BMF clears the claim after the job succeeds, using the Machine ID in `externalHostID`.
- After deletion, the OSAC BMI and its NICo Instance are absent; the original Machine is unassigned and available for reuse. No unrelated allocation is removed.

### PRD / Tenant User: see progress and success or failure

#### TC-PROGRESS-01: Observe provisioning progress and its outcome

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-4, IC-6, IC-9 | high | automated |

**Preconditions:** The component harness controls the NICo Instance status returned to AAP.

**Steps:** 1. Return Instance status `Provisioning` and read the AAP job and BMI status. → 2. Return `Ready` with no guest callback and read the result. → 3. Repeat with `Error` and with `Provisioning` persisting until the job times out.

**Expected:** The tenant sees provisioning in progress while AAP waits for `Ready`. At `Ready` the job succeeds and OSAC reports `PROVISIONED=True`. `Error` and timeout fail the job and surface through the existing provisioning retry and failure conditions with provider-neutral reasons and messages (§4.5).

### PRD / Cloud Provider Admin: existing access controls

#### TC-ISOLATION-01: Enforce OSAC isolation within the shared NICo tenant

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-4, IC-6, IC-8, IC-9, IC-10 | critical | automated |

**Preconditions:** Two OSAC tenants use the same NICo tenant and API access. Approved offerings and capacity are available; neither OSAC tenant has access to the other's tenant-local resources.

##### Steps

1. Provision a BMI for each OSAC tenant and inspect the provider allocations through administrator access.
2. Attempt to list, read, change power on, or delete the other tenant's BMI, use its tenant-local catalog/image, or override the image inputs resolved from the selected DiskImage.
3. Delete one tenant's BMI through its authorized OSAC API and inspect both allocations.

##### Expected Results

- Both allocations are in the NICo tenant allocated to OSAC, each carrying its owning BMI UID. OSAC tenant annotations remain on the OSAC Kubernetes resources; NICo ownership does not require a duplicate OSAC tenant ID.
- OSAC API authorization prevents cross-tenant access and changes, including power operations; BMF does not issue a provider operation for the other tenant's allocation. AAP prepares OS definitions only from the authorized DiskImage's URL and digest. Tenant parameters cannot substitute another artifact or select NICo credentials.
- Deleting one BMI releases only its owned allocation; the other tenant's allocation remains assigned.

### PRD / Individual host lifecycle and recovery documentation scope

#### TC-OWNERSHIP-01: Resume work without duplicating or redirecting an allocation

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-4, IC-6, IC-9, IC-10 | critical | automated |

**Preconditions:** The component harness records provider calls and can restart BMF with its persisted Kubernetes state. BMI state contains the Machine ID in `spec.externalHostID`, and the AAP job result supplies no NICo Instance ID.

##### Steps

1. Restart BMF during provisioning or deletion and change the pool selector
   after the Machine claim.
2. Retry the AAP job after OS-definition creation and let reconciliation finish.
3. Interrupt provisioning after definition creation and delete the BMI before
   an Instance is created.
4. In a separate run, drop the response to the NICo Instance create. Let the AAP
   job stop, then delete the BMI while the NICo REST API shows no Instance on
   the Machine.

##### Expected Results

- BMF saves the Machine ID and verifies the Machine claim before launching
  provisioning. AAP reuses the OS definition on retry and creates at most one
  Instance on the claimed Machine.
- After a restart or pool selector change, power and deprovisioning still use
  the saved Machine ID to find the Instance and verify its BMI UID. No
  additional Instance ID is stored in BMI status.
- The deprovisioning job removes the OS definition even if provisioning stopped
  before Instance creation.
- BMF keeps the claim and finalizer while the create result is unknown. Once
  the site confirms the result, cleanup removes any Instance the BMI owns and
  its OS definition before releasing the Machine.

### PRD / In Scope: OSAC networking provisioning disabled

#### TC-NETWORKING-01: Provision with OSAC networking disabled

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-4, IC-5 | critical | automated |

**Preconditions:** `global.networking.provisioningEnabled=false`. The administrator has prepared the Flat `osac-provisioning` VPC and HostInband networking at the Machine's site. The NICo boot environment can reach the image URL. The component fixture records OSAC networking tasks, BMF power calls, and NICo resource requests separately.

**Steps:** 1. Create and delete a NICo-backed BMI. → 2. Inspect the native Instance request, OSAC networking jobs, resources and conditions, BMF power calls during deletion, and the prepared NICo network resources after deletion.

**Expected:** AAP creates the Instance in the Flat VPC at the Machine's site. The installed OS uses that network without OSAC attachment MAC recording, NetworkAttachment, Fabric Manager task, handoff, DHCP lease query, or BMF networking offboard power-off. After OS provisioning, `NetworkAttachmentsReady`, `NetworkHandoffComplete`, and `IPDiscoveryComplete` are `True` with reason `ProvisioningDisabled`. Attachment status stays empty and the public BMI omits a tenant IP. Instance deletion preserves the VPC and HostInband network. Check guest connectivity through the approved provider test access path.

#### TC-NETWORKING-02: Resolve the named VPC and require Flat mode

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-4 | high | automated |

**Preconditions:** The AAP fixture exposes the claimed Machine and a Ready VPC
named `osac-provisioning` in OSAC's NICo tenant at that Machine's site. It also
exposes a Flat VPC with the same name at another site and a Flat VPC with a
different name at the claimed Machine's site.

| Mode of the matching VPC | Expected result |
|--------------------------|-----------------|
| `FLAT` | The request uses the resolved `vpcId`, `autoNetwork=true`, and an empty or omitted `interfaces` list. |
| `FNN` | Provisioning fails before creating an Instance. |
| `ETHERNET_VIRTUALIZER` | Provisioning fails before creating an Instance. |

**Steps:** Run the provisioning role against each fixture. Include tenant
parameters that try to select a different NICo VPC. Inspect the VPC lookup,
the job result, and any Instance create request.

**Expected:** AAP checks the VPC found by exact name at the claimed Machine's
site in OSAC's NICo tenant. It fails the job for an unsupported mode even when
another Flat VPC is visible. Tenant parameters and OSAC Subnet references
cannot redirect the lookup.

### User direction / Existing BMF power-management path

#### TC-POWER-01: Manage power directly from BMF

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-4, IC-5, IC-8 | high | automated |

##### Preconditions

A NICo-backed BMI is provisioned with saved allocation ownership. BMF has the
shared credential with both roles from design §4.7. The component fixture uses
distinct tenant and provider org names and distinct REST and Core Machine IDs.
It rejects AAP launches during the power phase and records direct provider
calls. The real-provider test uses booted hardware on a NICo installation
that meets the version and Flow requirements in design §7.

##### Steps

1. Request power off through the existing BMI controls and observe the host
   powered off with its Instance still assigned. Then request power on and
   reboot.
2. Inspect the provider requests, the Instance association, and AAP job records.
3. In the component fixture, repeat a power operation while the Tray GET
   reports a transition, then a settled state. Repeat with the GET absent,
   Flow disabled, the Tray unlinked, and a response with unknown or unavailable
   actual state.
4. In the component fixture, associate the Machine with an Instance carrying a
   different BMI UID and repeat a power request.
5. Restore the owned Instance and change the pool selector to exclude the
   claimed Machine. Request a power change, then delete the BMI.
6. On NICo, let a Machine power call time out while its site workflow is still
   running, then delete the BMI.

##### Expected Results

- BMF uses the configured credential and verifies the claim and Instance's BMI UID. Reboot uses the tenant Instance endpoint with `triggerReboot: true`, and BMF observes the Instance return to `Ready`.
- BMF sends `ForceOff` and `On` with `acknowledgeAttachedInstance: true` to the
  owning provider org's Machine endpoint. It reads the Tray endpoint in the
  same org using the Machine's `controllerMachineId` and `siteId`, and confirms
  power only from a settled `actual.state`.
- Transitions require another observation. Unavailable reads and unknown or
  unavailable actual states leave power unconfirmed even if the write returned
  `202 Accepted`.
- In the real-provider test, Tray observations agree with the hardware after
  power off and power on.
- The same Instance and BMI UID are present after each power operation. BMF
  handles the operations without launching AAP jobs.
- An Instance with another BMI UID receives no power operation.
- The selector change leaves the owned Machine eligible for power operations
  and release. It excludes the Machine from new claims.
- BMF holds the Machine claim until the timed-out request can no longer change
  the Machine's power.

### User direction / Direct BMF inventory client

#### TC-INVENTORY-01: Select, assign, and release hosts directly from BMF

| Interface Change | Priority | Automation |
|------------------|----------|------------|
| IC-2, IC-5, IC-9 | critical | automated |

##### Preconditions

BMF has the installation pool label selector and Secret-backed NICo API access.
Matching hardware is available both inside and outside the pool. The component
fixture rejects AAP launches while exercising inventory operations and supports
overlapping BMF reconciliations.

##### Steps

1. Find a free Machine using the installation pool and requested hardware selectors.
2. Have two BMI reconciliations attempt to claim the same Machine, then repeat assignment for the successful owner.
3. Inspect the saved Machine ID, ownership metadata, and provider calls before provisioning.
4. Make the claimed Machine available to simulate completed deprovisioning, then call `UnassignHost` with its saved Machine ID and BMI UID.
5. Repeat release with the Machine claim owned by another BMI UID.

##### Expected Results

- Selection, assignment, and release call NICo directly from BMF using the configured credentials; no AAP job is launched.
- The selected Machine matches the configured pool and requested hardware type. An otherwise eligible Machine outside the pool is not selected.
- After competing reconciliations, `osac.openshift.io/bmi-uid` contains the
  owning BMI UID. Repeating assignment for that BMI preserves its claim and
  the existing pool labels. Metadata assignment creates no NICo Instance and
  starts no provisioning.
- `UnassignHost` clears only the matching BMI claim. The original Machine becomes eligible for selection again and the pool labels remain in place.

## Required Boundary Coverage

All new files below are **proposed**, not existing coverage. Commands for existing
harnesses are verified entry points, not claims that NICo cases already run.
Paths are relative to the repository root unless a working directory is given.

| Component / touched behavior | Cases and interfaces | Tier / owner | Suite, command, and prerequisites | Real boundary and omissions |
|-------------------------------|----------------------|--------------|----------------------------------|-----------------------------|
| Fulfillment image-source validation, access and reference resolution | HARDWARE-01, IMAGE-01, ISOLATION-01; IC-2, IC-3, IC-4 | Component integration / [DEV] | Extend `fulfillment-service/internal/servers/` and `fulfillment-service/it/it_private_baremetal_instance_types_test.go`; proposed DiskImage source/digest and OSAC tenant-isolation cases. From `fulfillment-service/`: `ginkgo run --timeout 10m internal/servers`; deployed from root: `make -C osac-installer test PLATFORM=kind PROFILE=dev NS=osac SUITE=fulfillment`. Requires container runtime and prepared Kind dependencies. | Server suite uses PostgreSQL with in-process servers and controlled identity/external clients; deployed suite uses real Fulfillment, PostgreSQL, authenticated APIs and CLI. Neither proves provider installation. |
| Fulfillment-to-BMF projection and status | HARDWARE-01, IMAGE-01, PROGRESS-01, ISOLATION-01, NETWORKING-01; IC-2..4, IC-6 | Unit / [DEV] | Extend `fulfillment-service/internal/controllers/baremetalinstance/baremetalinstance_reconciler_function_test.go`; from that component: `go test ./internal/controllers/baremetalinstance`. Requires the Go test dependencies. | Real reconciliation logic; controlled Kubernetes/provider clients. Verify that projection preserves the private NICo type selector, the selected DiskImage URL and digest, and trusted OSAC ownership. Deployed handoff is also required in the QE journey below. |
| BMF image compatibility, claims, direct client routing, ownership, finalizers and status | IMAGE-01, LIFECYCLE-01, PROGRESS-01, ISOLATION-01, OWNERSHIP-01, NETWORKING-01, POWER-01, INVENTORY-01; IC-3, IC-4, IC-6, IC-8, IC-9 | Unit + Envtest / [DEV] | Proposed NICo cases in `bare-metal-fulfillment-operator/internal/controller/`; from that component: `make test`. Requires envtest binaries. | Real API server/etcd and BMF reconciliation; NICo and AAP are doubles. Verify BMF rejects a registry image for NICo before launching AAP. Verify persisted Machine identity/claim, owner-checked power lookup after restart, direct inventory and power calls, and that `UnassignHost` follows AAP deprovisioning success. Disabled networking skips attachment MAC recording, NetworkAttachment creation and networking offboard power-off; its conditions report `ProvisioningDisabled` and attachment status stays empty. No Instance ID status/output, Fulfillment/PostgreSQL or guest OS. |
| NICo inventory client selection, assignment, ownership and release | HARDWARE-01, ISOLATION-01, OWNERSHIP-01, INVENTORY-01; IC-2, IC-5, IC-9 | Unit / [DEV] | Extend `bare-metal-fulfillment-operator/internal/inventory/` with proposed `nico_test.go`, following existing inventory tests. From that component: `go test ./internal/inventory`. | Real client and local HTTP transport against a stateful provider double; verify that the Machine query uses the selected type UUID and that pool labels and availability constrain selection. Verify serialized metadata claims, repeat assignment, and release of only the matching BMI claim. Assignment and release affect Machine metadata only. No AAP, live NICo or hardware. |
| NICo management client authentication, power calls and completion parsing | SETUP-01, ISOLATION-01, POWER-01; IC-5, IC-8 | Unit / [DEV] | Extend `bare-metal-fulfillment-operator/internal/management/` with proposed `nico_test.go`, following existing management tests. From that component: `go test ./internal/management`. | Real client and local HTTP transport against a provider double. Verify tenant-org reboot, provider-org Machine power writes and Tray reads, response handling in POWER-01, and claim and BMI UID checks with the configured credential. |
| BMF installed CRDs, configuration and controller wiring | SETUP-01, LIFECYCLE-01, ISOLATION-01, OWNERSHIP-01, NETWORKING-01, POWER-01, INVENTORY-01; IC-4..6, IC-8, IC-9 | Component integration / [DEV] | Extend `bare-metal-fulfillment-operator/test/integration/` with proposed NICo cases. From the component: `make integration-tests` after deploying the candidate operator/CRDs to a dedicated Kind cluster. | Real deployed BMF, Secret mounts and Kubernetes persistence; inventory/management API doubles and recorded AAP jobs. Verify BMF retains the Machine claim until the AAP deprovisioning job succeeds. Verify the installed networking flag produces skipped conditions, empty attachment status and no networking offboard power-off. Fixtures must be added; no live AAP, NICo or hardware. |
| Shared AAP OS provisioning inputs, credential selection and result consumption | SETUP-01, IMAGE-01, LIFECYCLE-01, PROGRESS-01, OWNERSHIP-01; IC-6 | Unit / [DEV] | Extend `osac-operator/pkg/aap/client_test.go` and `pkg/provisioning/aap_provider_test.go`; from `osac-operator/`: `go test ./pkg/aap ./pkg/provisioning`. Requires Go dependencies. | Shared launch code against test clients; verify the job receives BMF's claimed Machine ID and resolved image URL/digest, then reports the OS provisioning result without requiring a NICo Instance ID in its output. No live AAP or NICo. |
| NICo OS definition preparation, provisioning, and deprovisioning | SETUP-01, IMAGE-01, LIFECYCLE-01, PROGRESS-01, ISOLATION-01, OWNERSHIP-01, NETWORKING-01, NETWORKING-02; IC-3, IC-4, IC-5, IC-6, IC-10 | Unit + component integration / [DEV] | Proposed `osac-aap/tests/unit/test_nico_bmaas.py` and `tests/integration/targets/nico_bmaas/`; extend existing `uv run pytest tests/unit` and `make test` entry points from `osac-aap/`. Requires Ansible dependencies and Kind for the component target. | Real Ansible execution and a provider double; verify the site-scoped template lookup, one OS definition per BMI across retries, and Instance creation on the supplied Machine after site sync. Verify VPC lookup by Machine site and exact name. Verify the Flat request and that other modes fail the job before Instance creation. SSH keys and user data belong to the Instance. The create job succeeds on Instance `Ready` and fails on `Error` or timeout. The delete job uses the Machine association and BMI UID to delete only the owned Instance and waits for Machine availability, leaving the claim for BMF. It removes the BMI's definition after Instance deletion or when provisioning stopped before Instance creation. No live AAP server, NICo or physical installation. Register the target before claiming execution readiness. |
| Actual NICo inventory, power, OS-definition, native networking and guest semantics | HARDWARE-01, IMAGE-01, LIFECYCLE-01, ISOLATION-01, OWNERSHIP-01, NETWORKING-01, NETWORKING-02 (Flat row), POWER-01, INVENTORY-01; IC-2..6, IC-8..10 | Contract / real-provider integration / [DEV] | Proposed provider qualification harness; **command unresolved**. Requires supported NICo, eligible hardware, a site exposing the qcow-image template, boot facilities, a Flat VPC and HostInband networking, plus the required roles and per-site grant in design §4.7 and approved guest access. | Must run real NICo for BMF claims/release/power, AAP OS-definition preparation, physical installation, and Instance deletion on the claimed Machine. Verify the guest applies the supplied SSH key and user data. Verify that the allocated Machine has the configured NICo Instance Type UUID. Verify that AAP finds the named Flat VPC, NICo resolves the host interfaces through HostInband, and the guest is accessible through the provider test path. Verify that deletion preserves the VPC and HostInband network. Doubles do not qualify. Generic provider-boundary follow-up: [OSAC-4843](https://redhat.atlassian.net/browse/OSAC-4843). NICo-specific execution ownership remains unresolved. |
| Installer values/schema, Machine pool, shared NICo tenant and Secret-backed API access | SETUP-01, NETWORKING-01, POWER-01, INVENTORY-01; IC-5, IC-8, IC-9 | Helm contract + component integration / [DEV] | Extend `osac-installer` chart checks and deployed install coverage. Existing static entry point: `make -C osac-installer helm-validate`. NICo deployed setup assertion/runner is **proposed; command unresolved**. | Render/schema checks verify that the chart renders the credential Secret from the supplied values. Deployed coverage must prove the pool selector reaches BMF and the BMF clients and AAP use the shared credential for their respective NICo API calls. Preserve explicit `global.networking.provisioningEnabled=false`. |
| Enclave schema uptake and Wizard behavior | SETUP-02; IC-5 | Integration verification / [DEV, Enclave] | Candidate installer schema, consuming plugin version and running Wizard. **Automated runner unresolved; manual steps above.** | Use the actual plugin/schema/Wizard to verify the NICo connection settings, credentials, pool selector, and explicit networking disablement reach the installer. Chart rendering alone does not prove UI behavior. No dedicated execution ticket assigned. |
| Complete tenant catalog-to-host journey | LIFECYCLE-01 with HARDWARE-01, IMAGE-01, ISOLATION-01, NETWORKING-01, POWER-01, INVENTORY-01 assertions; IC-2..6, IC-8..10 except Wizard behavior | E2E / [QE] | Proposed `tests/e2e/bmaas/nico/test_nico_lifecycle.py`, reusing public API/CLI helpers. Once added: proposed `uv run pytest -n 0 tests/e2e/bmaas/nico/test_nico_lifecycle.py` from root. Requires the compatible OSAC stack, AAP, real NICo/hardware, prepared image artifacts, boot facilities, the named Flat VPC and HostInband networking, two OSAC tenants sharing one NICo tenant/API access, the roles and per-site grant in design §4.7, and approved guest access. | Real Fulfillment/PostgreSQL, operators, AAP and NICo; no synthetic completion. Verify the claim precedes the OS job, AAP creates the matching OS definition and Instance, and later deletes the Instance before BMF clears the claim. Verify direct inventory and power calls and physical OS, power, and release outcomes. Exercise the Flat VPC path in NETWORKING-01 and verify that deletion preserves the VPC and HostInband network. NICo fixtures and runner remain unresolved. |

Case names in the matrix abbreviate the `TC-` prefix. Environment preparation and
commands must follow the component suite guides linked by
`docs/INTEGRATION-TESTING.md`; isolated Kind runs must not reuse an unrelated
development cluster.

## Gaps

### Requirement Coverage Gaps

All six user stories, the disabled-networking/installer scope, and the
user-directed BMF inventory and management paths have planned behavioral cases.
Setup, mappings, support limits, and recovery documentation remain a review
deliverable under PRD / In Scope, fourth bullet; they do not need artificial
product test cases.

NICo contract and deployed runner setup, installed shared-access configuration
checks, and Enclave verification ownership still need resolution. The Instance
create and power timeout cases still need testing on NICo. No specific
implementation task is assigned to these gaps.

### Interface Change Coverage Gaps

Every IC has a planned case. The matrix records remaining execution gaps.

## Summary

| Metric | Count |
|--------|-------|
| Total test cases | 14 |
| Critical | 7 |
| High | 7 |
| Medium | 0 |
| Low | 0 |
| Automated | 13 |
| Manual | 1 |
| PRD user stories with planned cases | 6 / 6 |
| Interface changes with planned cases | 8 / 8 |
| Executed implementation tests | 0 |
