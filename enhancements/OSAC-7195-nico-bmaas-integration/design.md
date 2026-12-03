---
title: nico-bmaas-integration
authors:
  - ncarboni@redhat.com
creation-date: 2026-11-20
last-updated: 2026-12-03
tracking-link:
  - https://redhat.atlassian.net/browse/OSAC-7195
  - https://redhat.atlassian.net/browse/OSAC-7895
prd: prd.md
see-also:
  - /enhancements/OSAC-1437-bmaas-networking/design.md
replaces:
  - N/A
superseded-by:
  - N/A
---

# NICo Backend Integration for BMaaS

| Field | Value |
|-------|-------|
| Author(s) | Nick Carboni |
| Jira | [OSAC-7195](https://redhat.atlassian.net/browse/OSAC-7195) |
| Design task | [OSAC-7895](https://redhat.atlassian.net/browse/OSAC-7895) |
| PRD | [prd.md](prd.md) |
| Date | 2026-11-20 |
| Target milestone | 0.6 |

# 1. Overview

This design adds NICo support for BMaaS. BMF selects and claims Machines, and
AAP runs provisioning and deprovisioning jobs.

# 2. Goals and Non-Goals

## 2.1 Goals

- Provision Machines from an administrator-assigned pool.
- Install the selected DiskImage on matching hardware.
- Keep provider configuration and credentials under administrator control.
- Keep host claims separate from OS provisioning.

## 2.2 Non-Goals

- NICo hardware ingestion or firmware/BIOS management.
- OSAC-managed NICo networking (OSAC-7351).
- New tenant lifecycle APIs or direct CaaS worker integration.
- New tenant web-console workflows.

# 3. Motivation / Background

Most existing behavior and integration between services remains unchanged.
Fulfillment checks tenant access to catalog offerings, images, and hardware
types, then resolves the selected references into a BareMetalInstance (BMI) CR. The
bare-metal fulfillment operator (BMF) uses inventory and management clients to
claim hosts and control power, and invokes AAP for provisioning and
deprovisioning. Job references, conditions, and finalizers track progress and
cleanup. Tenant-scoped resources carry `osac.openshift.io/tenant` and, where
applicable, `osac.openshift.io/owner-reference` annotations.

Administrators define hardware selectors in BareMetalInstanceTypes.
Fulfillment copies the selected type's `match_labels` to the BMI's
`spec.selector.hostSelector` for BMF.
DiskImage currently references images in OCI registries. The installer supplies
backend configuration and credentials.

NICo represents physical hosts as Machines, tenant allocations as Instances, and
boot definitions as Operating Systems. Creating an Instance starts provisioning,
so the integration will implement a separate way to claim a Machine before
installation similar to existing backend implementations.

# 4. Design

## 4.1 Architecture

```mermaid
flowchart LR
    BMF[BMF] -->|Machine claims, power, and release| NICo[NICo]
    BMF -->|Provision and deprovision jobs| AAP[AAP]
    AAP -->|OS definition, Instance creation and deletion| NICo
    AAP -->|Job result| BMF
```

BareMetalFulfillment Operator will label machines when claiming them before provisioning.
This separates BMF's ownership claim from the Instance creation that starts installation
which is in line with the pattern developed for other backend implementations. If this
strategy must co-exist with other consumers of NICo (outside of OSAC) then BMF must be the
sole component selecting Machines from its dedicated pool; its claim labels coordinate BMF
rather than excluding unrelated NICo consumers.

1. `FindFreeHost` selects an available, unclaimed Machine based on the selected
   type (details in §4.1.2).
2. `AssignHost` rechecks ownership on the Machine selected by the existing BMF
   allocation flow and sets its `osac.openshift.io/bmi-uid` claim label to the
   BMI UID.
3. AAP verifies the claim and prepares the NICo Operating System based on the
   selected DiskImage content (details in §4.1.3). It creates the Instance on
   the claimed Machine with the BMI UID label, SSH keys, and user data.
4. BMF uses its NICo management client to read Machine power state and handle
   power on, power off, and reboot. The configured identity must have both
   roles described in §4.7.
5. On deletion, BMF cancels any recorded provisioning job that is still running
   and waits for it to stop before starting deprovisioning. AAP deletes the
   owned Instance and waits for NICo to sanitize the Machine and mark it
   available.
6. After the job succeeds, `UnassignHost` clears the Machine's claim label
   when it matches the BMI UID.

AAP polls `GET /v2/org/{org}/nico/instance/{instanceId}` and completes the
provisioning job when the Instance's `status` is `Ready`. This criterion applies
across NICo network modes.

For power operations and deprovisioning, BMF and AAP read the saved Machine's
`instanceId` and verify the Instance's BMI UID. BMF also verifies the Machine's
claim before a power operation. The pool selector applies to new claims.
Power and release remain available for existing allocations after a selector
change, subject to the same ownership checks.

BMF requests a reboot with `triggerReboot: true` on the tenant's Instance
`PATCH` endpoint and polls the Instance for `Ready`.

For an explicit power on or off request, BMF looks up the Machine with
`includeRelation=InfrastructureProvider` and uses `infrastructureProvider.org`
in `PATCH /v2/org/{org}/nico/machine/{machineId}/power`. It sends `On` or
`ForceOff` and sets `acknowledgeAttachedInstance: true` after verifying
ownership.

For observed power, BMF uses the provider org and the Machine's
`controllerMachineId` and `siteId` in
`GET /v2/org/{org}/nico/tray/{controllerMachineId}/power?siteId={siteId}`.
Flow links compute trays to Core Machines by host BMC MAC and uses the Core
Machine ID as the Tray component ID. BMF confirms settled power from `On` or
`Off` in `actual.state`. It polls through `PoweringOn` and `PoweringOff`.
An unavailable or unknown hardware observation leaves power unconfirmed,
including after the Machine power write returns `202 Accepted`.

### 4.1.1 Networking with OSAC provisioning disabled

Install OSAC with `global.networking.provisioningEnabled=false`. At each site
used by the Machine pool, the administrator prepares a `FLAT` VPC named
`osac-provisioning` in OSAC's NICo tenant and sets up HostInband networking.
The pool contains only Machines without DPUs or with DPUs in NIC mode.
The NICo boot environment must be able to reach the image URL.

AAP finds the VPC by exact name in the claimed Machine's site and OSAC's
NICo tenant. It requires `networkVirtualizationType=FLAT` and fails provisioning
before creating an Instance if the mode check fails. AAP uses the resolved
`vpcId`, `autoNetwork=true`, and an empty `interfaces` list when creating the
instance. NICo discovers the Machine's interfaces and assigns addresses. Hosts
at the same site share the VPC, which stays in place after BMI deletion. The
lookup requires no NICo networking settings in the installer or tenant request.

The host stays on the Flat VPC for the life of the Instance, following the
existing BMaaS behavior when provider networking is disabled.

### 4.1.2 Mapping BareMetalInstanceTypes to NICo Instance Types

NICo Instance Types group Machines with compatible hardware at a single site.
The administrator associates Machines with the type in NICo and sets
`instanceTypeId` in the OSAC BareMetalInstanceType's private
`spec.host_label_selector.match_labels` to the NICo type's UUID. The offering
selects both hardware and site. To offer the same hardware at two sites,
configure a separate OSAC type for each site.

During free host selection BMF uses the UUID as the `instanceTypeId` filter on
NICo's Machine list. From those results it selects a Ready, unassigned Machine
that matches the installation pool labels and has no BMF claim.

AAP uses the Machine ID in `spec.externalHostID` as `machineId` for Instance
creation.

### 4.1.3 Mapping DiskImages to NICo Operating Systems

NICo installs QCOW2 images using the built-in `qcow-image` template at the
claimed Machine's site.
AAP lists templates through `GET /v2/org/{org}/nico/ipxe-template?siteId=<siteId>`
using the Machine's site ID and finds the exact name `qcow-image`. If the
template is missing, the job fails before creating the Instance.

AAP creates one Operating System definition per BMI in OSAC's NICo tenant
using `POST /v2/org/{org}/nico/operating-system`. The BMI owns the definition,
so AAP can remove it during deprovisioning. Retries look up the definition by
name and reuse it.

| Field | Value |
|-------|-------|
| `name` | Name derived from the BMI UID. |
| `siteIds` | A list containing only the Machine's site ID. |
| `ipxeTemplateId` | The UUID returned by the template lookup. |
| `ipxeTemplateParameters` | Name-value entries for `image_url` from `DiskImage.spec.source_ref`, `image_sha` from the SHA-256 digest as 64 hex characters, and `ds` set to `nocloud-net;s=${tenant-cloudinit-url}`. |
| `allowOverride` | `true` so each Instance can supply its own `userData`. |

AAP waits for the definition's site association to report `Synced`, then uses
its UUID as `operatingSystemId` in the Instance create request.

At boot, NICo expands `${tenant-cloudinit-url}` to the site's PXE cloud-init
endpoint. The imager downloads and verifies the image, writes it to disk, and
saves the Instance's cloud-init data for first boot. This request uses the
imager's defaults for target disk and root filesystem selection.

After the NICo Instance is gone, the AAP deprovisioning job looks up the
Operating System record by name and deletes it by UUID. The job also removes the
definition if provisioning stopped before creating the Instance.

## 4.2 Install-time configuration

This example enables NICo for BMaaS using OAuth client credentials.

```yaml
global:
  services:
    bmaas:
      enabled: true
  networking:
    provisioningEnabled: false

bmf:
  nico:
    enabled: true
    url: https://nico.example.com
    org: osac
    credentials:
      tokenUrl: https://idp.example.com/realms/nico/protocol/openid-connect/token
      clientId: osac-nico
      clientSecret: "<client-secret>"
    machinePoolSelector:
      pool: osac
```

The `org` value selects the NICo tenant. The `osac` chart creates the credential
Secret from the install values. Assign the OAuth client `TENANT_ADMIN` in that
tenant org and `PROVIDER_ADMIN` in the org that owns the Machines (§4.7).

## 4.3 API Changes

- Add `SOURCE_TYPE_HTTP_URL` to `DiskImage.spec.source_type` (`http-url` in the
  CLI) and an immutable SHA-256 digest field. On DiskImage creation with this
  source type, Fulfillment Service requires a valid HTTP(S) URL in `source_ref`
  and a digest of 64 hex characters.
- BMF checks the resolved DiskImage against its configured backend before
  launching provisioning. A NICo-backed BareMetalInstance requires a
  `SOURCE_TYPE_HTTP_URL` DiskImage. BMF reports an incompatible image through
  the BMI's provisioning status.
- When an `http-url` DiskImage is used for provisioning a BareMetalInstance,
  Fulfillment Service sets `imageURL` from `DiskImage.spec.source_ref` and
  `imageChecksum` from the SHA-256 digest in the BareMetalInstance's
  `spec.templateParameters`.

## 4.4 Scalability and Performance

Load comes from inventory reads and per-Instance provisioning polls. An
Operating System definition syncs its boot parameters and image reference to
the Machine's site. Image cache reuse during provisioning is unverified.
Hardware capacity and installation time remain NICo constraints.

## 4.5 Security Considerations

BMF reads the Helm-managed Secret. The installer supplies the same credentials
through AAP's protected credential configuration. Credentials stay out of
tenant requests, public responses, CR status, and logs. BMF rejects changes to
another BMI's claim or allocation. Tenant inputs cannot override the
installation pool selector or resolved image URL and digest.

Tenant-facing condition reasons and messages use provider-neutral language.
Operator logs carry provider-specific diagnostics for this integration.

This NICo integration defers the network isolation to a later effort. The NICo
backend for bare metal provisioning should not be considered production-ready until
network isolation is implemented.

## 4.6 Failure Handling and Recovery

A NICo Instance status of `Error` or a timeout waiting for `Ready` fails the
provisioning job.

Retries use the saved Machine ID and claim to resume work on an existing
Instance, even after a pool selector change. BMF retains ownership after an
installation failure so deletion can release the host even if provisioning never
completes. The deletion finalizer remains until release is observed.

If BMF cannot tell whether NICo created the Instance, it keeps the Machine
claimed and leaves the finalizers in place. If the NICo REST API cannot confirm
the result, the Cloud Infrastructure Admin checks the site workflow and Core
allocation before BMF retries or releases the Machine.

A NICo power request can still run after the REST call times out. BMF releases
the Machine only once that request can no longer change its power.

## 4.7 RBAC / Tenancy

The Cloud Infrastructure Admin allocates one NICo tenant to OSAC. BMF and AAP
share one OAuth client identity. It requires `TENANT_ADMIN` in the NICo tenant
org and `PROVIDER_ADMIN` in each Machine's owning provider org. With Keycloak,
assign the org-qualified roles to the client's service account so that both
appear in its access token, for example `osac:TENANT_ADMIN` and
`infra:PROVIDER_ADMIN`. NICo checks the role for the org in each request URL.
OSAC enforces access for its own tenants.

`TENANT_ADMIN` lets AAP read the tenant's VPC and published iPXE templates,
create, read, and delete tenant-owned Operating System definitions, and read
and delete the tenant's Instances. BMF can read and reboot those Instances.

A NICo `PROVIDER_ADMIN` grants `targetedInstanceCreation` on OSAC's tenant
account for each site in the Machine pool. BMF uses the grant to list Machines
and write or clear claim labels. BMF and AAP use it to read Machines, and AAP
uses it to create Instances by `machineId`. BMF applies the pool selector within
the authorized sites.

`PROVIDER_ADMIN` lets BMF request Machine power on and off and read observed
power through the Tray API (§4.1). The NICo role is scoped to the provider org.
BMF limits power operations to Machines whose claim and attached Instance
belong to the requesting BMI.

## 4.8 Extensibility / Future-Proofing

Other backends can consume HTTP URL sources using the same DiskImage fields.
The NICo provisioning path uses a resolved VPC ID. A future networking
integration can supply that ID directly.

## 4.9 Risks and Mitigations

**NICo release-candidate dependency.** The live Tray power GET is available in
`v2.5.0-rc.1`. The current stable release, `v2.4.0`, supports Tray power writes
only. Deployments on stable NICo depend on an upstream release that exposes
the read (§7). If the read is unavailable, AAP can install the OS while BMF
reports the BMI as `Failed` and skips start and stop commands.

Document the compatible NICo versions and Flow requirements in the backend
setup guide. Run TC-POWER-01 against the NICo version targeted by the
integration.

# 5. Alternatives Considered

| Alternative | Trade-off |
|-------------|-----------|
| Grant OSAC `TENANT_ADMIN` with `targetedInstanceCreation` only | Limits the OSAC credential to tenant access. NICo supports provisioning and Instance reboot with this access. It denies direct Machine power on and off. Tenant APIs expose Instance lifecycle status, so OSAC cannot verify the Machine's actual power state. BMF reads power state after AAP provisioning and currently marks the BMI `Failed` on power read or write errors, so a permission denial can look like an infrastructure failure. |
| Fully stub BMF inventory APIs and allocate through AAP | Fits a NICo pool shared with other consumers: NICo allocates hosts for OSAC through its normal flow, without a dedicated OSAC pool. It bypasses BMF's claim lifecycle and moves selection and identity recovery into provisioning. |
| Allocate with an iPXE holding script before final OS provisioning | Separates NICo allocation from final installation, but adds a maintained boot script and another boot. The complete staged flow also needs provider validation. |
| Provision from BMF and use AAP only to monitor | Gives BMF control of NICo Instance creation, but requires image and boot inputs in the inventory request and moves installation initiation out of the AAP job. |
| Require prepared NICo OS definitions and deployment image mappings | Avoids creating image resources during provisioning, but adds administrator setup for every image and requires each mapping to agree with the DiskImage artifact. |

# 6. Observability and Monitoring

Use the saved Machine ID to correlate BMF diagnostics, AAP job
results, and NICo records. No new metrics are proposed.

# 7. Impact and Compatibility

The DiskImage source extension is additive. Fulfillment, BMF, and AAP must
support the added image inputs before NICo offerings are enabled.

Installer values and schema expose the settings in §4.2. The consuming Enclave
plugin and Wizard must pick up, render, and validate those settings.

BMF requires a NICo version that exposes the live Tray power GET. The endpoint
is available in `v2.5.0-rc.1`, a release candidate. The `v2.3.5` and `v2.4.0`
Tray power endpoints support writes only. Each site in the Machine pool must
have Flow enabled (`capabilities.flow`) and its Machines linked to compute
trays with a backend that provides live hardware observations. The NICo
reference REST installer deploys Flow.

Administrator guides cover the required org-scoped roles and
`targetedInstanceCreation` grant (§4.7), network setup (§4.1.1), image sources,
boot prerequisites, NICo version and Flow prerequisites, and recovery.
The test plan separates component checks from real-provider evidence.

# 8. Open Questions

None.

# 9. References

- [NICo infra-controller repository](https://github.com/dsx-ai-factory/infra-controller)
- [NICo organization roles in Keycloak](https://github.com/dsx-ai-factory/infra-controller/blob/v2.3.5/docs/configuration/tenant-management-keycloak.md#how-nico-derives-orgs-and-roles)
- [NICo Machine power control](https://github.com/dsx-ai-factory/infra-controller/blob/v2.3.5/rest-api/openapi/spec.yaml#L11972-L12027)
- [NICo Machine power workflow timeout behavior](https://github.com/dsx-ai-factory/infra-controller/blob/v2.5.0-rc.1/rest-api/api/pkg/api/handler/util/common/grpcproxy.go#L201-L223)
- [NICo Instance create recovery](https://github.com/dsx-ai-factory/infra-controller/blob/v2.5.0-rc.1/rest-api/api/pkg/api/handler/instance.go#L2108-L2198)
- [NICo live Tray power endpoint](https://github.com/dsx-ai-factory/infra-controller/blob/v2.5.0-rc.1/rest-api/openapi/spec.yaml#L17557-L17571)
- [NICo v2.3.5 Tray power endpoint](https://github.com/dsx-ai-factory/infra-controller/blob/v2.3.5/rest-api/openapi/spec.yaml#L15936-L15957)
- [NICo v2.4.0 Tray power endpoint](https://github.com/dsx-ai-factory/infra-controller/blob/v2.4.0/rest-api/openapi/spec.yaml#L16325-L16346)
- [NICo Flow Machine and Tray linking](https://github.com/dsx-ai-factory/infra-controller/blob/v2.5.0-rc.1/rest-api/flow/internal/scheduler/jobs/inventorysync/actual_sync_machine.go#L301-L350)
- [NICo Flow reference installation](https://github.com/dsx-ai-factory/infra-controller/blob/v2.3.5/docs/manuals/upgrade.md#L373)
- [BMaaS behavior when provider networking is disabled](https://github.com/osac-project/enhancement-proposals/blob/main/enhancements/OSAC-1437-bmaas-networking/design.md#provider-networking-disabled)
- [OSAC-managed NICo networking (OSAC-7351)](https://redhat.atlassian.net/browse/OSAC-7351)
- [Test plan](testplan.md)

---

## Provenance

Authored: draft @ design 0.15.0 - 7653641, workspace main @ fb227b4fd
Final: respond @ design 0.16.0 - 29c032b, workspace main @ 678b9bb94

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.16.0","ai_workflows":"29c032b","source_repo":"678b9bb94","source_repo_branch":"main","commits_behind_main":0,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","manual-edit","revise","revise","manual-edit","revise","revise","manual-edit","revise","revise","revise","revise","revise","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","manual-edit","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond"],"authoring_modes":["manual","skill"],"context_changed":true,"origin_untracked":false} -->
