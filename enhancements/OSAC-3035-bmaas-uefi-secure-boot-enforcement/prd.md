# BMaaS UEFI Secure Boot Enforcement

| Field | Value |
|---|---|
| Author(s) | Matthieu Bernardin |
| Jira | [OSAC-3035](https://redhat.atlassian.net/browse/OSAC-3035) |
| Date | 2026-12-01 |

## Problem Statement

OSAC currently has no declarations for whether bare-metal hardware and
DiskImages support UEFI Secure Boot, and Tenant Admins and Tenant Users cannot
choose or observe what OSAC requests and whether enforcement is guaranteed.
Secure Boot can therefore remain disabled when it is available, while
incompatible selections may fail only during provisioning. This leaves tenants
without consistent assurance that
unsigned or tampered boot components are rejected on BMaaS instances and CaaS
bare-metal workers.

## In Scope

- **FR-1 — Hardware support declaration:** Cloud Provider Admins can set
  whether a BareMetalInstanceType's hardware supports UEFI Secure Boot. Cloud
  Provider Admins, Tenant Admins, and Tenant Users can inspect the declaration
  through the CLI and API when permitted to view the type.
  [Clarify: R2.Q1, R3.Q2]
- **FR-2 — Image compatibility declaration:** Cloud Provider Admins, Tenant
  Admins, and Tenant Users can declare whether a DiskImage they create or update
  is Secure Boot compatible. They can inspect the declaration through the CLI
  and API when permitted to view the image. Omission on create is incompatible;
  omission on update preserves the stored value, and no explicit clear operation
  is added. [Clarify: R1.Q4, R2.Q5]

> **Declaration semantics:** FR-1 is set by the Cloud Provider Admin, and FR-2
> is set by the DiskImage creator. Both are informative declarations that
> represent the declarer's knowledge and are not independently verified at
> creation. A `preferred` request does not guarantee enforcement; `required`
> does, as defined by FR-7.

- **FR-3 — Instance intention:** Tenant Admins and Tenant Users select one of
  three Secure Boot intentions for a BareMetalInstance: `required`,
  `preferred`, or `disabled`. `preferred` is the default.
  [Clarify: R1.Q5, R2.Q1, R6.Q1]

| Tenant intention | Hardware and image declarations | Provisioning policy |
|---|---|---|
| `required` | Hardware declared supported and image declared compatible | `required` |
| `required` | Hardware declared unsupported, image declared incompatible, or either declaration missing | Reject before host allocation |
| `preferred` | Hardware declared supported and image declared compatible | `preferred` |
| `preferred` | Hardware declared unsupported, image declared incompatible, or either declaration missing | `disabled` |
| `disabled` | Any | `disabled` |

The declarations are evaluated when the BareMetalInstance is created, and the
resolved policy is stored on the instance. Later declaration updates affect
only new instances. Before allocation, OSAC resolves provider capability,
stores the provider request, and uses that decision for provisioning. Later
capability changes affect only unresolved instances. [Clarify: R6.Q2, R7.Q1]

- **FR-4 — Actionable create-time validation:** Before host allocation,
  `required` is rejected if the selected BareMetalInstanceType
  declares no hardware support, the selected DiskImage declares
  incompatibility, or either declaration is missing. The error identifies each
  blocking declaration and who can correct it. [Clarify: R4.Q1, R4.Q2]
- **FR-5 — Workload consistency:** The same intention resolution, validation,
  request-decision visibility, provider decision, and failure behavior
  apply to tenant-created BMaaS instances and CaaS worker BareMetalInstances.
  [Clarify: R3.Q4, R6.Q4, R7.Q1]
- **FR-6 — Request-decision visibility:** Tenant Admins and Tenant Users can
  inspect through the CLI and API whether OSAC resolved the provider request to
  Secure Boot. This optional value is used for provisioning, not observed
  firmware state, confirmation, or attestation. A positive `preferred` decision
  does not guarantee enablement by a request-only provider.
  [Clarify: R2.Q2, R6.Q3, R7.Q3]
- **FR-7 — Pre-boot enforcement:** A `required` request proceeds only through a
  provider that can confirm Secure Boot before the first boot attempt from the
  selected DiskImage and fail provisioning otherwise. For `preferred`, a
  provider that cannot issue the request selects ordinary UEFI before
  provisioning. An explicit provider error after selecting Secure Boot fails
  without a disabled retry. [Clarify: R5.Q1, R5.Q2, R5.Q4, R6.Q4, R7.Q2]
- **NFR-1 — Backward compatibility:** Existing BareMetalInstanceTypes and
  DiskImages without declarations retain their existing no-Secure-Boot boot
  behavior after upgrade until their owners add declarations. Existing
  instances without Secure Boot policy remain ordinary UEFI and are not
  defaulted, backfilled, migrated, or reprovisioned.
  [Clarify: R3.Q1, R3.Q2, R7.Q4]
- **NFR-2 — Backend consistency:** Users receive the same defaults,
  validation, requested behavior, and failure handling across all supported
  BMaaS management implementations. [Clarify: R2.Q2]
- **NFR-3 — Decision integrity:** The stored policy and provider request do not
  change when a declaration or provider capability is later updated.
  Provisioning uses the persisted request.
  [Clarify: R6.Q2, R7.Q1, R7.Q2, R7.Q3]
- **Verification scope:** The current deployed `preferred` success and
  `required` admission outcomes must be demonstrated end to end. Provider-owned
  fail-closed confirmation remains qualification evidence for providers that
  claim it.

## Out of Scope

- TPM measured boot or clearing TPM state between tenants.
- Independent runtime firmware attestation after provisioning.
- Cryptographic inspection of DiskImage contents or independent verification
  of hardware-support and image-compatibility declarations.
- Automatic detection or population of hardware-support and image-compatibility
  declarations; future detection may populate the same declarations without
  changing their meaning.
- Automatic attribution of a provisioning failure to hardware versus the
  DiskImage, and a Secure Boot-specific host quarantine mechanism.
- Secure Boot and persistent boot or security state for virtual machines,
  which are covered by [OSAC-7205](https://redhat.atlassian.net/browse/OSAC-7205).

## User Stories

### Cloud Provider Admin

- As a Cloud Provider Admin, I want to declare whether each
  BareMetalInstanceType supports Secure Boot so that tenants receive a safe
  default based on the provider's knowledge of its inventory.

### Cloud Provider Admin / Tenant Admin / Tenant User

- As a Cloud Provider Admin, Tenant Admin, or Tenant User, I want to declare
  whether a DiskImage supports Secure Boot when I create or update it so that users can
  identify images for which Secure Boot is available when selecting an
  instance image.

### Tenant Admin / Tenant User

- As a Tenant Admin or Tenant User, I want to see the Secure Boot declarations
  on BareMetalInstanceTypes and DiskImages available to me so that I can
  understand the default and avoid incompatible requests.
- As a Tenant Admin or Tenant User, I want to require, prefer, or disable
  Secure Boot so that I can choose the appropriate protection for each
  bare-metal workload.
- As a Tenant Admin or Tenant User, I want to see whether OSAC will omit Secure
  Boot or ask the provisioner for it without mistaking that request for
  observed firmware state.
- As a Tenant Admin or Tenant User, when I require Secure Boot, I want my tenant
  OS to start only after it is confirmed so that provisioning cannot silently
  downgrade my request.
- As a Tenant Admin or Tenant User, I want BMaaS instances and CaaS workers I
  provision to use the same Secure Boot behavior through provisioning so that
  choosing a CaaS workflow does not weaken the expected boot protection.

## Dependencies

- **BMaaS provisioning backends:** Backends must support the requested
  assurance level. Providers claiming fail-closed enforcement must confirm
  UEFI Secure Boot before tenant-image boot and report failure when they cannot.
- **Resource declarations:** Cloud Provider Admins must provide accurate
  hardware-support declarations, and DiskImage owners are responsible for
  accurate image-compatibility declarations.

---

## Provenance

Authored: draft @ prd 0.11.5 - 7b2b8de, workspace feat/OSAC-3035-UEFI-Secure-Boot @ a3ec34fbf
Final: respond @ prd 0.11.5 - 760cf64, workspace feat/OSAC-3035-UEFI-Secure-Boot @ a3ec34fbf (350 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"prd","workflow_version":"0.11.5","ai_workflows":"760cf64","source_repo":"a3ec34fbf","source_repo_branch":"feat/OSAC-3035-UEFI-Secure-Boot","commits_behind_main":350,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","respond","revise","respond","respond","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
