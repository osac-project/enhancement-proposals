# BMaaS UEFI Secure Boot Enforcement — Design

| Field | Value |
|---|---|
| Author(s) | Matthieu Bernardin |
| Jira | [OSAC-3035](https://redhat.atlassian.net/browse/OSAC-3035) |
| PRD | [prd.md](prd.md) |
| Date | 2026-12-01 |

## 1. Overview

This design adds Secure Boot declarations to `BareMetalInstanceType` and
`DiskImage`, an immutable `required`/`preferred`/`disabled` intention to
`BareMetalInstance` (BMI), and a declaration-resolved policy. Fulfillment
projects `Disabled`, `Preferred`, or `Required` to the bare-metal fulfillment
operator (BMFO). Before allocation, BMFO resolves and persists the provider
request as an optional boolean; provisioning uses that decision.

Current providers hardcode request-only support: `Preferred` requests Secure
Boot, while `Required` fails before allocation. `Unsupported` selects ordinary
UEFI for `Preferred` but rejects `Required`. A provider may claim fail-closed
support only after provider-specific qualification.

## 2. Goals and Non-Goals

### 2.1 Goals

- Resolve and persist intention and declaration-derived policy at BMI create.
- Reject every declaration blocker for `required` before host allocation.
- Resolve and persist the provider request before allocation.
- Keep provider mapping and future fail-closed qualification behind BMFO's
  inventory boundary.

### 2.2 Non-Goals

- Add CaaS resource fields, service-level overrides, or CaaS-specific status.
- Implement OSAC-owned Redfish/IPMI confirmation, BMH detachment, or a
  validation-image workflow.
- Expose observed firmware state or confirmation status, or implement an
  OSAC-owned force-off operation.
- Verify declarations, image signatures, or keys; add attestation, quarantine,
  automatic failure attribution, or Secure Boot-specific notifications.
- Support VM Secure Boot, tracked by
  [OSAC-7205](https://redhat.atlassian.net/browse/OSAC-7205).

## 3. Background

Metal3 requests `BareMetalHost.spec.bootMode: UEFISecureBoot`; direct
OpenStack/Ironic sets `instance_info.capabilities.secure_boot: "true"`.
Neither proves fail-closed enforcement: sampled Ironic versions may warn and
continue when the Redfish `SecureBoot` resource is absent, while BMH status,
`HostFirmwareSettings`, and cached Ironic state are not fresh confirmation.
Ordinary UEFI or an absent capability is likewise not a portable force-off.

## 4. Design

### 4.1 Resolution and Data Flow

Fulfillment resolves the declarations after locking the selected type and
image, then stores the intention and policy in the BMI create transaction.

| Intention | Hardware and image declarations | BMFO policy |
|---|---|---|
| `REQUIRED` | Both true | `Required` |
| `REQUIRED` | Either false or absent | Create rejected |
| `PREFERRED` or omitted | Both true | `Preferred` |
| `PREFERRED` or omitted | Either false or absent | `Disabled` |
| `DISABLED` | Any | `Disabled` |

The flow is BMI create → resolution → BMFO policy → provider decision → AAP
provider mapping. The caller's origin is irrelevant. Existing CaaS worker
creates omit the intention and therefore take the `PREFERRED` rows.

Fulfillment stores the declaration-resolved policy with the BMI. Projection
uses that stored value, so later declaration updates or CR recreation do not
change that policy. A recreated missing CR has no provider decision and resolves
again before allocation. The selected BareMetalInstanceType declaration is the
hardware input; this feature adds no host-specific probe.

### 4.2 API and BMFO Projection

| Message and field | Type | Contract |
|---|---|---|
| `BareMetalHardwareSpec.uefi_secure_boot_supported` | `optional bool` | Informative, mutable declaration on the selected `BareMetalInstanceType`; absence means unsupported. |
| `DiskImageSpec.uefi_secure_boot_compatible` | `optional bool` | Optional; mutable by authorized image owners; absence means incompatible. |
| `BareMetalInstanceSpec.secure_boot` | `BareMetalInstanceSecureBootIntention` | `REQUIRED`, `PREFERRED`, or `DISABLED`; `UNSPECIFIED` becomes `PREFERRED`; immutable. |
| `BareMetalInstanceStatus.secure_boot_requested` | `optional bool` | Persisted provider request synchronized from BMFO; not observed firmware state. |

The stored policy is private Fulfillment state and is not exposed through the
public API. Existing BMIs have no stored policy or decision.

BMFO receives optional immutable `spec.secureBoot` and stores optional boolean
`status.secureBootRequested`. False remains distinct from absence. Fulfillment
synchronizes the boolean to `status.secure_boot_requested`. Both booleans mean
the persisted provider request, never confirmation or attestation.

Absent BMFO spec and status preserve legacy ordinary-UEFI behavior without
defaulting, mutation, or backfill. New BMIs always project explicit policy.

Legacy CRs retain their existing projected configuration; no persistence
migration is required. Proto, public API, Go, BMFO CRD, and Helm outputs are
regenerated from their sources.

### 4.3 Validation and Lifecycle

`PrivateBareMetalInstancesServer.prepareCreate` canonicalizes omission to
`PREFERRED`, reads both declarations with absence treated as false, applies
§4.1, and persists the intention and policy. A blocked `REQUIRED`
request returns
`InvalidArgument` with `INCOMPATIBLE_SECURE_BOOT_DECLARATIONS`, listing every
blocker in hardware-then-image order with resource identity and corrector role.
It does not search for alternatives. No BMI or allocation is created.

New DiskImages may omit the declaration, which is treated as incompatible.
Authorized image owners may add or change the declaration through
DiskImage Update. Existing BMI or catalog-item references do not block these
updates; unlike architecture removal, no reverse-dependency guard applies.
Legacy absence survives unrelated updates and remains incompatible until an
owner adds a declaration. Hardware and image declaration updates affect only
later BMIs because each existing BMI retains its policy.

BMI intention and stored policy are immutable. Before allocation, BMFO resolves
provider capability when the status boolean is absent, persists the result, and
returns. Later reconciles of that CR use the decision for provisioning. A
controller restart preserves the CR and its decision; a recreated missing CR
resolves again. Fulfillment synchronization preserves the stored policy. Delete
behavior is unchanged.

CLI changes are limited to:

- BMI create: `--secure-boot required|preferred|disabled` (default `preferred`).
- DiskImage create: optional
  `--uefi-secure-boot-compatible=<true|false>`; omission creates no declaration
  and is interpreted as incompatible.
- DiskImage update: explicit `true` or `false` sets the declaration; omission
  preserves the stored declaration.
- BareMetalInstanceType create/update:
  `--uefi-secure-boot-supported=<true|false>`.
- Get/describe: declarations, intention, and whether Secure Boot was requested.

### 4.4 Backend Admission and Mapping

Each provider implementation hardcodes one capability; no user or installer
configuration is added. The capability is one internal enum with a conservative
zero value; exact Go types and names are implementation choices. One possible
shape:

```go
type ProviderCapabilities struct {
    SecureBoot SecureBootSupport
}

type SecureBootSupport uint8

const (
    SecureBootSupportUnsupported SecureBootSupport = iota
    SecureBootSupportRequestOnly
    SecureBootSupportFailClosed
)
```

Current Metal3, BCM, NetBox, and OpenStack paths return `RequestOnly`.

| BMFO policy | `Unsupported` | `RequestOnly` | `FailClosed` |
|---|---|---|---|
| Legacy absence | Resolve false; use ordinary UEFI; do not write status | Same | Same |
| `Disabled` | Resolve and report false; use ordinary UEFI | Same | Same |
| `Preferred` | Resolve and report false; use ordinary UEFI | Resolve and report true; request Secure Boot | Resolve and report true; request Secure Boot |
| `Required` | Reject before allocation | Reject before allocation | Resolve and report true; require fail-closed behavior |

BMFO applies this matrix once before allocation and persists the result for
explicit policies. Legacy absence uses false without writing status. A rejected
`Required` leaves status absent and creates no allocation. Later capability
changes affect only CRs without a persisted decision, including recreated
missing CRs. Provider failures never retry with Secure Boot disabled.

For AAP-backed provisioning, BMFO supplies the persisted decision as the
operator-owned `secure_boot_requested` extra variable rather than sourcing it
from `spec.templateParameters`.

True maps to BMH `spec.bootMode: UEFISecureBoot` or fresh Ironic
`instance_info.capabilities.secure_boot: "true"`. False and legacy absence map
to BMH `UEFI` or omit the Ironic capability after undeploy clears prior state.

A provider path, including NICo, may return `FailClosed` only after it confirms
Secure Boot before tenant-image power-on, fails closed on every non-success
outcome, and passes the E9/E10 real-boundary gate.

### 4.5 Failures, Security, and Operations

| Failure | Result |
|---|---|
| Declaration blocker for `required` | Create fails before persistence or allocation with every blocker. |
| Provider cannot enforce `Required` | Reject before allocation with status absent and no provider call. |
| Provider request returns an error after true | Existing provisioning failure; no ordinary-UEFI retry. |

No roles, permissions, credentials, BMC access, metrics, alerts, or tracing are
added. Existing resource visibility and tenant isolation apply. Resolution adds
no query and constant storage; the resolver call is in memory.

## 5. Interface Changes

| ID | Contract |
|---|---|
| IC-1 | API/admin CLI expose mutable hardware support; absence is unsupported. |
| IC-2 | API/CLI expose optional image declarations; DiskImage Update lets authorized owners add or change the declaration without a BMI/catalog reference guard. |
| IC-3 | API/BMI create CLI expose immutable intention; omission stores `PREFERRED`. |
| IC-4 | API/CLI expose optional boolean `secure_boot_requested`; it is the provisioner request, not observed firmware state. |
| IC-5 | Blocked create returns the exact actionable declaration error before allocation. |
| IC-7 | Fulfillment stores policy, projects it to BMFO `spec.secureBoot`, and synchronizes optional boolean `status.secureBootRequested`; absence preserves legacy behavior. |
| IC-8 | One resolver persists the provider request before allocation; later capability changes affect only CRs without a persisted decision. |
| IC-9 | AAP maps the persisted provider request to provider-native requests. |

IC-6, the former CaaS-specific interface, remains retired. CaaS uses IC-3,
IC-4, and IC-7–IC-9 through the shared BMI contract.

## 6. Compatibility, Risks, and Alternatives

- Existing types, images, BMIs, and CRs are not defaulted, backfilled, migrated,
  or reprovisioned.
  Authorized owners may add declarations to existing types and images. Existing
  BMIs retain stored policy; an extant BMFO CR retains its provider decision,
  while a recreated missing CR resolves again.
- Old clients may omit the DiskImage declaration; omission remains incompatible.
- Current backends request Secure Boot for `Preferred` but reject `Required`.
  The OpenStack/Ironic fail-closed dependency is tracked by
  [RFE-10199](https://redhat.atlassian.net/browse/RFE-10199); other provider
  paths require provider-specific qualification.
- OSAC does not support in-place upgrades. Mixed versions are unsupported;
  generated BMFO CRDs, BMFO, and the AAP role must roll out before Fulfillment
  accepts the new fields.
- No installer setting or UI surface is added. API/CLI and BMaaS documentation
  must explain declaration ownership, defaulting, and current backend limits.
- OSAC-owned Redfish confirmation was rejected because it duplicates provider
  credentials, locking, and power ownership and retains time-of-check gaps.
- `templateParameters` were rejected because users can override them.
- Explicit force-off was rejected because absent/false Ironic capability is not
  a portable disable operation.

## 7. Test Plan

The companion [test plan](testplan.md) covers all ten PRD requirements and all
eight active interfaces. FR-5 and the CaaS branch of FR-7
map to the shared BMI defaulting, visibility, projection, and enforcement cases;
there is no separate CaaS behavior or changed CaaS boundary to duplicate.

E1–E8 cover persisted decisions, preferred fallback, and required rejection.
E9 and E10 qualify fail-closed providers. E11 validates
the current deployed preferred request; E12 is the deferred required-failure
journey. Planning approval is not execution evidence.

---

## Provenance

Authored: draft @ design 0.15.0 - cd88680, workspace feat/OSAC-3035-UEFI-Secure-Boot @ a3ec34fbf (169 behind origin/main)
Final: respond @ design 0.15.0 - 760cf64, workspace feat/OSAC-3035-UEFI-Secure-Boot @ a3ec34fbf (350 behind origin/main)

> Context changed between draft and respond.

<!-- ai-workflow-provenance:{"schema_version":1,"provenance_kind":"session","workflow":"design","workflow_version":"0.15.0","ai_workflows":"760cf64","source_repo":"a3ec34fbf","source_repo_branch":"feat/OSAC-3035-UEFI-Secure-Boot","commits_behind_main":350,"commits_ahead_main":0,"main_ref":"main","phases":["draft","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond","respond","revise","revise","respond","respond","revise","revise","revise","revise","revise","revise","revise","revise","revise","respond","respond","respond","respond","respond","respond","respond","respond"],"authoring_modes":["skill"],"context_changed":true,"origin_untracked":false} -->
